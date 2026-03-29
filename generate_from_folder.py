# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 文件夹一键生成入口 (Generate from Folder)
=========================================================

Phase 4 主入口：用户提供一个文件夹（包含图片 + 文字稿），
系统自动组织素材、挑选组件、排版渲染，输出一篇高质量的微信公众号文章 HTML。

使用方式：
    python generate_from_folder.py ./my_article_folder/
    python generate_from_folder.py ./my_article_folder/ --output ./output.html
    python generate_from_folder.py ./my_article_folder/ --tone lively --color-scheme warm
    python generate_from_folder.py ./my_article_folder/ --image-mode base64
"""

import argparse
import json
import os
import re
import sys
import time

# 导入项目模块
from folder_parser import parse_folder, ArticleInput
from image_manager import (
    analyze_images,
    build_image_inventory,
    resolve_image_ref,
    image_to_base64,
)
from generator import (
    load_templates,
    call_llm_for_blueprint,
    resolve_templates,
    assemble_article,
    save_html,
    map_data_to_template,
    render_component,
    enhance_images,
    TEMPLATES_PATH,
    BLUEPRINT_PATH,
)
from image_generator import (
    generate_image,
    build_image_prompt,
    get_image_for_component,
    _detect_theme,
    get_css_gradient,
)


# ============================================================
# 图片引用解析：将蓝图中的 image_ref 替换为实际路径
# ============================================================

def resolve_image_references(
    blueprint: dict,
    images: list,
    image_mode: str = "relative",
    output_dir: str = "",
) -> dict:
    """
    解析蓝图中所有组件的图片引用，替换为实际可用的路径/Base64。

    遍历蓝图中的每个组件，查找 data 中的 image_ref 字段，
    将其替换为对应图片的实际 URL/路径。

    Args:
        blueprint: LLM 生成的蓝图字典
        images: 已分析的 ImageAsset 列表
        image_mode: 图片路径模式 ("relative" / "absolute" / "base64")
        output_dir: 输出 HTML 所在目录

    Returns:
        更新后的蓝图字典
    """
    if not images:
        return blueprint

    components = blueprint.get("components", [])
    resolved_count = 0

    for comp in components:
        data = comp.get("data", {})
        if not isinstance(data, dict):
            continue

        # 查找 image_ref 字段
        image_ref = data.get("image_ref", "")
        if image_ref:
            resolved_url = resolve_image_ref(
                image_ref, images, mode=image_mode, output_dir=output_dir
            )
            if resolved_url:
                # 将解析后的 URL 写入 image_url 字段（模板使用此字段）
                data["image_url"] = resolved_url
                resolved_count += 1
                print(f"      [IMG] {image_ref} → {_truncate_url(resolved_url)}")
            else:
                print(f"      [⚠] 图片引用未找到: {image_ref}")

        # 也处理 image_url_1, image_url_2 等字段中可能的文件名引用
        for key in list(data.keys()):
            if key.startswith("image_") and key != "image_ref" and key != "image_url":
                val = data[key]
                if isinstance(val, str) and _looks_like_filename(val):
                    resolved = resolve_image_ref(
                        val, images, mode=image_mode, output_dir=output_dir
                    )
                    if resolved:
                        data[key] = resolved
                        resolved_count += 1

    print(f"[✓] 图片引用解析完成: {resolved_count} 个引用已替换")
    return blueprint


def _truncate_url(url: str, max_len: int = 60) -> str:
    """截断过长的 URL 用于日志显示"""
    if len(url) <= max_len:
        return url
    if url.startswith("data:"):
        return f"data:...base64 ({len(url)} chars)"
    return url[:max_len] + "..."


def _looks_like_filename(text: str) -> bool:
    """判断字符串是否看起来像文件名"""
    if not text:
        return False
    # 检查是否包含图片扩展名
    ext_pattern = r'\.(jpg|jpeg|png|gif|webp)$'
    return bool(re.search(ext_pattern, text, re.IGNORECASE))


# ============================================================
# 增强 User Prompt：注入图片信息和元数据
# ============================================================

def build_enhanced_prompt(
    text_content: str,
    images: list,
    meta: dict = None,
) -> str:
    """
    构建增强版的 User Prompt，包含文字稿和图片/元数据信息。

    Args:
        text_content: 原始文字稿
        images: 已分析的 ImageAsset 列表
        meta: 元数据配置

    Returns:
        增强后的 User Prompt 字符串
    """
    parts = []

    # 元数据提示
    if meta:
        meta_hints = []
        if meta.get("tone"):
            meta_hints.append(f"基调偏好: {meta['tone']}")
        if meta.get("color_scheme"):
            meta_hints.append(f"配色偏好: {meta['color_scheme']}")
        if meta.get("author"):
            meta_hints.append(f"作者: {meta['author']}")
        if meta.get("extra_notes"):
            meta_hints.append(f"额外说明: {meta['extra_notes']}")

        if meta_hints:
            parts.append("【用户偏好】")
            parts.append("\n".join(meta_hints))
            parts.append("")

    # 文字稿
    parts.append("【文字稿内容】")
    parts.append(text_content)

    return "\n".join(parts)


# ============================================================
# AI 图片生成：为缺少图片的组件调用 Gemini 生成配图
# ============================================================

# 需要图片的组件角色
IMAGE_ROLES = {"image", "photo", "cover", "banner"}

# 可以添加装饰图的角色（可选，用于美化）
DECORATABLE_ROLES = {"title", "section_title", "summary"}


def generate_ai_images_for_blueprint(
    blueprint: dict,
    article_text: str,
    max_images: int = 5,
) -> dict:
    """
    扫描蓝图中需要图片但缺少 image_url 的组件，
    调用 Gemini 文生图模型为其生成配图。

    只处理以下情况：
    1. role 为 image/photo/cover/banner 且 data 中无有效 image_url
    2. role 为 title/section_title 且 data 中有 image_url 占位符

    Args:
        blueprint: LLM 生成的蓝图字典
        article_text: 完整文章文本（用于主题检测和 prompt 构建）
        max_images: 最多生成的图片数量（避免过多 API 调用）

    Returns:
        更新后的蓝图字典（image_url 已替换为生成的图片 base64）
    """
    import base64 as b64_mod

    components = blueprint.get("components", [])
    theme = _detect_theme(article_text)
    generated_count = 0
    failed_count = 0

    # 透明占位符标识
    PLACEHOLDER = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"

    print(f"\n[AI-IMG] 开始为蓝图组件生成 AI 配图 (主题: {theme}, 上限: {max_images} 张)...")

    for comp in components:
        if generated_count >= max_images:
            print(f"[AI-IMG] 已达到最大生成数量 ({max_images})，跳过剩余组件")
            break

        role = comp.get("role", "").lower()
        data = comp.get("data", {})
        if not isinstance(data, dict):
            continue

        # 判断是否需要生成图片
        needs_image = False
        image_key = "image_url"  # 要填充的字段名

        # 情况 1: 图片类角色，且没有有效的 image_url
        if role in IMAGE_ROLES:
            current_url = data.get("image_url", "")
            has_image_ref = bool(data.get("image_ref", ""))
            if not current_url or current_url == PLACEHOLDER:
                if not has_image_ref:  # 没有用户提供的图片引用
                    needs_image = True

        # 情况 2: 标题/banner 类角色，有 background_image_url 占位符
        if role in DECORATABLE_ROLES:
            for key in ("background_image_url", "image_url", "center_image_url"):
                val = data.get(key, "")
                if val == PLACEHOLDER or (not val and key in data):
                    image_key = key
                    needs_image = True
                    break

        if not needs_image:
            continue

        # 构建图片生成 prompt
        title = data.get("title", "") or data.get("content", "")[:50]
        content = data.get("content", "") or data.get("caption", "")
        style_hints = comp.get("style_hints", [])

        # 根据角色选择图片类型
        if role in ("cover", "banner", "title"):
            img_role = "hero"
            size = "1024x1024"
        elif role in ("section_title",):
            img_role = "icon"
            size = "512x512"
        else:
            img_role = "inline"
            size = "1024x1024"

        prompt = build_image_prompt(
            role=img_role,
            title=title,
            content=content,
            theme=theme,
            style=_pick_style_from_hints(style_hints),
        )

        print(f"[AI-IMG] 组件 #{comp.get('order', '?')} (role={role}): 生成中...", flush=True)

        # 调用 Gemini 生成图片
        img_path = generate_image(prompt, size=size)

        if img_path:
            # 转为 base64 data URI（微信兼容）
            try:
                with open(img_path, "rb") as f:
                    img_data = f.read()
                ext = os.path.splitext(img_path)[1].lower()
                mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(ext, "image/png")
                data_uri = f"data:{mime};base64,{b64_mod.b64encode(img_data).decode()}"
                data[image_key] = data_uri
                generated_count += 1
                print(f"[AI-IMG] ✓ 组件 #{comp.get('order', '?')}: 图片已生成 ({len(img_data)//1024}KB)")
            except Exception as e:
                print(f"[AI-IMG] ⚠ 组件 #{comp.get('order', '?')}: 图片读取失败: {e}")
                failed_count += 1
        else:
            failed_count += 1
            print(f"[AI-IMG] ⚠ 组件 #{comp.get('order', '?')}: Gemini 生成失败，将使用 CSS 渐变替代")

    print(f"[AI-IMG] 完成: {generated_count} 张生成成功, {failed_count} 张失败/跳过")
    return blueprint


def _pick_style_from_hints(style_hints: list) -> str:
    """从 style_hints 中推断图片风格"""
    hints_str = " ".join(style_hints).lower()
    if any(kw in hints_str for kw in ("水彩", "watercolor", "手绘")):
        return "watercolor"
    if any(kw in hints_str for kw in ("扁平", "flat", "矢量")):
        return "flat"
    if any(kw in hints_str for kw in ("渐变", "gradient", "抽象")):
        return "gradient"
    if any(kw in hints_str for kw in ("简约", "minimalist", "简洁")):
        return "minimalist"
    return "modern"


# ============================================================
# 主入口：一键从文件夹生成公众号文章
# ============================================================

def generate_from_folder(
    folder_path: str,
    output_path: str = None,
    image_mode: str = "relative",
    enable_ai_images: bool = True,
    generate_images: bool = False,
    max_generated_images: int = 3,
) -> str:
    """
    一键从文件夹生成公众号文章。

    完整流水线：
    1. 解析文件夹 → ArticleInput
    2. 分析图片素材 → ImageAsset[]
    3. 构建增强 Prompt（含图片清单）
    4. LLM 生成蓝图（含图片引用）
    5. 解析图片引用 → 实际路径/Base64
    6. (可选) AI 图片生成 → 为缺少图片的组件调用 Gemini 生成配图
    7. 模板检索 + Jinja2 渲染
    8. 图片增强（CSS 渐变降级）
    9. 保存输出

    Args:
        folder_path: 包含图片和文字稿的文件夹路径
        output_path: 输出 HTML 文件路径（默认为 folder_path/output.html）
        image_mode: 图片路径模式
            - "relative": 相对路径（本地预览）
            - "absolute": 绝对路径
            - "base64": Base64 内嵌（适合小图）
        enable_ai_images: 是否启用图片增强（CSS 渐变降级）
        generate_images: 是否调用 Gemini 文生图模型主动生成配图
        max_generated_images: AI 生成图片的最大数量

    Returns:
        生成的 HTML 文件路径
    """
    start_time = time.time()

    print("=" * 60)
    print("  XiumiFlow AI v4.0 - 文件夹一键生成引擎")
    print(f"  输入: {folder_path}")
    print(f"  图片模式: {image_mode}")
    print(f"  AI 文生图: {'✅ 启用 (Gemini)' if generate_images else '❌ 禁用'}")
    print("=" * 60)

    # ── Step 1: 解析文件夹 ──
    article_input = parse_folder(folder_path)

    # ── Step 2: 分析图片素材 ──
    images = analyze_images(article_input.images)

    # ── Step 3: 构建图片清单（供 LLM 感知） ──
    image_inventory = build_image_inventory(images)

    # ── Step 4: 构建增强 User Prompt ──
    enhanced_prompt = build_enhanced_prompt(
        article_input.text_content,
        images,
        article_input.meta,
    )

    print(f"\n[...] 增强 Prompt 长度: {len(enhanced_prompt)} 字符")
    print(f"      图片清单: {len(images)} 张图片已告知 LLM")

    # ── Step 5: LLM 生成蓝图（含图片引用） ──
    blueprint = call_llm_for_blueprint(
        enhanced_prompt,
        mode="semantic",
        image_inventory=image_inventory,
        generate_images=generate_images,
    )

    # ── Step 6: 解析图片引用 → 实际路径 ──
    output_dir = os.path.dirname(os.path.abspath(output_path or folder_path))
    blueprint = resolve_image_references(
        blueprint, images,
        image_mode=image_mode,
        output_dir=output_dir,
    )

    # ── Step 6.5 (可选): AI 文生图 —— 为缺少图片的组件调用 Gemini 生成配图 ──
    ai_img_count = 0
    if generate_images:
        blueprint = generate_ai_images_for_blueprint(
            blueprint,
            article_text=article_input.text_content,
            max_images=max_generated_images,
        )
        # 统计生成的图片数
        for comp in blueprint.get("components", []):
            data = comp.get("data", {})
            for key, val in data.items():
                if isinstance(val, str) and val.startswith("data:image/") and len(val) > 1000:
                    ai_img_count += 1
                    break

    # ── Step 7: 智能模板检索 ──
    blueprint = resolve_templates(blueprint)

    # ── Step 8: 加载模板库 + 渲染 HTML ──
    template_map = load_templates()
    article_html = assemble_article(blueprint, template_map)

    # ── Step 9: 图片增强（CSS 渐变降级） ──
    if enable_ai_images:
        article_html = enhance_images(article_html, article_input.text_content)

    # ── Step 10: 保存输出 ──
    if output_path is None:
        output_path = os.path.join(folder_path, "output.html")

    save_html(article_html, output_path)

    # 保存蓝图（含检索结果和图片引用）
    blueprint_path = os.path.join(
        os.path.dirname(output_path), "article_blueprint.json"
    )
    with open(blueprint_path, "w", encoding="utf-8") as f:
        json.dump(blueprint, f, ensure_ascii=False, indent=2)

    elapsed = time.time() - start_time

    print("\n" + "=" * 60)
    print("  ✅ 文章生成完成！")
    print(f"  📄 输出文件: {output_path}")
    print(f"  📋 蓝图文件: {blueprint_path}")
    print(f"  🖼️  用户图片: {len(images)} 张")
    if generate_images:
        print(f"  🎨 AI 生成图片: {ai_img_count} 张 (Gemini)")
    print(f"  ⏱️  耗时: {elapsed:.1f} 秒")
    print(f"  💡 您可以将 HTML 内容复制到秀米编辑器中使用")
    print("=" * 60)

    return output_path


# ============================================================
# 命令行入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description="XiumiFlow AI v4.0 — 文件夹一键生成公众号文章",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python generate_from_folder.py ./my_article/
  python generate_from_folder.py ./my_article/ --output ./output.html
  python generate_from_folder.py ./my_article/ --image-mode base64
  python generate_from_folder.py ./my_article/ --generate-images
  python generate_from_folder.py ./my_article/ --generate-images --max-images 5
  python generate_from_folder.py ./my_article/ --no-ai-images
        """,
    )

    parser.add_argument(
        "folder",
        help="包含文字稿和图片的文件夹路径",
    )
    parser.add_argument(
        "--output", "-o",
        default=None,
        help="输出 HTML 文件路径（默认: <folder>/output.html）",
    )
    parser.add_argument(
        "--image-mode",
        choices=["relative", "absolute", "base64"],
        default="relative",
        help="图片路径模式 (默认: relative)",
    )
    parser.add_argument(
        "--no-ai-images",
        action="store_true",
        help="禁用 AI 图片增强（占位符不会被替换为 CSS 渐变）",
    )
    parser.add_argument(
        "--generate-images",
        action="store_true",
        help="启用 Gemini AI 文生图：为缺少图片的组件主动生成配图（每张约 60-120 秒）",
    )
    parser.add_argument(
        "--max-images",
        type=int,
        default=3,
        help="AI 文生图的最大数量（默认: 3，避免过多 API 调用）",
    )

    args = parser.parse_args()

    # 验证文件夹存在
    if not os.path.isdir(args.folder):
        print(f"[✗] 错误: 文件夹不存在: {args.folder}")
        sys.exit(1)

    try:
        output = generate_from_folder(
            folder_path=args.folder,
            output_path=args.output,
            image_mode=args.image_mode,
            enable_ai_images=not args.no_ai_images,
            generate_images=args.generate_images,
            max_generated_images=args.max_images,
        )
        print(f"\n🎉 成功！输出文件: {output}")
    except Exception as e:
        print(f"\n[✗] 生成失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
