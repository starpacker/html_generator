# -*- coding: utf-8 -*-
"""
XiumiFlow AI — 模板美化升级脚本
=================================
添加大量富视觉效果的模板，解决"全是文字、不够美观"的问题。

新增模板类型：
- 渐变背景标题卡片
- 带图标的编号内容卡片（彩色背景）
- 引用/高亮框
- 装饰性分隔线
- 带背景色的正文段落
- 总结/结语卡片
- 带 emoji 装饰的小贴士框
"""

import json, os

TEMPLATES_PATH = os.path.join(os.path.dirname(__file__), "xiumi_templates.json")

# 加载现有模板
with open(TEMPLATES_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

existing = data.get("templates", [])
existing_ids = {t["template_id"] for t in existing}

NEW_TEMPLATES = [
    # ============================================================
    # 1. 渐变背景大标题（蓝紫色系）
    # ============================================================
    {
        "template_id": "title_gradient_001",
        "category": "title",
        "description": "渐变背景大标题卡片，蓝紫色渐变背景+白色大字标题+副标题，底部圆弧装饰，视觉冲击力强",
        "tags": ["渐变", "蓝色", "紫色", "大标题", "背景色", "居中", "醒目"],
        "variables": {
            "title": "主标题文字",
            "subtitle": "副标题/引导语"
        },
        "html_template": """<section style="margin: 0px 0px 15px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);border-radius: 0 0 30px 30px;padding: 45px 25px 35px;text-align: center;box-sizing: border-box;">
    <section style="margin-bottom: 12px;box-sizing: border-box;">
      <span style="display: inline-block;background: rgba(255,255,255,0.2);border-radius: 20px;padding: 4px 18px;font-size: 12px;color: rgba(255,255,255,0.9);letter-spacing: 2px;box-sizing: border-box;">✦ 精选好文 ✦</span>
    </section>
    <p style="margin: 0px 0px 15px;padding: 0px;font-size: 24px;font-weight: bold;color: #ffffff;letter-spacing: 2px;line-height: 1.5;text-shadow: 0 2px 4px rgba(0,0,0,0.1);box-sizing: border-box;">{{ title }}</p>
    <section style="width: 40px;height: 3px;background: rgba(255,255,255,0.5);margin: 0 auto 12px;border-radius: 2px;box-sizing: border-box;"></section>
    <p style="margin: 0px;padding: 0px;font-size: 14px;color: rgba(255,255,255,0.85);letter-spacing: 1px;line-height: 1.6;box-sizing: border-box;">{{ subtitle }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 2. 引言/导读框（浅色背景+左侧彩色粗线）
    # ============================================================
    {
        "template_id": "quote_box_001",
        "category": "quote",
        "description": "引言/导读框，浅蓝灰色背景+左侧蓝色粗竖线+斜体引言文字，适合文章开头引导语或重要引述",
        "tags": ["引言", "引用", "导读", "蓝色", "背景", "竖线", "开场"],
        "variables": {
            "content": "引言/导读文字内容"
        },
        "html_template": """<section style="margin: 12px 5% 15px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #f5f7fa 0%, #e8ecf1 100%);border-radius: 12px;padding: 20px 20px 20px 24px;border-left: 4px solid #667eea;box-sizing: border-box;">
    <p style="margin: 0px;padding: 0px;font-size: 15px;color: #555;line-height: 2;letter-spacing: 1px;font-style: italic;box-sizing: border-box;">💡 {{ content }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 3. 带图标的编号内容卡片（渐变彩色背景）
    # ============================================================
    {
        "template_id": "numbered_card_rich_001",
        "category": "numbered_content",
        "description": "富视觉编号内容卡片，带渐变色编号圆圈+彩色标题+白色卡片正文+左侧装饰线+底部阴影，适合步骤/要点展示",
        "tags": ["编号", "卡片", "渐变", "圆圈", "阴影", "正文", "步骤", "彩色"],
        "variables": {
            "number": "编号数字（如01）",
            "title": "标题文字",
            "content": "正文内容"
        },
        "html_template": """<section style="margin: 10px 4% 18px;box-sizing: border-box;">
  <section style="background: #ffffff;border-radius: 16px;box-shadow: 0 4px 15px rgba(102,126,234,0.12);overflow: hidden;box-sizing: border-box;">
    <section style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);padding: 16px 20px;display: flex;align-items: center;box-sizing: border-box;">
      <section style="width: 42px;height: 42px;background: rgba(255,255,255,0.25);border-radius: 50%;display: flex;align-items: center;justify-content: center;flex-shrink: 0;box-sizing: border-box;">
        <span style="font-size: 18px;font-weight: bold;color: #ffffff;box-sizing: border-box;">{{ number }}</span>
      </section>
      <p style="margin: 0px 0px 0px 14px;padding: 0px;font-size: 17px;font-weight: bold;color: #ffffff;letter-spacing: 1px;line-height: 1.4;box-sizing: border-box;">{{ title }}</p>
    </section>
    <section style="padding: 18px 20px 20px;border-left: 3px solid #667eea;margin-left: 20px;box-sizing: border-box;">
      <p style="margin: 0px;padding: 0px;font-size: 14.5px;color: #555;line-height: 2;letter-spacing: 1px;box-sizing: border-box;">{{ content }}</p>
    </section>
  </section>
</section>"""
    },

    # ============================================================
    # 4. 装饰性分隔线（带 emoji 居中）
    # ============================================================
    {
        "template_id": "divider_emoji_001",
        "category": "divider",
        "description": "装饰性分隔线，中间有小圆点或星号装饰，两侧渐变细线，用于段落间视觉分隔",
        "tags": ["分隔线", "装饰", "渐变", "居中", "优雅"],
        "variables": {},
        "html_template": """<section style="margin: 18px 10% 18px;text-align: center;box-sizing: border-box;">
  <section style="display: flex;align-items: center;justify-content: center;box-sizing: border-box;">
    <section style="flex: 1;height: 1px;background: linear-gradient(to right, transparent, #c5cae9);box-sizing: border-box;"></section>
    <span style="margin: 0 15px;font-size: 16px;color: #9fa8da;box-sizing: border-box;">✦</span>
    <section style="flex: 1;height: 1px;background: linear-gradient(to left, transparent, #c5cae9);box-sizing: border-box;"></section>
  </section>
</section>"""
    },

    # ============================================================
    # 5. 带背景色的正文段落（浅色条纹背景）
    # ============================================================
    {
        "template_id": "body_styled_001",
        "category": "body",
        "description": "带浅色背景的正文段落，圆角容器+微妙渐变背景+标准正文排版，比纯白底更有层次感",
        "tags": ["正文", "背景", "浅色", "圆角", "段落", "层次"],
        "variables": {
            "content": "正文文字内容"
        },
        "html_template": """<section style="margin: 10px 5% 12px;box-sizing: border-box;">
  <section style="background: linear-gradient(to bottom right, #fafbff, #f0f4ff);border-radius: 10px;padding: 18px 20px;box-sizing: border-box;">
    <p style="margin: 0px;padding: 0px;text-indent: 2em;font-size: 15px;color: #444;line-height: 2;letter-spacing: 1.5px;box-sizing: border-box;">{{ content }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 6. 小贴士/温馨提示框（黄色系）
    # ============================================================
    {
        "template_id": "tip_box_001",
        "category": "card",
        "description": "温馨提示/小贴士框，浅黄色背景+左侧橙色竖线+灯泡图标+提示文字，适合注意事项和温馨提示",
        "tags": ["提示", "温馨", "黄色", "注意", "贴士", "图标"],
        "variables": {
            "content": "提示/注意事项文字"
        },
        "html_template": """<section style="margin: 12px 5% 15px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #fff9e6 0%, #fff3cd 100%);border-radius: 12px;padding: 18px 18px 18px 22px;border-left: 4px solid #ffa726;box-shadow: 0 2px 8px rgba(255,167,38,0.1);box-sizing: border-box;">
    <p style="margin: 0px 0px 6px;padding: 0px;font-size: 14px;font-weight: bold;color: #e65100;letter-spacing: 1px;box-sizing: border-box;">⚠️ 温馨提示</p>
    <p style="margin: 0px;padding: 0px;font-size: 14px;color: #6d4c00;line-height: 1.9;letter-spacing: 1px;box-sizing: border-box;">{{ content }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 7. 总结/结语卡片（渐变底色）
    # ============================================================
    {
        "template_id": "summary_card_001",
        "category": "card",
        "description": "总结/结语卡片，渐变绿色背景+白色文字+圆角大阴影+星号装饰，适合文章末尾总结段落",
        "tags": ["总结", "结语", "绿色", "渐变", "卡片", "结尾", "白色文字"],
        "variables": {
            "content": "总结/结语文字内容"
        },
        "html_template": """<section style="margin: 15px 4% 18px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #43a047 0%, #66bb6a 50%, #81c784 100%);border-radius: 16px;padding: 24px 22px;box-shadow: 0 6px 20px rgba(67,160,71,0.2);box-sizing: border-box;">
    <section style="text-align: center;margin-bottom: 10px;box-sizing: border-box;">
      <span style="font-size: 12px;color: rgba(255,255,255,0.8);letter-spacing: 3px;box-sizing: border-box;">— ✦ 写在最后 ✦ —</span>
    </section>
    <p style="margin: 0px;padding: 0px;font-size: 15px;color: #ffffff;line-height: 2;letter-spacing: 1.5px;text-indent: 2em;box-sizing: border-box;">{{ content }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 8. 章节标题（带装饰线和图标）
    # ============================================================
    {
        "template_id": "section_title_rich_001",
        "category": "section_title",
        "description": "带装饰的章节标题，左侧渐变竖条+标题文字+右侧细线延伸，现代感强烈的分段标题",
        "tags": ["章节标题", "装饰线", "渐变", "现代", "分段", "蓝色"],
        "variables": {
            "title": "章节标题文字"
        },
        "html_template": """<section style="margin: 20px 5% 12px;box-sizing: border-box;">
  <section style="display: flex;align-items: center;box-sizing: border-box;">
    <section style="width: 4px;height: 22px;background: linear-gradient(to bottom, #667eea, #764ba2);border-radius: 2px;flex-shrink: 0;box-sizing: border-box;"></section>
    <p style="margin: 0px 0px 0px 12px;padding: 0px;font-size: 18px;font-weight: bold;color: #333;letter-spacing: 2px;flex-shrink: 0;box-sizing: border-box;">{{ title }}</p>
    <section style="flex: 1;height: 1px;background: linear-gradient(to right, #c5cae9, transparent);margin-left: 15px;box-sizing: border-box;"></section>
  </section>
</section>"""
    },

    # ============================================================
    # 9. 署名/底部信息（带装饰线）
    # ============================================================
    {
        "template_id": "credits_styled_001",
        "category": "paragraph",
        "description": "精美署名/底部信息块，上方双色渐变分隔线+居中署名文字+淡色背景圆角框",
        "tags": ["署名", "底部信息", "居中", "装饰线", "渐变"],
        "variables": {
            "credits": "署名/编辑信息文字"
        },
        "html_template": """<section style="margin: 25px 8% 10px;box-sizing: border-box;">
  <section style="height: 2px;background: linear-gradient(to right, transparent, #c5cae9, #b39ddb, #c5cae9, transparent);border-radius: 1px;margin-bottom: 18px;box-sizing: border-box;"></section>
  <section style="background: #f8f9ff;border-radius: 10px;padding: 15px 18px;text-align: center;box-sizing: border-box;">
    <p style="margin: 0px;padding: 0px;font-size: 12px;color: #999;line-height: 2;letter-spacing: 1px;box-sizing: border-box;">{{ credits }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 10. 副标题/引导语（居中带装饰）
    # ============================================================
    {
        "template_id": "subtitle_decorated_001",
        "category": "subtitle",
        "description": "居中装饰副标题，两侧菱形装饰+渐变下划线+号召性文字，适合引出重点内容",
        "tags": ["副标题", "居中", "装饰", "号召", "引导", "菱形"],
        "variables": {
            "title": "副标题/引导文字"
        },
        "html_template": """<section style="margin: 15px 5% 12px;text-align: center;box-sizing: border-box;">
  <section style="display: inline-block;position: relative;padding: 8px 25px;box-sizing: border-box;">
    <span style="position: absolute;left: 0;top: 50%;transform: translateY(-50%);font-size: 10px;color: #9fa8da;box-sizing: border-box;">◆</span>
    <p style="margin: 0px;padding: 0px;font-size: 16px;font-weight: bold;color: #4a4a6a;letter-spacing: 2px;box-sizing: border-box;">{{ title }}</p>
    <section style="width: 80%;height: 2px;background: linear-gradient(to right, transparent, #667eea, transparent);margin: 6px auto 0;border-radius: 1px;box-sizing: border-box;"></section>
    <span style="position: absolute;right: 0;top: 50%;transform: translateY(-50%);font-size: 10px;color: #9fa8da;box-sizing: border-box;">◆</span>
  </section>
</section>"""
    },

    # ============================================================
    # 11. 信息高亮框（蓝色系）
    # ============================================================
    {
        "template_id": "highlight_box_001",
        "category": "card",
        "description": "信息高亮框，浅蓝渐变背景+蓝色左竖线+图标+醒目内容，适合强调关键信息或数据",
        "tags": ["高亮", "蓝色", "信息", "强调", "数据", "关键"],
        "variables": {
            "content": "需要高亮的关键信息内容"
        },
        "html_template": """<section style="margin: 12px 5% 15px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #e3f2fd 0%, #e8eaf6 100%);border-radius: 12px;padding: 18px 18px 18px 22px;border-left: 4px solid #42a5f5;box-shadow: 0 2px 8px rgba(66,165,245,0.1);box-sizing: border-box;">
    <p style="margin: 0px;padding: 0px;font-size: 14.5px;color: #1565c0;line-height: 2;letter-spacing: 1px;font-weight: 500;box-sizing: border-box;">📌 {{ content }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 12. 渐变色标题（橙红暖色系）
    # ============================================================
    {
        "template_id": "title_warm_001",
        "category": "title",
        "description": "暖色系渐变大标题，橙红色渐变背景+白色文字+装饰标签+底部波浪感圆弧，适合活泼/健康类文章",
        "tags": ["暖色", "橙色", "红色", "活泼", "健康", "渐变", "大标题"],
        "variables": {
            "title": "主标题文字",
            "subtitle": "副标题/引导语"
        },
        "html_template": """<section style="margin: 0px 0px 15px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #ff6b6b 0%, #ee5a24 50%, #f0932b 100%);border-radius: 0 0 25px 25px;padding: 40px 25px 30px;text-align: center;box-sizing: border-box;">
    <section style="margin-bottom: 10px;box-sizing: border-box;">
      <span style="display: inline-block;background: rgba(255,255,255,0.2);border-radius: 20px;padding: 4px 16px;font-size: 12px;color: rgba(255,255,255,0.9);letter-spacing: 2px;box-sizing: border-box;">🌿 健康生活 🌿</span>
    </section>
    <p style="margin: 0px 0px 12px;padding: 0px;font-size: 23px;font-weight: bold;color: #ffffff;letter-spacing: 2px;line-height: 1.5;box-sizing: border-box;">{{ title }}</p>
    <section style="width: 40px;height: 3px;background: rgba(255,255,255,0.5);margin: 0 auto 10px;border-radius: 2px;box-sizing: border-box;"></section>
    <p style="margin: 0px;padding: 0px;font-size: 13px;color: rgba(255,255,255,0.85);letter-spacing: 1px;box-sizing: border-box;">{{ subtitle }}</p>
  </section>
</section>"""
    },

    # ============================================================
    # 13. 带图标编号卡片（暖色系）
    # ============================================================
    {
        "template_id": "numbered_card_warm_001",
        "category": "numbered_content",
        "description": "暖色系编号内容卡片，橙色渐变编号圆圈+彩色标题栏+白色正文区+阴影，适合健康/生活类文章",
        "tags": ["编号", "暖色", "橙色", "卡片", "步骤", "圆圈", "健康"],
        "variables": {
            "number": "编号数字",
            "title": "标题文字",
            "content": "正文内容"
        },
        "html_template": """<section style="margin: 10px 4% 18px;box-sizing: border-box;">
  <section style="background: #ffffff;border-radius: 16px;box-shadow: 0 4px 15px rgba(238,90,36,0.1);overflow: hidden;box-sizing: border-box;">
    <section style="background: linear-gradient(135deg, #ff6b6b 0%, #f0932b 100%);padding: 14px 20px;display: flex;align-items: center;box-sizing: border-box;">
      <section style="width: 40px;height: 40px;background: rgba(255,255,255,0.25);border-radius: 50%;display: flex;align-items: center;justify-content: center;flex-shrink: 0;box-sizing: border-box;">
        <span style="font-size: 17px;font-weight: bold;color: #fff;box-sizing: border-box;">{{ number }}</span>
      </section>
      <p style="margin: 0px 0px 0px 14px;padding: 0px;font-size: 16px;font-weight: bold;color: #ffffff;letter-spacing: 1px;box-sizing: border-box;">{{ title }}</p>
    </section>
    <section style="padding: 16px 20px 18px;border-left: 3px solid #ff8a65;margin-left: 18px;box-sizing: border-box;">
      <p style="margin: 0px;padding: 0px;font-size: 14.5px;color: #555;line-height: 2;letter-spacing: 1px;box-sizing: border-box;">{{ content }}</p>
    </section>
  </section>
</section>"""
    },

    # ============================================================
    # 14. 带图标编号卡片（绿色系）
    # ============================================================
    {
        "template_id": "numbered_card_green_001",
        "category": "numbered_content",
        "description": "绿色系编号内容卡片，绿色渐变编号圆圈+标题栏+正文区+阴影，适合效率/成长类文章",
        "tags": ["编号", "绿色", "卡片", "步骤", "效率", "成长"],
        "variables": {
            "number": "编号数字",
            "title": "标题文字",
            "content": "正文内容"
        },
        "html_template": """<section style="margin: 10px 4% 18px;box-sizing: border-box;">
  <section style="background: #ffffff;border-radius: 16px;box-shadow: 0 4px 15px rgba(76,175,80,0.1);overflow: hidden;box-sizing: border-box;">
    <section style="background: linear-gradient(135deg, #43a047 0%, #66bb6a 100%);padding: 14px 20px;display: flex;align-items: center;box-sizing: border-box;">
      <section style="width: 40px;height: 40px;background: rgba(255,255,255,0.25);border-radius: 50%;display: flex;align-items: center;justify-content: center;flex-shrink: 0;box-sizing: border-box;">
        <span style="font-size: 17px;font-weight: bold;color: #fff;box-sizing: border-box;">{{ number }}</span>
      </section>
      <p style="margin: 0px 0px 0px 14px;padding: 0px;font-size: 16px;font-weight: bold;color: #ffffff;letter-spacing: 1px;box-sizing: border-box;">{{ title }}</p>
    </section>
    <section style="padding: 16px 20px 18px;border-left: 3px solid #81c784;margin-left: 18px;box-sizing: border-box;">
      <p style="margin: 0px;padding: 0px;font-size: 14.5px;color: #555;line-height: 2;letter-spacing: 1px;box-sizing: border-box;">{{ content }}</p>
    </section>
  </section>
</section>"""
    },

    # ============================================================
    # 15. 文章头部装饰条
    # ============================================================
    {
        "template_id": "header_decoration_001",
        "category": "divider",
        "description": "文章头部装饰条，渐变色细条+下方小三角形指示，放在标题前增加层次感",
        "tags": ["头部", "装饰", "渐变", "顶部"],
        "variables": {},
        "html_template": """<section style="margin: 0px 0px 5px;box-sizing: border-box;">
  <section style="height: 4px;background: linear-gradient(to right, #667eea, #764ba2, #ee5a24, #f0932b);border-radius: 0 0 2px 2px;box-sizing: border-box;"></section>
</section>"""
    },

    # ============================================================
    # 16. 暖色总结卡片
    # ============================================================
    {
        "template_id": "summary_card_warm_001",
        "category": "card",
        "description": "暖色总结/结语卡片，橙红渐变背景+白色文字+阴影，适合健康/生活类文章结尾",
        "tags": ["总结", "结语", "暖色", "橙色", "结尾"],
        "variables": {
            "content": "总结/结语内容"
        },
        "html_template": """<section style="margin: 15px 4% 18px;box-sizing: border-box;">
  <section style="background: linear-gradient(135deg, #ff6b6b 0%, #f0932b 100%);border-radius: 16px;padding: 22px;box-shadow: 0 6px 20px rgba(238,90,36,0.15);box-sizing: border-box;">
    <section style="text-align: center;margin-bottom: 8px;box-sizing: border-box;">
      <span style="font-size: 12px;color: rgba(255,255,255,0.8);letter-spacing: 3px;box-sizing: border-box;">— ✦ 写在最后 ✦ —</span>
    </section>
    <p style="margin: 0px;padding: 0px;font-size: 15px;color: #ffffff;line-height: 2;letter-spacing: 1.5px;text-indent: 2em;box-sizing: border-box;">{{ content }}</p>
  </section>
</section>"""
    },
]

# 只添加不存在的模板
added = 0
for tpl in NEW_TEMPLATES:
    if tpl["template_id"] not in existing_ids:
        existing.append(tpl)
        existing_ids.add(tpl["template_id"])
        added += 1
        print(f"  + Added: {tpl['template_id']} ({tpl['category']})")

data["templates"] = existing

with open(TEMPLATES_PATH, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"\nDone! Added {added} new templates. Total: {len(existing)} templates.")

for tpl in existing:
    vars_list = list(tpl.get("variables", {}).keys())
    print(f"  - {tpl['template_id']} ({tpl['category']}): {vars_list}")
