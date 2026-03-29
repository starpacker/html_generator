# -*- coding: utf-8 -*-
"""Fix xiumi_templates.json: recover valid templates + add new ones."""
import json, re

with open("xiumi_templates.json", "r", encoding="utf-8") as f:
    raw = f.read()

# Find and remove the broken numbered_content_001 entry
idx = raw.find('"numbered_content_001"')
if idx > 0:
    search_back = raw[:idx]
    last_comma = search_back.rfind(',')
    if last_comma > 0:
        good_part = raw[:last_comma].rstrip() + "\n  ]\n}"
        data = json.loads(good_part)
        print(f"Recovered {len(data['templates'])} templates")
else:
    data = json.loads(raw)
    print(f"Loaded {len(data['templates'])} templates")

# === NEW TEMPLATE 1: numbered_content_001 ===
# Green capsule number+title header with body text below (green left border)
html1_lines = [
    '<section style="margin: 20px 0px 15px;box-sizing: border-box;">',
    '  <section style="text-align: center;justify-content: center;display: flex;flex-flow: row;margin: 0px 0px 12px;box-sizing: border-box;">',
    '    <section style="display: inline-block;width: auto;vertical-align: top;align-self: flex-start;flex: 0 0 auto;border-radius: 50px;overflow: hidden;padding: 5px 18px;background-image: linear-gradient(135deg, rgb(91,168,74) 0%, rgb(127,210,109) 100%);box-shadow: rgba(127,210,109,0.25) 3px 3px 0px 0px;box-sizing: border-box;">',
    '      <section style="justify-content: center;display: flex;flex-flow: row;box-sizing: border-box;">',
    '        <section style="display: inline-block;vertical-align: middle;width: auto;align-self: center;flex: 0 0 auto;line-height: 0;box-sizing: border-box;">',
    '          <section style="display: inline-block;width: 8px;height: 8px;vertical-align: top;overflow: hidden;border-radius: 100%;background-color: rgb(255,255,255);box-sizing: border-box;"></section>',
    '        </section>',
    '        <section style="display: inline-block;vertical-align: middle;width: auto;align-self: center;flex: 0 0 auto;padding: 0px 10px;box-sizing: border-box;">',
    '          <section style="text-align: justify;color: rgb(255,255,255);letter-spacing: 2px;font-size: 16px;box-sizing: border-box;">',
    '            <p style="white-space: normal;margin: 0px;padding: 0px;box-sizing: border-box;"><strong style="box-sizing: border-box;">{{ number }}  {{ title }}</strong></p>',
    '          </section>',
    '        </section>',
    '        <section style="display: inline-block;vertical-align: middle;width: auto;align-self: center;flex: 0 0 auto;line-height: 0;box-sizing: border-box;">',
    '          <section style="display: inline-block;width: 8px;height: 8px;vertical-align: top;overflow: hidden;border-radius: 100%;background-color: rgb(255,255,255);box-sizing: border-box;"></section>',
    '        </section>',
    '      </section>',
    '    </section>',
    '  </section>',
    '  <section style="margin: 0px 5%;padding: 15px 20px;border-left: 3px solid rgb(127,210,109);box-sizing: border-box;">',
    '    <section style="text-align: justify;font-size: 15px;color: rgb(63,63,63);line-height: 2;letter-spacing: 1.5px;box-sizing: border-box;">',
    '      <p style="white-space: normal;margin: 0px;padding: 0px;box-sizing: border-box;">{{ content }}</p>',
    '    </section>',
    '  </section>',
    '</section>',
]

tpl1 = {
    "template_id": "numbered_content_001",
    "category": "numbered_content",
    "description": "绿色编号标题+正文内容组件，上方为绿色渐变胶囊编号标题（带白色圆点装饰和绿色阴影），下方为左侧绿色竖线装饰的正文段落，适用于带正文的编号章节",
    "tags": ["绿色", "编号", "正文", "内容", "竖线装饰", "章节", "步骤", "胶囊标题"],
    "variables": {
        "number": "编号/序号",
        "title": "标题文字内容",
        "content": "正文段落内容"
    },
    "html_template": "\n".join(html1_lines)
}

# === NEW TEMPLATE 2: body_paragraph_001 ===
# Clean body text paragraph with proper line-height and letter-spacing
html2_lines = [
    '<section style="margin: 10px 5%;padding: 0px 10px;box-sizing: border-box;">',
    '  <section style="text-align: justify;font-size: 15px;color: rgb(63,63,63);line-height: 2;letter-spacing: 1.5px;box-sizing: border-box;">',
    '    <p style="text-indent: 2em;white-space: normal;margin: 0px 0px 0.8em;padding: 0px;box-sizing: border-box;">{{ content }}</p>',
    '  </section>',
    '</section>',
]

tpl2 = {
    "template_id": "body_paragraph_001",
    "category": "body",
    "description": "简洁正文段落组件，首行缩进2em，适合公众号正文长段落展示，灰色文字、2倍行高、1.5px字间距",
    "tags": ["正文", "段落", "简约", "首行缩进", "灰色文字"],
    "variables": {
        "content": "正文段落内容"
    },
    "html_template": "\n".join(html2_lines)
}

# === NEW TEMPLATE 3: section_title_001 ===
# Standalone green capsule section title (no body text, just the heading)
html3_lines = [
    '<section style="text-align: center;justify-content: center;display: flex;flex-flow: row;margin: 25px 0px 10px;box-sizing: border-box;">',
    '  <section style="display: inline-block;width: auto;vertical-align: top;align-self: flex-start;flex: 0 0 auto;border-radius: 50px;overflow: hidden;padding: 6px 22px;background-image: linear-gradient(135deg, rgb(91,168,74) 0%, rgb(127,210,109) 100%);box-shadow: rgba(127,210,109,0.25) 3px 3px 0px 0px;box-sizing: border-box;">',
    '    <section style="text-align: center;color: rgb(255,255,255);letter-spacing: 2px;font-size: 17px;box-sizing: border-box;">',
    '      <p style="white-space: normal;margin: 0px;padding: 0px;box-sizing: border-box;"><strong style="box-sizing: border-box;">{{ title }}</strong></p>',
    '    </section>',
    '  </section>',
    '</section>',
]

tpl3 = {
    "template_id": "section_title_001",
    "category": "section_title",
    "description": "绿色渐变胶囊居中章节标题，适用于无编号的章节/段落标题",
    "tags": ["绿色", "胶囊", "居中", "章节标题", "简约"],
    "variables": {
        "title": "标题文字内容"
    },
    "html_template": "\n".join(html3_lines)
}

# Add new templates
data["templates"].append(tpl1)
data["templates"].append(tpl2)
data["templates"].append(tpl3)

# Save
with open("xiumi_templates.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"Saved {len(data['templates'])} templates to xiumi_templates.json")
for t in data["templates"]:
    print(f"  - {t['template_id']} ({t['category']}): {list(t['variables'].keys())}")
