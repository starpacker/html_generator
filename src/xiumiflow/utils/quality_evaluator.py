# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 文章质量评估器 (Article Quality Evaluator)
==========================================================

Phase 6 新增模块：对生成的文章 HTML 进行多维度质量评估，
输出质量报告和改进建议。

评估维度：
1. 视觉丰富度 (Visual Richness)
2. 结构完整性 (Structure Completeness)
3. 排版规范性 (Layout Compliance)
4. 组件多样性 (Component Diversity)
5. 微信兼容性 (WeChat Compatibility)
"""

import re
import os
import json
from typing import Optional

from xiumiflow.config.logger import get_logger

log = get_logger("evaluator")


# ============================================================
# 评估维度
# ============================================================

def evaluate_visual_richness(html: str) -> dict:
    """
    评估视觉丰富度。
    
    检查项：
    - 渐变效果数量
    - 阴影效果数量
    - 圆角使用数量
    - 颜色种类数量
    - 背景色/背景图使用
    - 装饰字符 (emoji/符号)
    
    Returns:
        {"score": float, "details": dict, "suggestions": list}
    """
    html_lower = html.lower()
    
    gradient_count = len(re.findall(r'linear-gradient|radial-gradient', html_lower))
    shadow_count = len(re.findall(r'box-shadow', html_lower))
    radius_count = len(re.findall(r'border-radius', html_lower))
    colors = set(re.findall(r'#[0-9a-fA-F]{3,8}', html))
    bg_count = len(re.findall(r'background(?:-color|-image)?\s*:', html_lower))
    
    # 装饰字符
    emoji_pattern = re.compile(
        "[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF\u2B50\u2728\u2764"
        "\u25C6\u25B6\u25CF\u2022\u2605\u2606\u2726\u2727\u2756\u2714\u2716"
        "\u2718\u2734\u2735\u2736\u2737\u2738\u2739\u273A\u273B\u273C\u273D]"
    )
    emoji_count = len(emoji_pattern.findall(html))
    
    # 评分 (满分 25)
    score = 0
    score += min(gradient_count * 1.5, 8)   # 渐变最多 8 分
    score += min(shadow_count * 1.0, 4)      # 阴影最多 4 分
    score += min(radius_count * 0.3, 3)      # 圆角最多 3 分
    score += min(len(colors) * 0.3, 5)       # 颜色最多 5 分
    score += min(bg_count * 0.3, 3)          # 背景最多 3 分
    score += min(emoji_count * 0.5, 2)       # 装饰最多 2 分
    
    suggestions = []
    if gradient_count < 3:
        suggestions.append("建议增加渐变效果，提升视觉层次感")
    if shadow_count < 2:
        suggestions.append("建议增加阴影效果，增强立体感")
    if len(colors) < 5:
        suggestions.append("颜色种类偏少，建议丰富配色方案")
    
    return {
        "score": round(score, 1),
        "max_score": 25,
        "details": {
            "gradients": gradient_count,
            "shadows": shadow_count,
            "border_radius": radius_count,
            "unique_colors": len(colors),
            "backgrounds": bg_count,
            "decorative_chars": emoji_count,
        },
        "suggestions": suggestions,
    }


def evaluate_structure(html: str) -> dict:
    """
    评估结构完整性。
    
    检查项：
    - 是否有标题组件
    - 是否有引言/导读
    - 是否有分隔线
    - 是否有总结/结尾
    - 是否有署名
    - 组件总数是否足够
    
    Returns:
        {"score": float, "details": dict, "suggestions": list}
    """
    html_lower = html.lower()
    
    # 统计顶层 section 数量（近似组件数）
    section_count = html_lower.count("<section")
    
    # 检查关键结构元素
    has_title = bool(re.search(r'font-size:\s*(2[0-9]|3[0-9])px.*font-weight:\s*bold', html_lower))
    has_gradient_title = "gradient" in html_lower and has_title
    has_quote = bool(re.search(r'font-style:\s*italic|border-left.*solid', html_lower))
    has_divider = html_lower.count("height: 1px") + html_lower.count("height:1px") + html_lower.count("height: 2px")
    has_shadow_card = "box-shadow" in html_lower
    has_footer = bool(re.search(r'编辑|审核|来源|END|end', html))
    
    # 评分 (满分 25)
    score = 0
    score += 5 if has_gradient_title else (3 if has_title else 0)
    score += 3 if has_quote else 0
    score += min(has_divider * 1.5, 5)
    score += 3 if has_shadow_card else 0
    score += 3 if has_footer else 0
    score += min(section_count * 0.2, 6)  # 组件数量奖励
    
    suggestions = []
    if not has_title:
        suggestions.append("缺少醒目的标题组件")
    if not has_quote:
        suggestions.append("建议添加引言/导读框，增强文章开场感")
    if has_divider < 2:
        suggestions.append("分隔线不足，建议在段落间添加装饰性分隔线")
    if not has_footer:
        suggestions.append("缺少文末署名/结束标记")
    if section_count < 10:
        suggestions.append(f"组件数量偏少 ({section_count})，建议增加到 15+ 个")
    
    return {
        "score": round(score, 1),
        "max_score": 25,
        "details": {
            "has_title": has_title,
            "has_gradient_title": has_gradient_title,
            "has_quote": has_quote,
            "divider_count": has_divider,
            "has_shadow_card": has_shadow_card,
            "has_footer": has_footer,
            "section_count": section_count,
        },
        "suggestions": suggestions,
    }


def evaluate_layout_compliance(html: str) -> dict:
    """
    评估排版规范性（微信公众号排版最佳实践）。
    
    检查项：
    - 行高是否合适 (1.75-2.0)
    - 字间距是否设置
    - 字号是否合适 (14-18px)
    - 是否使用 inline CSS
    - 是否有 box-sizing: border-box
    - 图片是否设置 max-width: 100%
    
    Returns:
        {"score": float, "details": dict, "suggestions": list}
    """
    html_lower = html.lower()
    
    # 行高检查
    line_heights = re.findall(r'line-height:\s*([\d.]+)', html_lower)
    good_line_heights = sum(1 for lh in line_heights if 1.6 <= float(lh) <= 2.2)
    
    # 字间距检查
    letter_spacings = re.findall(r'letter-spacing:\s*([\d.]+)px', html_lower)
    has_letter_spacing = len(letter_spacings) > 0
    
    # 字号检查
    font_sizes = re.findall(r'font-size:\s*(\d+)px', html_lower)
    good_font_sizes = sum(1 for fs in font_sizes if 13 <= int(fs) <= 20)
    
    # inline CSS 检查
    style_count = html_lower.count('style="')
    has_style_tag = "<style" in html_lower
    
    # box-sizing 检查
    box_sizing_count = html_lower.count("box-sizing: border-box")
    
    # 图片 max-width 检查
    img_count = html_lower.count("<img")
    img_max_width = html_lower.count("max-width: 100%")
    
    # 评分 (满分 25)
    score = 0
    if line_heights:
        score += min(good_line_heights / max(len(line_heights), 1) * 5, 5)
    else:
        score += 2  # 没有行高设置也给基础分
    
    score += 3 if has_letter_spacing else 0
    
    if font_sizes:
        score += min(good_font_sizes / max(len(font_sizes), 1) * 4, 4)
    else:
        score += 2
    
    score += 5 if not has_style_tag else 0  # 没有 <style> 标签加分
    score += min(box_sizing_count * 0.1, 4)
    score += 4 if (img_count == 0 or img_max_width >= img_count * 0.8) else 2
    
    suggestions = []
    if has_style_tag:
        suggestions.append("⚠️ 检测到 <style> 标签，微信会剥离它，请改用 inline CSS")
    if not has_letter_spacing:
        suggestions.append("建议设置 letter-spacing (1-2px) 提升阅读体验")
    if line_heights and good_line_heights < len(line_heights) * 0.5:
        suggestions.append("部分行高设置不在最佳范围 (1.75-2.0)，建议调整")
    
    return {
        "score": round(score, 1),
        "max_score": 25,
        "details": {
            "line_height_count": len(line_heights),
            "good_line_heights": good_line_heights,
            "has_letter_spacing": has_letter_spacing,
            "font_size_count": len(font_sizes),
            "good_font_sizes": good_font_sizes,
            "has_style_tag": has_style_tag,
            "box_sizing_count": box_sizing_count,
            "img_count": img_count,
        },
        "suggestions": suggestions,
    }


def evaluate_diversity(html: str, blueprint: dict = None) -> dict:
    """
    评估组件多样性。
    
    检查项：
    - 使用了多少种不同的组件类型
    - 是否有重复使用过多的模板
    - 颜色方案是否多样
    
    Returns:
        {"score": float, "details": dict, "suggestions": list}
    """
    if blueprint is None:
        blueprint = {}
    
    components = blueprint.get("components", [])
    
    # 统计角色类型
    roles = [c.get("role", "unknown") for c in components]
    unique_roles = set(roles)
    
    # 统计模板使用
    template_ids = [c.get("resolved_template_id", "") for c in components if c.get("resolved_template_id")]
    unique_templates = set(template_ids)
    
    # 颜色多样性
    colors = set(re.findall(r'#[0-9a-fA-F]{3,8}', html))
    
    # 评分 (满分 25)
    score = 0
    score += min(len(unique_roles) * 2, 10)       # 角色多样性
    score += min(len(unique_templates) * 1, 8)     # 模板多样性
    score += min(len(colors) * 0.3, 5)             # 颜色多样性
    score += 2 if len(components) >= 15 else (1 if len(components) >= 10 else 0)
    
    suggestions = []
    if len(unique_roles) < 4:
        suggestions.append(f"组件类型偏少 ({len(unique_roles)} 种)，建议使用 5+ 种不同类型")
    if len(unique_templates) < 5:
        suggestions.append("模板重复使用过多，建议增加模板多样性")
    
    # 检查是否有某个模板使用超过 3 次
    from collections import Counter
    template_counter = Counter(template_ids)
    overused = [(tid, cnt) for tid, cnt in template_counter.items() if cnt > 3]
    if overused:
        for tid, cnt in overused:
            suggestions.append(f"模板 {tid} 使用了 {cnt} 次，建议减少重复")
    
    return {
        "score": round(score, 1),
        "max_score": 25,
        "details": {
            "total_components": len(components),
            "unique_roles": len(unique_roles),
            "role_list": sorted(unique_roles),
            "unique_templates": len(unique_templates),
            "unique_colors": len(colors),
        },
        "suggestions": suggestions,
    }


# ============================================================
# 综合评估
# ============================================================

def evaluate_article(html: str, blueprint: dict = None) -> dict:
    """
    对生成的文章进行综合质量评估。
    
    Args:
        html: 生成的文章 HTML
        blueprint: 蓝图字典（可选，用于评估组件多样性）
    
    Returns:
        {
            "total_score": float,      # 总分 (0-100)
            "grade": str,              # 等级 (S/A/B/C/D)
            "visual": dict,            # 视觉丰富度
            "structure": dict,         # 结构完整性
            "layout": dict,            # 排版规范性
            "diversity": dict,         # 组件多样性
            "suggestions": list,       # 综合改进建议
            "summary": str,            # 一句话总结
        }
    """
    visual = evaluate_visual_richness(html)
    structure = evaluate_structure(html)
    layout = evaluate_layout_compliance(html)
    diversity = evaluate_diversity(html, blueprint)
    
    total = visual["score"] + structure["score"] + layout["score"] + diversity["score"]
    
    # 等级划分
    if total >= 85:
        grade = "S"
        summary = "🌟 卓越品质！文章排版精美，视觉效果出色，结构完整。"
    elif total >= 70:
        grade = "A"
        summary = "✅ 优秀品质！文章整体效果很好，有少量可优化空间。"
    elif total >= 55:
        grade = "B"
        summary = "👍 良好品质！文章基本达标，建议参考改进建议提升。"
    elif total >= 40:
        grade = "C"
        summary = "⚠️ 一般品质。文章有明显不足，需要改进。"
    else:
        grade = "D"
        summary = "❌ 品质不足。文章需要大幅改进。"
    
    # 汇总所有建议
    all_suggestions = (
        visual["suggestions"] + 
        structure["suggestions"] + 
        layout["suggestions"] + 
        diversity["suggestions"]
    )
    
    result = {
        "total_score": round(total, 1),
        "max_score": 100,
        "grade": grade,
        "visual": visual,
        "structure": structure,
        "layout": layout,
        "diversity": diversity,
        "suggestions": all_suggestions[:8],  # 最多 8 条建议
        "summary": summary,
    }
    
    # 打印报告
    log.info(f"\n{'='*50}")
    log.info(f"  文章质量评估报告")
    log.info(f"{'='*50}")
    log.info(f"  总分: {total:.1f}/100 ({grade})")
    log.info(f"  视觉丰富度: {visual['score']:.1f}/{visual['max_score']}")
    log.info(f"  结构完整性: {structure['score']:.1f}/{structure['max_score']}")
    log.info(f"  排版规范性: {layout['score']:.1f}/{layout['max_score']}")
    log.info(f"  组件多样性: {diversity['score']:.1f}/{diversity['max_score']}")
    log.info(f"  {summary}")
    if all_suggestions:
        log.info(f"\n  改进建议:")
        for i, s in enumerate(all_suggestions[:5], 1):
            log.info(f"    {i}. {s}")
    log.info(f"{'='*50}")
    
    return result


def evaluate_html_file(filepath: str, blueprint_path: str = None) -> dict:
    """
    评估一个 HTML 文件的质量。
    
    Args:
        filepath: HTML 文件路径
        blueprint_path: 蓝图 JSON 文件路径（可选）
    
    Returns:
        评估结果字典
    """
    with open(filepath, "r", encoding="utf-8") as f:
        html = f.read()
    
    blueprint = None
    if blueprint_path and os.path.exists(blueprint_path):
        with open(blueprint_path, "r", encoding="utf-8") as f:
            blueprint = json.load(f)
    
    return evaluate_article(html, blueprint)


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("用法: python quality_evaluator.py <html_file> [blueprint_file]")
        print("示例: python quality_evaluator.py outputs/output_article_1.html article_blueprint.json")
        sys.exit(1)
    
    html_path = sys.argv[1]
    bp_path = sys.argv[2] if len(sys.argv) > 2 else None
    
    result = evaluate_html_file(html_path, bp_path)
    
    # 输出 JSON 结果
    print(json.dumps(result, ensure_ascii=False, indent=2))
