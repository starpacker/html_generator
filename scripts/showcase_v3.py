# -*- coding: utf-8 -*-
"""
XiumiFlow AI v3 - 全能力展示测试
==================================

本脚本展示 v3 的全部能力：
1. 多模型 LLM 协作（Claude 生成文案 + Gemini 辅助）
2. 图片生成（Gemini 原生 + CSS 渐变降级）
3. 智能模板匹配
4. 高质量公众号 HTML 输出

使用方法：
    python showcase_v3.py           # 运行所有测试
    python showcase_v3.py 1         # 只运行测试 1
    python showcase_v3.py --crawl   # 先爬取新文章再生成
"""

import json
import os
import sys
import time

# 确保 UTF-8 输出
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from xiumiflow.core.generator import generate_article
from xiumiflow.config.llm_client import get_llm_client
from xiumiflow.utils.image_generator import (
    get_image_for_component,
    generate_hero_banner_css,
    generate_inline_image_css,
    _detect_theme,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# ============================================================
# 测试 1: 用 LLM 生成全新文案，再排版
# ============================================================

def test_llm_generated_copy():
    """让 LLM 生成一篇全新的文案，然后用排版引擎渲染"""
    print("\n" + "🔥" * 30)
    print("  测试 1: LLM 生成文案 + 排版引擎渲染")
    print("🔥" * 30)

    llm = get_llm_client()

    # 用 Claude 生成一篇高质量文案
    print("\n[Step 1] 用 Claude 生成文案...")
    copy_result = llm.chat(
        role="copywriting",
        messages=[{
            "role": "user",
            "content": """请你写一篇适合微信公众号发布的科普文章，主题是：

"2026年最值得关注的3个AI趋势"

要求：
1. 标题吸引人，适合公众号传播
2. 正文 800-1200 字
3. 分为 3 个主要段落，每段有小标题
4. 语言通俗易懂，适合大众阅读
5. 结尾有总结和互动引导
6. 不要使用 Markdown 格式，纯文本即可

直接输出文章内容，不要加任何前缀说明。"""
        }],
        max_tokens=4096,
    )

    article_text = copy_result["content"]
    print(f"  ✓ 文案生成完成 (model={copy_result['model']}, {len(article_text)} 字)")
    print(f"  预览: {article_text[:200]}...")

    # 保存文案
    copy_path = os.path.join(BASE_DIR, "generated_copy_1.txt")
    with open(copy_path, "w", encoding="utf-8") as f:
        f.write(article_text)
    print(f"  ✓ 文案已保存到 {copy_path}")

    # 用排版引擎渲染
    print("\n[Step 2] 排版引擎渲染...")
    output_path = os.path.join(BASE_DIR, "showcase_article_1.html")
    html = generate_article(
        article_text,
        output_path=output_path,
        mode="semantic",
        enable_images=True,
    )

    print(f"\n  ✓ 文章已生成: {output_path} ({len(html)} bytes)")
    return output_path


# ============================================================
# 测试 2: 不同风格的文章（暖色养生类）
# ============================================================

def test_warm_style_article():
    """生成暖色调养生类文章"""
    print("\n" + "🌸" * 30)
    print("  测试 2: 暖色养生类文章")
    print("🌸" * 30)

    llm = get_llm_client()

    print("\n[Step 1] 生成养生类文案...")
    copy_result = llm.chat(
        role="copywriting",
        messages=[{
            "role": "user",
            "content": """请写一篇微信公众号养生科普文章，主题：

"春季养肝黄金期：中医推荐的4个日常调理方法"

要求：
1. 温暖亲切的语气
2. 800-1000 字
3. 4 个具体方法，每个方法有标题和详细说明
4. 包含中医理论解释（通俗化）
5. 结尾有温馨提示
6. 纯文本，不要 Markdown

直接输出文章内容。"""
        }],
        max_tokens=4096,
    )

    article_text = copy_result["content"]
    print(f"  ✓ 文案生成完成 ({len(article_text)} 字)")

    copy_path = os.path.join(BASE_DIR, "generated_copy_2.txt")
    with open(copy_path, "w", encoding="utf-8") as f:
        f.write(article_text)

    print("\n[Step 2] 排版引擎渲染...")
    output_path = os.path.join(BASE_DIR, "showcase_article_2.html")
    html = generate_article(
        article_text,
        output_path=output_path,
        mode="semantic",
        enable_images=True,
    )

    print(f"\n  ✓ 文章已生成: {output_path} ({len(html)} bytes)")
    return output_path


# ============================================================
# 测试 3: 用 Gemini 生成文案（测试多模型切换）
# ============================================================

def test_gemini_copy():
    """用 Gemini 3.1 Pro 生成文案"""
    print("\n" + "💎" * 30)
    print("  测试 3: Gemini 生成文案 + 排版")
    print("💎" * 30)

    llm = get_llm_client()

    print("\n[Step 1] 用 Gemini 3.1 Pro 生成文案...")
    try:
        copy_result = llm.chat(
            role="copywriting",
            model="gemini-3.1-pro-preview",
            messages=[{
                "role": "user",
                "content": """写一篇微信公众号文章，主题：

"高效工作的5个数字工具推荐（2026年版）"

要求：
1. 标题有吸引力
2. 600-900 字
3. 推荐 5 个工具，每个有名称、用途、亮点
4. 语言简洁有力
5. 结尾有总结
6. 纯文本格式

直接输出文章内容。"""
            }],
            max_tokens=4096,
        )

        article_text = copy_result["content"]
        if not article_text:
            raise ValueError("Gemini 返回空内容")
        print(f"  ✓ Gemini 文案生成完成 ({len(article_text)} 字)")

    except Exception as e:
        print(f"  ⚠ Gemini 生成失败: {e}")
        print(f"  降级到 Claude...")
        copy_result = llm.chat(
            role="copywriting",
            messages=[{
                "role": "user",
                "content": """写一篇微信公众号文章，主题：

"高效工作的5个数字工具推荐（2026年版）"

要求：标题有吸引力，600-900字，推荐5个工具，每个有名称、用途、亮点，
语言简洁有力，结尾有总结，纯文本格式。直接输出文章内容。"""
            }],
            max_tokens=4096,
        )
        article_text = copy_result["content"]
        print(f"  ✓ Claude 降级文案完成 ({len(article_text)} 字)")

    copy_path = os.path.join(BASE_DIR, "generated_copy_3.txt")
    with open(copy_path, "w", encoding="utf-8") as f:
        f.write(article_text)

    print("\n[Step 2] 排版引擎渲染...")
    output_path = os.path.join(BASE_DIR, "showcase_article_3.html")
    html = generate_article(
        article_text,
        output_path=output_path,
        mode="semantic",
        enable_images=True,
    )

    print(f"\n  ✓ 文章已生成: {output_path} ({len(html)} bytes)")
    return output_path


# ============================================================
# 测试 4: 图片生成能力展示
# ============================================================

def test_image_generation():
    """测试图片生成和 CSS 渐变降级"""
    print("\n" + "🖼️ " * 20)
    print("  测试 4: 图片生成能力")
    print("🖼️ " * 20)

    themes = ["tech", "health", "warm", "business", "lifestyle"]

    for theme in themes:
        print(f"\n  [{theme}] 测试图片生成...")
        result = get_image_for_component(
            role="hero",
            title=f"测试 {theme} 主题头图",
            article_text=f"这是一篇关于{theme}的文章",
        )
        print(f"    类型: {result['type']}")
        if result["type"] == "image":
            print(f"    路径: {result['value']}")
        else:
            print(f"    CSS 长度: {len(result['value'])} 字符")

    # 生成一个完整的图片展示页面
    print("\n  生成图片展示页面...")
    showcase_parts = ['<section style="padding: 20px; font-family: -apple-system, sans-serif;">']
    showcase_parts.append('<h1 style="text-align: center; color: #333;">XiumiFlow AI v3 - 图片能力展示</h1>')

    for theme in themes:
        banner = generate_hero_banner_css(f"{theme.upper()} 主题示例", theme)
        showcase_parts.append(f'<h3 style="color: #666; margin-top: 30px;">主题: {theme}</h3>')
        showcase_parts.append(banner)

        for i in range(2):
            inline = generate_inline_image_css(f"{theme} 配图 {i+1}", theme, i)
            showcase_parts.append(inline)

    showcase_parts.append('</section>')
    showcase_html = "\n".join(showcase_parts)

    showcase_path = os.path.join(BASE_DIR, "showcase_images.html")
    with open(showcase_path, "w", encoding="utf-8") as f:
        f.write(showcase_html)
    print(f"  ✓ 图片展示页面: {showcase_path}")

    return showcase_path


# ============================================================
# 生成综合预览页面
# ============================================================

def generate_preview_page(article_paths: list[str]):
    """生成一个包含所有文章的预览页面"""
    print("\n" + "📋" * 20)
    print("  生成综合预览页面")
    print("📋" * 20)

    html_parts = ['''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>XiumiFlow AI v3 - 全能力展示</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: #f5f5f5;
            margin: 0;
            padding: 20px;
        }
        .header {
            text-align: center;
            padding: 40px 20px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-radius: 16px;
            margin-bottom: 30px;
        }
        .header h1 { margin: 0; font-size: 32px; }
        .header p { margin: 10px 0 0; opacity: 0.8; }
        .article-card {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 30px;
            box-shadow: 0 2px 12px rgba(0,0,0,0.08);
        }
        .article-card h2 {
            color: #333;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }
        .article-content {
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background: #fff;
            border: 1px solid #eee;
            border-radius: 8px;
        }
        .stats {
            display: flex;
            gap: 20px;
            margin: 20px 0;
            flex-wrap: wrap;
        }
        .stat {
            background: #f0f0ff;
            padding: 10px 20px;
            border-radius: 8px;
            font-size: 14px;
        }
        .stat strong { color: #667eea; }
    </style>
</head>
<body>
    <div class="header">
        <h1>🎨 XiumiFlow AI v3.0</h1>
        <p>多模型协作 · 智能排版 · 图片生成 · 全能力展示</p>
    </div>
''']

    for i, path in enumerate(article_paths, 1):
        if not os.path.exists(path):
            continue

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()

        filename = os.path.basename(path)
        size_kb = len(content) / 1024

        html_parts.append(f'''
    <div class="article-card">
        <h2>📄 文章 {i}: {filename}</h2>
        <div class="stats">
            <div class="stat">📏 大小: <strong>{size_kb:.1f} KB</strong></div>
            <div class="stat">📝 HTML 长度: <strong>{len(content)} 字符</strong></div>
        </div>
        <div class="article-content">
            {content}
        </div>
    </div>
''')

    html_parts.append('''
    <div style="text-align: center; padding: 40px; color: #999;">
        <p>Generated by XiumiFlow AI v3.0</p>
        <p>多模型 LLM 协作 · Gemini 图片生成 · 智能模板匹配</p>
    </div>
</body>
</html>''')

    preview_path = os.path.join(BASE_DIR, "showcase_preview.html")
    with open(preview_path, "w", encoding="utf-8") as f:
        f.write("\n".join(html_parts))

    print(f"  ✓ 预览页面: {preview_path}")
    return preview_path


# ============================================================
# 主入口
# ============================================================

def main():
    start_time = time.time()

    # 解析参数
    run_all = True
    test_id = None
    do_crawl = False

    if len(sys.argv) > 1:
        if sys.argv[1] == "--crawl":
            do_crawl = True
        else:
            try:
                test_id = int(sys.argv[1])
                run_all = False
            except ValueError:
                pass

    # 可选：先爬取新文章
    if do_crawl:
        print("\n[预处理] 爬取新文章...")
        try:
            from xiumiflow.crawler.smart_crawler import crawl_and_harvest
            crawl_and_harvest(max_articles=5)
        except Exception as e:
            print(f"  ⚠ 爬取失败: {e}")

    # 运行测试
    article_paths = []

    tests = {
        1: ("LLM 生成文案 + 排版", test_llm_generated_copy),
        2: ("暖色养生类文章", test_warm_style_article),
        3: ("Gemini 多模型切换", test_gemini_copy),
        4: ("图片生成能力", test_image_generation),
    }

    for tid, (name, func) in tests.items():
        if run_all or test_id == tid:
            try:
                result = func()
                if result:
                    article_paths.append(result)
            except Exception as e:
                print(f"\n  ❌ 测试 {tid} ({name}) 失败: {e}")
                import traceback
                traceback.print_exc()

            if run_all and tid < max(tests.keys()):
                print("\n  ⏳ 等待 3 秒...")
                time.sleep(3)

    # 生成综合预览
    if article_paths:
        generate_preview_page(article_paths)

    # 统计
    elapsed = time.time() - start_time
    print("\n" + "=" * 60)
    print(f"  🎉 全部测试完成!")
    print(f"  ⏱️  总耗时: {elapsed:.1f} 秒")
    print(f"  📄 生成文章: {len(article_paths)} 篇")
    print(f"  📋 预览页面: showcase_preview.html")
    print("=" * 60)


if __name__ == "__main__":
    main()
