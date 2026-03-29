# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 清洗机 (The Cleanser)
======================================

阶段 2：将 raw_widgets/ 中的 Raw HTML 挂件通过 LLM 清洗，转换为
参数化的 Jinja2 模板，并提取语义标签，最终入库到 xiumi_templates.json。

工作流程：
1. 批量读取 raw_widgets/ 中的 HTML 文件
2. 逐个发送给 LLM，要求识别语义类型 + 参数化 + 清理冗余
3. 使用 Pydantic 校验 LLM 输出的 JSON 结构
4. 用 Jinja2 试渲染，确保模板语法正确
5. 基于 HTML 结构相似度去重
6. 合并入库到 xiumi_templates.json

产出物：更新后的 xiumi_templates.json（包含真实的秀米组件模板）
"""

import difflib
import glob
import json
import os
import re
import sys
import time
from typing import Optional

from jinja2 import Environment, BaseLoader, TemplateSyntaxError, UndefinedError

# 导入集中配置
from xiumiflow.config.config import (
    TEMPLATES_PATH, RAW_WIDGETS_DIR, LOGS_DIR,
    DEDUP_THRESHOLD, MAX_LLM_RETRIES, VALID_COMPONENT_TYPES,
)
from xiumiflow.config.llm_client import get_llm_client
from xiumiflow.config.logger import get_logger

log = get_logger("cleanser")

# ============================================================
# 可选依赖：Pydantic（校验 LLM 输出）
# ============================================================

try:
    from pydantic import BaseModel, Field, field_validator, ValidationError
    HAS_PYDANTIC = True
except ImportError:
    HAS_PYDANTIC = False
    log.warning("Pydantic 未安装，将使用基础 JSON 校验（建议 pip install pydantic）")


# ============================================================
# 配置常量
# ============================================================

CLEANSER_LOG_PATH = os.path.join(LOGS_DIR, "cleanser_log.json")

# LLM 重试次数
MAX_RETRIES = MAX_LLM_RETRIES


# ============================================================
# Pydantic 数据模型（LLM 输出校验）
# ============================================================

if HAS_PYDANTIC:
    class CleanedComponent(BaseModel):
        """LLM 清洗后的组件数据模型"""
        type: str = Field(..., description="组件语义类型")
        template: str = Field(..., description="参数化的 Jinja2 HTML 模板")
        params: list[str] = Field(..., description="模板中的 Jinja2 变量列表")
        description: str = Field(..., description="组件的自然语言描述")
        tags: list[str] = Field(default_factory=list, description="风格标签")

        @field_validator("type")
        @classmethod
        def validate_type(cls, v):
            if v not in VALID_COMPONENT_TYPES:
                # 尝试模糊匹配
                for valid_type in VALID_COMPONENT_TYPES:
                    if v.replace("-", "_").replace(" ", "_").lower() == valid_type:
                        return valid_type
                # 如果实在匹配不上，归类为 other
                return "other"
            return v

        @field_validator("template")
        @classmethod
        def validate_template(cls, v):
            if not v or len(v) < 20:
                raise ValueError("模板内容过短")
            if "<script" in v.lower():
                raise ValueError("模板中包含禁止的 <script> 标签")
            return v

        @field_validator("params")
        @classmethod
        def validate_params(cls, v):
            if not v:
                raise ValueError("参数列表不能为空")
            return v


# ============================================================
# LLM Prompt
# ============================================================

CLEANSER_SYSTEM_PROMPT = """你是一个微信公众号排版组件清洗专家。你的任务是将从秀米/135编辑器提取的 Raw HTML 挂件片段清洗为可复用的 Jinja2 模板。

## 任务步骤

### 1. 识别语义类型
从以下列表中选择最匹配的类型：
- title_card: 标题卡片（带装饰边框/背景的标题）
- subtitle: 副标题/小标题
- quote_box: 引用框（带左侧竖线或背景色的引用文本）
- image_text_left: 图文混排-图左文右
- image_text_right: 图文混排-图右文左
- image_single: 单图展示（带装饰边框/说明）
- image_gallery: 多图画廊
- divider: 分割线（装饰性横线）
- highlight_text: 高亮文本（带背景色/边框的强调段落）
- list_item: 列表项（带序号/图标的列表）
- numbered_section: 带编号的段落/章节
- button: 按钮（带链接的装饰性按钮）
- card: 卡片容器（通用带装饰的内容块）
- banner: 横幅/大图banner
- icon_text: 图标+文字组合
- callout: 提示/注意框
- paragraph_decorated: 带装饰的正文段落
- timeline_item: 时间线项目
- footer: 文末装饰
- other: 其他

### 2. 参数化替换
将硬编码内容替换为 Jinja2 变量：
- 主要文本内容 → {{ title }} / {{ text }} / {{ content }}
- 次要文本 → {{ subtitle }} / {{ description }} / {{ caption }}
- 图片 URL → {{ image_url }}
- 链接 URL → {{ link_url }}
- 编号/序号 → {{ number }}
- **保留所有 inline CSS 样式**（这是核心！）
- 颜色值保持硬编码（除非颜色是该组件的核心设计变量）

### 3. 清理规则
- ✅ 保留所有 style="..." 属性（这是核心）
- ✅ 保留 <section> 嵌套结构（秀米特色）
- ✅ 保留 box-sizing: border-box
- ✅ 保留 display: flex 等布局属性
- ✅ 保留 transform, box-shadow, border-radius 等视觉效果
- ❌ 删除所有 class 属性
- ❌ 删除所有 id 属性
- ❌ 删除所有 data-* 属性（除 data-src）
- ❌ 删除 HTML 注释 <!-- -->
- ❌ 删除空的 <span>/<p> 标签
- ❌ 删除 <script> 和 <link> 标签

### 4. 风格标签规范 (Phase 6 升级)
tags 字段必须包含以下维度的标签（至少 4 个标签）：
- **颜色标签**: 绿色/蓝色/红色/橙色/紫色/粉色/黑色/白色/暖色/冷色/多彩
- **效果标签**: 渐变/阴影/圆角/边框/透明/模糊/发光
- **布局标签**: 居中/左对齐/右对齐/两栏/三栏/全宽/卡片/弹性布局
- **风格标签**: 简约/现代/复古/可爱/商务/科技/文艺/清新/高级/活泼
- **装饰标签**: 图标/emoji/线条/圆点/箭头/星号/花纹/几何
- **用途标签**: 标题/正文/引言/总结/提示/编号/分隔/署名/封面

### 5. 输出格式
严格输出以下 JSON 格式，不要有任何其他文字：
```json
{
  "type": "组件类型",
  "template": "清洗后的 Jinja2 HTML 模板（单行字符串，换行用 \\n）",
  "params": ["变量名1", "变量名2"],
  "description": "组件的简短中文描述（包含颜色、布局、效果等关键信息）",
  "tags": ["颜色标签", "效果标签", "布局标签", "风格标签", "装饰标签", "用途标签"]
}
```

## 重要约束
- 模板必须是合法的 HTML + Jinja2 语法
- 所有样式必须是 inline CSS（style 属性）
- 只使用白名单标签：section, p, span, img, a, strong, em, br
- 颜色用 HEX 格式，字号用 px
- 不要生成任何 <style> 标签或 <script> 标签
- description 要详细描述组件的视觉特征（颜色、形状、布局、效果）
- tags 至少包含 4 个标签，覆盖颜色+效果+风格+用途四个维度"""


# ============================================================
# LLM 调用
# ============================================================

def call_llm_for_cleaning(raw_html: str) -> Optional[dict]:
    """
    调用 LLM 清洗一个 Raw HTML 挂件。

    Args:
        raw_html: 原始 HTML 挂件字符串

    Returns:
        清洗后的组件字典，失败返回 None
    """
    llm = get_llm_client()
    user_message = f"请清洗以下 Raw HTML 挂件，输出 JSON：\n\n```html\n{raw_html}\n```"

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            log.info(f"    LLM 调用中 (尝试 {attempt}/{MAX_RETRIES})...")
            result = llm.chat(
                role="template_cleaning",
                messages=[
                    {"role": "system", "content": CLEANSER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                temperature=0.3,
                max_tokens=4096,
            )
            raw_content = result["content"].strip()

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

            # 解析 JSON
            return json.loads(raw_content)

        except json.JSONDecodeError as e:
            log.warning(f"    JSON 解析失败 (尝试 {attempt}): {e}")
            if attempt < MAX_RETRIES:
                time.sleep(1)
        except Exception as e:
            log.error(f"    LLM 调用失败 (尝试 {attempt}): {e}")
            if attempt < MAX_RETRIES:
                time.sleep(2)

    return None


# ============================================================
# 校验 LLM 输出
# ============================================================

def validate_component(data: dict) -> Optional[dict]:
    """
    校验 LLM 返回的组件数据。
    如果安装了 Pydantic，使用严格校验；否则使用基础校验。

    Args:
        data: LLM 返回的组件字典

    Returns:
        校验通过的组件字典，失败返回 None
    """
    if HAS_PYDANTIC:
        try:
            component = CleanedComponent(**data)
            return component.model_dump()
        except ValidationError as e:
            print(f"    [⚠] Pydantic 校验失败: {e}")
            return None
    else:
        # 基础校验
        required_fields = ["type", "template", "params", "description"]
        for field in required_fields:
            if field not in data:
                print(f"    [⚠] 缺少必需字段: {field}")
                return None

        if not data["template"] or len(data["template"]) < 20:
            print(f"    [⚠] 模板内容过短")
            return None

        if not data["params"]:
            print(f"    [⚠] 参数列表为空")
            return None

        if data["type"] not in VALID_COMPONENT_TYPES:
            data["type"] = "other"

        if "tags" not in data:
            data["tags"] = []

        return data


def validate_template_rendering(template_str: str, params: list[str]) -> bool:
    """
    尝试用 Jinja2 渲染模板，验证语法正确性。

    Args:
        template_str: Jinja2 模板字符串
        params: 模板参数列表

    Returns:
        True 如果渲染成功
    """
    try:
        env = Environment(loader=BaseLoader(), autoescape=False)
        template = env.from_string(template_str)

        # 用占位数据试渲染
        test_data = {}
        for param in params:
            if "url" in param.lower() or "image" in param.lower():
                test_data[param] = "https://example.com/test.jpg"
            elif "color" in param.lower():
                test_data[param] = "#333333"
            elif "size" in param.lower() or "number" in param.lower():
                test_data[param] = "16"
            else:
                test_data[param] = "测试内容"

        rendered = template.render(**test_data)

        # 检查渲染结果不为空
        if not rendered or len(rendered) < 10:
            print(f"    [⚠] 渲染结果过短")
            return False

        return True

    except TemplateSyntaxError as e:
        print(f"    [⚠] Jinja2 语法错误: {e}")
        return False
    except UndefinedError as e:
        print(f"    [⚠] Jinja2 未定义变量: {e}")
        return False
    except Exception as e:
        print(f"    [⚠] 渲染异常: {e}")
        return False


# ============================================================
# 去重
# ============================================================

def compute_html_similarity(html1: str, html2: str) -> float:
    """
    计算两段 HTML 模板的结构相似度。
    基于去除变量和空白后的 diff 比率。

    Args:
        html1: 第一个 HTML 模板
        html2: 第二个 HTML 模板

    Returns:
        相似度 (0.0 - 1.0)
    """
    # 将 Jinja2 变量统一替换为占位符
    def normalize(html: str) -> str:
        # 替换 Jinja2 变量
        html = re.sub(r'\{\{.*?\}\}', '{{VAR}}', html)
        # 移除多余空白
        html = re.sub(r'\s+', ' ', html)
        # 移除引号内的具体值（保留结构）
        html = html.strip()
        return html

    norm1 = normalize(html1)
    norm2 = normalize(html2)

    # 使用 SequenceMatcher 计算相似度
    return difflib.SequenceMatcher(None, norm1, norm2).ratio()


def deduplicate_components(components: list[dict],
                           threshold: float = DEDUP_THRESHOLD) -> list[dict]:
    """
    基于 HTML 模板结构相似度去重。

    Args:
        components: 组件列表
        threshold: 相似度阈值，超过此值视为重复

    Returns:
        去重后的组件列表
    """
    if not components:
        return []

    unique = [components[0]]

    for comp in components[1:]:
        is_dup = False
        for existing in unique:
            similarity = compute_html_similarity(
                comp["template"], existing["template"]
            )
            if similarity > threshold:
                is_dup = True
                print(f"    [去重] 跳过相似组件 (相似度 {similarity:.2f}): "
                      f"{comp.get('description', '')[:30]}...")
                break

        if not is_dup:
            unique.append(comp)

    print(f"  [✓] 去重: {len(components)} → {len(unique)} 个独特组件")
    return unique


# ============================================================
# 入库
# ============================================================

def generate_component_id(comp_type: str, existing_ids: set) -> str:
    """
    为组件生成唯一的 template_id。
    格式：{type}_{三位序号}

    Args:
        comp_type: 组件类型
        existing_ids: 已存在的 ID 集合

    Returns:
        唯一的 template_id
    """
    counter = 1
    while True:
        candidate = f"{comp_type}_{counter:03d}"
        if candidate not in existing_ids:
            return candidate
        counter += 1


def save_to_template_library(components: list[dict],
                             templates_path: str = TEMPLATES_PATH,
                             keep_existing: bool = True) -> int:
    """
    将清洗后的组件保存到 xiumi_templates.json。

    Args:
        components: 清洗后的组件列表
        templates_path: 模板库文件路径
        keep_existing: 是否保留已有的模板（True=追加，False=覆盖）

    Returns:
        新增的模板数量
    """
    # 加载已有模板
    existing_templates = []
    if keep_existing and os.path.exists(templates_path):
        try:
            with open(templates_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            existing_templates = data.get("templates", [])
        except (json.JSONDecodeError, IOError):
            existing_templates = []

    # 收集已有 ID
    existing_ids = {t["template_id"] for t in existing_templates}

    # 转换组件格式并追加
    new_count = 0
    for comp in components:
        template_id = generate_component_id(comp["type"], existing_ids)
        existing_ids.add(template_id)

        # 构建模板库格式的条目
        # 从 params 生成 variables 描述字典
        variables = {}
        for param in comp["params"]:
            if "title" in param.lower():
                variables[param] = "标题文字内容"
            elif "text" in param.lower() or "content" in param.lower():
                variables[param] = "文本内容"
            elif "image" in param.lower() or "url" in param.lower() and "image" in param.lower():
                variables[param] = "图片地址（微信 CDN 或占位符）"
            elif "link" in param.lower():
                variables[param] = "链接 URL"
            elif "color" in param.lower():
                variables[param] = "颜色值，HEX 格式"
            elif "number" in param.lower() or "index" in param.lower():
                variables[param] = "编号/序号"
            elif "caption" in param.lower():
                variables[param] = "说明文字/图注"
            elif "subtitle" in param.lower():
                variables[param] = "副标题文字"
            elif "description" in param.lower():
                variables[param] = "描述文字"
            else:
                variables[param] = f"{param} 参数"

        entry = {
            "template_id": template_id,
            "category": comp["type"].split("_")[0] if "_" in comp["type"] else comp["type"],
            "description": comp["description"],
            "tags": comp.get("tags", []),
            "variables": variables,
            "html_template": comp["template"],
        }

        existing_templates.append(entry)
        new_count += 1

    # 构建完整的模板库 JSON
    template_lib = {
        "version": "2.0.0",
        "description": "XiumiFlow AI 组件模板库 —— 秀米风格微信公众号排版模板",
        "author": "XiumiFlow AI",
        "notes": [
            "所有模板严格遵循微信公众号 HTML 规范：纯 Inline CSS，无 <style> 标签",
            "模板使用 Jinja2 变量语法 {{ variable }}，由 generator.py 渲染",
            "嵌套 <section> 结构还原秀米编辑器的组件化设计",
            "所有尺寸单位使用 px，颜色使用 HEX",
            "v2.0: 包含从真实公众号文章中提取并 LLM 清洗的组件模板"
        ],
        "templates": existing_templates,
    }

    # 保存
    with open(templates_path, "w", encoding="utf-8") as f:
        json.dump(template_lib, f, ensure_ascii=False, indent=2)

    print(f"[✓] 模板库已更新: {templates_path}")
    print(f"    新增 {new_count} 个模板，总计 {len(existing_templates)} 个")

    return new_count


# ============================================================
# 完整的清洗流水线
# ============================================================

def cleanse_all(widgets_dir: str = RAW_WIDGETS_DIR,
                templates_path: str = TEMPLATES_PATH,
                keep_existing: bool = True,
                max_widgets: int = None,
                skip_llm: bool = False) -> dict:
    """
    批量清洗 raw_widgets/ 中的所有 HTML 挂件。

    完整流程：
    1. 扫描 raw_widgets/ 中的 HTML 文件
    2. 逐个调用 LLM 清洗
    3. Pydantic 校验 + Jinja2 试渲染
    4. 去重
    5. 入库到 xiumi_templates.json

    Args:
        widgets_dir: 挂件目录
        templates_path: 模板库输出路径
        keep_existing: 是否保留已有模板
        max_widgets: 最大处理数量（None=全部）
        skip_llm: 跳过 LLM 调用（调试用，读取缓存）

    Returns:
        统计信息字典
    """
    print("=" * 60)
    print("  XiumiFlow AI - 清洗机 (The Cleanser)")
    print("=" * 60)

    # 扫描 HTML 文件
    pattern = os.path.join(widgets_dir, "*.html")
    html_files = sorted(glob.glob(pattern))

    if not html_files:
        print(f"[✗] 目录 {widgets_dir} 中没有 HTML 文件")
        return {"total": 0, "success": 0, "failed": 0}

    if max_widgets:
        html_files = html_files[:max_widgets]

    print(f"[✓] 找到 {len(html_files)} 个待清洗的挂件")

    stats = {
        "total": len(html_files),
        "success": 0,
        "failed": 0,
        "validation_failed": 0,
        "render_failed": 0,
        "after_dedup": 0,
        "new_templates": 0,
    }

    cleaned_components = []
    failed_log = []

    for i, filepath in enumerate(html_files, 1):
        filename = os.path.basename(filepath)
        print(f"\n[{i}/{len(html_files)}] 清洗: {filename}")

        # 读取 Raw HTML
        with open(filepath, "r", encoding="utf-8") as f:
            raw_html = f.read()

        if len(raw_html) < 30:
            print(f"  [⚠] HTML 内容过短，跳过")
            stats["failed"] += 1
            continue

        print(f"  [i] HTML 大小: {len(raw_html)} 字节")

        # 调用 LLM 清洗
        result = call_llm_for_cleaning(raw_html)
        if not result:
            print(f"  [✗] LLM 清洗失败")
            stats["failed"] += 1
            failed_log.append({"file": filename, "reason": "LLM调用失败"})
            continue

        # 校验输出
        validated = validate_component(result)
        if not validated:
            print(f"  [✗] 校验失败")
            stats["validation_failed"] += 1
            stats["failed"] += 1
            failed_log.append({"file": filename, "reason": "校验失败", "data": result})
            continue

        # Jinja2 试渲染
        if not validate_template_rendering(validated["template"], validated["params"]):
            print(f"  [✗] Jinja2 渲染失败")
            stats["render_failed"] += 1
            stats["failed"] += 1
            failed_log.append({"file": filename, "reason": "渲染失败", "data": validated})
            continue

        print(f"  [✓] 清洗成功: type={validated['type']}, params={validated['params']}")
        print(f"       描述: {validated['description'][:50]}...")
        cleaned_components.append(validated)
        stats["success"] += 1

        # 每处理 5 个休息一下（避免 API 限流）
        if i % 5 == 0 and i < len(html_files):
            print(f"  [zzz] 短暂休息 2 秒...")
            time.sleep(2)

    # 去重
    print(f"\n{'─' * 50}")
    print(f"  去重处理...")
    unique_components = deduplicate_components(cleaned_components, DEDUP_THRESHOLD)
    stats["after_dedup"] = len(unique_components)

    # 入库
    if unique_components:
        print(f"\n{'─' * 50}")
        print(f"  入库...")
        new_count = save_to_template_library(
            unique_components, templates_path, keep_existing
        )
        stats["new_templates"] = new_count

    # 保存清洗日志
    log_data = {
        "stats": stats,
        "failed": failed_log,
        "cleaned_types": [c["type"] for c in unique_components],
    }
    with open(CLEANSER_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log_data, f, ensure_ascii=False, indent=2)
    print(f"\n[✓] 清洗日志已保存到 {CLEANSER_LOG_PATH}")

    # 打印汇总
    print(f"\n{'=' * 60}")
    print(f"  ✅ 清洗完成！")
    print(f"  📊 统计:")
    print(f"     总挂件数: {stats['total']}")
    print(f"     清洗成功: {stats['success']}")
    print(f"     清洗失败: {stats['failed']}")
    print(f"       - 校验失败: {stats['validation_failed']}")
    print(f"       - 渲染失败: {stats['render_failed']}")
    print(f"     去重后: {stats['after_dedup']} 个独特组件")
    print(f"     新入库: {stats['new_templates']} 个模板")
    print(f"  📁 模板库: {templates_path}")
    print(f"{'=' * 60}")

    return stats


# ============================================================
# 单文件清洗（调试用）
# ============================================================

def cleanse_single(filepath: str) -> Optional[dict]:
    """
    清洗单个 HTML 挂件文件（调试用）。

    Args:
        filepath: HTML 文件路径

    Returns:
        清洗后的组件字典，失败返回 None
    """
    if not os.path.exists(filepath):
        print(f"[✗] 文件不存在: {filepath}")
        return None

    print(f"[...] 清洗文件: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        raw_html = f.read()

    print(f"  [i] HTML 大小: {len(raw_html)} 字节")

    # 调用 LLM 清洗
    result = call_llm_for_cleaning(raw_html)
    if not result:
        print(f"  [✗] LLM 清洗失败")
        return None

    # 校验
    validated = validate_component(result)
    if not validated:
        print(f"  [✗] 校验失败")
        return None

    # 试渲染
    if not validate_template_rendering(validated["template"], validated["params"]):
        print(f"  [✗] Jinja2 渲染失败")
        return None

    print(f"  [✓] 清洗成功!")
    print(f"       类型: {validated['type']}")
    print(f"       参数: {validated['params']}")
    print(f"       描述: {validated['description']}")
    print(f"       标签: {validated.get('tags', [])}")
    print(f"\n  模板预览:")
    # 打印模板前 200 字符
    template_preview = validated["template"][:200]
    print(f"  {template_preview}...")

    return validated


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="XiumiFlow AI Cleanser - LLM 清洗 Raw HTML 挂件并入库"
    )
    parser.add_argument(
        "--mode", choices=["all", "single"], default="all",
        help="运行模式: all=批量清洗所有挂件, single=清洗单个文件"
    )
    parser.add_argument(
        "--file", type=str, default=None,
        help="单文件模式：指定 HTML 文件路径"
    )
    parser.add_argument(
        "--widgets-dir", default=RAW_WIDGETS_DIR,
        help="挂件目录路径 (默认: raw_widgets/)"
    )
    parser.add_argument(
        "--output", default=TEMPLATES_PATH,
        help="模板库输出路径 (默认: xiumi_templates.json)"
    )
    parser.add_argument(
        "--no-keep", action="store_true",
        help="不保留已有模板（覆盖模式）"
    )
    parser.add_argument(
        "--max", type=int, default=None,
        help="最大处理挂件数量"
    )
    parser.add_argument(
        "--dedup-threshold", type=float, default=DEDUP_THRESHOLD,
        help=f"去重相似度阈值 (默认: {DEDUP_THRESHOLD})"
    )

    args = parser.parse_args()

    if args.mode == "single":
        if not args.file:
            print("[✗] 单文件模式需要指定 --file 参数")
            sys.exit(1)
        result = cleanse_single(args.file)
        if result:
            print(f"\n[✓] 清洗结果 JSON:")
            print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        # 更新全局去重阈值
        DEDUP_THRESHOLD = args.dedup_threshold
        cleanse_all(
            widgets_dir=args.widgets_dir,
            templates_path=args.output,
            keep_existing=not args.no_keep,
            max_widgets=args.max,
        )
