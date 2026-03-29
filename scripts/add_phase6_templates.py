# -*- coding: utf-8 -*-
"""
Phase 6: 新增高质量手写模板
============================
补充模板库中缺失或薄弱的类型：
- quote (引言框): 1 → 4
- divider (分隔线): 2 → 5
- body (正文): 2 → 5
- card (卡片): 新增 2 个不同风格
- section_title: 新增 2 个
- credits/footer: 新增 2 个
"""

import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_PATH = os.path.join(BASE_DIR, "xiumi_templates.json")

NEW_TEMPLATES = [
    # ============================================================
    # 引言/引用框 (quote) — 补充 3 个
    # ============================================================
    {
        "template_id": "quote_elegant_001",
        "category": "quote",
        "description": "优雅引言框，浅灰背景+左侧紫色渐变竖线+斜体引言文字+右下角引号装饰，适合文艺/文化类文章",
        "tags": ["紫色", "渐变", "圆角", "文艺", "优雅", "引言", "竖线装饰", "斜体"],
        "variables": {
            "content": "引言/导读文字内容"
        },
        "html_template": "<section style=\"margin: 15px 20px; box-sizing: border-box;\">\n  <section style=\"background: linear-gradient(135deg, #f8f6ff 0%, #f0ecf8 100%); border-left: 4px solid; border-image: linear-gradient(180deg, #9b59b6, #8e44ad) 1; border-radius: 0 12px 12px 0; padding: 20px 25px 20px 20px; position: relative; box-sizing: border-box;\">\n    <section style=\"font-size: 15px; color: #555555; line-height: 1.8; letter-spacing: 1px; font-style: italic; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n    <section style=\"position: absolute; right: 15px; bottom: 8px; font-size: 36px; color: rgba(155, 89, 182, 0.15); font-family: Georgia, serif; line-height: 1; box-sizing: border-box;\">\u201d</section>\n  </section>\n</section>"
    },
    {
        "template_id": "quote_modern_001",
        "category": "quote",
        "description": "现代引言框，深色背景+白色文字+顶部渐变装饰线+底部作者署名，适合科技/商务类文章",
        "tags": ["深色", "现代", "渐变", "科技", "商务", "引言", "装饰线", "白色文字"],
        "variables": {
            "content": "引言/导读文字内容",
            "author": "引言作者/来源"
        },
        "html_template": "<section style=\"margin: 15px 20px; box-sizing: border-box;\">\n  <section style=\"background-color: #1a1a2e; border-radius: 12px; overflow: hidden; box-sizing: border-box;\">\n    <section style=\"height: 4px; background: linear-gradient(90deg, #3498db, #2ecc71, #e74c3c); box-sizing: border-box;\"></section>\n    <section style=\"padding: 22px 25px 18px; box-sizing: border-box;\">\n      <section style=\"font-size: 15px; color: #e0e0e0; line-height: 1.9; letter-spacing: 1px; box-sizing: border-box;\">\n        <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n      </section>\n      <section style=\"text-align: right; margin-top: 12px; font-size: 13px; color: #888888; box-sizing: border-box;\">\n        <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">—— {{ author }}</p>\n      </section>\n    </section>\n  </section>\n</section>"
    },
    {
        "template_id": "quote_warm_001",
        "category": "quote",
        "description": "暖色引言框，浅橙色背景+左侧橙色圆点装饰+引言文字，适合生活/美食/健康类文章",
        "tags": ["橙色", "暖色", "圆角", "清新", "活泼", "引言", "圆点装饰"],
        "variables": {
            "content": "引言/导读文字内容"
        },
        "html_template": "<section style=\"margin: 15px 20px; box-sizing: border-box;\">\n  <section style=\"display: flex; flex-flow: row; background: linear-gradient(135deg, #fff8f0 0%, #fff3e6 100%); border-radius: 12px; padding: 18px 22px; box-sizing: border-box;\">\n    <section style=\"flex: 0 0 auto; width: 8px; margin-right: 15px; box-sizing: border-box;\">\n      <section style=\"width: 8px; height: 8px; border-radius: 50%; background-color: #ff6827; margin-bottom: 6px; box-sizing: border-box;\"></section>\n      <section style=\"width: 8px; height: 8px; border-radius: 50%; background-color: #ffaa5c; margin-bottom: 6px; box-sizing: border-box;\"></section>\n      <section style=\"width: 8px; height: 8px; border-radius: 50%; background-color: #ffd699; box-sizing: border-box;\"></section>\n    </section>\n    <section style=\"flex: 1; font-size: 15px; color: #5a4a3a; line-height: 1.8; letter-spacing: 1px; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n  </section>\n</section>"
    },

    # ============================================================
    # 分隔线 (divider) — 补充 3 个
    # ============================================================
    {
        "template_id": "divider_gradient_001",
        "category": "divider",
        "description": "渐变色分隔线，从左到右蓝紫渐变+中间钻石装饰，现代感强烈",
        "tags": ["蓝色", "紫色", "渐变", "现代", "钻石装饰", "分隔"],
        "variables": {},
        "html_template": "<section style=\"margin: 20px 30px; display: flex; align-items: center; box-sizing: border-box;\">\n  <section style=\"flex: 1; height: 1px; background: linear-gradient(90deg, transparent, #3498db); box-sizing: border-box;\"></section>\n  <section style=\"margin: 0 12px; color: #9b59b6; font-size: 12px; box-sizing: border-box;\">◆</section>\n  <section style=\"flex: 1; height: 1px; background: linear-gradient(90deg, #9b59b6, transparent); box-sizing: border-box;\"></section>\n</section>"
    },
    {
        "template_id": "divider_dots_001",
        "category": "divider",
        "description": "三圆点分隔线，居中三个渐变色圆点，简约清新风格",
        "tags": ["多彩", "简约", "清新", "圆点装饰", "居中", "分隔"],
        "variables": {},
        "html_template": "<section style=\"margin: 18px 0; text-align: center; box-sizing: border-box;\">\n  <section style=\"display: inline-flex; align-items: center; gap: 8px; box-sizing: border-box;\">\n    <section style=\"width: 6px; height: 6px; border-radius: 50%; background-color: #3498db; box-sizing: border-box;\"></section>\n    <section style=\"width: 8px; height: 8px; border-radius: 50%; background: linear-gradient(135deg, #e74c3c, #ff6827); box-sizing: border-box;\"></section>\n    <section style=\"width: 6px; height: 6px; border-radius: 50%; background-color: #2ecc71; box-sizing: border-box;\"></section>\n  </section>\n</section>"
    },
    {
        "template_id": "divider_wave_001",
        "category": "divider",
        "description": "波浪线分隔线，使用重复的波浪字符+渐变色，活泼可爱风格",
        "tags": ["多彩", "渐变", "活泼", "可爱", "波浪", "分隔"],
        "variables": {},
        "html_template": "<section style=\"margin: 15px 30px; text-align: center; box-sizing: border-box;\">\n  <section style=\"font-size: 16px; letter-spacing: 4px; background: linear-gradient(90deg, #ff6b6b, #ffa07a, #ffd700, #98fb98, #87ceeb, #dda0dd); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; box-sizing: border-box;\">〰〰〰〰〰〰〰</section>\n</section>"
    },

    # ============================================================
    # 正文 (body) — 补充 3 个
    # ============================================================
    {
        "template_id": "body_card_001",
        "category": "body",
        "description": "卡片式正文段落，白色卡片+微阴影+左侧蓝色装饰线+标准正文排版，层次感强",
        "tags": ["白色", "蓝色", "阴影", "圆角", "卡片", "现代", "正文", "竖线装饰"],
        "variables": {
            "content": "正文文字内容"
        },
        "html_template": "<section style=\"margin: 12px 16px; box-sizing: border-box;\">\n  <section style=\"background-color: #ffffff; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); border-left: 3px solid #3498db; padding: 18px 20px; box-sizing: border-box;\">\n    <section style=\"font-size: 15px; color: #3f3f3f; line-height: 2.0; letter-spacing: 1.5px; text-align: justify; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n  </section>\n</section>"
    },
    {
        "template_id": "body_indent_001",
        "category": "body",
        "description": "首行缩进正文段落，浅米色背景+圆角+首行缩进2em+舒适行高，适合长文阅读",
        "tags": ["米色", "暖色", "圆角", "简约", "正文", "首行缩进", "舒适阅读"],
        "variables": {
            "content": "正文文字内容"
        },
        "html_template": "<section style=\"margin: 10px 16px; box-sizing: border-box;\">\n  <section style=\"background-color: #faf8f5; border-radius: 8px; padding: 18px 22px; box-sizing: border-box;\">\n    <section style=\"font-size: 15px; color: #444444; line-height: 2.0; letter-spacing: 1.5px; text-indent: 2em; text-align: justify; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n  </section>\n</section>"
    },
    {
        "template_id": "body_highlight_001",
        "category": "body",
        "description": "带高亮标记的正文段落，浅绿色背景+绿色左边框+正文内容，适合重要段落强调",
        "tags": ["绿色", "清新", "边框", "圆角", "正文", "高亮", "强调"],
        "variables": {
            "content": "正文文字内容"
        },
        "html_template": "<section style=\"margin: 12px 16px; box-sizing: border-box;\">\n  <section style=\"background: linear-gradient(135deg, #f0fff4 0%, #e8f8f0 100%); border-left: 3px solid #2ecc71; border-radius: 0 8px 8px 0; padding: 18px 22px; box-sizing: border-box;\">\n    <section style=\"font-size: 15px; color: #2d5a3d; line-height: 2.0; letter-spacing: 1.5px; text-align: justify; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n  </section>\n</section>"
    },

    # ============================================================
    # 章节标题 (section_title) — 补充 2 个
    # ============================================================
    {
        "template_id": "section_title_badge_001",
        "category": "section_title",
        "description": "徽章式章节标题，蓝色渐变胶囊徽章+白色文字+右侧延伸线，适合科技/商务类文章",
        "tags": ["蓝色", "渐变", "胶囊", "现代", "科技", "商务", "章节标题", "徽章"],
        "variables": {
            "title": "章节标题文字"
        },
        "html_template": "<section style=\"margin: 25px 16px 15px; display: flex; align-items: center; box-sizing: border-box;\">\n  <section style=\"flex: 0 0 auto; background: linear-gradient(135deg, #2c3e50, #3498db); border-radius: 20px; padding: 6px 20px; box-sizing: border-box;\">\n    <section style=\"font-size: 16px; color: #ffffff; font-weight: bold; letter-spacing: 2px; white-space: nowrap; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ title }}</p>\n    </section>\n  </section>\n  <section style=\"flex: 1; height: 1px; background: linear-gradient(90deg, #3498db, transparent); margin-left: 12px; box-sizing: border-box;\"></section>\n</section>"
    },
    {
        "template_id": "section_title_underline_001",
        "category": "section_title",
        "description": "下划线章节标题，居中大字标题+下方双色渐变装饰线+两侧小圆点，简约大气",
        "tags": ["多彩", "渐变", "居中", "简约", "大气", "章节标题", "下划线", "圆点装饰"],
        "variables": {
            "title": "章节标题文字"
        },
        "html_template": "<section style=\"margin: 25px 0 15px; text-align: center; box-sizing: border-box;\">\n  <section style=\"font-size: 18px; color: #2c3e50; font-weight: bold; letter-spacing: 2px; box-sizing: border-box;\">\n    <p style=\"margin: 0 0 8px; padding: 0; box-sizing: border-box;\">{{ title }}</p>\n  </section>\n  <section style=\"display: inline-flex; align-items: center; gap: 8px; box-sizing: border-box;\">\n    <section style=\"width: 5px; height: 5px; border-radius: 50%; background-color: #e74c3c; box-sizing: border-box;\"></section>\n    <section style=\"width: 60px; height: 3px; background: linear-gradient(90deg, #e74c3c, #3498db); border-radius: 2px; box-sizing: border-box;\"></section>\n    <section style=\"width: 5px; height: 5px; border-radius: 50%; background-color: #3498db; box-sizing: border-box;\"></section>\n  </section>\n</section>"
    },

    # ============================================================
    # 卡片 (card) — 补充 2 个不同风格
    # ============================================================
    {
        "template_id": "card_gradient_001",
        "category": "card",
        "description": "渐变背景信息卡片，蓝紫渐变背景+白色文字+圆角大阴影+标题+内容，适合重要信息展示",
        "tags": ["蓝色", "紫色", "渐变", "阴影", "圆角", "现代", "卡片", "白色文字"],
        "variables": {
            "title": "卡片标题",
            "content": "卡片内容文字"
        },
        "html_template": "<section style=\"margin: 15px 16px; box-sizing: border-box;\">\n  <section style=\"background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); border-radius: 12px; box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3); padding: 22px 25px; box-sizing: border-box;\">\n    <section style=\"font-size: 17px; color: #ffffff; font-weight: bold; letter-spacing: 1px; margin-bottom: 10px; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ title }}</p>\n    </section>\n    <section style=\"font-size: 14px; color: rgba(255,255,255,0.9); line-height: 1.8; letter-spacing: 1px; box-sizing: border-box;\">\n      <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n    </section>\n  </section>\n</section>"
    },
    {
        "template_id": "card_minimal_001",
        "category": "card",
        "description": "极简信息卡片，白色背景+细边框+顶部彩色装饰条+标题+内容，适合清新/简约风格",
        "tags": ["白色", "简约", "边框", "圆角", "清新", "卡片", "装饰线"],
        "variables": {
            "title": "卡片标题",
            "content": "卡片内容文字"
        },
        "html_template": "<section style=\"margin: 15px 16px; box-sizing: border-box;\">\n  <section style=\"background-color: #ffffff; border: 1px solid #e8e8e8; border-radius: 10px; overflow: hidden; box-sizing: border-box;\">\n    <section style=\"height: 3px; background: linear-gradient(90deg, #ff6b6b, #ffd93d, #6bcb77, #4d96ff); box-sizing: border-box;\"></section>\n    <section style=\"padding: 20px 22px; box-sizing: border-box;\">\n      <section style=\"font-size: 16px; color: #2c3e50; font-weight: bold; letter-spacing: 1px; margin-bottom: 10px; box-sizing: border-box;\">\n        <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ title }}</p>\n      </section>\n      <section style=\"font-size: 14px; color: #666666; line-height: 1.8; letter-spacing: 1px; box-sizing: border-box;\">\n        <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ content }}</p>\n      </section>\n    </section>\n  </section>\n</section>"
    },

    # ============================================================
    # 署名/底部 (paragraph/credits) — 补充 2 个
    # ============================================================
    {
        "template_id": "credits_modern_001",
        "category": "paragraph",
        "description": "现代署名块，居中排列+上方渐变分隔线+编辑/审核信息+底部装饰圆点，适合正式文章",
        "tags": ["灰色", "渐变", "居中", "现代", "正式", "署名", "装饰线", "圆点装饰"],
        "variables": {
            "editor": "编辑者姓名",
            "reviewer": "审核者姓名"
        },
        "html_template": "<section style=\"margin: 30px 20px 15px; text-align: center; box-sizing: border-box;\">\n  <section style=\"width: 60px; height: 2px; background: linear-gradient(90deg, #bdc3c7, #95a5a6, #bdc3c7); margin: 0 auto 15px; border-radius: 1px; box-sizing: border-box;\"></section>\n  <section style=\"font-size: 12px; color: #999999; line-height: 2.0; letter-spacing: 1px; box-sizing: border-box;\">\n    <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">编辑 | {{ editor }}</p>\n    <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">审核 | {{ reviewer }}</p>\n  </section>\n  <section style=\"display: inline-flex; gap: 4px; margin-top: 10px; box-sizing: border-box;\">\n    <section style=\"width: 4px; height: 4px; border-radius: 50%; background-color: #bdc3c7; box-sizing: border-box;\"></section>\n    <section style=\"width: 4px; height: 4px; border-radius: 50%; background-color: #95a5a6; box-sizing: border-box;\"></section>\n    <section style=\"width: 4px; height: 4px; border-radius: 50%; background-color: #bdc3c7; box-sizing: border-box;\"></section>\n  </section>\n</section>"
    },
    {
        "template_id": "footer_end_001",
        "category": "paragraph",
        "description": "文末结束标记，居中的 END 文字+两侧渐变线+底部版权信息，适合文章收尾",
        "tags": ["灰色", "渐变", "居中", "简约", "署名", "结束标记", "版权"],
        "variables": {
            "copyright": "版权/来源信息"
        },
        "html_template": "<section style=\"margin: 30px 20px 10px; box-sizing: border-box;\">\n  <section style=\"display: flex; align-items: center; margin-bottom: 12px; box-sizing: border-box;\">\n    <section style=\"flex: 1; height: 1px; background: linear-gradient(90deg, transparent, #d0d0d0); box-sizing: border-box;\"></section>\n    <section style=\"margin: 0 15px; font-size: 11px; color: #bbbbbb; letter-spacing: 3px; box-sizing: border-box;\">END</section>\n    <section style=\"flex: 1; height: 1px; background: linear-gradient(90deg, #d0d0d0, transparent); box-sizing: border-box;\"></section>\n  </section>\n  <section style=\"text-align: center; font-size: 11px; color: #cccccc; letter-spacing: 1px; box-sizing: border-box;\">\n    <p style=\"margin: 0; padding: 0; box-sizing: border-box;\">{{ copyright }}</p>\n  </section>\n</section>"
    },
]


def main():
    """将新模板追加到 xiumi_templates.json"""
    # 加载现有模板
    with open(TEMPLATES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    existing_ids = {t["template_id"] for t in data["templates"]}
    added = 0

    for tpl in NEW_TEMPLATES:
        if tpl["template_id"] in existing_ids:
            print(f"  [跳过] {tpl['template_id']} 已存在")
            continue
        data["templates"].append(tpl)
        existing_ids.add(tpl["template_id"])
        added += 1
        print(f"  [新增] {tpl['template_id']} ({tpl['category']}) - {tpl['description'][:40]}...")

    # 更新版本号
    data["version"] = "3.0.0"

    # 保存
    with open(TEMPLATES_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    total = len(data["templates"])
    print(f"\n[✓] 新增 {added} 个模板，总计 {total} 个模板")

    # 打印分类统计
    cats = {}
    for t in data["templates"]:
        c = t["category"]
        cats[c] = cats.get(c, 0) + 1
    print("\n分类统计:")
    for c, n in sorted(cats.items()):
        print(f"  {c}: {n}")


if __name__ == "__main__":
    main()
