# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 收割机 (The Harvester)
=======================================

阶段 1：从已发布的微信公众号文章中自动提取秀米/135 等编辑器生成的
装饰性 HTML 组件（挂件），存为独立的 Raw HTML 文件。

工作流程：
1. 从 urls.txt 读取文章 URL 列表
2. 下载每篇文章的完整 HTML（requests 优先，Playwright 降级）
3. 解析 HTML，定位 <div id="js_content"> 主体
4. 切分出顶层 <section>，应用启发式过滤
5. 判断是否为装饰性挂件（非纯文本段落）
6. 下载挂件中的图片到本地
7. 保存每个挂件为独立 HTML 文件

产出物：raw_widgets/ 文件夹（每个文件是一个独立的 Raw HTML 挂件片段）
"""

import hashlib
import os
import re
import sys
import time
import urllib.parse
from typing import Optional

import requests
from bs4 import BeautifulSoup, Tag

# ============================================================
# 配置常量
# ============================================================

from xiumiflow.config.config import BASE_DIR, URLS_PATH, RAW_PAGES_DIR, RAW_WIDGETS_DIR

# 文件路径
RAW_IMAGES_DIR = os.path.join(RAW_WIDGETS_DIR, "images")

# 微信内置浏览器的 User-Agent
WECHAT_UA = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro Build/UQ1A.240205.002) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/122.0.6261.119 "
    "Mobile Safari/537.36 MicroMessenger/8.0.47.2560(0x28002F35) "
    "Process/toolsmp WeChat/arm64 Weixin NetType/WIFI Language/zh_CN ABI/arm64"
)

# HTTP 请求头
HEADERS = {
    "User-Agent": WECHAT_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

# 请求延迟（秒），防止反爬
REQUEST_DELAY_MIN = 2.0
REQUEST_DELAY_MAX = 5.0

# 启发式过滤关键词 —— 这些是文末固定模块，不是排版组件
FILTER_KEYWORDS = [
    "二维码", "扫码", "关注", "长按识别", "阅读原文",
    "原创声明", "版权声明", "原文链接", "点击阅读",
    "微信号", "公众号", "欢迎关注", "转载请",
    "点赞", "在看", "分享", "收藏",
]

# 装饰性 CSS 属性 —— 含有这些属性的 <section> 视为"挂件"
DECORATIVE_CSS_PROPERTIES = [
    "border",
    "border-top", "border-bottom", "border-left", "border-right",
    "background",
    "background-color", "background-image",
    "box-shadow",
    "border-radius",
    "gradient",
    "linear-gradient", "radial-gradient",
]


# ============================================================
# 工具函数
# ============================================================

def ensure_dirs():
    """确保所有输出目录存在。"""
    for d in [RAW_PAGES_DIR, RAW_WIDGETS_DIR, RAW_IMAGES_DIR]:
        os.makedirs(d, exist_ok=True)


def url_to_article_id(url: str) -> str:
    """
    根据 URL 生成一个简短的文章 ID。
    使用 URL 的 MD5 前 8 位作为唯一标识。

    Args:
        url: 文章 URL

    Returns:
        8 字符的文章 ID
    """
    return hashlib.md5(url.encode("utf-8")).hexdigest()[:8]


def load_urls(urls_path: str = URLS_PATH) -> list[str]:
    """
    从 urls.txt 加载文章 URL 列表。
    跳过空行和以 # 开头的注释行。

    Args:
        urls_path: URL 文件路径

    Returns:
        URL 列表
    """
    if not os.path.exists(urls_path):
        print(f"[✗] URL 文件不存在: {urls_path}")
        return []

    urls = []
    with open(urls_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                # 基本 URL 验证
                if "mp.weixin.qq.com" in line or "weixin.qq.com" in line:
                    urls.append(line)
                else:
                    print(f"  [⚠] 跳过非微信 URL: {line[:60]}...")

    print(f"[✓] 从 {urls_path} 加载了 {len(urls)} 个 URL")
    return urls


# ============================================================
# Step 1：下载网页 HTML
# ============================================================

def download_page_requests(url: str, article_id: str) -> Optional[str]:
    """
    使用 requests 下载微信文章 HTML。

    Args:
        url: 文章 URL
        article_id: 文章 ID（用于保存文件名）

    Returns:
        HTML 内容字符串，失败返回 None
    """
    try:
        print(f"  [↓] 正在下载 (requests): {url[:80]}...")
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        response.encoding = response.apparent_encoding or "utf-8"
        html = response.text

        # 检查是否获取到有效内容
        if len(html) < 1000:
            print(f"  [⚠] HTML 内容过短 ({len(html)} 字节)，可能被反爬拦截")
            return None

        if "js_content" not in html:
            print(f"  [⚠] HTML 中未找到 js_content，可能需要 JavaScript 渲染")
            return None

        # 保存原始页面
        save_path = os.path.join(RAW_PAGES_DIR, f"{article_id}.html")
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  [✓] 已保存原始页面: {save_path} ({len(html)} 字节)")

        return html

    except requests.RequestException as e:
        print(f"  [✗] requests 下载失败: {e}")
        return None


def download_page_playwright(url: str, article_id: str) -> Optional[str]:
    """
    使用 Playwright 无头浏览器下载微信文章 HTML（降级方案）。
    只在 requests 下载失败时使用。

    Args:
        url: 文章 URL
        article_id: 文章 ID

    Returns:
        HTML 内容字符串，失败返回 None
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  [⚠] Playwright 未安装，跳过降级方案")
        print("  [i] 可通过 pip install playwright && playwright install chromium 安装")
        return None

    try:
        print(f"  [↓] 正在下载 (Playwright): {url[:80]}...")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=WECHAT_UA,
                viewport={"width": 375, "height": 812},  # iPhone 尺寸
            )
            page = context.new_page()
            page.goto(url, wait_until="networkidle", timeout=30000)

            # 等待内容加载
            page.wait_for_selector("#js_content", timeout=10000)

            html = page.content()
            browser.close()

        # 保存原始页面
        save_path = os.path.join(RAW_PAGES_DIR, f"{article_id}.html")
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(html)
        print(f"  [✓] 已保存原始页面 (Playwright): {save_path} ({len(html)} 字节)")

        return html

    except Exception as e:
        print(f"  [✗] Playwright 下载失败: {e}")
        return None


def download_page(url: str, article_id: str) -> Optional[str]:
    """
    下载微信文章 HTML。优先使用 requests，失败则降级为 Playwright。

    Args:
        url: 文章 URL
        article_id: 文章 ID

    Returns:
        HTML 内容字符串，失败返回 None
    """
    # 先尝试 requests
    html = download_page_requests(url, article_id)
    if html:
        return html

    # requests 失败，尝试 Playwright
    print("  [i] 尝试使用 Playwright 降级方案...")
    html = download_page_playwright(url, article_id)
    if html:
        return html

    print(f"  [✗] 两种下载方式均失败，跳过此文章")
    return None


# ============================================================
# Step 2：DOM 切分 — 提取独立挂件
# ============================================================

def has_decorative_styles(element: Tag) -> bool:
    """
    检查一个元素（及其子孙元素）是否包含装饰性 CSS 样式。
    装饰性样式包括：border, background, box-shadow, border-radius, gradient 等。

    Args:
        element: BeautifulSoup Tag 对象

    Returns:
        True 如果含有装饰性样式
    """
    # 检查元素自身的 style
    def check_style(style_str: str) -> bool:
        if not style_str:
            return False
        style_lower = style_str.lower()
        for prop in DECORATIVE_CSS_PROPERTIES:
            if prop in style_lower:
                # 排除 "background-color: transparent" 和类似的无效装饰
                if prop == "background-color":
                    # 提取 background-color 的值
                    match = re.search(r'background-color\s*:\s*([^;]+)', style_lower)
                    if match:
                        val = match.group(1).strip()
                        if val in ("transparent", "initial", "inherit", "unset"):
                            continue
                if prop == "border":
                    # 排除 "border: none" 和 "border: 0"
                    match = re.search(r'border\s*:\s*([^;]+)', style_lower)
                    if match:
                        val = match.group(1).strip()
                        if val in ("none", "0", "0px", "initial", "inherit"):
                            continue
                return True
        return False

    # 检查元素自身
    if check_style(element.get("style", "")):
        return True

    # 递归检查子孙元素
    for child in element.find_all(style=True):
        if check_style(child.get("style", "")):
            return True

    return False


def contains_filter_keywords(element: Tag) -> bool:
    """
    检查元素文本中是否包含过滤关键词（二维码、关注、原创声明等）。

    Args:
        element: BeautifulSoup Tag 对象

    Returns:
        True 如果包含过滤关键词
    """
    text = element.get_text(strip=True)
    if not text:
        return False

    for keyword in FILTER_KEYWORDS:
        if keyword in text:
            return True

    return False


def is_pure_text_section(element: Tag) -> bool:
    """
    判断一个 <section> 是否是纯文本段落（没有装饰性样式）。
    纯文本段落不入库。

    Args:
        element: BeautifulSoup Tag 对象

    Returns:
        True 如果是纯文本段落
    """
    # 如果没有装饰性样式，就是纯文本
    if not has_decorative_styles(element):
        return True

    return False


def extract_widgets_from_html(html: str, article_id: str) -> list[dict]:
    """
    从一篇微信文章的 HTML 中提取所有装饰性挂件。

    切分规则：
    1. 定位 <div id="js_content">
    2. 智能寻找"内容层"：如果 js_content 直接子级只有 1 个大 <section>
       （包裹型结构），则下钻到该 section 内部取其子元素作为挂件候选
    3. 启发式过滤：排除包含"二维码/关注/原创"等关键词的部分
    4. 最小单元判断：只保留含装饰性样式的挂件

    Args:
        html: 完整的文章 HTML
        article_id: 文章 ID

    Returns:
        挂件列表，每个元素包含 {html, article_id, widget_index}
    """
    soup = BeautifulSoup(html, "lxml")

    # 定位主体内容
    content_div = soup.find("div", id="js_content")
    if not content_div:
        # 尝试其他可能的容器
        content_div = soup.find("div", class_="rich_media_content")
        if not content_div:
            print(f"  [⚠] 未找到 #js_content 或 .rich_media_content，跳过")
            return []

    # ====== 智能寻找"内容层" ======
    # 微信文章常见结构：
    #   js_content > 一个大的 wrapper <section> > 实际的各个组件 section
    # 需要下钻到实际的组件层
    
    def get_real_children(container):
        """从容器中获取实际的内容子元素（跳过包裹层）。"""
        # 获取直接子级中的有效标签（排除 display:none 等隐藏元素）
        direct_tags = []
        for child in container.children:
            if not hasattr(child, "name") or not child.name:
                continue
            # 跳过隐藏元素
            style = child.get("style", "")
            if "display: none" in style or "display:none" in style:
                continue
            direct_tags.append(child)
        
        if not direct_tags:
            return []
        
        # 如果直接子级只有 1-2 个 section，且其中一个有很多子元素，
        # 说明是包裹型结构，需要下钻
        sections = [t for t in direct_tags if t.name == "section"]
        
        if len(sections) <= 2:
            # 找最大的那个 section（子元素最多的）
            best = None
            best_count = 0
            for sec in sections:
                sub_count = len([c for c in sec.children 
                                if hasattr(c, "name") and c.name])
                if sub_count > best_count:
                    best = sec
                    best_count = sub_count
            
            # 如果最大的 section 有 >= 3 个子元素，说明它是包裹层
            if best and best_count >= 3:
                print(f"  [i] 检测到包裹型结构，下钻到内部 (内含 {best_count} 个子元素)")
                # 递归检查：内部是否还有包裹层
                return get_real_children(best)
        
        # 否则直接返回当前层的所有标签
        return direct_tags
    
    content_elements = get_real_children(content_div)
    
    # 从 content_elements 中筛选 section 和 p（带装饰的 p 也可能是组件）
    top_sections = []
    for elem in content_elements:
        if elem.name in ("section", "p"):
            top_sections.append(elem)

    if not top_sections:
        print(f"  [⚠] 文章 {article_id} 中未找到可提取的组件元素")
        return []

    print(f"  [i] 找到 {len(top_sections)} 个候选组件元素")

    widgets = []
    widget_index = 0

    for section in top_sections:
        # 过滤规则 1：启发式关键词过滤
        if contains_filter_keywords(section):
            continue

        # 过滤规则 2：纯文本段落不入库
        if is_pure_text_section(section):
            continue

        # 过滤规则 3：空白或极短的 section 不入库
        text_content = section.get_text(strip=True)
        if len(text_content) < 2 and not section.find("img"):
            continue

        widget_index += 1
        widget_html = str(section)

        widgets.append({
            "html": widget_html,
            "article_id": article_id,
            "widget_index": widget_index,
            "text_preview": text_content[:80] if text_content else "(图片/装饰组件)",
            "html_length": len(widget_html),
        })

    print(f"  [✓] 提取了 {len(widgets)} 个装饰性挂件（过滤了 {len(top_sections) - len(widgets)} 个）")
    return widgets


def dedupe_nested_sections(sections: list[Tag]) -> list[Tag]:
    """
    去重嵌套的 section：如果 A 是 B 的祖先，则只保留 A。

    Args:
        sections: section 列表

    Returns:
        去重后的 section 列表
    """
    result = []
    for sec in sections:
        is_descendant = False
        for other in sections:
            if sec != other and sec in other.descendants:
                is_descendant = True
                break
        if not is_descendant:
            result.append(sec)
    return result


# ============================================================
# Step 3：图片下载与路径替换
# ============================================================

def download_images_in_widget(widget_html: str, article_id: str,
                              widget_index: int) -> str:
    """
    下载挂件中的所有图片到本地，并替换 src 为本地相对路径。

    Args:
        widget_html: 挂件 HTML 字符串
        article_id: 文章 ID
        widget_index: 挂件序号

    Returns:
        替换图片路径后的 HTML 字符串
    """
    soup = BeautifulSoup(widget_html, "lxml")
    images = soup.find_all("img")

    if not images:
        return widget_html

    for img_idx, img in enumerate(images, 1):
        src = img.get("src") or img.get("data-src")
        if not src:
            continue

        # 构建本地文件名
        # 从 URL 推断扩展名
        ext = ".jpg"  # 默认 jpg
        parsed = urllib.parse.urlparse(src)
        path_lower = parsed.path.lower()
        if path_lower.endswith(".png"):
            ext = ".png"
        elif path_lower.endswith(".gif"):
            ext = ".gif"
        elif path_lower.endswith(".webp"):
            ext = ".webp"

        local_filename = f"{article_id}_w{widget_index:03d}_img{img_idx:02d}{ext}"
        local_path = os.path.join(RAW_IMAGES_DIR, local_filename)
        relative_path = f"images/{local_filename}"

        # 下载图片
        try:
            img_response = requests.get(src, headers=HEADERS, timeout=15)
            img_response.raise_for_status()
            with open(local_path, "wb") as f:
                f.write(img_response.content)
            print(f"    [img] 已下载: {local_filename} ({len(img_response.content)} 字节)")
        except Exception as e:
            print(f"    [img] 下载失败: {src[:60]}... -> {e}")
            # 保留原始 URL
            continue

        # 替换 src
        img["src"] = relative_path
        # 同时处理 data-src（微信懒加载属性）
        if img.get("data-src"):
            img["data-src"] = relative_path

    # 返回修改后的 HTML（只取 body 内容，去掉 lxml 自动添加的 html/body 标签）
    body = soup.find("body")
    if body:
        return "".join(str(child) for child in body.children)
    return str(soup)


# ============================================================
# Step 4：保存 Raw HTML 挂件文件
# ============================================================

def save_widget(widget_html: str, article_id: str, widget_index: int) -> str:
    """
    将单个挂件的 HTML 保存为独立文件。

    文件名格式：{article_id}_widget_{序号}.html

    Args:
        widget_html: 挂件 HTML 字符串
        article_id: 文章 ID
        widget_index: 挂件序号

    Returns:
        保存的文件路径
    """
    filename = f"{article_id}_widget_{widget_index:03d}.html"
    filepath = os.path.join(RAW_WIDGETS_DIR, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(widget_html)

    return filepath


# ============================================================
# Step 5：支持从本地 HTML 文件提取（手动备选方案）
# ============================================================

def process_local_html(html_path: str) -> list[dict]:
    """
    从本地保存的 HTML 文件中提取挂件。
    适用于手动在浏览器中"另存为"的情况（反爬失败时的备选方案）。

    Args:
        html_path: 本地 HTML 文件路径

    Returns:
        提取的挂件列表
    """
    if not os.path.exists(html_path):
        print(f"[✗] 文件不存在: {html_path}")
        return []

    # 从文件名生成 article_id
    basename = os.path.splitext(os.path.basename(html_path))[0]
    article_id = hashlib.md5(basename.encode("utf-8")).hexdigest()[:8]

    with open(html_path, "r", encoding="utf-8") as f:
        html = f.read()

    print(f"[...] 处理本地文件: {html_path} (article_id: {article_id})")
    return extract_widgets_from_html(html, article_id)


# ============================================================
# 完整的收割流水线
# ============================================================

def harvest_from_urls(urls_path: str = URLS_PATH,
                      download_images: bool = True,
                      delay: float = None) -> dict:
    """
    从 urls.txt 批量提取微信文章中的装饰性挂件。

    完整流程：
    1. 读取 URL 列表
    2. 逐篇下载 HTML
    3. 从每篇文章提取挂件
    4. 下载挂件中的图片（可选）
    5. 保存挂件到 raw_widgets/

    Args:
        urls_path: URL 文件路径
        download_images: 是否下载图片
        delay: 请求延迟（秒），None 则使用随机延迟

    Returns:
        统计信息字典
    """
    import random

    print("=" * 60)
    print("  XiumiFlow AI - 收割机 (The Harvester)")
    print("=" * 60)

    # 确保目录存在
    ensure_dirs()

    # 加载 URL
    urls = load_urls(urls_path)
    if not urls:
        print("[✗] 没有可处理的 URL")
        return {"total_urls": 0, "total_widgets": 0}

    stats = {
        "total_urls": len(urls),
        "success_urls": 0,
        "failed_urls": 0,
        "total_widgets": 0,
        "total_images": 0,
        "widgets_per_article": {},
    }

    all_widgets = []

    for i, url in enumerate(urls, 1):
        print(f"\n{'─' * 50}")
        print(f"  [{i}/{len(urls)}] 处理文章...")
        print(f"  URL: {url[:80]}...")

        article_id = url_to_article_id(url)
        print(f"  Article ID: {article_id}")

        # 检查是否已下载
        cached_page = os.path.join(RAW_PAGES_DIR, f"{article_id}.html")
        if os.path.exists(cached_page):
            print(f"  [i] 使用缓存页面: {cached_page}")
            with open(cached_page, "r", encoding="utf-8") as f:
                html = f.read()
        else:
            # 下载页面
            html = download_page(url, article_id)
            if not html:
                stats["failed_urls"] += 1
                continue

            # 添加延迟（防反爬）
            if i < len(urls):
                wait = delay or random.uniform(REQUEST_DELAY_MIN, REQUEST_DELAY_MAX)
                print(f"  [zzz] 等待 {wait:.1f} 秒...")
                time.sleep(wait)

        stats["success_urls"] += 1

        # 提取挂件
        widgets = extract_widgets_from_html(html, article_id)
        stats["widgets_per_article"][article_id] = len(widgets)

        # 处理每个挂件
        for w in widgets:
            widget_html = w["html"]

            # 下载图片（如果启用）
            if download_images:
                widget_html = download_images_in_widget(
                    widget_html, w["article_id"], w["widget_index"]
                )

            # 保存挂件文件
            filepath = save_widget(widget_html, w["article_id"], w["widget_index"])
            w["saved_path"] = filepath
            print(f"    [✓] 已保存挂件: {os.path.basename(filepath)}")
            print(f"        预览: {w['text_preview'][:50]}...")

        all_widgets.extend(widgets)
        stats["total_widgets"] += len(widgets)

    # 统计图片数量
    if os.path.exists(RAW_IMAGES_DIR):
        stats["total_images"] = len([
            f for f in os.listdir(RAW_IMAGES_DIR)
            if os.path.isfile(os.path.join(RAW_IMAGES_DIR, f))
        ])

    # 打印汇总
    print(f"\n{'=' * 60}")
    print(f"  ✅ 收割完成！")
    print(f"  📊 统计:")
    print(f"     文章总数: {stats['total_urls']}")
    print(f"     成功下载: {stats['success_urls']}")
    print(f"     下载失败: {stats['failed_urls']}")
    print(f"     提取挂件: {stats['total_widgets']} 个")
    print(f"     下载图片: {stats['total_images']} 张")
    print(f"  📁 输出目录: {RAW_WIDGETS_DIR}")
    print(f"{'=' * 60}")

    return stats


def harvest_from_local(directory: str = RAW_PAGES_DIR,
                       download_images: bool = False) -> dict:
    """
    从本地已保存的 HTML 文件批量提取挂件。
    适用于手动下载的场景。

    Args:
        directory: 包含 HTML 文件的目录
        download_images: 是否下载图片

    Returns:
        统计信息字典
    """
    print("=" * 60)
    print("  XiumiFlow AI - 收割机 (本地模式)")
    print("=" * 60)

    ensure_dirs()

    html_files = [
        f for f in os.listdir(directory)
        if f.endswith(".html") or f.endswith(".htm")
    ]

    if not html_files:
        print(f"[✗] 目录 {directory} 中没有 HTML 文件")
        return {"total_files": 0, "total_widgets": 0}

    print(f"[✓] 找到 {len(html_files)} 个 HTML 文件")

    stats = {
        "total_files": len(html_files),
        "total_widgets": 0,
    }

    for i, filename in enumerate(html_files, 1):
        filepath = os.path.join(directory, filename)
        print(f"\n[{i}/{len(html_files)}] 处理: {filename}")

        widgets = process_local_html(filepath)

        for w in widgets:
            widget_html = w["html"]

            if download_images:
                widget_html = download_images_in_widget(
                    widget_html, w["article_id"], w["widget_index"]
                )

            save_path = save_widget(widget_html, w["article_id"], w["widget_index"])
            print(f"  [✓] 已保存: {os.path.basename(save_path)}")

        stats["total_widgets"] += len(widgets)

    print(f"\n{'=' * 60}")
    print(f"  ✅ 本地收割完成！共提取 {stats['total_widgets']} 个挂件")
    print(f"{'=' * 60}")

    return stats


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="XiumiFlow AI Harvester - 从微信公众号文章中提取装饰性 HTML 组件"
    )
    parser.add_argument(
        "--mode", choices=["url", "local"], default="url",
        help="运行模式: url=从urls.txt下载并提取, local=从raw_pages/本地文件提取"
    )
    parser.add_argument(
        "--urls-file", default=URLS_PATH,
        help="URL 列表文件路径 (默认: urls.txt)"
    )
    parser.add_argument(
        "--local-dir", default=RAW_PAGES_DIR,
        help="本地 HTML 文件目录 (默认: raw_pages/)"
    )
    parser.add_argument(
        "--no-images", action="store_true",
        help="跳过图片下载"
    )
    parser.add_argument(
        "--delay", type=float, default=None,
        help="请求间隔秒数 (默认: 随机 2-5 秒)"
    )
    parser.add_argument(
        "--file", type=str, default=None,
        help="处理单个本地 HTML 文件"
    )

    args = parser.parse_args()

    if args.file:
        # 处理单个文件
        ensure_dirs()
        widgets = process_local_html(args.file)
        for w in widgets:
            widget_html = w["html"]
            if not args.no_images:
                widget_html = download_images_in_widget(
                    widget_html, w["article_id"], w["widget_index"]
                )
            save_path = save_widget(widget_html, w["article_id"], w["widget_index"])
            print(f"  [✓] 已保存: {os.path.basename(save_path)}")
        print(f"\n共提取 {len(widgets)} 个挂件")
    elif args.mode == "url":
        harvest_from_urls(
            urls_path=args.urls_file,
            download_images=not args.no_images,
            delay=args.delay,
        )
    elif args.mode == "local":
        harvest_from_local(
            directory=args.local_dir,
            download_images=not args.no_images,
        )
