# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 图片管理器 (Image Manager)
==========================================

Phase 4 核心模块：分析图片素材的尺寸、比例，自动分类用途，
并提供 Base64 内嵌和路径处理能力。

核心功能：
1. 图片分析：读取尺寸、宽高比，自动分类（banner/inline/decoration）
2. 图片路径处理：本地相对路径 / Base64 内嵌 / HTTPS URL
3. 图片与段落自动关联：按文件名顺序或 meta.json 指定映射

使用方式：
    from xiumiflow.utils.image_manager import analyze_images, resolve_image_ref
    images = analyze_images(article_input.images)
    url = resolve_image_ref("img_01.jpg", images, mode="base64")
"""

import base64
import os
import struct
from typing import Optional

from xiumiflow.utils.folder_parser import ImageAsset


# ============================================================
# 图片尺寸读取（纯 Python，无需 Pillow）
# ============================================================

def _read_image_dimensions(file_path: str) -> tuple[int, int]:
    """
    读取图片的宽度和高度（纯 Python 实现，不依赖 Pillow）。

    支持格式：JPEG, PNG, GIF, WebP

    Args:
        file_path: 图片文件路径

    Returns:
        (width, height) 元组，读取失败返回 (0, 0)
    """
    try:
        with open(file_path, "rb") as f:
            header = f.read(32)

            # PNG: 8-byte signature + IHDR chunk
            if header[:8] == b'\x89PNG\r\n\x1a\n':
                # Width at offset 16, Height at offset 20 (4 bytes each, big-endian)
                width = struct.unpack(">I", header[16:20])[0]
                height = struct.unpack(">I", header[20:24])[0]
                return width, height

            # GIF: "GIF87a" or "GIF89a"
            if header[:6] in (b'GIF87a', b'GIF89a'):
                width = struct.unpack("<H", header[6:8])[0]
                height = struct.unpack("<H", header[8:10])[0]
                return width, height

            # JPEG: SOI marker (0xFFD8)
            if header[:2] == b'\xff\xd8':
                return _read_jpeg_dimensions(file_path)

            # WebP: "RIFF" + size + "WEBP"
            if header[:4] == b'RIFF' and header[8:12] == b'WEBP':
                return _read_webp_dimensions(file_path)

    except (IOError, struct.error, IndexError):
        pass

    return 0, 0


def _read_jpeg_dimensions(file_path: str) -> tuple[int, int]:
    """
    读取 JPEG 图片尺寸。

    JPEG 尺寸存储在 SOF (Start of Frame) 标记中，
    需要遍历 JPEG 标记段来找到它。
    """
    try:
        with open(file_path, "rb") as f:
            f.read(2)  # Skip SOI marker

            while True:
                marker = f.read(2)
                if len(marker) < 2:
                    break

                if marker[0] != 0xFF:
                    break

                marker_type = marker[1]

                # SOF markers: 0xC0-0xCF (except 0xC4, 0xC8, 0xCC)
                if marker_type in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                                   0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    f.read(3)  # Skip length (2 bytes) + precision (1 byte)
                    height = struct.unpack(">H", f.read(2))[0]
                    width = struct.unpack(">H", f.read(2))[0]
                    return width, height

                # Skip non-SOF markers
                if marker_type == 0xD9:  # EOI
                    break
                if marker_type in (0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5,
                                   0xD6, 0xD7, 0x01):
                    continue  # Standalone markers, no payload

                # Read and skip segment length
                length_bytes = f.read(2)
                if len(length_bytes) < 2:
                    break
                length = struct.unpack(">H", length_bytes)[0]
                f.seek(length - 2, 1)  # Skip segment data

    except (IOError, struct.error):
        pass

    return 0, 0


def _read_webp_dimensions(file_path: str) -> tuple[int, int]:
    """
    读取 WebP 图片尺寸。

    支持 VP8 (lossy) 和 VP8L (lossless) 格式。
    """
    try:
        with open(file_path, "rb") as f:
            f.read(12)  # Skip RIFF header

            chunk_header = f.read(4)

            if chunk_header == b'VP8 ':
                # Lossy VP8
                f.read(6)  # Skip chunk size (4) + frame tag (3) - already read 4
                f.read(6)  # Skip to dimensions
                data = f.read(4)
                width = struct.unpack("<H", data[0:2])[0] & 0x3FFF
                height = struct.unpack("<H", data[2:4])[0] & 0x3FFF
                return width, height

            elif chunk_header == b'VP8L':
                # Lossless VP8L
                f.read(4)  # Skip chunk size
                f.read(1)  # Skip signature byte
                data = f.read(4)
                bits = struct.unpack("<I", data)[0]
                width = (bits & 0x3FFF) + 1
                height = ((bits >> 14) & 0x3FFF) + 1
                return width, height

            elif chunk_header == b'VP8X':
                # Extended VP8X
                f.read(4)  # Skip chunk size
                f.read(4)  # Skip flags
                data = f.read(6)
                width = (data[0] | (data[1] << 8) | (data[2] << 16)) + 1
                height = (data[3] | (data[4] << 8) | (data[5] << 16)) + 1
                return width, height

    except (IOError, struct.error, IndexError):
        pass

    return 0, 0


# ============================================================
# 图片分类逻辑
# ============================================================

def _classify_image_role(image: ImageAsset) -> str:
    """
    根据图片尺寸和文件名，自动分类推荐用途。

    分类规则：
    - 文件名包含 cover/banner/hero → "cover"
    - 宽图（ratio > 1.8）→ "banner"
    - 方图（0.8 ≤ ratio ≤ 1.2）→ "inline"
    - 竖图（ratio < 0.8）→ "decoration"
    - 默认 → "inline"

    Args:
        image: ImageAsset 对象（需已填充 width/height/ratio）

    Returns:
        推荐用途字符串
    """
    # 文件名优先
    if image.suggested_role == "cover":
        return "cover"

    # 基于宽高比分类
    if image.ratio > 1.8:
        return "banner"
    elif 0.8 <= image.ratio <= 1.2:
        return "inline"
    elif image.ratio < 0.8 and image.ratio > 0:
        return "decoration"

    return "inline"


# ============================================================
# 核心功能：图片分析
# ============================================================

def analyze_images(images: list[ImageAsset]) -> list[ImageAsset]:
    """
    分析图片列表，填充尺寸、比例和推荐用途信息。

    Args:
        images: ImageAsset 列表（由 folder_parser 生成）

    Returns:
        增强后的 ImageAsset 列表（已填充 width/height/ratio/suggested_role）
    """
    if not images:
        print("[IMG] 无图片素材")
        return images

    print(f"\n[...] 正在分析 {len(images)} 张图片素材...")

    for img in images:
        # 读取尺寸
        width, height = _read_image_dimensions(img.path)
        img.width = width
        img.height = height
        img.ratio = round(width / height, 2) if height > 0 else 0.0

        # 自动分类
        img.suggested_role = _classify_image_role(img)

        print(f"      {img.filename}: {width}x{height} "
              f"(ratio={img.ratio}, {img.size_kb:.0f}KB) → {img.suggested_role}")

    # 排序：cover 排最前，然后按文件名排序
    role_priority = {"cover": 0, "banner": 1, "inline": 2, "decoration": 3}
    images.sort(key=lambda x: (role_priority.get(x.suggested_role, 9), x.filename))

    print(f"[✓] 图片分析完成: "
          f"{sum(1 for i in images if i.suggested_role == 'cover')} 封面, "
          f"{sum(1 for i in images if i.suggested_role == 'banner')} banner, "
          f"{sum(1 for i in images if i.suggested_role == 'inline')} 内联, "
          f"{sum(1 for i in images if i.suggested_role == 'decoration')} 装饰")

    return images


# ============================================================
# 图片路径/Base64 处理
# ============================================================

def _get_mime_type(filename: str) -> str:
    """根据文件扩展名返回 MIME 类型"""
    ext = os.path.splitext(filename)[1].lower()
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    return mime_map.get(ext, "image/jpeg")


def image_to_base64(image: ImageAsset, max_size_kb: float = 200) -> str:
    """
    将图片转换为 Base64 Data URI。

    Args:
        image: ImageAsset 对象
        max_size_kb: 最大文件大小限制（KB），超过则返回空字符串

    Returns:
        Base64 Data URI 字符串，或空字符串（如果超过大小限制）
    """
    if image.size_kb > max_size_kb:
        print(f"      [⚠] {image.filename} ({image.size_kb:.0f}KB) 超过 Base64 限制 ({max_size_kb}KB)，跳过")
        return ""

    try:
        with open(image.path, "rb") as f:
            data = f.read()
        mime = _get_mime_type(image.filename)
        b64 = base64.b64encode(data).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except IOError as e:
        print(f"      [⚠] 读取图片失败: {image.filename} → {e}")
        return ""


def resolve_image_ref(
    image_ref: str,
    images: list[ImageAsset],
    mode: str = "relative",
    output_dir: str = "",
) -> str:
    """
    将蓝图中的图片引用（文件名）解析为实际可用的 URL/路径。

    Args:
        image_ref: 图片引用（文件名，如 "img_01.jpg"）
        images: 已分析的 ImageAsset 列表
        mode: 路径模式
            - "relative": 相对路径（本地预览用）
            - "absolute": 绝对路径
            - "base64": Base64 Data URI 内嵌
        output_dir: 输出 HTML 所在目录（用于计算相对路径）

    Returns:
        解析后的图片 URL/路径，找不到则返回空字符串
    """
    # 查找匹配的图片
    target = None
    for img in images:
        if img.filename == image_ref or img.filename.lower() == image_ref.lower():
            target = img
            break

    if not target:
        # 尝试模糊匹配（去掉扩展名比较）
        ref_stem = os.path.splitext(image_ref)[0].lower()
        for img in images:
            img_stem = os.path.splitext(img.filename)[0].lower()
            if ref_stem == img_stem:
                target = img
                break

    if not target:
        return ""

    if mode == "base64":
        b64 = image_to_base64(target)
        if b64:
            return b64
        # Base64 失败，回退到绝对路径
        return target.path

    elif mode == "absolute":
        return target.path

    else:  # relative
        if output_dir:
            try:
                return os.path.relpath(target.path, output_dir)
            except ValueError:
                # 不同盘符时 relpath 会失败
                return target.path
        return target.path


# ============================================================
# 构建图片清单（供 LLM Prompt 使用）
# ============================================================

def build_image_inventory(images: list[ImageAsset]) -> str:
    """
    构建图片素材清单文本，嵌入到 LLM Prompt 中，
    让 LLM 知道有哪些可用图片及其特征。

    Args:
        images: 已分析的 ImageAsset 列表

    Returns:
        格式化的图片清单字符串
    """
    if not images:
        return "（无可用图片素材）"

    lines = [f"共 {len(images)} 张可用图片："]
    for i, img in enumerate(images, 1):
        size_desc = f"{img.width}x{img.height}" if img.width > 0 else "尺寸未知"
        lines.append(
            f"  {i}. `{img.filename}` — {size_desc}, "
            f"{img.size_kb:.0f}KB, 推荐用途: {img.suggested_role}"
        )

    lines.append("")
    lines.append("在蓝图中引用图片时，请使用 image_ref 字段指定文件名，例如：")
    lines.append('  "image_ref": "img_01.jpg"')

    return "\n".join(lines)


# ============================================================
# 自动分配图片到段落
# ============================================================

def auto_assign_images(
    images: list[ImageAsset],
    num_paragraphs: int,
    meta_mapping: Optional[dict] = None,
) -> dict[int, ImageAsset]:
    """
    自动将图片分配到文章段落位置。

    分配策略：
    1. 如果 meta.json 中有 image_mapping → 按指定映射
    2. 否则按顺序均匀分配：
       - cover 图 → 标题位置（段落 0）
       - 其余图片均匀分布在正文段落之间

    Args:
        images: 已分析的 ImageAsset 列表
        num_paragraphs: 文章段落数
        meta_mapping: meta.json 中的 image_mapping 配置

    Returns:
        {段落索引: ImageAsset} 的映射字典
    """
    assignment = {}

    if not images:
        return assignment

    # 方案 1：使用 meta.json 中的映射
    if meta_mapping:
        for filename, position in meta_mapping.items():
            # 查找对应图片
            target = None
            for img in images:
                if img.filename == filename or img.filename.lower() == filename.lower():
                    target = img
                    break

            if not target:
                continue

            # 解析位置
            if position == "title" or position == "cover":
                assignment[0] = target
            elif position.startswith("after_paragraph_"):
                try:
                    idx = int(position.split("_")[-1])
                    assignment[idx] = target
                except ValueError:
                    pass

        return assignment

    # 方案 2：自动均匀分配
    cover_images = [img for img in images if img.suggested_role == "cover"]
    other_images = [img for img in images if img.suggested_role != "cover"]

    # 封面图 → 位置 0
    if cover_images:
        assignment[0] = cover_images[0]

    # 其余图片均匀分布
    if other_images and num_paragraphs > 1:
        step = max(1, num_paragraphs // (len(other_images) + 1))
        for i, img in enumerate(other_images):
            pos = min((i + 1) * step, num_paragraphs - 1)
            assignment[pos] = img

    return assignment


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python image_manager.py <图片文件或文件夹路径>")
        sys.exit(1)

    path = sys.argv[1]

    if os.path.isdir(path):
        # 分析文件夹中的所有图片
        from xiumiflow.utils.folder_parser import _classify_files
        classified = _classify_files(path)
        from xiumiflow.utils.folder_parser import _parse_image_files
        images = _parse_image_files(classified["image_files"])
        images = analyze_images(images)
        print(f"\n图片清单:\n{build_image_inventory(images)}")
    elif os.path.isfile(path):
        # 分析单张图片
        w, h = _read_image_dimensions(path)
        print(f"图片: {path}")
        print(f"尺寸: {w}x{h}")
        print(f"比例: {w/h:.2f}" if h > 0 else "比例: N/A")
    else:
        print(f"[✗] 路径不存在: {path}")
        sys.exit(1)
