# -*- coding: utf-8 -*-
"""Quick script to verify the template library."""
import json

with open("xiumi_templates.json", "r", encoding="utf-8") as f:
    data = json.load(f)

templates = data["templates"]
print(f"Version: {data['version']}")
print(f"Total templates: {len(templates)}")
print()

for t in templates:
    tid = t["template_id"]
    cat = t.get("category", "?")
    desc = t["description"][:60]
    nvars = len(t.get("variables", {}))
    tlen = len(t.get("html_template", ""))
    print(f"  {tid:30s} | {cat:15s} | vars={nvars} | html={tlen:5d}B | {desc}")

# Test loading with generator
print("\n--- Testing generator compatibility ---")
try:
    from xiumiflow.core.generator import load_templates
    tpl_dict = load_templates()
    print(f"generator.load_templates() OK: {len(tpl_dict)} templates loaded")
except Exception as e:
    print(f"generator.load_templates() FAILED: {e}")
