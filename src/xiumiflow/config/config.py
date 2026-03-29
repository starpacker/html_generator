# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 集中配置模块 (Centralized Configuration)
========================================================

所有配置常量的唯一来源（Single Source of Truth）。
其他模块通过 `from config import ...` 获取配置，不再各自硬编码。

配置优先级：
1. 环境变量（最高优先级，适合部署/CI）
2. config_llm.yaml（模型级配置）
3. 本文件中的默认值（兜底）
"""

import os

# ============================================================
# 路径常量
# ============================================================

# 因为 config.py 位于 src/xiumiflow/config/ 下，根目录需要向上三层
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# 核心数据文件
TEMPLATES_PATH = os.path.join(BASE_DIR, "xiumi_templates.json")
BLUEPRINT_PATH = os.path.join(BASE_DIR, "article_blueprint.json")
CONFIG_LLM_PATH = os.path.join(BASE_DIR, "config_llm.yaml")
RULES_PATH = os.path.join(BASE_DIR, "rules.json")

# 输出目录
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
GENERATED_IMAGES_DIR = os.path.join(BASE_DIR, "generated_images")

# 数据目录
DATA_DIR = os.path.join(BASE_DIR, "data")
RAW_PAGES_DIR = os.path.join(DATA_DIR, "raw_pages")
RAW_WIDGETS_DIR = os.path.join(DATA_DIR, "raw_widgets")
URLS_PATH = os.path.join(DATA_DIR, "urls.txt")

# 默认输出文件
DEFAULT_OUTPUT_PATH = os.path.join(OUTPUTS_DIR, "output_article.html")
DEFAULT_TWEAKED_PATH = os.path.join(OUTPUTS_DIR, "user_tweaked.html")

# 确保关键目录存在
for _dir in [OUTPUTS_DIR, LOGS_DIR, GENERATED_IMAGES_DIR, DATA_DIR,
             RAW_PAGES_DIR, RAW_WIDGETS_DIR]:
    os.makedirs(_dir, exist_ok=True)


# ============================================================
# LLM API 配置
# ============================================================

# 从环境变量读取，兜底使用默认值
LLM_BASE_URL = os.environ.get(
    "XIUMI_LLM_BASE_URL",
    "https://ai-gateway-internal.dp.tech/v1"
)
LLM_API_KEY = os.environ.get("XIUMI_LLM_API_KEY")
LLM_DEFAULT_MODEL = os.environ.get(
    "XIUMI_LLM_MODEL",
    "zhangli/claude-4.6-opus"
)

# 各任务的默认参数
LLM_DEFAULTS = {
    "blueprint": {
        "model": LLM_DEFAULT_MODEL,
        "temperature": 0.7,
        "max_tokens": 8192,
    },
    "cleaning": {
        "model": LLM_DEFAULT_MODEL,
        "temperature": 0.3,   # 清洗需要确定性输出
        "max_tokens": 4096,
    },
    "diff_analysis": {
        "model": LLM_DEFAULT_MODEL,
        "temperature": 0.3,
        "max_tokens": 2048,
    },
    "copywriting": {
        "model": LLM_DEFAULT_MODEL,
        "temperature": 0.7,
        "max_tokens": 4096,
    },
}


# ============================================================
# 图片生成配置
# ============================================================

IMAGE_MODEL = os.environ.get(
    "XIUMI_IMAGE_MODEL",
    "gemini-3-pro-image-preview"
)
IMAGE_GENERATION_TIMEOUT = 180  # 秒


# ============================================================
# 爬虫配置
# ============================================================

CRAWLER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)
CRAWLER_HEADERS = {
    "User-Agent": CRAWLER_USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
CRAWLER_REQUEST_TIMEOUT = 15  # 秒
CRAWLER_RATE_LIMIT_DELAY = (1, 3)  # 随机延迟范围（秒）


# ============================================================
# 模板清洗配置
# ============================================================

DEDUP_THRESHOLD = 0.85  # HTML 结构相似度去重阈值
MAX_LLM_RETRIES = 3     # LLM 调用最大重试次数


# ============================================================
# 组件语义类型白名单
# ============================================================

VALID_COMPONENT_TYPES = [
    "title_card",          # 标题卡片
    "subtitle",            # 副标题
    "quote_box",           # 引用框
    "image_text_left",     # 图文混排-图左文右
    "image_text_right",    # 图文混排-图右文左
    "image_single",        # 单图展示
    "image_gallery",       # 多图画廊
    "divider",             # 分割线
    "highlight_text",      # 高亮文本
    "list_item",           # 列表项
    "numbered_section",    # 带编号段落
    "button",              # 按钮
    "card",                # 卡片容器
    "banner",              # 横幅
    "footer",              # 文末装饰
    "icon_text",           # 图标+文字
    "timeline_item",       # 时间线
    "callout",             # 提示框
    "paragraph_decorated", # 带装饰正文
    "other",               # 其他
]
