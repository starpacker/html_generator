# -*- coding: utf-8 -*-
"""
Phase 7 图片生成样本文章
========================
主题：深海探索 — 人类最后的未知疆域
特点：
- 视觉感强的主题，适合 AI 生图
- 需要 2-4 张配图（深海生物、潜水器、海底地貌等）
- 文字+图片混排，验证 enhance_images 全流程
"""

import sys
import os
import time
import io

# 修复 Windows 终端 GBK 编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# 将项目根目录加入 Python 路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src'))

from xiumiflow.core.generator import generate_article

# ============================================================
# 视觉感强的主题：深海探索
# ============================================================

ARTICLE_TEXT = """
# 深海探索：人类最后的未知疆域

## 引言

我们对火星表面的了解，比对自己星球的海底还要多。地球 71% 的表面被海洋覆盖，但人类迄今只探索了不到 5% 的海底世界。在那片永恒黑暗、压力巨大的深渊中，隐藏着地球上最神秘的生命形态和最壮观的地质奇观。

2024 年，中国"奋斗者"号载人潜水器完成了马里亚纳海沟 10909 米的深潜，日本 JAMSTEC 的无人探测器在太平洋 8000 米深处发现了全新的化学合成生态系统。深海探索正在进入一个前所未有的黄金时代。

## 一、深海的极端世界

### 压力与黑暗

每下潜 10 米，水压增加 1 个大气压。在马里亚纳海沟底部，压力高达 1100 个大气压——相当于在你的指甲盖上放一辆小汽车。阳光在 200 米深处就已完全消失，深海是地球上最大的永夜区域。

### 热液喷口：海底的"黑烟囱"

1977 年，科学家在加拉帕戈斯裂谷发现了第一个深海热液喷口。这些"黑烟囱"喷出 400°C 的富含矿物质的热水，周围却生活着密密麻麻的管虫、盲虾和巨型蛤蜊。它们不依赖阳光，而是靠化学能维生——这彻底改变了我们对生命起源的理解。

### 深海平原：地球最大的栖息地

占地球表面 54% 的深海平原，是地球上面积最大、最不为人知的生态系统。这里看似荒芜，实际上每平方米的沉积物中就生活着数千种微生物和小型底栖动物。

## 二、深海中的奇异生命

### 发光生物：黑暗中的灯笼

在深海中，超过 76% 的生物能够发出生物荧光。琵琶鱼用头顶的发光器引诱猎物，深海水母用脉冲式的蓝光进行交流，火体虫则像一条发光的围巾在水中飘荡。这些生物的发光机制正在启发新一代的医学成像技术和生物传感器。

### 巨型化现象

深海的低温、高压和稀缺的食物资源催生了一种奇特的现象——深海巨型化。日本蜘蛛蟹的腿展可达 3.8 米，大王具足虫体长超过 50 厘米，巨型管虫可以长到 2.4 米。科学家认为，这与深海的低代谢率和漫长的寿命有关。

### 极端生命：生存的极限

在海底热液喷口附近，庞贝蠕虫能在 80°C 的高温中生存；在冷泉区域，甲烷冰虫以甲烷水合物为食；在超深渊带，钝口螺能承受 1000 个大气压的极端压力。这些极端生命的研究，为我们寻找外星生命提供了重要线索。

## 三、深海探索技术的飞跃

### 载人潜水器

从 1960 年 Trieste 号首次到达海沟底部，到今天中国"奋斗者"号、美国 Limiting Factor 号的常态化深潜，载人潜水器技术已经实现了质的飞跃。新一代钛合金球壳、锂电池组和声学通信系统，让科学家能够在万米深海停留数小时进行观测和采样。

### 自主水下机器人（AUV）

AUV 可以在没有人类操控的情况下，自主完成大面积的海底测绘、生物调查和样品采集。MBARI 的 MiniROV、中国的"海斗一号"等新型 AUV 正在将深海探索的效率提升 10 倍以上。

### 深海观测网络

中国的"海底观测网"、日本的 DONET、加拿大的 ONC 等海底观测网络，通过铺设在海底的光纤电缆，实现了对深海环境的 24/7 实时监测。这些数据正在帮助科学家理解海底地震、海啸预警和深海生态变化。

## 四、深海资源与保护

深海蕴藏着丰富的矿产资源：多金属结核、富钴结壳、热液硫化物中含有锰、钴、镍、铜等关键金属。然而，深海采矿可能对脆弱的深海生态系统造成不可逆的破坏。

2023 年，联合国通过了《公海生物多样性条约》（BBNJ），首次为公海和深海的生物多样性保护建立了法律框架。如何在资源开发与生态保护之间找到平衡，是人类面临的重大挑战。

## 结语

深海是地球上最后的未知疆域，也是生命多样性的宝库。每一次深潜，都可能发现改变我们认知的新物种、新现象、新规律。在这个星球上，最伟大的探险不在太空，而在我们脚下的深蓝之中。

正如海洋学家西尔维亚·厄尔所说："没有蓝色，就没有绿色。没有海洋，就没有生命。"保护深海，就是保护我们自己的未来。
"""

if __name__ == "__main__":
    output_path = os.path.join(PROJECT_ROOT, "outputs", "showcase_deep_sea.html")
    preview_path = os.path.join(PROJECT_ROOT, "outputs", "preview_deep_sea.html")
    
    print("=" * 60)
    print("  🌊 Phase 7 图片生成测试")
    print("  主题：深海探索 — 人类最后的未知疆域")
    print(f"  📝 文本长度: {len(ARTICLE_TEXT)} 字符")
    print("=" * 60)
    print()
    
    t0 = time.time()
    
    html = generate_article(
        user_text=ARTICLE_TEXT,
        output_path=output_path,
        mode="semantic",
        enable_images=True,  # Phase 7: 启用 Gemini 文生图
    )
    
    elapsed = time.time() - t0
    
    # 生成预览页面
    preview_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Phase 7 图片生成预览 — 深海探索</title>
    <style>
        body {{
            background: #f5f5f5;
            margin: 0;
            padding: 20px;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        }}
        .phone-frame {{
            max-width: 375px;
            margin: 0 auto;
            background: #ffffff;
            border-radius: 20px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.15);
            overflow: hidden;
            padding: 15px;
        }}
        .header {{
            text-align: center;
            padding: 20px;
            background: linear-gradient(135deg, #0077b6, #00b4d8);
            color: white;
            border-radius: 12px;
            margin-bottom: 15px;
        }}
        .header h1 {{ font-size: 18px; margin: 0 0 5px; }}
        .header p {{ font-size: 12px; opacity: 0.8; margin: 0; }}
        .stats {{
            display: flex;
            justify-content: space-around;
            padding: 10px;
            background: #f0f9ff;
            border-radius: 8px;
            margin-bottom: 15px;
            font-size: 12px;
            color: #0077b6;
        }}
    </style>
</head>
<body>
    <div class="phone-frame">
        <div class="header">
            <h1>🌊 Phase 7 图片生成预览</h1>
            <p>深海探索 — 人类最后的未知疆域</p>
        </div>
        <div class="stats">
            <span>⏱ {elapsed:.1f}s</span>
            <span>📄 {len(html)//1024}KB</span>
            <span>🖼️ Gemini 文生图</span>
        </div>
        {html}
    </div>
</body>
</html>"""
    
    with open(preview_path, "w", encoding="utf-8") as f:
        f.write(preview_html)
    
    print(f"\n{'=' * 60}")
    print(f"  ✅ Phase 7 图片生成完成!")
    print(f"  ⏱  耗时: {elapsed:.1f} 秒")
    print(f"  📄 文章: {output_path}")
    print(f"  👁  预览: {preview_path}")
    print(f"  📊 文件大小: {len(html)//1024} KB")
    print(f"{'=' * 60}")
