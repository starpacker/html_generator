# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 进化引擎 (Feedback Diff Engine)
================================================

核心差异化功能：基于代码 Diff 的"自我进化"经验提取模块。

工作流程：
1. 接收 output_article.html（AI 初始生成的 HTML）
2. 接收 user_tweaked.html（用户在秀米中手动修改后复制出来的 HTML）
3. 使用 BeautifulSoup 解析两份 HTML，逐元素比对 CSS style 属性
4. 提取所有样式差异，构造 Diff 报告
5. 调用 LLM 分析 Diff，生成用户偏好规则
6. 将规则存入 rules.json，供下次生成时自动应用

这实现了一个"越用越懂你"的正反馈循环：
  用户修改 → 检测差异 → 提取规则 → 注入 Prompt → 下次生成更符合用户偏好
"""

import json
import os
import re
import sys
from typing import Optional

from bs4 import BeautifulSoup, Tag

from xiumiflow.config.config import RULES_PATH, DEFAULT_OUTPUT_PATH, DEFAULT_TWEAKED_PATH
from xiumiflow.config.llm_client import get_llm_client
from xiumiflow.core.prompts import get_diff_analysis_prompt
from xiumiflow.config.logger import get_logger

log = get_logger("feedback")


# ============================================================
# 文件路径
# ============================================================

OUTPUT_HTML_PATH = DEFAULT_OUTPUT_PATH
TWEAKED_HTML_PATH = DEFAULT_TWEAKED_PATH


# ============================================================
# 第一步：解析 Inline CSS 为字典
# ============================================================

def parse_inline_style(style_str: str) -> dict:
    """
    将 HTML 元素的 inline style 字符串解析为 {属性名: 值} 的字典。

    示例：
        输入: "color: #333333; font-size: 15px; line-height: 1.75;"
        输出: {"color": "#333333", "font-size": "15px", "line-height": "1.75"}

    Args:
        style_str: CSS inline style 字符串

    Returns:
        {CSS属性名: CSS属性值} 的字典
    """
    if not style_str:
        return {}

    style_dict = {}
    # 按分号分割，处理每一个 CSS 声明
    declarations = style_str.split(";")
    for decl in declarations:
        decl = decl.strip()
        if ":" in decl:
            prop, value = decl.split(":", 1)
            style_dict[prop.strip().lower()] = value.strip()

    return style_dict


# ============================================================
# 第二步：为 HTML 元素生成唯一标识路径
# ============================================================

def get_element_path(element: Tag) -> str:
    """
    为一个 HTML 元素生成类似 XPath 的路径标识。
    用于在两份 HTML 中匹配对应的元素。

    示例输出: "section[0] > section[1] > p[0]"

    Args:
        element: BeautifulSoup Tag 对象

    Returns:
        元素路径字符串
    """
    parts = []
    current = element
    while current and current.name:
        # 计算在同名兄弟中的索引
        if current.parent:
            siblings = [s for s in current.parent.children if isinstance(s, Tag) and s.name == current.name]
            index = siblings.index(current) if current in siblings else 0
        else:
            index = 0
        parts.append(f"{current.name}[{index}]")
        current = current.parent
    parts.reverse()
    return " > ".join(parts)


# ============================================================
# 第三步：递归提取所有带 style 的元素
# ============================================================

def extract_styled_elements(html_content: str) -> dict:
    """
    解析 HTML 并提取所有带有 style 属性的元素。
    返回一个以元素路径为 key、解析后的样式字典为 value 的映射。

    Args:
        html_content: HTML 字符串

    Returns:
        {元素路径: {CSS属性: CSS值}} 的字典
    """
    soup = BeautifulSoup(html_content, "lxml")
    styled_map = {}

    # 遍历所有带 style 属性的元素
    for element in soup.find_all(style=True):
        path = get_element_path(element)
        style_dict = parse_inline_style(element.get("style", ""))
        # 同时记录元素的标签名和文本内容（用于上下文分析）
        styled_map[path] = {
            "styles": style_dict,
            "tag": element.name,
            "text_preview": element.get_text(strip=True)[:50] if element.get_text(strip=True) else ""
        }

    return styled_map


# ============================================================
# 第四步：比对两份 HTML 的样式差异
# ============================================================

def compute_style_diff(original_html: str, tweaked_html: str) -> list[dict]:
    """
    比对 AI 生成的 HTML 和用户修改后的 HTML 之间的 CSS 样式差异。

    对于每个匹配的元素路径，逐一比较 CSS 属性值：
    - 值不同：记录为"修改"
    - 原版有但新版没有：记录为"删除"
    - 新版有但原版没有：记录为"新增"

    Args:
        original_html: AI 初始生成的 HTML
        tweaked_html: 用户修改后的 HTML

    Returns:
        差异列表，每个元素包含差异详情
    """
    original_map = extract_styled_elements(original_html)
    tweaked_map = extract_styled_elements(tweaked_html)

    diffs = []

    # 遍历原始 HTML 中的所有带样式元素
    for path, original_info in original_map.items():
        if path not in tweaked_map:
            # 元素在修改版中不存在（可能被删除或结构变化）
            continue

        tweaked_info = tweaked_map[path]
        original_styles = original_info["styles"]
        tweaked_styles = tweaked_info["styles"]

        # 检查所有原始样式属性
        all_props = set(original_styles.keys()) | set(tweaked_styles.keys())
        for prop in all_props:
            orig_val = original_styles.get(prop)
            tweak_val = tweaked_styles.get(prop)

            if orig_val != tweak_val:
                diff_type = "modified"
                if orig_val is None:
                    diff_type = "added"
                elif tweak_val is None:
                    diff_type = "removed"

                diffs.append({
                    "element_path": path,
                    "tag": original_info["tag"],
                    "text_preview": original_info["text_preview"],
                    "css_property": prop,
                    "original_value": orig_val or "(不存在)",
                    "tweaked_value": tweak_val or "(已删除)",
                    "diff_type": diff_type,
                })

    print(f"[✓] 检测到 {len(diffs)} 处样式差异")
    return diffs


# ============================================================
# 第五步：格式化 Diff 报告
# ============================================================

def format_diff_report(diffs: list[dict]) -> str:
    """
    将样式差异列表格式化为人类可读（也适合 LLM 阅读）的报告。

    Args:
        diffs: compute_style_diff 返回的差异列表

    Returns:
        格式化的 Diff 报告字符串
    """
    if not diffs:
        return "未检测到任何样式差异。"

    lines = []
    for i, diff in enumerate(diffs, 1):
        lines.append(f"差异 #{i}:")
        lines.append(f"  元素路径: {diff['element_path']}")
        lines.append(f"  标签: <{diff['tag']}>")
        lines.append(f"  文本预览: \"{diff['text_preview']}\"")
        lines.append(f"  CSS 属性: {diff['css_property']}")
        lines.append(f"  类型: {diff['diff_type']}")
        lines.append(f"  AI 原始值: {diff['original_value']}")
        lines.append(f"  用户修改值: {diff['tweaked_value']}")
        lines.append("")

    return "\n".join(lines)


# ============================================================
# 第六步：调用 LLM 分析差异并生成规则
# ============================================================

def analyze_diff_with_llm(diff_report: str) -> list[dict]:
    """
    调用 LLM 分析 Diff 报告，生成结构化的用户偏好规则。

    Args:
        diff_report: 格式化的 Diff 报告字符串

    Returns:
        规则列表（每条规则是一个字典）
    """
    prompt = get_diff_analysis_prompt(diff_report)

    log.info("正在调用 LLM 分析样式差异...")

    llm = get_llm_client()
    try:
        result = llm.chat(
            role="lightweight",
            messages=[
                {"role": "system", "content": "你是一个精确的 CSS 样式分析专家，只输出 JSON。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2048,
        )
        raw_content = result["content"].strip()
    except Exception as e:
        log.error(f"LLM 调用失败: {e}")
        return []

    # 处理 Markdown 代码块包裹
    if raw_content.startswith("```"):
        lines = raw_content.split("\n")
        json_lines = []
        inside = False
        for line in lines:
            if line.strip().startswith("```") and not inside:
                inside = True
                continue
            elif line.strip() == "```" and inside:
                break
            elif inside:
                json_lines.append(line)
        raw_content = "\n".join(json_lines)

    try:
        rules = json.loads(raw_content)
        if not isinstance(rules, list):
            rules = [rules]
    except json.JSONDecodeError as e:
        log.error(f"LLM 返回的规则无法解析为 JSON: {e}")
        log.debug(f"原始返回:\n{raw_content[:300]}...")
        return []

    print(f"[✓] LLM 生成了 {len(rules)} 条偏好规则")
    return rules


# ============================================================
# 第七步：将规则持久化存储到 rules.json
# ============================================================

def save_rules(new_rules: list[dict], rules_path: str = RULES_PATH):
    """
    将新规则合并到已有的 rules.json 中。
    如果已有相同 property + apply_to 的规则，更新其值和置信度；
    否则追加新规则。

    Args:
        new_rules: LLM 生成的新规则列表
        rules_path: 规则文件路径
    """
    # 加载已有规则
    existing_rules = []
    if os.path.exists(rules_path):
        try:
            with open(rules_path, "r", encoding="utf-8") as f:
                existing_rules = json.load(f)
        except (json.JSONDecodeError, IOError):
            existing_rules = []

    # 构建已有规则的索引（按 property + apply_to 去重）
    rule_index = {}
    for rule in existing_rules:
        key = f"{rule.get('property', '')}|{rule.get('apply_to', '')}"
        rule_index[key] = rule

    # 合并新规则
    for new_rule in new_rules:
        key = f"{new_rule.get('property', '')}|{new_rule.get('apply_to', '')}"
        if key in rule_index:
            # 规则已存在 → 更新值，提升置信度
            old_rule = rule_index[key]
            old_rule["preferred_value"] = new_rule.get("preferred_value", old_rule.get("preferred_value"))
            old_rule["original_value"] = new_rule.get("original_value", old_rule.get("original_value"))
            old_confidence = float(old_rule.get("confidence", 0.6))
            # 每次重复确认提升 0.1，上限 0.95
            old_rule["confidence"] = min(0.95, old_confidence + 0.1)
            old_rule["description"] = new_rule.get("description", old_rule.get("description"))
            print(f"  [↑] 更新已有规则: {key} (置信度: {old_rule['confidence']})")
        else:
            # 新规则 → 追加
            # 为新规则生成唯一 ID
            existing_ids = [r.get("rule_id", "") for r in existing_rules]
            max_id_num = 0
            for rid in existing_ids:
                match = re.search(r"(\d+)", rid)
                if match:
                    max_id_num = max(max_id_num, int(match.group(1)))
            new_rule["rule_id"] = f"rule_{max_id_num + 1:03d}"
            existing_rules.append(new_rule)
            rule_index[key] = new_rule
            print(f"  [+] 新增规则: {new_rule['rule_id']} - {new_rule.get('description', '')}")

    # 保存到文件
    with open(rules_path, "w", encoding="utf-8") as f:
        json.dump(existing_rules, f, ensure_ascii=False, indent=2)

    print(f"[✓] 规则已保存到 {rules_path}，当前共 {len(existing_rules)} 条规则")


# ============================================================
# 完整的反馈分析流水线
# ============================================================

def run_feedback_loop(original_path: str = OUTPUT_HTML_PATH,
                      tweaked_path: str = TWEAKED_HTML_PATH,
                      rules_path: str = RULES_PATH,
                      use_llm: bool = True) -> list[dict]:
    """
    运行完整的反馈进化流水线。

    流程：
    1. 读取 AI 生成的 HTML 和用户修改后的 HTML
    2. 计算样式差异
    3. (可选) 调用 LLM 分析差异并生成规则
    4. 保存规则到 rules.json

    Args:
        original_path: AI 生成的 HTML 文件路径
        tweaked_path: 用户修改后的 HTML 文件路径
        rules_path: 规则存储文件路径
        use_llm: 是否调用 LLM 进行分析（False 则仅输出 Diff 报告）

    Returns:
        检测到的样式差异列表
    """
    print("=" * 60)
    print("  XiumiFlow AI - 进化引擎 (Feedback Diff Engine)")
    print("=" * 60)

    # 读取两份 HTML
    if not os.path.exists(original_path):
        print(f"[✗] 找不到 AI 生成的 HTML: {original_path}")
        return []
    if not os.path.exists(tweaked_path):
        print(f"[✗] 找不到用户修改的 HTML: {tweaked_path}")
        return []

    with open(original_path, "r", encoding="utf-8") as f:
        original_html = f.read()
    with open(tweaked_path, "r", encoding="utf-8") as f:
        tweaked_html = f.read()

    print(f"[✓] 已加载 AI 原始 HTML ({len(original_html)} 字节)")
    print(f"[✓] 已加载用户修改 HTML ({len(tweaked_html)} 字节)")

    # 计算差异
    diffs = compute_style_diff(original_html, tweaked_html)

    if not diffs:
        print("[i] 未检测到任何样式差异，无需更新规则。")
        return []

    # 格式化并打印报告
    report = format_diff_report(diffs)
    print("\n" + "-" * 40)
    print("  样式差异报告")
    print("-" * 40)
    print(report)

    # 调用 LLM 分析
    if use_llm:
        rules = analyze_diff_with_llm(report)
        if rules:
            save_rules(rules, rules_path)
    else:
        print("[i] 跳过 LLM 分析（离线模式），仅输出差异报告。")

    print("=" * 60)
    print("  ✅ 进化引擎运行完成！")
    print("=" * 60)

    return diffs


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    if len(sys.argv) >= 3:
        # 命令行指定两份 HTML 文件
        original_path = sys.argv[1]
        tweaked_path = sys.argv[2]
        use_llm = "--no-llm" not in sys.argv
    else:
        # 使用默认路径
        original_path = OUTPUT_HTML_PATH
        tweaked_path = TWEAKED_HTML_PATH
        use_llm = "--no-llm" not in sys.argv

    run_feedback_loop(
        original_path=original_path,
        tweaked_path=tweaked_path,
        use_llm=use_llm,
    )
