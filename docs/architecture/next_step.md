# XiumiFlow AI — Next Step 计划

## 📌 目标

构建一个端到端的公众号文章生成系统：**用户提供一个文件夹（包含图片 + 文字稿），系统自动组织素材、挑选组件、排版渲染，输出一篇高质量的微信公众号文章 HTML**。

---

## 📋 当前状态评估

### ✅ 已有能力
| 能力 | 状态 | 说明 |
|------|------|------|
| 模板库 | 34 个模板 | 渐变标题、编号卡片、引言框、分隔线、提示框、总结卡片等 |
| LLM 蓝图生成 | 可用 | 语义角色 (role + style_hints) → JSON Blueprint |
| 模板智能检索 | 可用 | 基于 category + tags 的加权匹配 |
| Jinja2 渲染 | 可用 | 数据注入 + 智能变量映射 |
| 三篇示例文章 | 已生成 | AI Agent / 春季养生 / 时间管理 |

### ⚠️ 当前问题
| 问题 | 严重度 | 说明 |
|------|--------|------|
| **无图片支持** | 🔴 高 | 系统不接受用户图片，所有 image_url 为透明占位符或空白 |
| **输入方式原始** | 🔴 高 | 文字稿硬编码在 Python 字符串中，无文件夹输入能力 |
| **空内容组件** | 🟡 中 | Article 3 出现空的 card_001 和 highlight_box_001（LLM data 字段与模板变量不匹配） |
| **组件多样性不足** | 🟡 中 | summary_card / tip_box / highlight_box 未被 LLM 充分使用 |
| **无用户交互** | 🟡 中 | 缺乏预览、修改、确认的交互流程 |

---

## 🎯 Phase 4 计划：文件夹输入 → 智能排版 → 高质量输出

### 4.1 输入层：文件夹解析器 (`folder_parser.py`)

- [ ] **构建文件夹输入解析器**：支持读取 Markdown/TXT 文本、JSON Meta 配置和配套的 JPG/PNG 图片。

**输入格式约定：**
```
input_folder/
├── text.md          # 或 text.txt — 文字稿（主要内容）
├── meta.json        # （可选）元数据：标题、作者、基调偏好等
├── cover.jpg        # （可选）封面/头图
├── img_01.jpg       # 配图 1
├── img_02.png       # 配图 2
├── img_03.jpg       # 配图 3
└── ...              # 更多图片
```

**解析逻辑：**
1. 扫描文件夹，分类所有文件：
   - `.md` / `.txt` → 文字稿（支持 Markdown 标记）
   - `.jpg` / `.png` / `.gif` / `.webp` → 图片素材
   - `.json` → 元数据配置
2. 读取文字稿，提取结构（标题、段落、列表等）
3. 读取 meta.json（如果存在），获取用户偏好
4. 返回标准化的 `ArticleInput` 数据结构

```python
@dataclass
class ArticleInput:
    title: str                    # 文章标题
    text_content: str             # 完整文字稿
    images: list[ImageAsset]      # 图片列表（路径+尺寸+推荐用途）
    meta: dict                    # 元数据（作者、基调、配色偏好等）
    source_folder: str            # 原始文件夹路径
```

### 4.2 图片处理层：图片管理器 (`image_manager.py`)

- [ ] **实现图片管理器**：读取图片尺寸、比例，为后续排版提供元数据。
- [ ] 决定图片本地预览或 Base64 嵌入方案。

**核心功能：**
1. **图片分析**：读取图片尺寸、宽高比，自动分类
   - 宽图（ratio > 1.5）→ 适合做 banner / 全宽配图
   - 方图（ratio ≈ 1.0）→ 适合做卡片内嵌图
   - 竖图（ratio < 0.8）→ 适合做侧边装饰
2. **图片路径处理**：
   - **方案 A（本地预览）**：使用相对路径 `./input_folder/img_01.jpg`
   - **方案 B（微信兼容）**：图片 Base64 内嵌（< 100KB 的图）
   - **方案 C（生产级）**：上传到图床，返回 HTTPS URL
3. **图片与段落自动关联**：
   - 按文件名顺序分配（`img_01` → 第一个需要图片的段落）
   - 或按 meta.json 中的指定映射
   - 或让 LLM 根据文字内容建议图片插入位置

```python
@dataclass
class ImageAsset:
    path: str           # 文件路径
    filename: str       # 文件名
    width: int          # 宽度 px
    height: int         # 高度 px
    ratio: float        # 宽高比
    size_kb: float      # 文件大小 KB
    suggested_role: str  # 推荐用途: "cover" / "banner" / "inline" / "decoration"
    base64_data: str    # （可选）Base64 编码数据
```

### 4.3 LLM 蓝图升级：图文混排蓝图

- [ ] **修改 Prompt**：让 LLM 能感知到本地文件夹中的图片素材。
- [ ] LLM 在蓝图中标注图片插入位置（`image_ref`）。

**升级 System Prompt：**
- 告知 LLM 有哪些可用图片及其尺寸/用途
- LLM 在蓝图中标注图片插入位置和使用方式
- 新增 `image_ref` 字段引用用户提供的图片

```json
{
  "order": 3,
  "role": "image",
  "style_hints": ["全宽", "居中", "圆角"],
  "data": {
    "image_ref": "img_01.jpg",
    "caption": "AI Agent 工作流程示意图"
  }
}
```

**新增图片相关模板：**
- `image_full_width_001`：全宽圆角图片 + 底部图注
- `image_card_001`：图片 + 文字说明的卡片组合
- `image_side_001`：图文左右排列
- `image_banner_001`：带渐变遮罩的 banner 图

### 4.4 主入口：一键生成 (`generate_from_folder.py`)

- [ ] **提供完整的交互或命令行入口**：如 `python generate_from_folder.py ./my_article_folder/`。

```python
def generate_from_folder(folder_path: str, output_path: str = None) -> str:
    """
    一键从文件夹生成公众号文章。
    
    Args:
        folder_path: 包含图片和文字稿的文件夹路径
        output_path: 输出 HTML 文件路径（默认为 folder_path/output.html）
    
    Returns:
        生成的 HTML 文件路径
    """
    # Step 1: 解析文件夹
    article_input = parse_folder(folder_path)
    
    # Step 2: 分析图片素材
    images = analyze_images(article_input.images)
    
    # Step 3: 构建增强的 user prompt（包含图片信息）
    enhanced_prompt = build_enhanced_prompt(article_input.text_content, images)
    
    # Step 4: LLM 生成蓝图（包含图片引用）
    blueprint = call_llm_for_blueprint(enhanced_prompt)
    
    # Step 5: 解析图片引用，替换为实际路径/Base64
    blueprint = resolve_image_references(blueprint, images)
    
    # Step 6: 模板检索 + 渲染
    blueprint = resolve_templates(blueprint)
    html = assemble_article(blueprint, template_map)
    
    # Step 7: 保存输出
    save_html(html, output_path)
    return output_path
```

**命令行用法：**
```bash
python generate_from_folder.py ./my_article_folder/
python generate_from_folder.py ./my_article_folder/ --output ./output.html
python generate_from_folder.py ./my_article_folder/ --tone lively --color-scheme warm
```

---

## 🔧 同步修复项

### 4.5 空组件问题修复

- [ ] **修复 Article 3 出现的空内容组件问题**：确保 LLM 输出的 data 字段与模板变量匹配。

**问题**：LLM 的 `data` 字段有时与模板变量名不匹配，导致渲染出空内容。

**修复方案**：
1. 在 `assemble_article()` 中增加**空内容检测**：如果渲染结果去除 HTML 标签后为空白，跳过该组件
2. 在 `map_data_to_template()` 中增加**模糊匹配**：如果精确匹配和别名匹配都失败，使用编辑距离最近的 data 字段
3. 在 System Prompt 中明确列出每种 role 需要的 data 字段名

### 4.6 模板多样性提升

- [ ] **优化 LLM Prompt / 模板选择逻辑**：确保 `summary_card` 等新模板能被充分使用。

**问题**：LLM 倾向于重复使用相同的模板（如所有编号都用 `numbered_card_rich_001`）。

**修复方案**：
1. 在 `resolve_blueprint_templates()` 中增加**去重惩罚**：同一模板被使用超过 2 次后，匹配分数衰减 30%
2. 在 System Prompt 中强调"编号内容应交替使用不同色系"

### 4.7 新增图片类模板

| 模板 ID | 类型 | 描述 |
|---------|------|------|
| `image_full_width_001` | image | 全宽圆角图片 + 灰色底部图注 |
| `image_card_001` | image | 白色卡片包裹的图片 + 标题 + 描述 |
| `image_with_text_001` | image | 左图右文（或右图左文）排版 |
| `image_banner_gradient_001` | banner | 图片 + 底部渐变遮罩 + 白色标题文字 |
| `image_gallery_001` | image | 两张图并排展示 |

---

## 📅 实施优先级

| 优先级 | 任务 | 预估工作量 | 依赖 |
|--------|------|------------|------|
| **P0** | `folder_parser.py` — 文件夹解析器 | 2h | 无 |
| **P0** | `image_manager.py` — 图片分析与路径处理 | 3h | 无 |
| **P0** | `generate_from_folder.py` — 主入口脚本 | 2h | folder_parser, image_manager |
| **P1** | 新增 5 个图片类模板 | 3h | 无 |
| **P1** | 升级 System Prompt（图片感知） | 1h | image_manager |
| **P1** | 空组件检测与跳过 | 1h | 无 |
| **P2** | 模板去重惩罚机制 | 1h | 无 |
| **P2** | meta.json 配置支持（基调/配色/图片映射） | 1h | folder_parser |
| **P3** | 图片 Base64 内嵌支持 | 2h | image_manager |
| **P3** | 图片上传到图床 | 3h | 需要图床 API |

---

## 🏗️ 目标架构图

```
用户输入文件夹
    │
    ├── text.md (文字稿)
    ├── cover.jpg
    ├── img_01.jpg
    ├── img_02.png
    └── meta.json (可选)
         │
         ▼
┌─────────────────────┐
│  folder_parser.py   │  ← 解析文件夹，分类文件
│  image_manager.py   │  ← 分析图片尺寸/用途
└─────────┬───────────┘
          │ ArticleInput
          ▼
┌─────────────────────┐
│  generate_from_     │  ← 主入口，编排整个流程
│  folder.py          │
└─────────┬───────────┘
          │ enhanced prompt (文字 + 图片清单)
          ▼
┌─────────────────────┐
│  LLM API            │  ← 生成语义蓝图 JSON
│  (prompts.py)       │     (含图片引用位置)
└─────────┬───────────┘
          │ Blueprint JSON
          ▼
┌─────────────────────┐
│  template_retriever  │  ← 为每个组件匹配最佳模板
│  .py                │
└─────────┬───────────┘
          │ Enhanced Blueprint
          ▼
┌─────────────────────┐
│  generator.py       │  ← Jinja2 渲染 HTML
│  (resolve images)   │     (图片引用 → 实际路径)
└─────────┬───────────┘
          │ Final HTML
          ▼
┌─────────────────────┐
│  output.html        │  ← 可直接粘贴到秀米
│  (图文并茂)          │
└─────────────────────┘
```

---

## 📝 meta.json 示例

```json
{
  "title": "2026年AI Agent元年",
  "author": "技术前沿编辑部",
  "tone": "professional",
  "color_scheme": "blue",
  "image_mapping": {
    "cover.jpg": "title",
    "img_01.jpg": "after_paragraph_2",
    "img_02.png": "after_paragraph_4"
  },
  "extra_notes": "文章偏科技风，希望配色以蓝紫为主"
}
```

---

## ✅ 成功标准

1. 用户准备好 `input_folder/`（含 text.md + 若干图片）
2. 运行 `python generate_from_folder.py ./input_folder/`
3. 30 秒内自动输出一篇**图文并茂、视觉精美**的公众号 HTML
4. HTML 可直接粘贴到秀米编辑器使用
5. 图片正确嵌入，文字排版美观，组件丰富多样
