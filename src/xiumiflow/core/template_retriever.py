# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 智能组件检索模块 (Template Retriever)
=====================================================

M2 核心模块：根据 LLM 蓝图中的语义需求（role + style_hints），
从组件库中智能检索最匹配的模板。

检索策略：
- 阶段 1（当前）：基于 category + tags 的加权标签匹配
- 阶段 2（未来）：当模板数 > 50 时，升级为向量语义检索（ChromaDB + bge-m3）

关键设计：
- 支持 fallback 机制 —— 找不到精确匹配时，返回同类型的默认模板
- 支持用户手动覆盖 —— 蓝图中可直接指定 template_id 跳过检索
- 返回匹配分数，便于调试和质量评估
"""

import json
import os
from typing import Optional

# ============================================================
# 配置
# ============================================================

from xiumiflow.config.config import TEMPLATES_PATH

# role → category 的映射表
# LLM 输出的 role 是语义角色（如 "title", "body", "image"）
# 模板库中的 category 是组件分类（如 "title", "card", "numbered"）
# 两者不完全一致，需要映射
ROLE_TO_CATEGORIES = {
    # 标题类
    "title": ["title", "heading"],
    "heading": ["title", "heading"],
    "subtitle": ["subtitle", "title"],
    "section_title": ["section_title", "numbered", "title"],
    # 正文类
    "body": ["body", "paragraph", "card"],
    "paragraph": ["body", "paragraph", "card"],
    "content": ["body", "card", "paragraph"],
    "text": ["body", "paragraph", "card"],
    # 图片类
    "image": ["image", "banner"],
    "photo": ["image", "banner"],
    "cover": ["banner", "image"],
    "banner": ["banner", "image"],
    # 引言/引用类
    "quote": ["quote", "card"],
    "intro": ["quote", "body"],
    "blockquote": ["quote", "card"],
    "lead": ["quote", "body"],
    # 卡片/容器类
    "card": ["card"],
    "info_card": ["card"],
    "summary": ["card", "body"],
    "highlight": ["card", "body"],
    "tip": ["card"],
    "warning": ["card"],
    "note": ["card", "body"],
    # 列表/编号类
    "numbered": ["numbered_content", "numbered"],
    "list": ["numbered_content", "numbered"],
    "step": ["numbered_content", "numbered"],
    "steps": ["numbered_content", "numbered"],
    "point": ["numbered_content", "numbered"],
    # 装饰类
    "divider": ["divider"],
    "separator": ["divider"],
    "spacer": ["divider"],
    "decoration": ["divider"],
    # 署名/底部
    "credits": ["paragraph"],
    "footer": ["paragraph"],
    "signature": ["paragraph"],
    "author": ["paragraph"],
    "end": ["paragraph"],
    # 副标题
    "call_to_action": ["subtitle", "banner"],
}


# ============================================================
# 核心检索函数
# ============================================================

def load_template_library(templates_path: str = TEMPLATES_PATH) -> list[dict]:
    """
    加载模板库，返回完整模板列表。

    Args:
        templates_path: 模板文件路径

    Returns:
        模板字典列表
    """
    with open(templates_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("templates", [])


def compute_match_score(template: dict, role: str, style_hints: list[str],
                        article_tone: str = "") -> float:
    """
    计算单个模板与语义需求的匹配分数。(Phase 6 升级版)

    评分规则：
    1. category 匹配 role 映射的首选类别 → +3.0 分
    2. category 匹配 role 映射的备选类别 → +1.5 分
    3. tags 与 style_hints 的重叠 → 每个匹配 +1.0 分
    4. description 包含 style_hints 关键词 → 每个匹配 +0.5 分
    5. (Phase 6) 基调匹配加分 → +1.0 分
    6. (Phase 6) 标签丰富度奖励 → +0.5 分

    Args:
        template: 模板字典
        role: 语义角色（如 "title", "body"）
        style_hints: 风格提示列表（如 ["绿色", "圆角", "简约"]）
        article_tone: 文章基调（如 "professional", "lively"）

    Returns:
        匹配分数（越高越好）
    """
    score = 0.0
    category = template.get("category", "")
    tags = [t.lower() for t in template.get("tags", [])]
    description = template.get("description", "").lower()

    # 1. Category 匹配
    role_lower = role.lower()
    mapped_categories = ROLE_TO_CATEGORIES.get(role_lower, [role_lower])
    if category in mapped_categories:
        # 首选类别加更多分
        idx = mapped_categories.index(category)
        if idx == 0:
            score += 3.0  # 首选类别
        else:
            score += 1.5  # 备选类别
    elif category == role_lower:
        # 直接 category 名匹配 role
        score += 3.0

    # 2. Tags 与 style_hints 的重叠
    hints_lower = [h.lower() for h in style_hints]
    tag_match_count = 0
    for hint in hints_lower:
        for tag in tags:
            if hint in tag or tag in hint:
                score += 1.0
                tag_match_count += 1
                break  # 每个 hint 最多匹配一次

    # 3. Description 包含 style_hints 关键词
    for hint in hints_lower:
        if hint in description:
            score += 0.5

    # 4. (Phase 6) 基调匹配加分
    if article_tone:
        TONE_TAG_MAP = {
            "professional": ["科技", "商务", "现代", "蓝色", "绿色", "简约", "正式"],
            "lively": ["活泼", "可爱", "橙色", "暖色", "多彩", "清新", "彩色"],
            "serious": ["深色", "红色", "正式", "商务", "严肃"],
            "literary": ["文艺", "优雅", "紫色", "简约", "淡雅", "清新"],
        }
        tone_tags = TONE_TAG_MAP.get(article_tone.lower(), [])
        for tone_tag in tone_tags:
            if any(tone_tag in t for t in tags):
                score += 0.3
                break  # 基调匹配最多加 0.3

    # 5. (Phase 6) 标签丰富度奖励 — 模板标签越多，匹配潜力越大
    if len(tags) >= 6:
        score += 0.3
    elif len(tags) >= 4:
        score += 0.1

    return score


def find_best_template(
    role: str,
    style_hints: list[str],
    templates: list[dict],
    exclude_ids: list[str] = None,
) -> tuple[Optional[dict], float]:
    """
    根据语义需求从模板库中检索最匹配的模板。

    Args:
        role: 语义角色（如 "title", "body", "image"）
        style_hints: 风格提示列表（如 ["科技感", "醒目", "渐变背景"]）
        templates: 模板库列表
        exclude_ids: 要排除的 template_id 列表（防止同一模板重复使用）

    Returns:
        (最佳模板字典, 匹配分数) 或 (None, 0.0) 如果完全无匹配
    """
    if exclude_ids is None:
        exclude_ids = []

    candidates = []
    for tpl in templates:
        if tpl["template_id"] in exclude_ids:
            continue
        score = compute_match_score(tpl, role, style_hints)
        if score > 0:
            candidates.append((tpl, score))

    if not candidates:
        # Fallback: 返回同 role 映射类别中的第一个可用模板
        fallback = find_fallback_template(role, templates, exclude_ids)
        if fallback:
            return fallback, 0.1  # 低分表示是 fallback
        return None, 0.0

    # 按分数降序排列
    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[0]


def find_fallback_template(
    role: str,
    templates: list[dict],
    exclude_ids: list[str] = None,
) -> Optional[dict]:
    """
    Fallback 机制：当标签匹配完全失败时，返回同类别的第一个可用模板。

    Args:
        role: 语义角色
        templates: 模板库列表
        exclude_ids: 排除列表

    Returns:
        模板字典或 None
    """
    if exclude_ids is None:
        exclude_ids = []

    role_lower = role.lower()
    mapped_categories = ROLE_TO_CATEGORIES.get(role_lower, [role_lower])

    for cat in mapped_categories:
        for tpl in templates:
            if tpl["template_id"] in exclude_ids:
                continue
            if tpl.get("category", "") == cat:
                return tpl

    # 最终 fallback：返回任意一个非排除的模板
    for tpl in templates:
        if tpl["template_id"] not in exclude_ids:
            return tpl

    return None


# ============================================================
# Phase 4: 带去重惩罚的模板检索
# ============================================================

# 去重惩罚配置
DEDUP_THRESHOLD = 1      # 增加惩罚阈值，一旦使用过就开始惩罚
DEDUP_PENALTY = 0.50     # 增加惩罚力度（50%）

def _find_best_with_dedup(
    role: str,
    style_hints: list[str],
    templates: list[dict],
    exclude_ids: list[str],
    usage_count: dict[str, int],
    article_tone: str = "",
    primary_color: str = "",
) -> tuple[Optional[dict], float]:
    """
    带去重惩罚的模板检索。(Phase 6 升级: 支持基调匹配)

    当同一模板被使用超过 DEDUP_THRESHOLD 次后，
    其匹配分数会按 DEDUP_PENALTY 比例衰减，
    从而鼓励使用不同的模板，提升视觉多样性。

    Args:
        role: 语义角色
        style_hints: 风格提示列表
        templates: 模板库列表
        exclude_ids: 排除列表
        usage_count: 当前模板使用次数统计
        article_tone: 文章基调
        primary_color: 文章主色调，用于主题色匹配

    Returns:
        (最佳模板, 调整后分数) 或 (None, 0.0)
    """
    candidates = []
    for tpl in templates:
        tid = tpl["template_id"]
        if tid in exclude_ids:
            continue
        score = compute_match_score(tpl, role, style_hints, article_tone)
        if score > 0:
            # Theme pack matching bonus
            theme_pack = tpl.get("tags", [])
            # 引入"模板族/主题包"机制
            if primary_color:
                if any(color.lower() in primary_color.lower() or primary_color.lower() in color.lower() for color in theme_pack):
                    score += 2.0
            
            # 惩罚含有硬编码微信 CDN URL的模板
            if 'mmbiz.qpic.cn' in tpl.get("html_template", ""):
                score -= 1.0

            # 应用去重惩罚
            count = usage_count.get(tid, 0)
            if count >= DEDUP_THRESHOLD:
                penalty_times = count - DEDUP_THRESHOLD + 1
                score *= (1 - DEDUP_PENALTY) ** penalty_times
            candidates.append((tpl, score))

    if not candidates:
        fallback = find_fallback_template(role, templates, exclude_ids)
        if fallback:
            return fallback, 0.1
        return None, 0.0

    candidates.sort(key=lambda x: x[1], reverse=True)
    return candidates[0]


# ============================================================
# 批量检索：为蓝图中所有组件匹配模板
# ============================================================

def resolve_blueprint_templates(
    blueprint: dict,
    templates: list[dict],
    allow_duplicates: bool = True,
) -> dict:
    """
    为蓝图中的所有组件匹配最佳模板，返回增强后的蓝图。

    处理逻辑：
    1. 如果组件已指定 template_id → 直接使用（用户手动覆盖模式）
    2. 如果组件只有 role + style_hints → 调用检索引擎匹配

    Args:
        blueprint: LLM 生成的蓝图字典
        templates: 模板库列表
        allow_duplicates: 是否允许多个组件使用相同模板
            - True: 同一模板可被多次使用（适合正文段落等）
            - False: 每个模板只能用一次（适合标题等唯一组件）

    Returns:
        增强后的蓝图字典（每个组件都有 resolved_template_id）
    """
    components = blueprint.get("components", [])
    used_ids = []  # 已使用的 template_id 列表
    usage_count = {}  # Phase 4: 模板使用次数计数（用于去重惩罚）
    
    # Phase 6: 提取文章基调用于匹配
    article_tone = blueprint.get("article_meta", {}).get("tone", "")
    primary_color = blueprint.get("article_meta", {}).get("primary_color", "")

    retrieval_log = []  # 检索日志

    for i, comp in enumerate(components):
        # 情况 1：已指定 template_id（向后兼容 M0/M1 模式）
        if "template_id" in comp and comp["template_id"]:
            comp["resolved_template_id"] = comp["template_id"]
            comp["match_score"] = 1.0
            comp["match_method"] = "manual"
            if not allow_duplicates:
                used_ids.append(comp["template_id"])
            usage_count[comp["template_id"]] = usage_count.get(comp["template_id"], 0) + 1
            retrieval_log.append({
                "order": comp.get("order", i),
                "method": "manual",
                "template_id": comp["template_id"],
                "score": 1.0,
            })
            continue

        # 情况 2：语义检索模式（role + style_hints）
        role = comp.get("role", "")
        style_hints = comp.get("style_hints", [])
        content = comp.get("content", "")

        # 如果 content 是字符串，可以从中提取额外的 style_hints
        # （例如包含"步骤"、"总结"等关键词）
        if isinstance(content, str) and not style_hints:
            style_hints = _extract_hints_from_content(content)

        exclude = used_ids if not allow_duplicates else []

        # Phase 4: 带去重惩罚的模板检索
        # 同一模板使用超过 2 次后，匹配分数衰减 30%
        # Phase 6: 传入文章基调用于匹配
        best_match = _find_best_with_dedup(
            role, style_hints, templates, exclude, usage_count, article_tone, primary_color
        )

        if best_match:
            best_template, score = best_match
            comp["resolved_template_id"] = best_template["template_id"]
            comp["match_score"] = round(score, 2)
            comp["match_method"] = "tag_match" if score > 0.1 else "fallback"
            if not allow_duplicates:
                used_ids.append(best_template["template_id"])
            usage_count[best_template["template_id"]] = usage_count.get(best_template["template_id"], 0) + 1
            retrieval_log.append({
                "order": comp.get("order", i),
                "role": role,
                "style_hints": style_hints,
                "method": comp["match_method"],
                "template_id": best_template["template_id"],
                "score": score,
            })
        else:
            comp["resolved_template_id"] = None
            comp["match_score"] = 0.0
            comp["match_method"] = "none"
            retrieval_log.append({
                "order": comp.get("order", i),
                "role": role,
                "style_hints": style_hints,
                "method": "none",
                "template_id": None,
                "score": 0.0,
            })

    blueprint["_retrieval_log"] = retrieval_log
    return blueprint


def _extract_hints_from_content(content: str) -> list[str]:
    """
    从内容文本中提取隐含的风格提示。

    简单的关键词匹配，后续可升级为 LLM 辅助分析。

    Args:
        content: 文本内容

    Returns:
        提取的 style_hints 列表
    """
    hints = []
    keyword_map = {
        "步骤": "步骤",
        "第一": "编号",
        "第二": "编号",
        "第三": "编号",
        "总结": "总结",
        "注意": "强调",
        "重要": "强调",
        "提示": "提示",
        "引用": "引用",
    }
    for keyword, hint in keyword_map.items():
        if keyword in content and hint not in hints:
            hints.append(hint)
    return hints


# ============================================================
# 获取模板库的类别和角色概要（供 LLM Prompt 使用）
# ============================================================

def get_available_roles(templates_path: str = TEMPLATES_PATH) -> dict:
    """
    分析模板库，返回可用的角色类型及其数量。
    供 prompts.py 构建 System Prompt 使用。

    Args:
        templates_path: 模板文件路径

    Returns:
        {category: [template_summaries]} 的字典
    """
    templates = load_template_library(templates_path)
    roles = {}
    for tpl in templates:
        cat = tpl.get("category", "unknown")
        if cat not in roles:
            roles[cat] = []
        roles[cat].append({
            "template_id": tpl["template_id"],
            "description": tpl["description"],
            "tags": tpl.get("tags", []),
            "variables": list(tpl.get("variables", {}).keys()),
        })
    return roles


def build_role_reference(templates_path: str = TEMPLATES_PATH) -> str:
    """
    构建角色参考文档，供 LLM Prompt 使用。
    不再列出所有模板的详细信息（避免 Context 爆炸），
    而是只展示可用的 role 类型和典型用法。

    Args:
        templates_path: 模板文件路径

    Returns:
        格式化的角色参考字符串
    """
    roles = get_available_roles(templates_path)
    lines = []
    for cat, templates in roles.items():
        example_tags = set()
        for t in templates:
            example_tags.update(t.get("tags", [])[:3])
        example_tags_str = "、".join(list(example_tags)[:8])
        lines.append(f"- **{cat}** ({len(templates)} 个模板)")
        lines.append(f"  可用风格: {example_tags_str}")
        lines.append(f"  示例: {templates[0]['description']}")
        lines.append("")
    return "\n".join(lines)


# ============================================================
# 命令行入口：测试检索
# ============================================================

if __name__ == "__main__":
    import sys

    print("=" * 60)
    print("  XiumiFlow AI - 模板检索引擎测试")
    print("=" * 60)

    templates = load_template_library()
    print(f"\n[✓] 加载了 {len(templates)} 个模板\n")

    # 测试用例
    test_cases = [
        {"role": "title", "style_hints": ["绿色", "居中", "大字号"]},
        {"role": "title", "style_hints": ["橙色", "胶囊", "圆角"]},
        {"role": "body", "style_hints": ["正文", "简约"]},
        {"role": "card", "style_hints": ["绿色", "边框", "圆角"]},
        {"role": "image", "style_hints": ["全宽", "居中"]},
        {"role": "numbered", "style_hints": ["绿色", "编号", "步骤"]},
        {"role": "banner", "style_hints": ["活动", "暑假"]},
        {"role": "subtitle", "style_hints": ["箭头", "号召"]},
        {"role": "credits", "style_hints": ["署名", "底部"]},
        {"role": "section_title", "style_hints": ["红色", "党政"]},
    ]

    for case in test_cases:
        best, score = find_best_template(case["role"], case["style_hints"], templates)
        if best:
            print(f"  role={case['role']:15s} hints={str(case['style_hints']):30s} "
                  f"→ {best['template_id']:25s} (score={score:.1f})")
        else:
            print(f"  role={case['role']:15s} hints={str(case['style_hints']):30s} "
                  f"→ ❌ 无匹配")

    print(f"\n{'=' * 60}")
    print("角色参考文档预览：")
    print("=" * 60)
    print(build_role_reference())
