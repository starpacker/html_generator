# -*- coding: utf-8 -*-
"""Quick script to inspect the HTML structure of downloaded articles."""
from bs4 import BeautifulSoup
import os

pages_dir = os.path.join(os.path.dirname(__file__), "raw_pages")

for fname in sorted(os.listdir(pages_dir))[:3]:
    fpath = os.path.join(pages_dir, fname)
    with open(fpath, "r", encoding="utf-8") as f:
        html = f.read()
    
    soup = BeautifulSoup(html, "lxml")
    content = soup.find("div", id="js_content")
    if not content:
        content = soup.find("div", class_="rich_media_content")
    
    print(f"\n{'='*60}")
    print(f"FILE: {fname} ({len(html)} bytes)")
    
    if not content:
        print("  NO content div found!")
        continue
    
    print(f"  Content div found: <{content.name} id={content.get('id','?')}>")
    
    # Direct children (tags only)
    children = [c for c in content.children if hasattr(c, "name") and c.name]
    print(f"  Direct children: {len(children)} tags")
    
    for i, child in enumerate(children[:8]):
        style_preview = str(child.get("style", ""))[:100]
        text_preview = child.get_text(strip=True)[:60]
        print(f"    [{i}] <{child.name}> style='{style_preview}'")
        print(f"         text: '{text_preview}'")
        
        # Sub-children
        sub = [s for s in child.children if hasattr(s, "name") and s.name]
        print(f"         sub-children: {len(sub)} tags")
        
        for j, sc in enumerate(sub[:5]):
            sc_style = str(sc.get("style", ""))[:80]
            sc_text = sc.get_text(strip=True)[:40]
            print(f"      [{j}] <{sc.name}> style='{sc_style}'")
            print(f"           text: '{sc_text}'")
            
            # Sub-sub children
            sub2 = [s2 for s2 in sc.children if hasattr(s2, "name") and s2.name]
            if sub2:
                print(f"           sub2: {len(sub2)} tags -> {[s2.name for s2 in sub2[:5]]}")
