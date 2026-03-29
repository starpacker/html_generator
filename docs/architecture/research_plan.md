# XiumiFlow AI — 技术方案书 (Research Plan v2.0)

> **版本**: v2.0 — 基于 MVP 实践经验全面修订  
> **最后更新**: 2026-03-26  
> **定位**: 本文档是项目的**唯一权威技术蓝图**，所有开发工作以此为准。  
> **与 `progress.md` 的关系**: 本文档定义"做什么、怎么做"，`progress.md` 记录"做到哪了"。

---

## 〇、项目目标（一句话）

**输入一段粗糙文案，自动输出一篇可直接粘贴到微信公众号后台的精美排版 HTML；并通过用户反馈不断进化排版质量。**

---

## 一、整体架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                    XiumiFlow AI 全局流水线                     │
│                                                             │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌─────────┐ │
│  │ Stage 1  │──▶│ Stage 2  │──▶│ Stage 3  │──▶│ Stage 4 │ │
│  │ Harvester│   │ Cleanser │   │ Designer │   │ Evolver │ │
│  │ 组件扒取  │   │ 清洗入库  │   │ 智能组装  │   │ 反馈进化 │ │
│  └──────────┘   └──────────┘   └──────────┘   └────┬────┘ │
│       │               │              ▲               │      │
│       ▼               ▼              │               │      │
│  urls.txt ──▶  components_db  ──▶  generator.py  ◀──┘      │
│  (目标池)      (向量化组件库)     (蓝图+渲染)    rules.json  │
└─────────────────────────────────────────────────────────────┘
```

**核心约束（贯穿所有阶段）**：

| # | 约束 | 原因 |
|---|------|------|
| C1 | **LLM 只输出 JSON，绝不直接生成 HTML** | HTML 模板由 Jinja2 渲染，确保输出 100% 可控、可复现 |
| C2 | **所有样式必须是纯 Inline CSS** | 微信公众号会剥离 `<style>` 标签和外部样式表 |
| C3 | **只使用白名单标签** | 微信仅保留 `section/p/span/img/a/strong/em/br` 等安全标签 |
| C4 | **图片必须使用微信 CDN 域名** | 非 `mmbiz.qpic.cn` 的图片会被过滤 |
| C5 | **禁止 JS 和 `position: fixed`** | 微信会剥离所有脚本和固定定位 |
| C6 | **颜色用 HEX，字号用 px** | 秀米风格惯例，兼容性最佳 |

---

## 二、阶段 0 — 深度研究（已完成 ✅）

> 本阶段已在 MVP 期间完成，结论固化于此，后续阶段直接引用。

### 2.1 研究目标

搞清楚三个核心问题：
1. 微信公众号后台对 HTML 有哪些限制？（白名单标签、CSS 过滤规则）
2. 秀米等编辑器生成的 HTML 有什么结构特征？（DOM 嵌套模式、样式惯例）
3. 如何从已发布的公众号文章中提取组件 HTML？（DOM 入口点、切分策略）

### 2.2 核心结论

**微信公众号 HTML 限制**（已验证）：

| # | 限制 | 详情 |
|---|------|------|
| 1 | 纯 Inline CSS | 微信剥离所有 `<style>` 标签和外部样式表，只保留元素上的 `style="..."` |
| 2 | 标签白名单 | 仅保留 `section`, `p`, `span`, `img`, `a`, `strong`, `em`, `br` 等安全标签 |
| 3 | class/id 无效 | `class` 属性可保留但不引用任何样式（无对应 `<style>` 规则） |
| 4 | 图片必须微信 CDN | 所有 `<img>` 的 `src` 必须是 `mmbiz.qpic.cn` 域名，否则不显示 |
| 5 | 禁止 JS | 所有 `<script>` 标签会被剥离 |
| 6 | 禁止 fixed 定位 | `position: fixed` 会被过滤 |

**秀米 HTML 风格特征**（已验证）：
- 大量嵌套 `<section>` 标签（通常 3–5 层），这是秀米组件的核心骨架
- 全局 `box-sizing: border-box`
- `line-height` 精确控制（1.75 / 2.0）
- `letter-spacing` 字间距调控（0.5px–2px）
- 图片 `max-width: 100%` 防溢出
- 颜色一律 HEX，字号一律 px

**DOM 提取入口**（已验证）：
- 微信文章主体内容位于 `<div id="js_content">` 内
- 每个顶层 `<section>` 通常对应一个独立挂件或段落

---

## 三、阶段 1 — The Harvester（收割机）：组件扒取

> **状态**: 待开发 🔲  
> **前置条件**: 无  
> **产出物**: `raw_widgets/` 文件夹（每个文件是一个独立的 Raw HTML 挂件片段）

### 3.1 目标

从已发布的高质量微信公众号文章中，自动提取秀米/135 等编辑器生成的装饰性 HTML 组件（挂件），存为独立的 Raw HTML 文件，作为下一阶段 LLM 清洗的输入。

### 3.2 输入

`urls.txt` —— 一个纯文本文件，每行一个微信公众号文章 URL。由用户平时手动收集（看到好看的排版就把 URL 丢进去）。

**初期策略**：不要追求自动发现，先手动收集 **20 篇**高质量文章（苹果官方、各大厂宣发、设计类公号），跑通全链路后再考虑自动化发现。

### 3.3 实现步骤

#### Step 1：下载网页 HTML

```python
# 伪代码
for url in urls:
    html = requests.get(url, headers=WECHAT_UA_HEADERS).text
    save(html, f"raw_pages/{hash(url)}.html")
```

- 使用 `requests` 库下载，设置微信内置浏览器 UA 头
- 若遇到反爬（需要 JavaScript 渲染的页面），降级为 `Playwright` 无头浏览器
- 下载的完整 HTML 存入 `raw_pages/` 文件夹

#### Step 2：DOM 切分 — 提取独立挂件

```python
soup = BeautifulSoup(html, "lxml")
content_div = soup.find("div", id="js_content")
top_sections = content_div.find_all("section", recursive=False)
```

**切分规则**（核心逻辑，必须严格实现）：

| # | 规则 | 说明 |
|---|------|------|
| 1 | 入口点 | 提取 `<div id="js_content">` 下所有**直接子级** `<section>` |
| 2 | 启发式过滤 | 排除包含关键词"二维码""关注""阅读原文""原创声明"的 `<section>`（这些是文末固定模块，不是排版组件） |
| 3 | 最小单元判断 | 如果一个 `<section>` 内部**只包含纯文本**且**无装饰性样式**（即不含 `border`、`background`、`box-shadow`、`border-radius`、`gradient` 中的任何一个），视为普通段落，**不入库**；只有包含装饰性样式的才视为"挂件"并保存 |
| 4 | 图片下载 | 遇到 `<img>` 标签时，同步下载图片到 `raw_widgets/images/` 并将 `src` 替换为本地相对路径（防止微信 CDN 过期失效） |

#### Step 3：保存 Raw HTML 文件

每个通过过滤的 `<section>` 保存为独立文件：
```
raw_widgets/
├── article_001_widget_001.html
├── article_001_widget_002.html
├── article_002_widget_001.html
├── ...
└── images/
    ├── img_001.jpg
    └── img_002.png
```

文件名格式：`{article_id}_widget_{序号}.html`，便于回溯来源。

### 3.4 验收标准

- [ ] 能从 `urls.txt` 读取 URL 列表并批量下载
- [ ] 能正确定位 `#js_content` 并切分出顶层 `<section>`
- [ ] 启发式过滤能排除"二维码/关注/原创"等非排版组件
- [ ] 最小单元判断能区分"装饰性挂件"和"纯文本段落"
- [ ] 成功从 20 篇文章中提取出 ≥ 50 个 Raw HTML 挂件

---

## 四、阶段 2 — The Cleanser（清洗机）：LLM 清洗与入库

> **状态**: 待开发 🔲  
> **前置条件**: 阶段 1 完成（`raw_widgets/` 文件夹已有 ≥ 50 个 Raw HTML 挂件）  
> **产出物**: `xiumi_templates.json`（结构化的组件库，每个组件包含 Jinja2 模板 + 元数据）

### 4.1 目标

将 `raw_widgets/` 中的 Raw HTML 挂件通过 LLM 清洗，转换为**参数化的 Jinja2 模板**，并提取语义标签（如 `title_card`、`quote_box`、`image_text_left` 等），最终入库到 `xiumi_templates.json`。

### 4.2 为什么需要 LLM 清洗？

Raw HTML 挂件存在三大问题：
1. **硬编码内容**：文本、图片 URL 都是具体值，无法复用
2. **冗余样式**：可能包含大量无用的 `class`、`id`、注释
3. **缺乏语义**：不知道这个挂件是"标题卡片"还是"引用框"还是"图文混排"

LLM 的任务是：
- 识别挂件的**语义类型**（如 `title_card`、`quote_box`）
- 将硬编码内容替换为 **Jinja2 变量**（如 `{{ title }}`、`{{ image_url }}`）
- 清理冗余代码，保留核心结构和样式

### 4.3 实现步骤

#### Step 1：批量读取 Raw HTML 挂件

```python
for file in glob("raw_widgets/*.html"):
    raw_html = open(file).read()
    # 调用 LLM 清洗
```

#### Step 2：LLM Prompt 设计（核心）

```
你是一个微信公众号排版组件清洗专家。

输入：一段从秀米/135编辑器提取的 Raw HTML 挂件片段。

任务：
1. 识别这个挂件的语义类型（从以下列表选一个）：
   - title_card: 标题卡片（带装饰边框/背景的标题）
   - quote_box: 引用框（带左侧竖线或背景色的引用文本）
   - image_text_left: 图文混排-图左文右
   - image_text_right: 图文混排-图右文左
   - divider: 分割线（装饰性横线）
   - highlight_text: 高亮文本（带背景色/边框的强调段落）
   - list_item: 列表项（带序号/图标的列表）
   - button: 按钮（带链接的装饰性按钮）

2. 将硬编码内容替换为 Jinja2 变量：
   - 文本内容 → {{ text }} / {{ title }} / {{ content }}
   - 图片 URL → {{ image_url }}
   - 链接 URL → {{ link_url }}
   - 颜色值 → {{ color }} (如果颜色是可变的)

3. 清理冗余代码：
   - 删除所有 class 和 id 属性（微信不支持）
   - 删除 HTML 注释
   - 保留所有 inline style（这是核心）

4. 输出 JSON 格式：
{
  "type": "title_card",
  "template": "<section style=\"...\">{{ title }}</section>",
  "params": ["title"],
  "description": "带圆角边框和渐变背景的标题卡片"
}
```

#### Step 3：LLM 调用与结果收集

```python
results = []
for raw_html in raw_widgets:
    response = openai.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": CLEANSER_PROMPT},
            {"role": "user", "content": raw_html}
        ],
        response_format={"type": "json_object"}
    )
    component = json.loads(response.choices[0].message.content)
    results.append(component)
```

#### Step 4：去重与入库

由于不同文章可能使用相同的挂件模板（只是内容不同），需要去重：

```python
# 基于模板 HTML 结构的相似度去重（可用 difflib 或向量化）
unique_components = deduplicate(results, threshold=0.85)
save_json(unique_components, "xiumi_templates.json")
```

### 4.4 `xiumi_templates.json` 数据结构

```json
{
  "components": [
    {
      "id": "title_card_001",
      "type": "title_card",
      "template": "<section style=\"margin: 10px auto; padding: 15px; border-radius: 8px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); text-align: center;\"><p style=\"margin: 0; font-size: 18px; font-weight: bold; color: #ffffff;\">{{ title }}</p></section>",
      "params": ["title"],
      "description": "紫色渐变背景的标题卡片",
      "tags": ["title", "gradient", "purple"]
    },
    {
      "id": "quote_box_001",
      "type": "quote_box",
      "template": "<section style=\"margin: 10px 0; padding: 10px 15px; border-left: 4px solid #42b983; background: #f3f5f7;\"><p style=\"margin: 0; font-size: 14px; line-height: 1.8; color: #333333;\">{{ quote_text }}</p></section>",
      "params": ["quote_text"],
      "description": "左侧绿色竖线的引用框",
      "tags": ["quote", "green", "border-left"]
    }
  ]
}
```

### 4.5 验收标准

- [ ] 能批量处理 `raw_widgets/` 中所有 HTML 文件
- [ ] LLM 能正确识别 ≥ 80% 挂件的语义类型
- [ ] 生成的 Jinja2 模板能正确渲染（无语法错误）
- [ ] 去重后得到 ≥ 30 个独特的组件模板
- [ ] `xiumi_templates.json` 结构完整，包含 `id/type/template/params/description/tags`

---

## 五、阶段 3 — The Designer（设计师）：智能组装生成

> **状态**: MVP 已完成 ✅（基于 3 个 Mock 模板验证通过），待升级为完整版  
> **前置条件**: `xiumi_templates.json` 中有 ≥ 30 个可用组件模板  
> **产出物**: `output_article.html`（可直接粘贴到微信公众号后台的 HTML）  
> **已有代码**: `generator.py` + `prompts.py`（MVP 版，需升级适配新模板库）

### 5.1 目标

接收用户的原始文案，通过 LLM 分析内容结构与基调，从组件库中智能挑选合适的组件，填入对应内容，拼接为完整的排版 HTML。

### 5.2 核心流水线（四步）

```
用户文案 ──▶ [LLM] 蓝图生成 ──▶ [Python] 组件检索 ──▶ [Jinja2] HTML 渲染 ──▶ output_article.html
              (只输出 JSON)      (从组件库匹配)      (模板 + 数据 = HTML)
```

#### Step 1：LLM 蓝图生成（已实现 ✅，需升级）

LLM 阅读用户文案，输出一个 **Article Blueprint JSON**，包含：
- `article_meta`：文章基调（serious/lively/professional/literary）、主色调、预估阅读时间
- `components`：有序的组件列表，每个组件指定 `template_id` + `data`（变量值）

**MVP 现状**：LLM 直接指定 `template_id`，因为只有 3 个模板所以可行。

**升级方案**：当模板库扩大到 30+ 个后，不能把所有模板塞进 Prompt（会爆 Context）。改为两阶段：

1. **LLM 输出语义需求**（不指定具体 template_id）：
   ```json
   {
     "components": [
       {
         "order": 1,
         "role": "title",
         "content": "2026 AI 自动化实战峰会",
         "style_hints": ["科技感", "醒目", "渐变背景"]
       }
     ]
   }
   ```

2. **Python 脚本根据 `role` + `style_hints` 检索最匹配的模板**（见 Step 2）。

#### Step 2：智能组件检索（待实现 🔲）

当模板库较小（< 20 个）时，用简单的**标签匹配**即可：
```python
def find_best_template(role, style_hints, templates):
    """基于 type + tags 的简单匹配"""
    candidates = [t for t in templates if t["type"] == role]
    # 按 tags 与 style_hints 的重叠度排序
    candidates.sort(key=lambda t: len(set(t["tags"]) & set(style_hints)), reverse=True)
    return candidates[0] if candidates else fallback_template(role)
```

当模板库较大（≥ 50 个）时，升级为**向量语义检索**：
- 使用 `bge-m3` 模型对每个模板的 `description` + `tags` 做 Embedding
- 存入 ChromaDB 或 Faiss 向量数据库
- 检索时，将 `role` + `style_hints` 拼接为查询文本，做语义相似度搜索
- 返回 Top-1 最匹配的模板

```python
# 向量检索伪代码
query = f"{role}: {', '.join(style_hints)}"
results = chroma_collection.query(query_texts=[query], n_results=1)
best_template_id = results["ids"][0][0]
```

**选择标准**：先用标签匹配跑通，当匹配准确率 < 80% 或模板数 > 50 时切换到向量检索。

#### Step 3：Jinja2 渲染（已实现 ✅）

```python
from jinja2 import Environment, BaseLoader

env = Environment(loader=BaseLoader(), autoescape=False)
template = env.from_string(component["html_template"])
rendered_html = template.render(**data)
```

- 逐组件渲染，按 `order` 排序
- 所有组件拼接后用外层 `<section>` 包裹
- 未匹配到模板的组件记录警告并跳过（不中断流程）

#### Step 4：输出与人工微调（已实现 ✅）

1. 生成 `output_article.html` 并自动在浏览器打开预览
2. 用户检查排版效果
3. `Ctrl+A` → `Ctrl+C` → 粘贴到微信公众号后台
4. 在公众号后台做最后微调，点击群发

### 5.3 验收标准

- [ ] 蓝图 JSON 包含 `role` + `style_hints`（语义需求模式）
- [ ] 标签匹配能正确为 ≥ 80% 的组件找到合适模板
- [ ] 生成的 HTML 在浏览器预览中排版正常
- [ ] 生成的 HTML 粘贴到微信公众号后台后样式不丢失
- [ ] 全流程耗时 < 30 秒（含 LLM 调用）

---

## 六、阶段 4 — The Evolver（进化器）：反馈闭环

> **状态**: MVP 已完成 ✅（Diff 检测 + LLM 规则提取已验证），待接入真实用户数据  
> **前置条件**: 阶段 3 已能生成完整的 `output_article.html`  
> **产出物**: `rules.json`（用户偏好规则库，自动注入后续生成的 Prompt 中）  
> **已有代码**: `feedback_diff_engine.py`（MVP 版，核心逻辑已完成）

### 6.1 目标

实现"越用越懂你"的正反馈循环：  
**用户修改 HTML → 检测样式差异 → LLM 提取偏好规则 → 规则注入 Prompt → 下次生成自动应用**

### 6.2 核心流程

```
output_article.html (AI 生成)
        +
user_tweaked.html (用户修改后)
        ↓
  [BeautifulSoup] 逐元素比对 inline CSS
        ↓
  Diff Report（如：font-size 15px → 16px）
        ↓
  [LLM] 分析差异，提取偏好规则
        ↓
  rules.json（如：正文字号偏好 16px，置信度 0.6）
        ↓
  注入到下次生成的 System Prompt 末尾
```

### 6.3 实现细节（已完成 ✅）

#### 6.3.1 CSS Diff 检测

`feedback_diff_engine.py` 中的 `compute_style_diff()` 函数：
1. 用 BeautifulSoup 解析两份 HTML
2. 为每个带 `style` 属性的元素生成 XPath 路径（如 `section[0] > p[1]`）
3. 按路径匹配对应元素，逐属性比对 CSS 值
4. 输出差异类型：`modified`（值变化）/ `added`（新增属性）/ `removed`（删除属性）

#### 6.3.2 LLM 规则提取

将格式化的 Diff Report 发送给 LLM，要求输出结构化规则：
```json
{
  "rule_id": "rule_001",
  "category": "font_size",
  "description": "用户偏好正文字号为 16px 而非 15px",
  "property": "font-size",
  "original_value": "15px",
  "preferred_value": "16px",
  "confidence": 0.6,
  "apply_to": "paragraph"
}
```

#### 6.3.3 规则合并与置信度提升

`save_rules()` 函数的合并逻辑：
- 按 `property` + `apply_to` 作为唯一键去重
- 同一规则被多次确认时，置信度 +0.1（上限 0.95）
- 新规则初始置信度 0.6

#### 6.3.4 规则注入

`prompts.py` 中的 `inject_user_rules()` 函数：
- 读取 `rules.json`，将规则格式化为自然语言
- 附加到 System Prompt 末尾：`"用户偏好正文字号 16px，请优先使用"`
- LLM 在生成蓝图时自动遵循这些规则

### 6.4 待完善事项

| # | 事项 | 说明 |
|---|------|------|
| 1 | 真实数据验证 | 用用户真正在秀米中修改过的 HTML 跑一次完整闭环 |
| 2 | 规则冲突处理 | 当两条规则矛盾时（如同一属性不同值），按置信度高者优先 |
| 3 | 规则过期机制 | 长期未被确认的低置信度规则自动衰减或删除 |
| 4 | 结构变更检测 | 目前只检测 CSS 属性变化，未来支持检测 DOM 结构变化（如用户删除了某个组件） |

### 6.5 验收标准

- [x] 能检测两份 HTML 之间的 CSS 样式差异（已验证：24 处差异）
- [ ] LLM 能从 Diff 报告中提取有意义的偏好规则
- [ ] 规则能正确合并到 `rules.json`，置信度逻辑正确
- [ ] 注入规则后，下次生成的排版明显更符合用户偏好
- [ ] 完整闭环：生成 → 修改 → Diff → 规则 → 再生成，全程无人工干预

---

## 七、执行策略与里程碑

> **核心原则**：不追求一步到位的全自动化，采用"小步快跑、逐层验证"的迭代策略。

### 7.1 迭代路线图

```
里程碑 M0 (已完成)          里程碑 M1                 里程碑 M2                 里程碑 M3
─────────────────    ─────────────────    ─────────────────    ─────────────────
 MVP 验证通过          组件扒取+清洗          智能组装升级          产品化
 3 个 Mock 模板        50+ 真实模板入库       向量检索 + 语义匹配    CLI / Web UI
 生成引擎跑通          Stage 1 + Stage 2     Stage 3 升级          批量生成
 Diff 引擎跑通         Pydantic 校验         进化闭环实测          图片自动上传
```

### 7.2 里程碑详情

#### M0：MVP 验证 ✅ 已完成（2026-03-25）
- [x] 手动构建 3 个 Mock 秀米组件模板
- [x] 完成 `generator.py`：用户文案 → LLM 蓝图 → Jinja2 渲染 → HTML 输出
- [x] 完成 `feedback_diff_engine.py`：CSS Diff 检测 + LLM 规则提取
- [x] 完成 `prompts.py`：System Prompt + 规则注入
- [x] 端到端测试通过（离线渲染 9 组件 + LLM 全流程 7 组件）

#### M1：真实组件库建设（预计 2–3 天）
- [ ] 手动收集 20 篇高质量公众号文章 URL 到 `urls.txt`
- [ ] 开发 `harvester.py`（阶段 1），从文章中提取 ≥ 50 个 Raw HTML 挂件
- [ ] 开发 `cleanser.py`（阶段 2），LLM 清洗 + Pydantic 校验 + 入库
- [ ] 用真实模板替换当前 3 个 Mock 模板
- [ ] 回归测试：确保 `generator.py` 能正常使用新模板库

#### M2：智能组装升级（预计 2–3 天）
- [ ] 升级 `prompts.py`：LLM 输出 `role` + `style_hints`（不再直接指定 template_id）
- [ ] 开发组件检索模块：标签匹配 → 向量语义检索
- [ ] 升级 `generator.py`：蓝图生成 → 组件检索 → 渲染 三步流水线
- [ ] 用真实修改数据跑通进化闭环（Stage 4）
- [ ] 在秀米编辑器中实测粘贴兼容性

#### M3：产品化（预计 1 周）
- [ ] 添加 CLI 入口（`python main.py --input text.md --output result.html`）
- [ ] 支持批量文章生成
- [ ] 考虑 Web UI（可选，Streamlit / Gradio）
- [ ] 图片自动上传微信素材库并替换 URL

### 7.3 阶段间依赖关系

```
M0 ──▶ M1 ──▶ M2 ──▶ M3
       │              ▲
       └──────────────┘
     (M1 的真实模板是 M2 和 M3 的基础)
```

**关键决策点**：
- M1 完成后评估：如果 50 个模板中可用率 < 60%，需要回头优化 Cleanser Prompt
- M2 完成后评估：如果标签匹配准确率 < 80%，需要引入向量检索

---

## 八、技术栈与依赖

### 8.1 已使用（MVP 已验证）

| 技术 | 用途 | 版本 |
|------|------|------|
| Python | 主开发语言 | 3.14 |
| Jinja2 | HTML 模板渲染引擎 | ≥ 3.1 |
| BeautifulSoup4 + lxml | HTML 解析、DOM 操作、CSS Diff | ≥ 4.12 |
| OpenAI Python SDK | LLM API 调用（兼容 OpenAI 格式的网关） | ≥ 1.0 |

### 8.2 待引入（M1–M2 阶段）

| 技术 | 用途 | 引入时机 |
|------|------|----------|
| requests | HTTP 下载微信文章 HTML | M1：Harvester |
| Playwright | 无头浏览器（requests 下载失败时降级方案） | M1：Harvester（备选） |
| Pydantic | LLM 输出 JSON 结构化校验 | M1：Cleanser |
| ChromaDB 或 Faiss | 组件模板向量存储与语义检索 | M2：模板数 > 50 时引入 |
| sentence-transformers (bge-m3) | 文本 Embedding 模型 | M2：与 ChromaDB 配套引入 |

### 8.3 可选（M3 产品化阶段）

| 技术 | 用途 |
|------|------|
| Streamlit / Gradio | Web UI |
| Click / Typer | CLI 框架 |
| SQLite | 组件库持久化（替代 JSON 文件，适用于大规模场景） |

### 8.4 LLM API 配置

```python
LLM_CONFIG = {
    "base_url": "https://ai-gateway-internal.dp.tech/v1",  # OpenAI 兼容网关
    "model": "cds/Claude-4.6-opus",
    "api_key": "sk-***",  # 见 generator.py
    "temperature": 0.7,   # 蓝图生成
    "temperature_diff": 0.3,  # Diff 分析（需更确定性）
}
```

---

## 九、风险预判与应对

| # | 风险 | 概率 | 影响 | 应对措施 |
|---|------|------|------|----------|
| R1 | **微信反爬**：部分公众号文章 URL 直接 `requests.get` 返回空页面或 403 | 高 | 阻塞 Stage 1 | 优先使用 Playwright 无头浏览器；设置微信 UA 头；添加随机延迟（2–5 秒）；若仍失败，手动在浏览器中"另存为 HTML"作为备选方案 |
| R2 | **LLM 清洗质量不稳定**：LLM 可能破坏关键 CSS 样式、遗漏变量、或输出不合法 JSON | 高 | 组件库质量差 | 使用 Pydantic 强制校验 JSON 结构，不合法则自动重试（最多 3 次）；清洗后自动用 Jinja2 试渲染，渲染失败的丢弃并记录日志 |
| R3 | **模板去重不准**：相似但不完全相同的挂件被判为重复而丢弃 | 中 | 模板库多样性不足 | 去重阈值设为 0.85（HTML 结构相似度），可调节；人工抽检前 20 个去重结果 |
| R4 | **组件检索匹配偏差**：标签匹配或向量检索返回了不合适的组件 | 中 | 排版效果差 | 提供 fallback 机制（默认使用通用模板）；支持人工覆盖（用户可在蓝图 JSON 中手动指定 template_id） |
| R5 | **微信 HTML 兼容性问题**：生成的 HTML 在浏览器预览正常，但粘贴到微信后台后样式丢失 | 中 | 最终产出不可用 | 严格遵循约束 C1–C6；每个新模板入库前都在秀米编辑器中实测粘贴效果 |
| R6 | **LLM API 成本**：大量清洗任务消耗 Token | 低 | 成本超预算 | 清洗阶段优先使用较便宜的模型（如 GPT-4o-mini）；批量任务限制并发数 |
| R7 | **进化引擎过拟合**：Diff 规则基于少量修改就产生了过于具体的偏好 | 低 | 后续生成被错误规则影响 | 初始置信度设为 0.6（低），需多次确认才提升；添加规则衰减机制 |

---

## 十、文件结构规划

### 10.1 当前文件（MVP 已有）

```
xiumi/
├── research_plan.md          # 📍 本文档 — 技术方案书（只读参考）
├── progress.md               # 进度记录（记录每一步执行情况）
├── requirements.txt          # Python 依赖清单
├── xiumi_templates.json      # 组件模板库（当前 3 个 Mock，待替换为真实模板）
├── prompts.py                # LLM System Prompt + 规则注入 + Diff 分析 Prompt
├── generator.py              # 核心生成引擎（文案 → JSON 蓝图 → HTML）
├── feedback_diff_engine.py   # 进化引擎（HTML Diff → LLM 规则提取 → rules.json）
├── article_blueprint.json    # LLM 生成的蓝图 JSON（最近一次输出）
├── output_article.html       # 最终生成的 HTML（可粘贴到秀米/微信）
├── user_tweaked.html         # 用户修改后的 HTML（用于 Diff 引擎输入）
└── rules.json                # [待生成] 用户偏好规则库
```

### 10.2 规划新增文件（M1–M3 阶段）

```
xiumi/
├── urls.txt                  # [M1] 目标文章 URL 池
├── harvester.py              # [M1] 阶段 1：组件扒取脚本
├── cleanser.py               # [M1] 阶段 2：LLM 清洗 + 入库脚本
├── template_retriever.py     # [M2] 组件检索模块（标签匹配 / 向量检索）
├── main.py                   # [M3] 统一 CLI 入口
├── raw_pages/                # [M1] 下载的原始网页 HTML
├── raw_widgets/              # [M1] 切分后的 Raw HTML 挂件
│   └── images/               # [M1] 挂件中的图片本地缓存
└── vector_db/                # [M2] ChromaDB 向量数据库存储目录
```

---

> **文档结束** — 本方案书将随项目推进持续更新。所有变更请同步记录到 `progress.md`。
