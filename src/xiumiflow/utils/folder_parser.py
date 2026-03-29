# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 文件夹输入解析器 (Folder Parser)
=================================================

Phase 4 核心模块：解析用户提供的文件夹，提取文字稿、图片素材和元数据配置，
返回标准化的 ArticleInput 数据结构。

支持的文件类型：
- 文字稿：.md / .txt（支持 Markdown 标记）
- 图片素材：.jpg / .jpeg / .png / .gif / .webp
- 元数据配置：meta.json（可选）

使用方式：
    from xiumiflow.utils.folder_parser import parse_folder
    article_input = parse_folder("./my_article_folder/")
"""

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ============================================================
# 数据结构定义
# ============================================================

@dataclass
class ImageAsset:
    """图片素材信息"""
    path: str               # 文件绝对路径
    filename: str            # 文件名（含扩展名）
    width: int = 0           # 宽度 px（由 image_manager 填充）
    height: int = 0          # 高度 px（由 image_manager 填充）
    ratio: float = 0.0       # 宽高比（由 image_manager 填充）
    size_kb: float = 0.0     # 文件大小 KB
    suggested_role: str = ""  # 推荐用途: "cover" / "banner" / "inline" / "decoration"
    base64_data: str = ""    # （可选）Base64 编码数据


@dataclass
class ArticleInput:
    """标准化的文章输入数据结构"""
    title: str                          # 文章标题（从文字稿或 meta 中提取）
    text_content: str                   # 完整文字稿内容
    images: list[ImageAsset] = field(default_factory=list)  # 图片素材列表
    meta: dict = field(default_factory=dict)                # 元数据配置
    source_folder: str = ""             # 原始文件夹路径


# ============================================================
# 文件类型识别
# ============================================================

# 支持的文字稿扩展名
TEXT_EXTENSIONS = {".md", ".txt", ".markdown"}

# 支持的图片扩展名
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

# 元数据文件名
META_FILENAME = "meta.json"

# 封面图文件名模式（不区分大小写）
COVER_PATTERNS = {"cover", "封面", "hero", "banner", "头图"}


def _classify_files(folder_path: str) -> dict:
    """
    扫描文件夹，将所有文件按类型分类。

    Args:
        folder_path: 文件夹路径

    Returns:
        {
            "text_files": [路径列表],
            "image_files": [路径列表],
            "meta_file": 路径或 None,
            "other_files": [路径列表]
        }
    """
    result = {
        "text_files": [],
        "image_files": [],
        "meta_file": None,
        "other_files": [],
    }

    folder = Path(folder_path)
    if not folder.is_dir():
        raise FileNotFoundError(f"文件夹不存在: {folder_path}")

    for item in sorted(folder.iterdir()):
        if item.is_dir():
            continue  # 跳过子文件夹

        ext = item.suffix.lower()
        name = item.name.lower()

        if name == META_FILENAME:
            result["meta_file"] = str(item)
        elif ext in TEXT_EXTENSIONS:
            result["text_files"].append(str(item))
        elif ext in IMAGE_EXTENSIONS:
            result["image_files"].append(str(item))
        else:
            result["other_files"].append(str(item))

    return result


# ============================================================
# 文字稿解析
# ============================================================

def _extract_title_from_text(text: str) -> str:
    """
    从文字稿中提取标题。

    优先级：
    1. Markdown 一级标题（# 标题）
    2. 第一行非空文本

    Args:
        text: 文字稿内容

    Returns:
        提取的标题字符串
    """
    lines = text.strip().split("\n")

    # 尝试匹配 Markdown 一级标题
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()

    # 回退：使用第一行非空文本
    for line in lines:
        stripped = line.strip()
        if stripped:
            return stripped

    return "未命名文章"


def _read_text_file(file_path: str) -> str:
    """
    读取文字稿文件内容。

    支持 UTF-8 和 GBK 编码自动检测。

    Args:
        file_path: 文件路径

    Returns:
        文件内容字符串
    """
    # 优先尝试 UTF-8
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except UnicodeDecodeError:
        pass

    # 回退到 GBK（常见中文编码）
    try:
        with open(file_path, "r", encoding="gbk") as f:
            return f.read()
    except UnicodeDecodeError:
        pass

    # 最终回退：忽略错误字符
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


# ============================================================
# 图片素材解析
# ============================================================

def _parse_image_files(image_paths: list[str]) -> list[ImageAsset]:
    """
    解析图片文件列表，生成 ImageAsset 对象。

    此阶段只读取文件基本信息（路径、文件名、大小），
    图片尺寸和推荐用途由 image_manager.py 后续填充。

    Args:
        image_paths: 图片文件路径列表

    Returns:
        ImageAsset 列表
    """
    assets = []
    for path in image_paths:
        p = Path(path)
        filename = p.name
        size_kb = p.stat().st_size / 1024

        # 根据文件名猜测用途
        name_lower = p.stem.lower()
        suggested_role = "inline"  # 默认为内联配图

        for pattern in COVER_PATTERNS:
            if pattern in name_lower:
                suggested_role = "cover"
                break

        assets.append(ImageAsset(
            path=str(p.resolve()),
            filename=filename,
            size_kb=round(size_kb, 1),
            suggested_role=suggested_role,
        ))

    return assets


# ============================================================
# 元数据解析
# ============================================================

def _load_meta(meta_path: Optional[str]) -> dict:
    """
    加载 meta.json 配置文件。

    Args:
        meta_path: meta.json 文件路径，None 表示不存在

    Returns:
        元数据字典（如果文件不存在或解析失败，返回空字典）
    """
    if not meta_path or not os.path.exists(meta_path):
        return {}

    try:
        with open(meta_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        if isinstance(meta, dict):
            return meta
    except (json.JSONDecodeError, IOError) as e:
        print(f"[⚠] meta.json 解析失败: {e}")

    return {}


# ============================================================
# 主入口：解析文件夹
# ============================================================

def parse_folder(folder_path: str) -> ArticleInput:
    """
    解析用户提供的文件夹，返回标准化的 ArticleInput 数据结构。

    文件夹结构约定：
        input_folder/
        ├── text.md          # 或 text.txt — 文字稿
        ├── meta.json        # （可选）元数据配置
        ├── cover.jpg        # （可选）封面图
        ├── img_01.jpg       # 配图 1
        ├── img_02.png       # 配图 2
        └── ...

    Args:
        folder_path: 文件夹路径

    Returns:
        ArticleInput 数据结构

    Raises:
        FileNotFoundError: 文件夹不存在
        ValueError: 文件夹中没有文字稿
    """
    folder_path = os.path.abspath(folder_path)
    print(f"\n[...] 正在解析文件夹: {folder_path}")

    # Step 1: 扫描并分类文件
    classified = _classify_files(folder_path)

    text_files = classified["text_files"]
    image_files = classified["image_files"]
    meta_file = classified["meta_file"]

    print(f"      文字稿: {len(text_files)} 个")
    print(f"      图片: {len(image_files)} 个")
    print(f"      元数据: {'有' if meta_file else '无'}")

    # Step 2: 读取文字稿
    if not text_files:
        raise ValueError(
            f"文件夹 {folder_path} 中没有找到文字稿文件 "
            f"(支持的格式: {', '.join(TEXT_EXTENSIONS)})"
        )

    # 如果有多个文字稿，优先选择 text.md / text.txt / content.md
    preferred_names = {"text.md", "text.txt", "content.md", "content.txt", "article.md", "article.txt"}
    selected_text = text_files[0]  # 默认选第一个
    for tf in text_files:
        if Path(tf).name.lower() in preferred_names:
            selected_text = tf
            break

    text_content = _read_text_file(selected_text)
    print(f"      选中文字稿: {Path(selected_text).name} ({len(text_content)} 字符)")

    # Step 3: 解析图片素材
    images = _parse_image_files(image_files)

    # Step 4: 加载元数据
    meta = _load_meta(meta_file)

    # Step 5: 确定标题
    # 优先级：meta.json > 文字稿中提取
    title = meta.get("title", "") or _extract_title_from_text(text_content)

    # Step 6: 构建 ArticleInput
    article_input = ArticleInput(
        title=title,
        text_content=text_content,
        images=images,
        meta=meta,
        source_folder=folder_path,
    )

    print(f"[✓] 文件夹解析完成:")
    print(f"      标题: {article_input.title}")
    print(f"      文字稿长度: {len(article_input.text_content)} 字符")
    print(f"      图片数量: {len(article_input.images)} 张")
    if article_input.images:
        for img in article_input.images:
            print(f"        - {img.filename} ({img.size_kb:.1f} KB, 用途: {img.suggested_role})")
    if meta:
        print(f"      元数据: {list(meta.keys())}")

    return article_input


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python folder_parser.py <文件夹路径>")
        print("示例: python folder_parser.py ./data/sample_article/")
        sys.exit(1)

    folder = sys.argv[1]
    try:
        result = parse_folder(folder)
        print(f"\n解析结果:")
        print(f"  标题: {result.title}")
        print(f"  文字稿: {len(result.text_content)} 字符")
        print(f"  图片: {len(result.images)} 张")
        print(f"  元数据: {result.meta}")
    except (FileNotFoundError, ValueError) as e:
        print(f"[✗] 错误: {e}")
        sys.exit(1)
