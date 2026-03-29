# -*- coding: utf-8 -*-
"""
XiumiFlow AI - 智能爬虫 v2 (Smart Crawler)
=============================================

增强版公众号文章爬虫，支持：
1. 多源搜索（Bing + Sogou + 直接URL）
2. 文章质量评估（装饰组件密度、CSS 复杂度）
3. 智能挂件提取（改进的启发式过滤）
4. 批量处理 + 断点续传
5. 去重（URL + 内容指纹）

使用方法：
    python smart_crawler.py                    # 使用预设关键词搜索
    python smart_crawler.py --urls urls.txt    # 从文件读取URL
    python smart_crawler.py --keyword "设计"   # 指定搜索关键词
"""

import hashlib
import json
import os
import re
import sys
import time
import random
from typing import Optional
from urllib.parse import quote_plus, urlparse, parse_qs

import requests
from bs4 import BeautifulSoup, Tag

from xiumiflow.config.config import (
    RAW_PAGES_DIR, RAW_WIDGETS_DIR, DATA_DIR, LOGS_DIR,
    CRAWLER_HEADERS, CRAWLER_REQUEST_TIMEOUT, CRAWLER_RATE_LIMIT_DELAY,
)
from xiumiflow.config.logger import get_logger

log = get_logger("crawler")

# ============================================================
# 配置
# ============================================================

RAW_IMAGES_DIR = os.path.join(RAW_WIDGETS_DIR, "images")
URLS_PATH = os.path.join(DATA_DIR, "urls.txt")
CRAWL_LOG_PATH = os.path.join(LOGS_DIR, "crawl_log.json")

for d in [RAW_PAGES_DIR, RAW_WIDGETS_DIR, RAW_IMAGES_DIR]:
    os.makedirs(d, exist_ok=True)

# 微信 UA
WECHAT_UA = (
    "Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro Build/UQ1A.240205.002) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/122.0.6261.119 "
    "Mobile Safari/537.36 MicroMessenger/8.0.47.2560(0x28002F35) "
    "Process/toolsmp WeChat/arm64 Weixin NetType/WIFI Language/zh_CN ABI/arm64"
)

HEADERS = {
    "User-Agent": WECHAT_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

# 搜索关键词 —— 覆盖多种排版精美的公众号类型（Phase 6 扩充）
SEARCH_KEYWORDS = [
    # 设计类（排版最精美）
    "秀米排版 公众号 精美",
    "135编辑器 公众号 模板",
    "公众号排版 设计感",
    "微信公众号 精美排版 推文",
    "公众号排版 渐变 卡片",
    "秀米 公众号 模板 2026",
    # 品牌类（设计投入大）
    "品牌发布 公众号 推文",
    "新品上市 公众号 推送",
    "品牌营销 公众号 精美设计",
    # 教育/知识类（结构清晰）
    "知识科普 公众号 图文",
    "干货分享 公众号 排版",
    "教育培训 公众号 精美推文",
    # 生活方式类（视觉丰富）
    "美食推荐 公众号 精美",
    "旅行攻略 公众号 排版",
    "生活方式 公众号 设计",
    # 科技类
    "科技资讯 公众号 推送",
    "AI 人工智能 公众号",
    "互联网 科技 公众号 排版",
    # 节日/活动类（装饰最丰富）
    "节日祝福 公众号 排版",
    "活动推广 公众号 精美",
    "招聘 公众号 创意排版",
    # 医疗/健康类（结构化强）
    "健康科普 公众号 排版",
    "中医养生 公众号 精美",
]

# 过滤关键词（文末固定模块，非排版组件）
FILTER_KEYWORDS = [
    "二维码", "扫码", "关注", "长按识别", "阅读原文",
    "原创声明", "版权声明", "原文链接", "点击阅读",
    "微信号", "公众号", "欢迎关注", "转载请",
    "点赞", "在看", "分享", "收藏",
    "商务合作", "广告", "投稿",
]

# 装饰性 CSS 属性
DECORATIVE_CSS = [
    "border", "border-top", "border-bottom", "border-left", "border-right",
    "background", "background-color", "background-image",
    "box-shadow", "border-radius", "gradient",
    "linear-gradient", "radial-gradient",
]


# ============================================================
# 搜索引擎
# ============================================================

def search_bing(keyword: str, max_results: int = 10) -> list[str]:
    """通过 Bing 搜索微信公众号文章"""
    query = f"site:mp.weixin.qq.com {keyword}"
    url = f"https://www.bing.com/search?q={quote_plus(query)}&count={max_results}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    urls = []
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "mp.weixin.qq.com" in href and "/s" in href:
                    urls.append(href)
            # 也从文本中提取
            for match in re.findall(r'https?://mp\.weixin\.qq\.com/s[^\s"\'<>]+', resp.text):
                if match not in urls:
                    urls.append(match)
    except Exception as e:
        print(f"  [Bing] 搜索失败: {e}")

    return urls[:max_results]


def search_sogou(keyword: str, max_results: int = 10) -> list[str]:
    """通过搜狗微信搜索"""
    url = f"https://weixin.sogou.com/weixin?type=2&query={quote_plus(keyword)}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    urls = []
    try:
        resp = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        if resp.status_code == 200:
            for match in re.findall(r'https?://mp\.weixin\.qq\.com/s[^\s"\'<>]+', resp.text):
                clean = match.replace("&amp;", "&")
                if clean not in urls:
                    urls.append(clean)
    except Exception as e:
        print(f"  [Sogou] 搜索失败: {e}")

    return urls[:max_results]


def search_baidu(keyword: str, max_results: int = 10) -> list[str]:
    """通过百度搜索微信公众号文章（Phase 6 新增）"""
    query = f"site:mp.weixin.qq.com {keyword}"
    url = f"https://www.baidu.com/s?wd={quote_plus(query)}&rn={max_results}"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Cookie": "BAIDUID=random_id",
    }

    urls = []
    try:
        resp = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
        if resp.status_code == 200:
            # 百度搜索结果中的微信链接
            for match in re.findall(r'https?://mp\.weixin\.qq\.com/s[^\s"\'<>&]+', resp.text):
                clean = match.replace("&amp;", "&")
                if clean not in urls:
                    urls.append(clean)
            # 百度跳转链接中可能包含微信URL
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "mp.weixin.qq.com" in href:
                    urls.append(href)
    except Exception as e:
        print(f"  [Baidu] 搜索失败: {e}")

    return urls[:max_results]


def search_google(keyword: str, max_results: int = 10) -> list[str]:
    """通过 Google 搜索微信公众号文章（Phase 6 新增）"""
    query = f"site:mp.weixin.qq.com {keyword}"
    url = f"https://www.google.com/search?q={quote_plus(query)}&num={max_results}&hl=zh-CN"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    urls = []
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code == 200:
            for match in re.findall(r'https?://mp\.weixin\.qq\.com/s[^\s"\'<>&]+', resp.text):
                clean = match.replace("&amp;", "&")
                if clean not in urls:
                    urls.append(clean)
    except Exception as e:
        print(f"  [Google] 搜索失败: {e}")

    return urls[:max_results]


def collect_urls(keywords: list[str] = None, max_per_keyword: int = 5) -> list[str]:
    """
    从多个搜索引擎收集微信文章 URL。
    
    Returns:
        去重后的 URL 列表
    """
    if keywords is None:
        keywords = SEARCH_KEYWORDS

    all_urls = set()
    
    # 从现有 urls.txt 加载已有 URL
    if os.path.exists(URLS_PATH):
        with open(URLS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "mp.weixin.qq.com" in line:
                    all_urls.add(line)
        print(f"[URL] 已有 {len(all_urls)} 个 URL")

    new_count = 0
    for i, kw in enumerate(keywords):
        print(f"\n[URL] ({i+1}/{len(keywords)}) 搜索: {kw}")

        # Bing
        bing_urls = search_bing(kw, max_per_keyword)
        for u in bing_urls:
            if u not in all_urls:
                all_urls.add(u)
                new_count += 1
        print(f"  Bing: +{len(bing_urls)} URLs")

        # Sogou
        sogou_urls = search_sogou(kw, max_per_keyword)
        for u in sogou_urls:
            if u not in all_urls:
                all_urls.add(u)
                new_count += 1
        print(f"  Sogou: +{len(sogou_urls)} URLs")

        # Baidu (Phase 6)
        baidu_urls = search_baidu(kw, max_per_keyword)
        for u in baidu_urls:
            if u not in all_urls:
                all_urls.add(u)
                new_count += 1
        print(f"  Baidu: +{len(baidu_urls)} URLs")

        # Google (Phase 6, 可能被墙)
        try:
            google_urls = search_google(kw, max_per_keyword)
            for u in google_urls:
                if u not in all_urls:
                    all_urls.add(u)
                    new_count += 1
            print(f"  Google: +{len(google_urls)} URLs")
        except Exception:
            print(f"  Google: 跳过 (不可用)")

        # 防反爬延迟
        time.sleep(random.uniform(2, 4))

    print(f"\n[URL] 总计 {len(all_urls)} 个 URL (新增 {new_count})")

    # 保存到 urls.txt
    with open(URLS_PATH, "w", encoding="utf-8") as f:
        f.write(f"# XiumiFlow AI - URL 池\n")
        f.write(f"# 更新时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"# 总计: {len(all_urls)} 个\n\n")
        for u in sorted(all_urls):
            f.write(u + "\n")

    return list(all_urls)


# ============================================================
# 文章下载与解析
# ============================================================

def download_article(url: str) -> Optional[str]:
    """下载微信文章 HTML"""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20, allow_redirects=True)
        if resp.status_code == 200:
            resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
    except Exception as e:
        print(f"  下载失败: {e}")
    return None


def extract_article_content(html: str) -> Optional[Tag]:
    """提取文章主体内容区域"""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find("div", id="js_content")
    if not content:
        content = soup.find("div", class_="rich_media_content")
    return content


def _has_decorative_style(element: Tag) -> bool:
    """判断元素是否包含装饰性 CSS"""
    style = element.get("style", "")
    if not style:
        return False
    style_lower = style.lower()
    return any(prop in style_lower for prop in DECORATIVE_CSS)


def _contains_filter_keyword(element: Tag) -> bool:
    """判断元素是否包含过滤关键词"""
    text = element.get_text(strip=True)
    return any(kw in text for kw in FILTER_KEYWORDS)


def _count_decorative_depth(element: Tag) -> int:
    """计算装饰性 CSS 的嵌套深度"""
    count = 0
    for child in element.find_all(True):
        if _has_decorative_style(child):
            count += 1
    return count


def score_widget(element: Tag) -> float:
    """
    评估一个 HTML 片段作为"挂件"的质量分数。(Phase 6 升级版)
    
    评分标准：
    - 有装饰性 CSS: +2
    - 嵌套层数 > 2: +1
    - 有 background-image/gradient: +2
    - 有 box-shadow: +1
    - 有 border-radius: +1
    - 文本长度适中 (10-500字): +1
    - 包含过滤关键词: -5
    - 纯文本无样式: -3
    
    Phase 6 新增评分维度：
    - 多色彩使用 (>3种颜色): +2
    - 有 transform/animation: +1.5
    - 有 flexbox/grid 布局: +1
    - 嵌套 section 层数 >= 3: +1.5
    - 有 SVG 或 emoji 装饰: +1
    - HTML 结构复杂度适中 (200-5000字符): +1
    - 过于简单 (<100字符): -2
    - 过于复杂 (>10000字符): -1
    """
    score = 0.0
    style = element.get("style", "").lower()
    text = element.get_text(strip=True)
    html_str = str(element)
    html_lower = html_str.lower()

    # === 原有正面因素 ===
    if _has_decorative_style(element):
        score += 2
    if _count_decorative_depth(element) > 2:
        score += 1
    if "gradient" in html_lower:
        score += 2
    if "box-shadow" in html_lower:
        score += 1
    if "border-radius" in html_lower:
        score += 1
    if 10 < len(text) < 500:
        score += 1

    # === Phase 6 新增正面因素 ===
    
    # 多色彩使用
    color_matches = re.findall(r'#[0-9a-fA-F]{3,8}', html_str)
    unique_colors = set(c.lower() for c in color_matches)
    if len(unique_colors) >= 4:
        score += 2
    elif len(unique_colors) >= 2:
        score += 1

    # CSS transform/animation (高级视觉效果)
    if "transform" in html_lower and "perspective" not in html_lower:
        score += 1.5
    
    # Flexbox/Grid 布局 (现代布局)
    if "display: flex" in html_lower or "display:flex" in html_lower:
        score += 1
    if "display: grid" in html_lower or "display:grid" in html_lower:
        score += 1
    
    # 嵌套 section 层数
    section_count = html_lower.count("<section")
    if section_count >= 5:
        score += 1.5
    elif section_count >= 3:
        score += 0.5
    
    # SVG 或 emoji 装饰
    emoji_pattern = re.compile(
        "[\U0001F300-\U0001F9FF\u2600-\u26FF\u2700-\u27BF\u2B50\u2728\u2764\u2665"
        "\u2666\u2660\u2663\u25C6\u25B6\u25CF\u2022\u2605\u2606\u2726\u2727\u2756]"
    )
    if emoji_pattern.search(text) or "<svg" in html_lower:
        score += 1
    
    # HTML 结构复杂度
    html_len = len(html_str)
    if 200 <= html_len <= 5000:
        score += 1
    elif html_len < 100:
        score -= 2
    elif html_len > 10000:
        score -= 1

    # === 原有负面因素 ===
    if _contains_filter_keyword(element):
        score -= 5
    if len(text) > 0 and not _has_decorative_style(element) and _count_decorative_depth(element) == 0:
        score -= 3
    if len(text) == 0 and len(html_str) < 50:
        score -= 2

    return score


def extract_widgets(content: Tag, article_id: str, min_score: float = 1.0) -> list[dict]:
    """
    从文章内容中提取高质量挂件。
    
    Returns:
        [{"html": str, "score": float, "filename": str}, ...]
    """
    widgets = []
    sections = content.find_all("section", recursive=False)

    if not sections:
        # 有些文章直接用 <p> 和 <div>
        sections = content.find_all(["section", "div"], recursive=False)

    for i, section in enumerate(sections, 1):
        score = score_widget(section)
        if score >= min_score:
            filename = f"{article_id}_widget_{i:03d}.html"
            widgets.append({
                "html": str(section),
                "score": score,
                "filename": filename,
                "text_preview": section.get_text(strip=True)[:80],
            })

    # 按分数排序
    widgets.sort(key=lambda w: w["score"], reverse=True)
    return widgets


# ============================================================
# 文章质量评估 (Phase 6 新增)
# ============================================================

def score_article_quality(content: Tag) -> dict:
    """
    评估整篇文章的排版质量，用于优先处理高质量文章。(Phase 6 新增)
    
    Returns:
        {
            "score": float,          # 总分 (0-100)
            "widget_count": int,     # 潜在挂件数
            "color_richness": int,   # 颜色丰富度
            "layout_complexity": str, # 布局复杂度 (simple/medium/rich)
            "has_gradient": bool,
            "has_shadow": bool,
            "has_animation": bool,
            "section_depth": int,    # 最大嵌套深度
            "recommendation": str,   # 推荐等级 (A/B/C/D)
        }
    """
    html_str = str(content)
    html_lower = html_str.lower()
    
    score = 0.0
    
    # 1. 挂件数量 (越多越好，上限 20)
    sections = content.find_all("section", recursive=False)
    widget_count = len(sections)
    score += min(widget_count * 2, 20)
    
    # 2. 颜色丰富度
    colors = set(re.findall(r'#[0-9a-fA-F]{3,8}', html_str))
    color_richness = len(colors)
    score += min(color_richness * 0.5, 15)
    
    # 3. 渐变效果
    gradient_count = html_lower.count("gradient")
    has_gradient = gradient_count > 0
    score += min(gradient_count * 2, 10)
    
    # 4. 阴影效果
    shadow_count = html_lower.count("box-shadow")
    has_shadow = shadow_count > 0
    score += min(shadow_count * 1.5, 8)
    
    # 5. 圆角
    radius_count = html_lower.count("border-radius")
    score += min(radius_count * 0.5, 5)
    
    # 6. Flexbox 布局
    flex_count = html_lower.count("display: flex") + html_lower.count("display:flex")
    score += min(flex_count * 1, 10)
    
    # 7. 嵌套深度
    def _max_depth(tag, depth=0):
        max_d = depth
        for child in tag.find_all("section", recursive=False):
            max_d = max(max_d, _max_depth(child, depth + 1))
        return max_d
    section_depth = _max_depth(content)
    score += min(section_depth * 2, 10)
    
    # 8. Transform/Animation
    has_animation = "transform" in html_lower or "animation" in html_lower
    if has_animation:
        score += 5
    
    # 9. 背景图片
    bg_img_count = html_lower.count("background-image")
    score += min(bg_img_count * 1.5, 8)
    
    # 10. 文本内容适中
    text = content.get_text(strip=True)
    if 200 < len(text) < 5000:
        score += 5
    
    # 布局复杂度分级
    if score >= 50:
        layout_complexity = "rich"
    elif score >= 25:
        layout_complexity = "medium"
    else:
        layout_complexity = "simple"
    
    # 推荐等级
    if score >= 60:
        recommendation = "A"
    elif score >= 40:
        recommendation = "B"
    elif score >= 20:
        recommendation = "C"
    else:
        recommendation = "D"
    
    return {
        "score": round(score, 1),
        "widget_count": widget_count,
        "color_richness": color_richness,
        "layout_complexity": layout_complexity,
        "has_gradient": has_gradient,
        "has_shadow": has_shadow,
        "has_animation": has_animation,
        "section_depth": section_depth,
        "recommendation": recommendation,
    }


# ============================================================
# 图片下载
# ============================================================

def download_widget_images(html: str, article_id: str) -> str:
    """下载挂件中的图片到本地，替换 src"""
    soup = BeautifulSoup(html, "html.parser")

    for img in soup.find_all("img"):
        src = img.get("data-src") or img.get("src") or ""
        if not src or src.startswith("data:"):
            continue

        # 生成本地文件名
        img_hash = hashlib.md5(src.encode()).hexdigest()[:8]
        ext = ".jpg"  # 微信图片默认 jpg
        if ".png" in src:
            ext = ".png"
        elif ".gif" in src:
            ext = ".gif"
        local_name = f"{article_id}_{img_hash}{ext}"
        local_path = os.path.join(RAW_IMAGES_DIR, local_name)

        # 下载图片
        if not os.path.exists(local_path):
            try:
                resp = requests.get(src, headers=HEADERS, timeout=10)
                if resp.status_code == 200:
                    with open(local_path, "wb") as f:
                        f.write(resp.content)
            except Exception:
                pass

        # 替换 src
        img["src"] = f"images/{local_name}"
        if img.get("data-src"):
            del img["data-src"]

    return str(soup)


# ============================================================
# 主流程
# ============================================================

def process_article(url: str, existing_ids: set = None) -> dict:
    """
    处理单篇文章：下载 → 解析 → 提取挂件 → 保存。
    
    Returns:
        {"url": str, "article_id": str, "widgets": int, "status": str}
    """
    if existing_ids is None:
        existing_ids = set()

    # 生成文章 ID
    article_id = hashlib.md5(url.encode()).hexdigest()[:8]

    if article_id in existing_ids:
        return {"url": url, "article_id": article_id, "widgets": 0, "status": "skip_duplicate"}

    print(f"\n  [文章] {article_id} - {url[:80]}...")

    # 下载
    html = download_article(url)
    if not html:
        return {"url": url, "article_id": article_id, "widgets": 0, "status": "download_failed"}

    # 保存原始页面
    page_path = os.path.join(RAW_PAGES_DIR, f"{article_id}.html")
    with open(page_path, "w", encoding="utf-8") as f:
        f.write(html)

    # 提取内容区域
    content = extract_article_content(html)
    if not content:
        return {"url": url, "article_id": article_id, "widgets": 0, "status": "no_content"}

    # Phase 6: 文章质量评估
    quality = score_article_quality(content)
    print(f"  [质量] 评分: {quality['score']} ({quality['recommendation']}) "
          f"颜色: {quality['color_richness']} 布局: {quality['layout_complexity']}")
    
    # 跳过低质量文章 (D 级)
    if quality["recommendation"] == "D":
        print(f"  [跳过] 文章质量过低 (D级)，不提取挂件")
        return {"url": url, "article_id": article_id, "widgets": 0, 
                "status": "low_quality", "quality": quality}

    # 提取挂件
    widgets = extract_widgets(content, article_id)
    if not widgets:
        return {"url": url, "article_id": article_id, "widgets": 0, "status": "no_widgets"}

    # 保存挂件
    saved = 0
    for w in widgets:
        widget_path = os.path.join(RAW_WIDGETS_DIR, w["filename"])
        # 下载图片并替换路径
        processed_html = download_widget_images(w["html"], article_id)
        with open(widget_path, "w", encoding="utf-8") as f:
            f.write(processed_html)
        saved += 1

    print(f"  [文章] ✓ 提取 {saved} 个挂件 (最高分: {widgets[0]['score']:.1f})")

    return {"url": url, "article_id": article_id, "widgets": saved, "status": "success"}


def crawl_and_harvest(
    urls: list[str] = None,
    keywords: list[str] = None,
    max_articles: int = 20,
) -> dict:
    """
    完整的爬取+收割流程。
    
    Args:
        urls: 直接提供的 URL 列表
        keywords: 搜索关键词（如果 urls 为空则搜索）
        max_articles: 最大处理文章数
    
    Returns:
        {"total": int, "success": int, "widgets": int, "details": [...]}
    """
    print("=" * 60)
    print("  XiumiFlow AI - 智能爬虫 v2")
    print("=" * 60)

    # 收集 URL
    if not urls:
        if keywords:
            urls = collect_urls(keywords)
        else:
            # 从 urls.txt 读取
            urls = []
            if os.path.exists(URLS_PATH):
                with open(URLS_PATH, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith("#") and "mp.weixin.qq.com" in line:
                            urls.append(line)

    if not urls:
        print("[!] 没有可用的 URL，尝试搜索...")
        urls = collect_urls(SEARCH_KEYWORDS[:3])

    # 获取已处理的文章 ID
    existing_ids = set()
    for f in os.listdir(RAW_WIDGETS_DIR):
        if f.endswith(".html"):
            aid = f.split("_widget_")[0] if "_widget_" in f else ""
            if aid:
                existing_ids.add(aid)

    print(f"\n[爬虫] 待处理 {len(urls)} 篇文章 (已有 {len(existing_ids)} 篇)")

    # 处理文章
    results = []
    total_widgets = 0

    for i, url in enumerate(urls[:max_articles]):
        print(f"\n--- [{i+1}/{min(len(urls), max_articles)}] ---")
        result = process_article(url, existing_ids)
        results.append(result)
        total_widgets += result["widgets"]

        if result["status"] == "success":
            existing_ids.add(result["article_id"])

        # 防反爬延迟
        time.sleep(random.uniform(2, 5))

    # 统计
    success = sum(1 for r in results if r["status"] == "success")
    print(f"\n{'=' * 60}")
    print(f"  爬取完成!")
    print(f"  处理文章: {len(results)}")
    print(f"  成功: {success}")
    print(f"  新增挂件: {total_widgets}")
    print(f"  挂件总数: {len([f for f in os.listdir(RAW_WIDGETS_DIR) if f.endswith('.html')])}")
    print(f"{'=' * 60}")

    # 保存日志
    log = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": len(results),
        "success": success,
        "new_widgets": total_widgets,
        "details": results,
    }
    with open(CRAWL_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    return log


# ============================================================
# 命令行入口
# ============================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="XiumiFlow AI 智能爬虫")
    parser.add_argument("--urls", help="URL 文件路径")
    parser.add_argument("--keyword", help="搜索关键词")
    parser.add_argument("--max", type=int, default=20, help="最大文章数")
    parser.add_argument("--search-only", action="store_true", help="仅搜索URL不下载")
    args = parser.parse_args()

    if args.search_only:
        keywords = [args.keyword] if args.keyword else SEARCH_KEYWORDS[:5]
        urls = collect_urls(keywords)
        print(f"\n收集到 {len(urls)} 个 URL")
    elif args.urls:
        with open(args.urls, "r", encoding="utf-8") as f:
            urls = [l.strip() for l in f if l.strip() and not l.startswith("#") and "mp.weixin.qq.com" in l]
        crawl_and_harvest(urls=urls, max_articles=args.max)
    elif args.keyword:
        crawl_and_harvest(keywords=[args.keyword], max_articles=args.max)
    else:
        crawl_and_harvest(max_articles=args.max)
