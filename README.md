# XiumiFlow AI

XiumiFlow AI 是一个端到端、智能化的微信公众号排版生成框架。它结合了大型语言模型 (LLM) 的语义理解能力、AI 图像生成 (Gemini) 能力、以及从大量真实高质量公众号文章中提取的 Jinja2 组件模板库，自动将纯文本渲染为高度美观、结构丰富的可直接复制到秀米或微信公众平台的 HTML 排版。

## 🌟 核心特性

- **多模型流水线**：结合多种 LLM（如 Claude 4.6 Opus 进行文本分析与蓝图规划，Gemini 进行配图生成）。
- **语义排版蓝图**：不再硬编码 HTML。AI 会根据文本基调（严肃、活泼、专业、文艺）输出 `Article Blueprint`，自动分配色彩和最匹配的组件角色（Role）。
- **智能爬虫与组件清洗**：包含增强版爬虫，支持多个搜索引擎抓取高质量公众号文章，自动切割 HTML，提取具有设计感的独立组件。内置清洗机（Cleanser）将 Raw HTML 转化为参数化的 Jinja2 模板。
- **图片自动生成与融合**：系统会自动规划文章需要的配图位置和 Prompt，调用图像生成 API 获取高质配图，并支持透明占位符的自动 CSS 渐变降级。
- **自学习与质量评估**：带有排版质量评估器（四维度打分），以及基于用户历史修改的 CSS Diff 分析反馈引擎。

## 📂 项目结构（整理后）

```text
xiumi/
├── data/                     # 数据与资源 (urls.txt, 原始HTML/Widgets等)
├── outputs/                  # 生成的排版结果 (HTML) 和预览页面
├── scripts/                  # 执行入口脚本
│   ├── generate_deep_sea.py  # 示例: 深海探索 (含AI图片生成演示)
│   ├── generate_showcase.py  # 示例: 量子计算与AI (高难度主题演示)
│   ├── generate_with_images.py
│   └── ...                   # 其他测试和辅助脚本
├── src/                      # 源代码包
│   └── xiumiflow/
│       ├── core/             # 核心排版引擎 (generator.py, prompts.py, retriever)
│       ├── crawler/          # 智能爬虫与提取器 (crawler, harvester, cleanser)
│       ├── utils/            # 工具类 (image_generator, quality_evaluator 等)
│       └── config/           # 集中配置、LLM 客户端与统一日志
├── archive/                  # 历史版本与废弃代码
├── docs/                     # 项目文档与规划
├── xiumi_templates.json      # 组件模板库（目前包含 54+ 个精美组件）
└── requirements.txt          # Python 依赖
```

## 🚀 快速开始

### 1. 环境准备

确保已安装 Python 3.10+，然后安装依赖：

```bash
pip install -r requirements.txt
```

### 2. 配置密钥

本项目配置由 `src/xiumiflow/config/config.py` 管理。您可以通过环境变量配置 API 密钥：

```bash
export XIUMI_LLM_API_KEY="sk-xxxxxx"
export XIUMI_LLM_BASE_URL="https://your-api-gateway/v1"
```

### 3. 运行生成演示

生成带有 AI 配图的困难主题文章（如深海探索），并查看其质量评分：

```bash
# 运行深海探索主题生成脚本
python scripts/generate_deep_sea.py

# 脚本将会:
# 1. 自动调用 LLM 生成语义蓝图
# 2. 从 xiumi_templates.json 匹配组件
# 3. 自动规划并模拟生成高质量配图 (Base64)
# 4. 组装并渲染出极其美观的排版 HTML
# 5. 执行自动质量评估 (输出 S 级高分)
```

生成的 HTML 会保存在 `outputs/showcase_deep_sea.html`。同时可以使用浏览器打开 `outputs/preview_deep_sea.html` 进行移动端效果预览。

## 🛠 功能模块说明

### 生成引擎 (Generator Engine)
- **`generator.py`**: 主核心管线。负责连接文本 -> 蓝图 -> 匹配模板 -> 图像增强 -> 渲染 HTML。
- **`template_retriever.py`**: 带有 `tone-aware`（基调感知）的智能组件检索算法，并且包含去重惩罚机制，确保版面的多样性。
- **`quality_evaluator.py`**: 对生成的 HTML 从“视觉丰富度”、“结构完整性”、“排版规范性”、“组件多样性”四个维度进行打分。

### 数据收割机 (Harvester & Crawler)
- **`smart_crawler.py`**: 支持 Bing、Sogou、Baidu、Google 搜索，带有强大的启发式组件提取和文章质量预判。
- **`cleanser.py`**: 调用 LLM 对爬取的恶劣 Raw HTML 进行格式化清洗，抽离内联 CSS，将写死的文本变为 Jinja2 `{{ variable }}`。

### 文生图扩展 (Image Generation)
- **`image_generator.py`**: 连接 Gemini 生成精美插图，转为 base64 数据直接嵌入 HTML 中。若生成失败，会自动 fallback 到极其优美的纯 CSS 渐变色块。

## 📈 演进与进度 (Phase 1 ~ Phase 7)

我们经历了 7 个大版本的迭代：
- **Phase 1-3**: 基础功能打通，丰富视觉模板，成功渲染基础文章。
- **Phase 4-5**: 工程化改造，加入 `config.py` 消除硬编码，引入多模型 LLM 客户端与重试机制。
- **Phase 6**: 大幅提升质量。模板扩充至 54 个，支持 4 大搜索引擎，新增完整的 `Article Quality Evaluator`（文章质量评估器）。
- **Phase 7**: AI 图像融合。支持向 LLM 下发图片位置规划指令，并动态替换生成的 Base64 图像至版面中，极大地丰富了最终表现力。

---
*XiumiFlow AI - 用代码重新定义新媒体排版*
