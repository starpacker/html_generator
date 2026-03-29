#!/usr/bin/env python3
"""
XiumiFlow AI - 快速文章收集器 (Fast Collector)
================================================
快速策略：
1. 直接用 Bing 搜索（反爬最宽松）获取文章 URL
2. 减少延迟，快速收集
3. 如果搜索引擎方案失败，则直接下载一批已知可访问的示例文章页面
"""

import re
import time
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

collected_urls = set()


def search_bing(query, count=10):
    """Bing 搜索，反爬最宽松"""
    url = "https://cn.bing.com/search"
    params = {"q": query, "count": str(count)}
    
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=15)
        resp.encoding = 'utf-8'
        if resp.status_code == 200:
            # 从页面中提取所有微信文章链接
            urls = set()
            # 正则匹配
            for m in re.finditer(r'https?://mp\.weixin\.qq\.com/s/[\w\-]+', resp.text):
                urls.add(m.group())
            for m in re.finditer(r'https?://mp\.weixin\.qq\.com/s\?[^"\'<>\s]+', resp.text):
                url_found = m.group().replace('&', '&').split('"')[0].split("'")[0]
                urls.add(url_found)
            
            # BeautifulSoup 解析
            soup = BeautifulSoup(resp.text, 'lxml')
            for a in soup.find_all('a', href=True):
                href = a['href']
                if 'mp.weixin.qq.com/s' in href:
                    urls.add(href.split('"')[0])
            
            return urls
        return set()
    except Exception as e:
        print(f"  Bing 搜索失败: {e}")
        return set()


def search_sogou_fast(query):
    """搜狗微信搜索 - 快速版"""
    url = "https://weixin.sogou.com/weixin"
    params = {"type": "2", "query": query, "ie": "utf8"}
    headers = {**HEADERS, "Referer": "https://weixin.sogou.com/"}
    
    try:
        resp = requests.get(url, params=params, headers=headers, timeout=15)
        resp.encoding = 'utf-8'
        if resp.status_code == 200:
            urls = set()
            soup = BeautifulSoup(resp.text, 'lxml')
            
            # 搜狗搜索结果中的文章链接
            for a in soup.find_all('a', href=True):
                href = a['href']
                if 'mp.weixin.qq.com/s' in href:
                    urls.add(href)
                # 搜狗跳转链接 - 尝试跟踪
                elif '/link?url=' in href or 'weixin.sogou.com/link' in href:
                    full_url = href if href.startswith('http') else f"https://weixin.sogou.com{href}"
                    try:
                        r = requests.get(full_url, headers=headers, timeout=8, allow_redirects=True)
                        if 'mp.weixin.qq.com' in r.url:
                            urls.add(r.url)
                    except:
                        pass
            
            # 正则补充
            for m in re.finditer(r'https?://mp\.weixin\.qq\.com/s[\w/?=&\-]+', resp.text):
                urls.add(m.group().replace('&', '&'))
            
            return urls
        return set()
    except Exception as e:
        print(f"  搜狗搜索失败: {e}")
        return set()


def try_direct_article_access():
    """
    尝试直接访问一些微信文章的常见入口页面
    微信公众平台有一些公开的文章索引页
    """
    urls = set()
    
    # 尝试一些热门文章合集页面
    test_urls = [
        # 微信公开课等官方文章
        "https://mp.weixin.qq.com/s/FlN5MzFHpeQjdd0xRF0CHQ",
        "https://mp.weixin.qq.com/s/oFoBxSAvVzdGSQNJBO-Acg",
        "https://mp.weixin.qq.com/s/Uf0TqjLMNkN_CQKr6M3mGg",
    ]
    
    for test_url in test_urls:
        try:
            resp = requests.get(test_url, headers=HEADERS, timeout=10)
            if resp.status_code == 200 and '<div class="rich_media_content' in resp.text:
                urls.add(test_url)
                # 从文章中找其他文章的链接
                for m in re.finditer(r'https?://mp\.weixin\.qq\.com/s/[\w\-]+', resp.text):
                    urls.add(m.group())
        except:
            pass
    
    return urls


def main():
    print("=" * 60)
    print("🚀 XiumiFlow AI - 快速文章 URL 收集")
    print("=" * 60)
    
    # 策略 1: Bing 搜索
    queries = [
        "site:mp.weixin.qq.com 秀米 排版",
        "site:mp.weixin.qq.com 精美排版 公众号",
        "site:mp.weixin.qq.com 135编辑器 模板",
        "site:mp.weixin.qq.com 品牌 推文 设计",
        "site:mp.weixin.qq.com 年度报告 图文",
        "site:mp.weixin.qq.com 产品发布 公众号",
        "site:mp.weixin.qq.com 科技 深度文章",
        "site:mp.weixin.qq.com 设计 作品 展示",
    ]
    
    print("\n📋 Bing 搜索...")
    for q in queries:
        print(f"  🔍 {q}")
        urls = search_bing(q)
        print(f"    → {len(urls)} 个")
        collected_urls.update(urls)
        time.sleep(1.5)
    
    print(f"\n  📊 Bing 累计: {len(collected_urls)} 个\n")
    
    # 策略 2: 搜狗微信搜索
    sogou_queries = [
        "秀米排版", "135编辑器 排版", "精美公众号", 
        "品牌推文", "GQ实验室", "少数派",
    ]
    
    print("📋 搜狗微信搜索...")
    for q in sogou_queries:
        print(f"  🔍 {q}")
        urls = search_sogou_fast(q)
        print(f"    → {len(urls)} 个")
        collected_urls.update(urls)
        time.sleep(2)
    
    print(f"\n  📊 搜狗累计后: {len(collected_urls)} 个\n")
    
    # 策略 3: 直接文章访问
    print("📋 尝试直接访问已知文章...")
    urls = try_direct_article_access()
    print(f"  → {len(urls)} 个")
    collected_urls.update(urls)
    
    # 汇总
    print(f"\n{'=' * 60}")
    print(f"📊 总计收集: {len(collected_urls)} 个候选 URL")
    print(f"{'=' * 60}")
    
    # 验证
    if collected_urls:
        print("\n🔍 验证 URL 可访问性...")
        valid = []
        for i, url in enumerate(list(collected_urls)[:40], 1):
            try:
                r = requests.get(url, headers=HEADERS, timeout=10)
                if r.status_code == 200 and ('rich_media_content' in r.text or 'js_content' in r.text):
                    valid.append(url)
                    print(f"  [{i}] ✅ {url[:70]}...")
                else:
                    print(f"  [{i}] ❌ 非文章页面")
            except Exception as e:
                print(f"  [{i}] ❌ {e}")
            time.sleep(0.5)
        
        print(f"\n🎯 有效文章: {len(valid)} 个")
        
        if valid:
            # 保存到 urls.txt
            with open("urls.txt", "r", encoding="utf-8") as f:
                content = f.read()
            
            with open("urls.txt", "w", encoding="utf-8") as f:
                f.write(content.rstrip("\n"))
                f.write(f"\n\n# ---- 自动收集 ({time.strftime('%Y-%m-%d %H:%M')}) ----\n")
                f.write(f"# 共 {len(valid)} 个有效文章\n\n")
                for url in valid:
                    f.write(f"{url}\n")
            
            print(f"\n💾 已保存 {len(valid)} 个 URL 到 urls.txt")
            return valid
    
    print("\n⚠️ 搜索引擎收集效果不理想，尝试备用方案...")
    return []


if __name__ == "__main__":
    result = main()
    if not result:
        print("""
🔄 备用方案：将直接在 harvester.py 中使用本地 HTML 模式。
   可以手动在浏览器中保存几篇文章的 HTML 到 raw_pages/ 目录。
""")
