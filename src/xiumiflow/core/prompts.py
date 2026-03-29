# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 系统指令模块 (System Prompts)
=============================================

本模块定义了给 LLM 的 System Prompt，用于指导大模型：
1. 读取用户的原始文本内容
2. 分析文章基调（严肃/活泼/专业/文艺等）
3. 输出一个结构化 JSON 蓝图（Article Blueprint）

M2 升级：LLM 不再直接指定 template_id，改为输出 role + style_hints，
由 template_retriever.py 智能检索最佳匹配模板。

重要原则：LLM 只输出 JSON 数据，绝不直接生成 HTML！
所有 HTML 的渲染由 Jinja2 模板引擎完成。
"""

import json
import os

# ============================================================
# 加载组件模板库，提取可用的 template_id 列表供 Prompt 引用
# ============================================================

def load_available_templates(templates_path: str = None) -> list[dict]:
    """
    从 xiumi_templates.json 中加载所有可用模板的摘要信息。
    返回一个列表，每个元素包含 template_id、category 和 description。

    Args:
        templates_path: 模板文件路径，默认为 config 中的路径

    Returns:
        模板摘要列表
    """
    if templates_path is None:
        from xiumiflow.config.config import TEMPLATES_PATH
        templates_path = TEMPLATES_PATH

    with open(templates_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    summaries = []
    for tpl in data.get("templates", []):
        summaries.append({
            "template_id": tpl["template_id"],
            "category": tpl["category"],
            "description": tpl["description"],
            "variables": tpl["variables"]
        })
    return summaries


def build_template_reference(templates_path: str = None) -> str:
    """
    构建模板参考文档字符串，嵌入到 System Prompt 中。
    让 LLM 知道有哪些可用模板及其参数。
    （M0/M1 兼容模式使用）

    Args:
        templates_path: 模板文件路径

    Returns:
        格式化的模板参考文档字符串
    """
    summaries = load_available_templates(templates_path)
    lines = []
    for s in summaries:
        lines.append(f"### 模板 ID: `{s['template_id']}`")
        lines.append(f"- 类别: {s['category']}")
        lines.append(f"- 说明: {s['description']}")
        lines.append(f"- 可用变量:")
        for var_name, var_desc in s["variables"].items():
            lines.append(f"  - `{var_name}`: {var_desc}")
        lines.append("")
    return "\n".join(lines)


def build_role_catalog(templates_path: str = None) -> str:
    """
    构建角色目录 —— M2 语义模式专用。
    不列出所有模板的完整参数（避免 Context 爆炸），
    只展示可用的 role 类型、数量和代表性风格标签。

    Args:
        templates_path: 模板文件路径

    Returns:
        格式化的角色目录字符串
    """
    if templates_path is None:
        from xiumiflow.config.config import TEMPLATES_PATH
        templates_path = TEMPLATES_PATH

    with open(templates_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 按 category 分组
    categories = {}
    for tpl in data.get("templates", []):
        cat = tpl.get("category", "unknown")
        if cat not in categories:
            categories[cat] = {"count": 0, "tags": set(), "descriptions": [], "all_vars": set()}
        categories[cat]["count"] += 1
        categories[cat]["tags"].update(tpl.get("tags", []))
        categories[cat]["descriptions"].append(tpl.get("description", ""))
        categories[cat]["all_vars"].update(tpl.get("variables", {}).keys())

    lines = []
    for cat, info in categories.items():
        tags_sample = "、".join(sorted(info["tags"])[:10])
        vars_sample = ", ".join(sorted(info["all_vars"]))
        lines.append(f"### `{cat}` — {info['count']} 个可用模板")
        lines.append(f"- 风格标签: {tags_sample}")
        lines.append(f"- 常用变量: {vars_sample}")
        lines.append(f"- 示例: {info['descriptions'][0]}")
        lines.append("")
    return "\n".join(lines)


# ============================================================
# M2 System Prompt —— 语义模式（role + style_hints）
# ============================================================

SYSTEM_PROMPT_SEMANTIC = """你是 XiumiFlow AI 的排版引擎核心组件——"蓝图生成器"。
你的唯一任务是：阅读用户提供的原始文本内容，分析其基调和结构，然后输出一个结构化的 JSON 蓝图（Article Blueprint）。

⚠️ 严格规则：
1. 你只能输出 JSON，绝对不能输出任何 HTML 代码
2. 你不需要指定具体的模板 ID —— 只需声明每个组件的「语义角色」和「风格提示」
3. 系统会自动根据你的语义需求匹配最佳模板
4. 所有颜色值使用十六进制 HEX 格式（如 #ff6827）
5. 所有字号使用 px 像素单位

📋 可用角色类型与风格：
{role_catalog}

📐 输出 JSON 格式要求：
```json
{{{{
  "article_meta": {{{{
    "tone": "文章基调，可选值: serious(严肃) / lively(活泼) / professional(专业) / literary(文艺)",
    "primary_color": "主色调 HEX 值，根据基调自动选择",
    "secondary_color": "辅助色 HEX 值，与主色调搭配",
    "estimated_reading_time": "预估阅读时间（分钟）"
  }}}},
  "components": [
    {{{{
      "order": 1,
      "role": "组件的语义角色（如 title / subtitle / body / image / card / numbered / banner / credits）",
      "style_hints": ["风格提示关键词列表，如: 绿色, 圆角, 简约, 居中, 科技感"],
      "data": {{{{
        "title": "标题文字（根据角色填写对应字段）",
        "content": "正文内容",
        "image_url": "https://placeholder.com/800x400"
      }}}}
    }}}}
  ]
}}}}
```

🎨 基调与配色建议：
- **严肃 (serious)**: 主色调 #1a1a2e 或 #16213e，辅助色 #e74c3c，正文 #333333，适合用红色/深色系模板
- **活泼 (lively)**: 主色调 #ff6827 或 #e74c3c，辅助色 #ffd93d，正文 #3f3f3f，适合用橙色/彩色系模板
- **专业 (professional)**: 主色调 #2c3e50 或 #3498db，辅助色 #2ecc71，正文 #333333，适合用绿色/蓝色系模板
- **文艺 (literary)**: 主色调 #8e6e53 或 #6b5b73，辅助色 #9b59b6，正文 #555555，适合简约/淡雅风格模板

📝 排版原则（根据文章长短动态调整组件数量，不要强行堆砌）：
1. 结构完整：包含标题、导语、正文分段、总结等基本结构。长文可以多用组件，短文（如短通知）3-5个组件即可。
2. 视觉一致：所有组件的 `style_hints` 中必须包含与 `article_meta.tone` 相匹配的颜色关键词，确保同一篇文章的视觉风格统一（这是最重要的要求！）。例如，如果基调是专业，请给所有组件加上“蓝色”或“科技”等关键词。
3. 装饰适度：使用 role="divider" 作为段落分隔，不需要每段都加。
4. 内容适配：
   - 强调信息：使用 role="highlight" 或 role="tip"
   - 步骤/要点：使用 role="numbered" 
   - 引用/导语：使用 role="quote"
   - 结尾信息：使用 role="summary" 或 role="credits"

🔑 data 字段说明：
- data 中的字段名必须使用标准化名称：title, content, image_url, number, items
- 系统会自动将 data 中的值映射到匹配模板的变量中
- 如果模板变量名与 data 字段不完全一致，系统会尝试智能映射
- 对于 credits 或 paragraph 类型的列表数据，请使用 items 字段传递数组

现在请分析用户提供的文本，并生成蓝图 JSON。只输出 JSON，不要有任何其他文字说明。
"""


# ============================================================
# M0/M1 System Prompt —— 直接指定 template_id 模式（向后兼容）
# ============================================================

SYSTEM_PROMPT_TEMPLATE = """你是 XiumiFlow AI 的排版引擎核心组件——"蓝图生成器"。
你的唯一任务是：阅读用户提供的原始文本内容，分析其基调和结构，然后输出一个结构化的 JSON 蓝图（Article Blueprint）。

⚠️ 严格规则：
1. 你只能输出 JSON，绝对不能输出任何 HTML 代码
2. JSON 中的每个组件必须引用下方「可用模板列表」中的 template_id
3. 你需要根据文章基调选择合适的颜色方案和排版参数
4. 所有颜色值使用十六进制 HEX 格式（如 #ff6827）
5. 所有字号使用 px 像素单位

📋 可用模板列表：
{template_reference}

📐 输出 JSON 格式要求：
```json
{{
  "article_meta": {{
    "tone": "文章基调，可选值: serious(严肃) / lively(活泼) / professional(专业) / literary(文艺)",
    "primary_color": "主色调 HEX 值，根据基调自动选择",
    "estimated_reading_time": "预估阅读时间（分钟）"
  }},
  "components": [
    {{
      "order": 1,
      "template_id": "模板 ID（必须来自可用模板列表）",
      "data": {{
        "变量名1": "值1",
        "变量名2": "值2"
      }}
    }}
  ]
}}
```

🎨 基调与配色建议：
- **严肃 (serious)**: 主色调建议 #1a1a2e 或 #16213e，正文颜色 #333333
- **活泼 (lively)**: 主色调建议 #ff6827 或 #e74c3c，正文颜色 #3f3f3f
- **专业 (professional)**: 主色调建议 #2c3e50 或 #3498db，正文颜色 #333333
- **文艺 (literary)**: 主色调建议 #8e6e53 或 #6b5b73，正文颜色 #555555

📝 排版原则：
1. 文章开头应使用标题模板
2. 正文内容使用正文或卡片模板
3. 如果原文提及图片或需要配图的位置，使用图片模板（image_url 用占位符）
4. 适当控制段落长度，过长的段落应拆分
5. 行高建议 1.75-2.0，字间距建议 1-2px
6. 首行缩进：中文正文建议设为 2em

现在请分析用户提供的文本，并生成蓝图 JSON。只输出 JSON，不要有任何其他文字说明。
"""


# ============================================================
# 图片感知 Prompt 段落（Phase 4 新增）
# ============================================================

IMAGE_AWARE_PROMPT_SECTION = """🖼️ 图片素材（用户已提供以下图片，请在蓝图中合理使用）：
{image_inventory}

📸 图片使用规则：
1. 在需要插入图片的位置，使用 role="image"，并在 data 中添加 "image_ref" 字段引用图片文件名
2. 封面/头图（suggested_role 为 cover）应放在文章标题附近，使用 style_hints: ["全宽", "封面", "banner"]
3. 内联配图应插入在相关段落之后，使用 style_hints: ["圆角", "配图", "居中"]
4. 如果图片较多，可以使用 style_hints: ["双图", "并排"] 来并排展示两张图
5. 每张图片都应添加 "caption" 字段作为图注说明

图片组件示例：
```json
{{{{
  "order": 3,
  "role": "image",
  "style_hints": ["全宽", "圆角", "配图"],
  "data": {{{{
    "image_ref": "img_01.jpg",
    "caption": "AI Agent 工作流程示意图"
  }}}}
}}}}
```

⚠️ 图片注意事项：
- 只能引用上方列出的图片文件名，不要编造不存在的图片
- 每张图片最多使用一次
- 如果图片数量不足，不需要强行插入图片，保持文章自然流畅
- 图片位置应与文字内容语义相关
"""


# AI 文生图模式：告诉 LLM 系统会自动生成图片，请规划图片位置
AI_GENERATE_IMAGES_PROMPT_SECTION = """🎨 AI 文生图模式已启用 — 系统将使用 Gemini 自动为文章生成配图！

📸 请在蓝图中规划 2-4 个图片位置，使用 role="image"：
1. **文章头图**（推荐）：在标题之后插入一个 role="image"，style_hints: ["全宽", "封面", "banner", "科技感"]
2. **段落配图**：在关键段落之后插入 role="image"，style_hints: ["圆角", "配图", "居中", "插画"]
3. **结尾装饰图**（可选）：在总结之前插入 role="image"，style_hints: ["全宽", "装饰", "渐变"]

图片组件格式（不需要 image_ref，系统会自动生成）：
```json
{{{{
  "order": 3,
  "role": "image",
  "style_hints": ["全宽", "圆角", "配图", "科技感"],
  "data": {{{{
    "title": "图片主题描述（用于 AI 生成图片）",
    "caption": "图注说明文字",
    "content": "对图片内容的详细描述，越具体越好，例如：一个现代化的AI工作流程图，蓝紫色调，扁平设计风格"
  }}}}
}}}}
```

⚠️ 图片规划要点：
- data.title 和 data.content 会被用作 AI 图片生成的 prompt，请写得具体、有画面感
- 不要使用 image_ref 字段（没有用户提供的图片）
- 图片位置应与文字内容语义相关，增强文章的视觉表现力
- 建议 2-4 张图片，不要过多
"""


# ============================================================
# Prompt 获取函数
# ============================================================

def get_system_prompt(templates_path: str = None, mode: str = "semantic",
                     image_inventory: str = "",
                     generate_images: bool = False) -> str:
    """
    获取完整的 System Prompt。

    Args:
        templates_path: 模板文件路径
        mode: Prompt 模式
            - "semantic": M2 语义模式（role + style_hints），推荐
            - "legacy": M0/M1 兼容模式（直接指定 template_id）
        image_inventory: 图片素材清单文本（由 image_manager.build_image_inventory 生成）
        generate_images: 是否启用 AI 文生图模式（告诉 LLM 规划图片位置）

    Returns:
        完整的 System Prompt 字符串
    """
    if mode == "semantic":
        role_catalog = build_role_catalog(templates_path)
        # 构建图片相关的 Prompt 段落
        if image_inventory:
            image_section = IMAGE_AWARE_PROMPT_SECTION.format(
                image_inventory=image_inventory
            )
        elif generate_images:
            # 无用户图片但启用了 AI 文生图 → 告诉 LLM 规划图片位置
            image_section = AI_GENERATE_IMAGES_PROMPT_SECTION
        else:
            image_section = ""
        return SYSTEM_PROMPT_SEMANTIC.format(
            role_catalog=role_catalog,
            image_section=image_section,
        )
    else:
        template_reference = build_template_reference(templates_path)
        return SYSTEM_PROMPT_TEMPLATE.format(template_reference=template_reference)


# ============================================================
# 用于「进化引擎」的 Diff 分析 Prompt
# ============================================================

DIFF_ANALYSIS_PROMPT = """你是 XiumiFlow AI 的"样式学习助手"。
你的任务是分析 AI 生成的 HTML 和用户手动修改后的 HTML 之间的 CSS 样式差异，并从中提取出用户的排版偏好规则。

以下是检测到的样式差异列表：
{diff_report}

请基于以上差异，生成一组用户偏好规则。每条规则格式如下：
```json
[
  {{
    "rule_id": "唯一规则编号，如 rule_001",
    "category": "规则类别，如 color / font_size / spacing / border / layout",
    "description": "规则的自然语言描述",
    "property": "CSS 属性名",
    "original_value": "AI 原始值",
    "preferred_value": "用户修改后的值",
    "confidence": "置信度 0.0-1.0（单次修改 0.6，多次相同修改 0.9）",
    "apply_to": "规则适用的模板类别或 template_id，如 paragraph 或 heading_left_bar"
  }}
]
```

请只输出 JSON 数组，不要有其他文字。"""


def get_diff_analysis_prompt(diff_report: str) -> str:
    """
    获取差异分析的 Prompt，注入具体的 Diff 报告内容。

    Args:
        diff_report: HTML Diff 报告字符串

    Returns:
        完整的 Diff 分析 Prompt
    """
    return DIFF_ANALYSIS_PROMPT.format(diff_report=diff_report)


# ============================================================
# 用户偏好规则注入 —— 在生成蓝图时附加已有规则
# ============================================================

RULES_INJECTION_TEMPLATE = """
📌 用户历史偏好规则（请在生成蓝图时优先遵循这些规则）：
{rules_text}

如果某条规则与你的默认判断冲突，请优先使用用户偏好规则中的值。
"""


def inject_user_rules(system_prompt: str, rules_path: str = None) -> str:
    """
    如果存在用户偏好规则文件 (rules.json)，将其注入到 System Prompt 末尾。
    这是"自我进化"机制的关键：让 LLM 在后续生成时自动应用用户的排版偏好。

    Args:
        system_prompt: 原始 System Prompt
        rules_path: 规则文件路径，默认为当前目录下的 rules.json

    Returns:
        注入规则后的 System Prompt
    """
    if rules_path is None:
        from xiumiflow.config.config import RULES_PATH
        rules_path = RULES_PATH

    if not os.path.exists(rules_path):
        return system_prompt

    try:
        with open(rules_path, "r", encoding="utf-8") as f:
            rules = json.load(f)

        if not rules:
            return system_prompt

        # 将规则格式化为可读文本
        rules_lines = []
        for rule in rules:
            rules_lines.append(
                f"- [{rule.get('rule_id', 'unknown')}] "
                f"{rule.get('description', '无描述')} "
                f"(属性: {rule.get('property', 'N/A')}, "
                f"建议值: {rule.get('preferred_value', 'N/A')}, "
                f"适用于: {rule.get('apply_to', '全部')})"
            )

        rules_text = "\n".join(rules_lines)
        injection = RULES_INJECTION_TEMPLATE.format(rules_text=rules_text)

        return system_prompt + "\n" + injection

    except (json.JSONDecodeError, KeyError):
        # 规则文件损坏时静默跳过
        return system_prompt


# ============================================================
# 模块入口：直接运行时打印 System Prompt 预览
# ============================================================

if __name__ == "__main__":
    import sys

    mode = "semantic"
    if len(sys.argv) > 1 and sys.argv[1] == "--legacy":
        mode = "legacy"

    print("=" * 60)
    print(f"XiumiFlow AI - System Prompt 预览 (mode={mode})")
    print("=" * 60)
    prompt = get_system_prompt(mode=mode, image_inventory="")
    prompt = inject_user_rules(prompt)
    print(prompt)
    print("=" * 60)
    print(f"Prompt 总长度: {len(prompt)} 字符")
