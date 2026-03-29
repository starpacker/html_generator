# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 生成引擎 (Generator Engine) v2.0
=================================================

M2 升级版：三步流水线架构

核心工作流：
1. 接收用户原始文本
2. 调用 LLM API，让大模型输出语义化 JSON 蓝图 (role + style_hints)
3. 智能组件检索：根据 role + style_hints 匹配最佳模板
4. 使用 Jinja2 引擎，将蓝图中的数据注入到匹配的 HTML 模板中
5. 拼接所有组件，输出最终可粘贴到秀米的 output_article.html

关键原则：
- LLM 只生成 JSON（语义需求），不指定具体模板
- 模板匹配由 template_retriever.py 完成
- HTML 渲染由 Jinja2 完成
- 向后兼容 M0/M1 模式（LLM 直接指定 template_id）
"""

import json
import os
import re
import sys
from typing import Optional

from jinja2 import Environment, BaseLoader

# 导入集中配置
from xiumiflow.config.config import (
    TEMPLATES_PATH, DEFAULT_OUTPUT_PATH, BLUEPRINT_PATH,
    LLM_BASE_URL, LLM_API_KEY, LLM_DEFAULT_MODEL, LLM_DEFAULTS,
)
from xiumiflow.core.prompts import get_system_prompt, inject_user_rules
from xiumiflow.core.template_retriever import (
    load_template_library,
    resolve_blueprint_templates,
)
from xiumiflow.config.llm_client import get_llm_client, LLMClient
from xiumiflow.utils.image_generator import (
    get_image_for_component,
    generate_hero_banner_css,
    _detect_theme,
    get_css_gradient,
)
from xiumiflow.utils.quality_evaluator import evaluate_article
from xiumiflow.config.logger import get_logger

log = get_logger("generator")


# ============================================================
# 配置常量（向后兼容，实际值来自 config.py）
# ============================================================

LLM_CONFIG = {
    "base_url": LLM_BASE_URL,
    "api_key": LLM_API_KEY,
    "model": LLM_DEFAULT_MODEL,
    "temperature": LLM_DEFAULTS["blueprint"]["temperature"],
    "max_tokens": LLM_DEFAULTS["blueprint"]["max_tokens"],
}

OUTPUT_PATH = DEFAULT_OUTPUT_PATH


# ============================================================
# 第一步：加载组件模板库
# ============================================================

def load_templates(templates_path: str = TEMPLATES_PATH) -> dict:
    """
    加载 xiumi_templates.json，返回一个以 template_id 为 key 的字典。
    便于后续按 template_id 快速查找对应的 HTML 模板。

    Args:
        templates_path: 模板文件路径

    Returns:
        {template_id: template_dict} 的字典
    """
    with open(templates_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    template_map = {}
    for tpl in data.get("templates", []):
        template_map[tpl["template_id"]] = tpl

    print(f"[✓] 已加载 {len(template_map)} 个模板: {list(template_map.keys())}")
    return template_map


# ============================================================
# JSON 截断修复工具
# ============================================================

def _fix_chinese_quotes(text: str) -> str:
    """
    修复 JSON 字符串值内部的中文引号 \u201c \u201d。
    遍历文本，追踪是否在 JSON 字符串内部，将中文引号保留为原字符
    （json.loads 可以处理 Unicode 字符），但避免它们被误认为 JSON 分隔符。
    
    核心问题：LLM 输出类似 "subtitle": "告别\u201c春困\u201d"
    其中 \u201c\u201d 是中文引号，不应被当作 JSON 字符串分隔符。
    """
    result = []
    i = 0
    in_string = False
    while i < len(text):
        ch = text[i]
        if ch == '\\' and in_string and i + 1 < len(text):
            # 转义序列，保留并跳过下一个字符
            result.append(ch)
            result.append(text[i + 1])
            i += 2
            continue
        if ch == '"':
            if not in_string:
                in_string = True
                result.append(ch)
            else:
                # 检查这是否真的是字符串结束
                # 如果下一个非空白字符是 : , } ] 则是真正的结束引号
                rest = text[i + 1:].lstrip()
                if rest and rest[0] in ':,}]':
                    in_string = False
                    result.append(ch)
                elif not rest:
                    # 文本结尾
                    in_string = False
                    result.append(ch)
                else:
                    # 可能是字符串内部的引号，转义它
                    result.append('\\"')
            i += 1
            continue
        if in_string and ch in ('\u201c', '\u201d'):
            # 中文引号在字符串值内部，保留为 Unicode 字符（json.loads 可处理）
            result.append(ch)
            i += 1
            continue
        result.append(ch)
        i += 1
    return ''.join(result)


def _repair_truncated_json(raw: str) -> Optional[str]:
    """
    尝试修复被截断或有轻微格式问题的 JSON 字符串。
    
    策略：
    1. 先清理常见问题（尾部逗号、特殊字符等）
    2. 逐步从末尾回退，找到最后一个完整的组件对象
    3. 补全括号使 JSON 合法
    """
    # 清理阶段：修复常见的 JSON 格式问题
    cleaned = raw
    
    # 移除可能的 BOM 和不可见字符
    cleaned = cleaned.strip('\ufeff\u200b\u200c\u200d\u00a0')
    
    # 修复：移除对象/数组末尾的多余逗号（trailing comma）
    cleaned = re.sub(r',\s*}', '}', cleaned)
    cleaned = re.sub(r',\s*]', ']', cleaned)
    
    # 修复中文引号（复用模块级函数）
    cleaned = _fix_chinese_quotes(cleaned)
    
    # 修复：处理未转义的换行符（在字符串值内部）
    # 先尝试直接解析清理后的内容
    try:
        result = json.loads(cleaned)
        return json.dumps(result, ensure_ascii=False)
    except json.JSONDecodeError:
        pass
    
    # 逐步回退策略：从末尾开始，每次去掉最后一行，尝试补全
    # 找到所有 "}," 和 "}" 的位置作为候选截断点
    candidates = []
    for m in re.finditer(r'\}\s*,', cleaned):
        candidates.append(m.end() - 1)  # 逗号前的位置
    for m in re.finditer(r'\}', cleaned):
        candidates.append(m.end())
    
    # 从后往前尝试每个截断点
    candidates = sorted(set(candidates), reverse=True)
    
    for pos in candidates:
        truncated = cleaned[:pos]
        # 去掉末尾可能残留的逗号
        truncated = truncated.rstrip().rstrip(',')
        
        # 计算需要补全的括号
        open_braces = truncated.count('{') - truncated.count('}')
        open_brackets = truncated.count('[') - truncated.count(']')
        
        if open_braces < 0 or open_brackets < 0:
            continue  # 多了闭合括号，跳过
        
        # 补全：先关闭数组，再关闭对象
        repair = truncated
        # 交替补全，遵循 JSON 结构
        repair += ']' * max(0, open_brackets)
        repair += '}' * max(0, open_braces)
        
        try:
            result = json.loads(repair)
            # 验证：至少要有 components 字段
            if isinstance(result, dict) and 'components' in result:
                return repair
        except json.JSONDecodeError:
            continue
    
    return None


# ============================================================
# 第二步：调用 LLM API 生成蓝图 JSON
# ============================================================

def call_llm_for_blueprint(user_text: str, mode: str = "semantic",
                           image_inventory: str = "",
                           generate_images: bool = False) -> dict:
    """
    调用 LLM API，将用户原始文本转换为结构化的 Article Blueprint JSON。

    M2 升级：
    - mode="semantic": LLM 输出 role + style_hints（推荐）
    - mode="legacy": LLM 直接指定 template_id（向后兼容）

    Phase 4 升级：
    - image_inventory: 图片素材清单，让 LLM 感知可用图片
    - generate_images: 启用 AI 文生图模式，让 LLM 规划图片位置

    Args:
        user_text: 用户提供的原始文本内容
        mode: "semantic" 或 "legacy"
        image_inventory: 图片素材清单文本
        generate_images: 是否启用 AI 文生图模式

    Returns:
        解析后的蓝图字典
    """
    # 构建 System Prompt，注入模板信息和用户偏好规则
    system_prompt = get_system_prompt(TEMPLATES_PATH, mode=mode,
                                      image_inventory=image_inventory,
                                      generate_images=generate_images)
    system_prompt = inject_user_rules(system_prompt)

    log.info(f"正在调用 LLM API 生成排版蓝图 (mode={mode})...")
    log.info(f"System Prompt 长度: {len(system_prompt)} 字符")

    # 使用多模型 LLM 客户端（支持自动降级）
    llm = get_llm_client()
    result = llm.chat(
        role="blueprint",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"请为以下文本生成排版蓝图 JSON：\n\n{user_text}"},
        ],
        max_tokens=LLM_CONFIG["max_tokens"],
    )
    raw_content = result["content"].strip()
    log.info(f"LLM 响应成功 (model={result['model']}, tokens={result['usage'].get('total_tokens', '?')})")

    # 处理可能被 Markdown 代码块包裹的 JSON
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

    # 预处理：修复 JSON 字符串值中的中文引号问题
    # LLM 经常在 JSON 值中使用 \u201c \u201d（中文双引号），导致解析失败
    raw_content = _fix_chinese_quotes(raw_content)

    # 解析 JSON（含截断修复逻辑）
    try:
        blueprint = json.loads(raw_content)
    except json.JSONDecodeError as e:
        print(f"[⚠] JSON 解析失败，尝试修复截断的 JSON: {e}")
        # 尝试修复：移除末尾不完整的对象/数组，补全括号
        repaired = _repair_truncated_json(raw_content)
        if repaired:
            try:
                blueprint = json.loads(repaired)
                print(f"[✓] JSON 修复成功！")
            except json.JSONDecodeError as e2:
                print(f"[✗] JSON 修复失败: {e2}")
                print(f"[DEBUG] 原始返回内容:\n{raw_content[:500]}...")
                raise e2
        else:
            print(f"[✗] 无法修复 JSON")
            print(f"[DEBUG] 原始返回内容:\n{raw_content[:500]}...")
            raise

    # 保存蓝图到文件，方便调试和回溯
    with open(BLUEPRINT_PATH, "w", encoding="utf-8") as f:
        json.dump(blueprint, f, ensure_ascii=False, indent=2)
    print(f"[✓] 蓝图已保存到 {BLUEPRINT_PATH}")

    return blueprint


# ============================================================
# 第二步半（M2 新增）：智能组件检索
# ============================================================

def resolve_templates(blueprint: dict, templates_path: str = TEMPLATES_PATH) -> dict:
    """
    M2 核心步骤：为蓝图中的语义组件匹配最佳模板。

    处理逻辑：
    1. 如果组件有 template_id → 直接使用（兼容 M0/M1）
    2. 如果组件有 role + style_hints → 调用检索引擎匹配

    Args:
        blueprint: LLM 生成的蓝图字典
        templates_path: 模板库路径

    Returns:
        增强后的蓝图（每个组件都有 resolved_template_id）
    """
    templates = load_template_library(templates_path)

    print(f"\n[...] 正在为 {len(blueprint.get('components', []))} 个组件检索最佳模板...")

    enhanced = resolve_blueprint_templates(
        blueprint, templates, allow_duplicates=True
    )

    # 打印检索结果
    log = enhanced.get("_retrieval_log", [])
    matched = sum(1 for l in log if l.get("method") != "none")
    total = len(log)
    print(f"[✓] 模板检索完成: {matched}/{total} 个组件成功匹配")

    for entry in log:
        method = entry.get("method", "unknown")
        tid = entry.get("template_id", "N/A")
        score = entry.get("score", 0)
        role = entry.get("role", "")
        hints = entry.get("style_hints", [])

        if method == "manual":
            print(f"    #{entry['order']} ✓ [手动] → {tid}")
        elif method == "tag_match":
            print(f"    #{entry['order']} ✓ [匹配] role={role} hints={hints} → {tid} (score={score:.1f})")
        elif method == "fallback":
            print(f"    #{entry['order']} ⚠ [兜底] role={role} hints={hints} → {tid}")
        else:
            print(f"    #{entry['order']} ✗ [失败] role={role} hints={hints} → 无匹配")

    return enhanced


# ============================================================
# 第三步：数据映射 + Jinja2 渲染 HTML
# ============================================================

def map_data_to_template(data: dict, template_info: dict) -> dict:
    """
    M2 智能数据映射：将蓝图中的 data 字段映射到模板的变量。

    映射策略：
    1. 直接匹配：data 中的 key 与模板变量名完全一致 → 直接使用
    2. 编号后缀智能映射：data["title"] → template 需要 "title_1", "title_2"
    3. 常见别名映射：如 data["text"] → template 需要 "content"
    4. 图片占位符：图片类变量使用透明占位符而非中文描述
    5. 未匹配的模板变量 → 使用空字符串（避免展示占位文字）

    Args:
        data: 蓝图组件中的 data 字典
        template_info: 模板字典（含 variables 定义）

    Returns:
        映射后的数据字典，key 为模板变量名
    """
    template_vars = template_info.get("variables", {})
    mapped = {}

    # 常见别名映射表（双向查找）
    ALIASES = {
        "text": ["content", "body", "description", "paragraph"],
        "content": ["text", "body", "description", "paragraph"],
        "body": ["text", "content", "description", "paragraph"],
        "description": ["text", "content", "body", "paragraph"],
        "title": ["heading", "section_title", "item_one_title", "title_1", "title_2"],
        "heading": ["title", "section_title", "item_one_title", "title_1", "title_2"],
        "subtitle": ["sub_title", "section_title", "description"],
        "image": ["image_url", "background_image_url", "center_image_url",
                   "image_url_1", "image_url_2", "decoration_image_url"],
        "image_url": ["image", "background_image_url", "image_url_1", "image_url_2"],
        "url": ["image_url", "link_url"],
        "number": ["number_1", "number_2", "index", "step"],
        "label": ["label_1", "tag", "category"],
        "value": ["value_1", "content", "text"],
        "items": ["list", "bullet_points", "credits"],
        "list": ["items", "bullet_points", "credits"],
        "credits": ["items", "list", "authors"],
    }

    # 图片类变量的关键词（用于识别并给予透明占位符）
    IMAGE_KEYWORDS = {"image", "url", "background", "icon", "decoration", "center"}

    def _is_image_var(name: str) -> bool:
        """判断变量名是否为图片类型"""
        return any(kw in name.lower() for kw in IMAGE_KEYWORDS)

    def _strip_suffix(name: str) -> str:
        """去掉变量名的数字后缀，如 title_1 → title, number_2 → number"""
        return re.sub(r'_\d+$', '', name)

    for var_name, var_desc in template_vars.items():
        if var_name in data:
            # 1. 直接匹配
            mapped[var_name] = data[var_name]
            continue

        found = False

        # 2. 编号后缀智能映射：模板要 title_1，data 有 title
        base_name = _strip_suffix(var_name)
        if base_name != var_name and base_name in data:
            mapped[var_name] = data[base_name]
            found = True
        
        # 3. 别名映射（正向 + 反向）
        if not found:
            # 优先精确匹配，避免嵌套循环产生的歧义
            # 例如 data 中有 content 和 text，模板有 text_1，确保优先映射 text -> text_1
            # 同样优先匹配别名中的第一个
            for data_key, data_val in data.items():
                if data_key in ALIASES and var_name in ALIASES[data_key]:
                    mapped[var_name] = data_val
                    found = True
                    break
                
                if var_name in ALIASES and data_key in ALIASES[var_name]:
                    mapped[var_name] = data_val
                    found = True
                    break
                
                base_var = _strip_suffix(var_name)
                if data_key in ALIASES and base_var in ALIASES[data_key]:
                    mapped[var_name] = data_val
                    found = True
                    break
                    
        if not found:
            # 特殊处理 expected list，如 credits
            if 'items' in var_name or 'list' in var_name or 'credits' in var_name:
                for data_key, data_val in data.items():
                    if isinstance(data_val, list):
                        mapped[var_name] = data_val
                        found = True
                        break
                    found = True
                    break
                # 反向编号：var_name 的 base 的别名包含 data_key
                base_aliases = ALIASES.get(base_var, [])
                if data_key in base_aliases:
                    mapped[var_name] = data_val
                    found = True
                    break

        if not found:
            # 4. 智能默认值（不再使用中文描述作为占位符）
            if _is_image_var(var_name):
                # 图片变量：使用透明 1x1 占位图
                mapped[var_name] = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
            else:
                # 文本变量：使用空字符串（模板会渲染为空，不显示占位文字）
                mapped[var_name] = ""

    return mapped


def render_component(template_html: str, data: dict, meta: dict = None) -> str:
    """
    使用 Jinja2 将单个组件的 HTML 模板与数据合并渲染。

    Args:
        template_html: 包含 {{ 变量 }} 的 HTML 模板字符串
        data: 变量名到值的映射字典
        meta: 包含 primary_color 等文章元数据的字典

    Returns:
        渲染后的 HTML 字符串
    """
    env = Environment(loader=BaseLoader(), autoescape=False)
    template = env.from_string(template_html)
    
    # 将 primary_color 等 meta 注入到变量中
    render_data = data.copy()
    if meta:
        render_data['primary_color'] = meta.get('primary_color', '#667eea')
        render_data['secondary_color'] = meta.get('secondary_color', '#764ba2')
    else:
        render_data['primary_color'] = '#667eea'
        render_data['secondary_color'] = '#764ba2'
        
    # M4 升级：进行正则表达式颜色替换以支持硬编码的颜色
    rendered_html = template.render(**render_data)
    
    # 将各种硬编码颜色替换为主色调
    if meta and 'primary_color' in meta:
        primary = meta['primary_color']
        # 常见硬编码颜色如 #5BA84A (爬取的绿色), #ff6b6b (橙色), #42a5f5 (蓝色)
        colors_to_replace = [r'#5ba84a', r'#5BA84A', r'rgb\(127,\s*210,\s*109\)', r'#ff6b6b', r'#f0932b', r'#42a5f5', r'#667eea']
        for color_pattern in colors_to_replace:
            rendered_html = re.sub(color_pattern, primary, rendered_html)
            
    return rendered_html


def assemble_article(blueprint: dict, template_map: dict) -> str:
    """
    根据蓝图 JSON 和模板库，逐一渲染每个组件并拼接为完整的文章 HTML。

    M2 升级：支持两种模式
    1. template_id 模式（M0/M1 兼容）：直接从 comp["template_id"] 读取
    2. resolved_template_id 模式（M2）：从检索结果中读取

    Args:
        blueprint: LLM 生成的蓝图字典（可能经过 resolve_templates 增强）
        template_map: {template_id: template_dict} 的模板字典

    Returns:
        完整的文章 HTML 字符串
    """
    components = blueprint.get("components", [])
    meta = blueprint.get("article_meta", {})

    print(f"\n[...] 正在渲染 {len(components)} 个组件...")
    print(f"      文章基调: {meta.get('tone', '未指定')}")
    print(f"      主色调: {meta.get('primary_color', '未指定')}")

    # 按 order 字段排序
    components_sorted = sorted(components, key=lambda c: c.get("order", 0))

    rendered_parts = []
    skipped_empty = 0
    for i, comp in enumerate(components_sorted):
        # M2: 优先使用 resolved_template_id，回退到 template_id
        template_id = comp.get("resolved_template_id") or comp.get("template_id", "")
        data = comp.get("data", {})

        if not template_id or template_id not in template_map:
            role = comp.get("role", "unknown")
            print(f"  [{i+1}/{len(components_sorted)}] ⚠ 跳过: 无匹配模板 "
                  f"(role={role}, template_id={template_id})")
            continue

        template_info = template_map[template_id]
        template_html = template_info["html_template"]

        # M2: 智能数据映射（处理变量名不一致的情况）
        mapped_data = map_data_to_template(data, template_info)

        try:
            rendered_html = render_component(template_html, mapped_data, meta)

            # Phase 4 修复：空内容检测 —— 如果渲染结果去除 HTML 标签后为空白，跳过该组件
            text_only = re.sub(r'<[^>]+>', '', rendered_html).strip()
            # 移除常见的装饰字符（如 ✦ — ▲ 等），只检查实质内容
            text_only = re.sub(r'[✦—▲●◆★☆♦♠♣♥♢✧✩✪✫✬✭✮✯✰\s\-\|·•]', '', text_only)
            # 对于 divider 类组件，允许无文字内容（它们本身就是装饰性的）
            is_divider = comp.get("role", "").lower() in ("divider", "separator", "spacer")
            is_image = comp.get("role", "").lower() in ("image", "photo", "cover", "banner")
            if not text_only and not is_divider and not is_image:
                skipped_empty += 1
                print(f"  [{i+1}/{len(components_sorted)}] ⚠ 跳过空内容组件: {template_id} "
                      f"(role={comp.get('role', '?')})")
                continue

            rendered_parts.append(rendered_html)
            method = comp.get("match_method", "direct")
            score = comp.get("match_score", "N/A")
            print(f"  [{i+1}/{len(components_sorted)}] ✓ 渲染完成: {template_id} "
                  f"({method}, score={score})")
        except Exception as e:
            print(f"  [{i+1}/{len(components_sorted)}] ✗ 渲染失败: {template_id} -> {e}")

    if skipped_empty > 0:
        print(f"  [!] 共跳过 {skipped_empty} 个空内容组件")

    # 拼接所有组件，用外层 section 包裹（秀米风格）
    # M4 升级：全局外层容器增加统一排版规范 (font-family, color, line-height, margin)
    article_html = (
        '<section style="max-width: 100%; font-family: -apple-system, BlinkMacSystemFont, '
        '\'Helvetica Neue\', \'PingFang SC\', \'Hiragino Sans GB\', \'Microsoft YaHei UI\', '
        '\'Microsoft YaHei\', Arial, sans-serif; font-size: 16px; letter-spacing: 0.544px; '
        'line-height: 27.2px; color: rgb(51, 51, 51); padding: 10px 0px; box-sizing: border-box;">\n'
        + "\n".join(rendered_parts)
        + "\n</section>"
    )

    return article_html


# ============================================================
# 第四步：保存最终 HTML
# ============================================================

def save_html(html_content: str, output_path: str = OUTPUT_PATH) -> str:
    """
    将最终 HTML 保存到文件。

    Args:
        html_content: 完整的文章 HTML
        output_path: 输出文件路径

    Returns:
        输出文件路径
    """
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"\n[✓] 最终 HTML 已保存到 {output_path}")
    print(f"    文件大小: {len(html_content)} 字节")
    return output_path


# ============================================================
# 第四步半 (v3 新增)：图片增强
# ============================================================

def enhance_images(article_html: str, user_text: str,
                    blueprint: dict = None) -> str:
    """
    Phase 7 升级：替换文章中的图片占位符为 Gemini 生成的真实图片或 CSS 渐变。
    
    策略（按优先级）：
    1. 从蓝图中提取 image 组件的描述信息
    2. 调用 Gemini 生成真实图片 → 嵌入为 base64 data URI
    3. 如果 Gemini 失败 → 使用高质量 CSS 渐变装饰替代
    4. 替换残留的 1x1 透明占位图（模板渲染遗留）
    
    两种注入模式：
    A. 已匹配模板的 image 组件 → 替换模板中的占位图 src 为 data URI
    B. 未匹配模板的 image 组件 → 生成独立 HTML 并注入到正确位置
    """
    theme = _detect_theme(user_text)
    placeholder = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
    
    # 收集所有生成的图片 data URI（按顺序），用于替换模板中的占位图
    generated_data_uris = []
    
    # === Phase 7: 为蓝图中的 image 组件生成真实图片 ===
    if blueprint:
        components = blueprint.get("components", [])
        image_components = [
            c for c in components
            if c.get("role", "").lower() in ("image", "photo", "cover", "banner")
        ]
        
        if image_components:
            log.info(f"发现 {len(image_components)} 个图片组件，开始生成...")
            
            for i, comp in enumerate(image_components):
                data = comp.get("data", {})
                img_title = data.get("title", data.get("caption", ""))
                img_desc = data.get("content", data.get("description", img_title))
                img_role = "hero" if i == 0 else "inline"
                hints = comp.get("style_hints", [])
                
                if any(h in str(hints) for h in ["封面", "banner", "全宽", "cover"]):
                    img_role = "hero"
                
                log.info(f"  [{i+1}/{len(image_components)}] 生成图片: {img_desc[:40]}...")
                
                # 调用 Gemini 生成图片
                result = get_image_for_component(
                    role=img_role,
                    title=img_title,
                    content=img_desc,
                    article_text=user_text,
                    prefer_css=False,
                )
                
                resolved_tid = comp.get("resolved_template_id", "")
                order = comp.get("order", 0)
                
                if result["type"] == "image" and result.get("data_uri"):
                    data_uri = result["data_uri"]
                    log.info(f"  ✓ 图片生成成功 (Gemini)")
                    
                    if resolved_tid:
                        # 模式 A：已匹配模板 → 收集 data URI，稍后替换占位图
                        generated_data_uris.append(data_uri)
                    else:
                        # 模式 B：未匹配模板 → 生成独立 HTML 并注入
                        caption = data.get("caption", img_title)
                        img_html = _build_image_html(data_uri, caption, img_role, is_real=True)
                        article_html = _inject_image_at_order(
                            article_html, img_html, order, components
                        )
                else:
                    # CSS 渐变降级
                    gradient = get_css_gradient(theme, i)
                    caption = data.get("caption", img_desc[:30] if img_desc else img_title)
                    log.info(f"  ⚠ 使用 CSS 渐变替代")
                    
                    if resolved_tid:
                        # 模式 A：已匹配模板 → 收集 None，稍后用渐变替换占位图
                        generated_data_uris.append(None)
                    else:
                        # 模式 B：未匹配模板 → 生成渐变 HTML 并注入
                        img_html = _build_gradient_html(
                            gradient, img_title, caption, img_role
                        )
                        article_html = _inject_image_at_order(
                            article_html, img_html, order, components
                        )
    
    # === 替换模板中的透明占位图 ===
    if placeholder in article_html:
        # 逐个替换占位图：优先使用 Gemini 生成的 data URI，否则用 CSS 渐变
        uri_iter = iter(generated_data_uris)
        gradient_idx = [0]  # 用列表以便在闭包中修改
        
        def _replace_placeholder_img(match):
            data_uri = next(uri_iter, None)
            if data_uri:
                # 有 Gemini 生成的真实图片 → 替换 src
                full_tag = match.group(0)
                # 替换 src 属性（兼容 data-src 和 src）
                new_tag = re.sub(
                    r'(data-)?src="[^"]*"',
                    f'src="{data_uri}"',
                    full_tag,
                    count=1
                )
                return new_tag
            else:
                # 无真实图片 → 用 CSS 渐变装饰替代
                gradient = get_css_gradient(theme, gradient_idx[0])
                gradient_idx[0] += 1
                return (
                    f'<section style="width: 100%; height: 140px; '
                    f'background: {gradient}; border-radius: 8px; '
                    f'display: flex; align-items: center; justify-content: center; '
                    f'margin: 10px 0; box-sizing: border-box;">'
                    f'<span style="color: rgba(255,255,255,0.5); font-size: 12px;">✦</span>'
                    f'</section>'
                )
        
        pattern = re.compile(
            r'<img[^>]*(?:data-)?src="' + re.escape(placeholder) + r'"[^>]*/?>',
            re.IGNORECASE
        )
        article_html = pattern.sub(_replace_placeholder_img, article_html)
        log.info(f"已替换占位图（{len(generated_data_uris)} 个 Gemini + CSS 渐变降级）")
    
    return article_html


def _build_image_html(data_uri: str, caption: str, role: str,
                      is_real: bool = True) -> str:
    """构建图片展示 HTML（真实图片版本）。"""
    if role == "hero":
        return (
            f'<section style="margin: 15px 0; text-align: center; box-sizing: border-box;">'
            f'<section style="border-radius: 12px; overflow: hidden; '
            f'box-shadow: 0 4px 20px rgba(0,0,0,0.12); box-sizing: border-box;">'
            f'<img src="{data_uri}" style="width: 100%; max-width: 100%; '
            f'display: block; box-sizing: border-box;" />'
            f'</section>'
            f'<section style="text-align: center; margin-top: 8px; box-sizing: border-box;">'
            f'<span style="font-size: 12px; color: #999; letter-spacing: 1px;">▲ {caption}</span>'
            f'</section>'
            f'</section>'
        )
    else:
        return (
            f'<section style="margin: 15px 16px; box-sizing: border-box;">'
            f'<section style="background: #ffffff; border-radius: 10px; '
            f'overflow: hidden; box-shadow: 0 2px 12px rgba(0,0,0,0.08); '
            f'box-sizing: border-box;">'
            f'<img src="{data_uri}" style="width: 100%; max-width: 100%; '
            f'display: block; box-sizing: border-box;" />'
            f'<section style="padding: 10px 16px; box-sizing: border-box;">'
            f'<p style="margin: 0; font-size: 12px; color: #999; '
            f'text-align: center; letter-spacing: 1px; box-sizing: border-box;">'
            f'▲ {caption}</p>'
            f'</section></section></section>'
        )


def _build_gradient_html(gradient: str, title: str, caption: str,
                         role: str) -> str:
    """构建 CSS 渐变装饰 HTML（降级版本）。"""
    if role == "hero":
        return (
            f'<section style="margin: 10px 0; box-sizing: border-box;">'
            f'<section style="width: 100%; padding: 50px 30px; '
            f'background: {gradient}; border-radius: 12px; '
            f'text-align: center; box-shadow: 0 4px 15px rgba(0,0,0,0.1); '
            f'box-sizing: border-box;">'
            f'<p style="font-size: 22px; font-weight: bold; color: #ffffff; '
            f'text-shadow: 0 2px 8px rgba(0,0,0,0.3); line-height: 1.6; '
            f'letter-spacing: 2px; margin: 0; box-sizing: border-box;">'
            f'{title}</p>'
            f'<p style="font-size: 13px; color: rgba(255,255,255,0.7); '
            f'margin: 10px 0 0; letter-spacing: 1px; box-sizing: border-box;">'
            f'✦ {caption} ✦</p>'
            f'</section></section>'
        )
    else:
        return (
            f'<section style="margin: 12px 16px; box-sizing: border-box;">'
            f'<section style="width: 100%; height: 160px; '
            f'background: {gradient}; border-radius: 10px; '
            f'display: flex; align-items: center; justify-content: center; '
            f'box-shadow: 0 2px 10px rgba(0,0,0,0.08); '
            f'box-sizing: border-box;">'
            f'<p style="color: rgba(255,255,255,0.8); font-size: 13px; '
            f'letter-spacing: 1px; margin: 0; box-sizing: border-box;">'
            f'✦ {caption} ✦</p>'
            f'</section>'
            f'<p style="text-align: center; font-size: 11px; color: #bbb; '
            f'margin: 6px 0 0; box-sizing: border-box;">▲ {caption}</p>'
            f'</section>'
        )


def _inject_image_at_order(article_html: str, img_html: str,
                           target_order: int, components: list) -> str:
    """
    将图片 HTML 注入到文章中指定 order 位置之后。
    Phase 8 升级：使用 BeautifulSoup 进行 DOM 操作，代替脆弱的字符串操作。
    """
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(article_html, 'html.parser')
        
        # 找到最外层的包裹容器
        wrapper = soup.find('section')
        if not wrapper:
            return article_html # 退回原样
            
        # 计算在所有顶层子节点中的位置
        # 注意：这里需要跳过非元素节点（如换行文本）
        children = [child for child in wrapper.children if child.name == 'section']
        
        # 找到 target_order 之前最近的非 image 组件的 order
        prev_orders = [
            c.get("order", 0) for c in components
            if c.get("order", 0) < target_order
            and c.get("role", "").lower() not in ("image", "photo", "cover", "banner")
        ]
        
        img_soup = BeautifulSoup(img_html, 'html.parser')
        img_node = img_soup.section
        
        if not img_node:
            return article_html
            
        if not prev_orders:
            # 插入到最前面
            wrapper.insert(0, img_node)
        else:
            section_index = max(prev_orders)
            if section_index - 1 < len(children):
                target_child = children[section_index - 1]
                target_child.insert_after(img_node)
            else:
                wrapper.append(img_node)
                
        # 由于 BeautifulSoup 会重新格式化 HTML，我们只需要返回转换后的字符串即可
        return str(soup)
    except Exception as e:
        log.warning(f"DOM 注入图片失败: {e}，回退到末尾追加")
        # 兜底：追加到末尾（</section> 之前）
        close_pos = article_html.rfind("</section>")
        if close_pos != -1:
            return article_html[:close_pos] + img_html + "\n" + article_html[close_pos:]
        return article_html + "\n" + img_html
    last_close = article_html.rfind("</section>")
    if last_close > 0:
        return article_html[:last_close] + img_html + "\n" + article_html[last_close:]
    
    return article_html + "\n" + img_html


# 向后兼容别名
_enhance_images = enhance_images


# ============================================================
# 完整流水线 v3：多模型 + 图片生成 + 语义蓝图 → 模板检索 → Jinja2 渲染
# ============================================================

def generate_article(user_text: str, output_path: str = OUTPUT_PATH,
                     mode: str = "semantic",
                     enable_images: bool = True,
                     image_inventory: str = "") -> str:
    """
    XiumiFlow AI v3 的完整生成流水线。

    v3 升级：多模型 LLM + 图片生成 + CSS 渐变降级
    Phase 4 升级：支持图片素材清单，让 LLM 感知用户提供的图片

    流水线：
    1. 原始文本 → LLM → 语义蓝图 JSON (role + style_hints)
    2. 语义蓝图 → 模板检索引擎 → 匹配最佳模板
    3. 模板 + 数据 → Jinja2 渲染 → 输出 HTML
    4. (v3) 图片占位符 → 真实图片/CSS 渐变

    Args:
        user_text: 用户提供的原始文本
        output_path: 输出 HTML 文件路径
        mode: "semantic"（M2 推荐）或 "legacy"（M0/M1 兼容）
        enable_images: 是否启用图片生成
        image_inventory: 图片素材清单文本（Phase 4）

    Returns:
        生成的 HTML 内容字符串
    """
    print("=" * 60)
    print("  XiumiFlow AI v3.0 - 多模型文章生成引擎")
    print(f"  模式: {'语义检索' if mode == 'semantic' else '直接指定'}")
    print(f"  图片: {'启用' if enable_images else '禁用'}")
    print("=" * 60)

    # Step 1: 加载模板库
    template_map = load_templates()

    # Step 2: 调用 LLM 生成蓝图（Phase 7: 启用图片规划）
    blueprint = call_llm_for_blueprint(user_text, mode=mode,
                                        image_inventory=image_inventory,
                                        generate_images=enable_images)

    # Step 2.5 (M2 新增): 智能模板检索
    if mode == "semantic":
        blueprint = resolve_templates(blueprint)

    # Step 3: 渲染 HTML
    article_html = assemble_article(blueprint, template_map)

    # Step 3.5 (Phase 7 升级): 图片增强 — 调用 Gemini 生成真实图片
    if enable_images:
        article_html = enhance_images(article_html, user_text, blueprint)

    # Step 4: 保存文件
    save_html(article_html, output_path)

    # Step 4.5 (Phase 6 新增): 质量评估
    quality_report = evaluate_article(article_html, blueprint)

    # 保存增强后的蓝图（含检索结果 + 质量评估）
    blueprint["_quality_report"] = {
        "total_score": quality_report["total_score"],
        "grade": quality_report["grade"],
        "summary": quality_report["summary"],
    }
    with open(BLUEPRINT_PATH, "w", encoding="utf-8") as f:
        json.dump(blueprint, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("  ✅ 文章生成完成！")
    print(f"  📄 输出文件: {output_path}")
    print(f"  📋 蓝图文件: {BLUEPRINT_PATH}")
    print(f"  🖼️  图片模式: {'Gemini 文生图 + CSS 渐变降级' if enable_images else '禁用'}")
    print(f"  📊 质量评分: {quality_report['total_score']}/100 ({quality_report['grade']})")
    print(f"  {quality_report['summary']}")
    if quality_report['suggestions']:
        print(f"  💡 改进建议:")
        for s in quality_report['suggestions'][:3]:
            print(f"     • {s}")
    print(f"  💡 您可以将 HTML 内容复制到秀米编辑器中使用")
    print("=" * 60)

    return article_html


# ============================================================
# 离线模式：使用已有蓝图 JSON 直接渲染（不调用 LLM）
# ============================================================

def render_from_blueprint(blueprint_path: str = BLUEPRINT_PATH,
                          output_path: str = OUTPUT_PATH,
                          mode: str = "semantic") -> str:
    """
    从已有的蓝图 JSON 文件直接渲染 HTML，不调用 LLM。
    适用于调试或重新渲染场景。

    M2 升级：如果蓝图包含 role + style_hints，会先执行模板检索。

    Args:
        blueprint_path: 蓝图 JSON 文件路径
        output_path: 输出 HTML 文件路径
        mode: "semantic" 或 "legacy"

    Returns:
        生成的 HTML 内容字符串
    """
    print("[...] 离线模式：从蓝图 JSON 直接渲染")

    template_map = load_templates()

    with open(blueprint_path, "r", encoding="utf-8") as f:
        blueprint = json.load(f)

    # M2: 如果蓝图中有 role 字段，执行模板检索
    if mode == "semantic":
        has_roles = any(
            "role" in comp
            for comp in blueprint.get("components", [])
        )
        if has_roles:
            blueprint = resolve_templates(blueprint)

    article_html = assemble_article(blueprint, template_map)
    save_html(article_html, output_path)

    return article_html


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    # 解析命令行参数
    mode = "semantic"  # 默认使用 M2 语义模式
    input_file = None

    args = sys.argv[1:]
    for arg in args:
        if arg == "--legacy":
            mode = "legacy"
        elif arg == "--semantic":
            mode = "semantic"
        elif arg == "--offline":
            # 离线模式：从已有蓝图渲染
            print("[...] 离线渲染模式")
            render_from_blueprint(mode=mode)
            sys.exit(0)
        elif not arg.startswith("--"):
            input_file = arg

    if input_file:
        # 从命令行参数读取输入文件
        with open(input_file, "r", encoding="utf-8") as f:
            user_text = f.read()
    else:
        # 使用内置示例文本
        user_text = """
人工智能正在深刻改变我们的生活方式

在过去的几年里，人工智能技术取得了飞速发展。从智能语音助手到自动驾驶汽车，
从医疗影像诊断到金融风控系统，AI 已经渗透到了社会的方方面面。

根据最新的行业报告，2024 年全球 AI 市场规模已突破 5000 亿美元，
预计到 2030 年将达到 1.5 万亿美元。这一增长主要由以下几个领域驱动：

第一，生成式 AI 的爆发。以 ChatGPT 为代表的大语言模型让普通用户也能
体验到 AI 的强大能力，极大地降低了 AI 技术的使用门槛。

第二，AI 在企业数字化转型中的应用。越来越多的企业开始将 AI 技术融入
到业务流程中，实现降本增效。

第三，AI 芯片和算力基础设施的快速发展。GPU、TPU 等专用芯片的性能不断提升，
为 AI 大模型的训练和推理提供了强大的算力支撑。

面对 AI 浪潮，我们每个人都应该积极拥抱变化，学习和掌握 AI 工具，
让技术为我们的工作和生活赋能。
"""

    generate_article(user_text, mode=mode)
