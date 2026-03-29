import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from xiumiflow.utils.quality_evaluator import evaluate_html_file

html_file = "outputs/showcase_deep_sea.html"
blueprint_file = "article_blueprint.json"

r = evaluate_html_file(html_file, blueprint_file)

print("=" * 60)
print("  📊 深海探索文章质量评估报告")
print("=" * 60)
print(f"  总分: {r['total_score']}/100 ({r['grade']})")
print(f"  {r['summary']}")
print()

bp = json.load(open(blueprint_file, "r", encoding="utf-8"))
components = bp.get('components', [])

images = [c for c in components if c.get('role') in ('image', 'photo', 'cover', 'banner')]

print(f"  包含 {len(images)} 张 AI 生成图片！")
print(f"  蓝图组件数: {len(components)}")
print(f"  文章基调: {bp.get('article_meta', {}).get('tone', 'N/A')}")
print(f"  主色调: {bp.get('article_meta', {}).get('primary_color', 'N/A')}")

print(f"\n  组件角色序列:")
for i, c in enumerate(components, 1):
    role = c.get('role', '?')
    tid = c.get('resolved_template_id', '?')
    score = c.get('match_score', 0)
    data = c.get('data', {})
    
    extra = ""
    if role in ('image', 'photo', 'cover', 'banner'):
        extra = f"  📸 描述: {data.get('title', '')[:20]}..."
        
    print(f"    {i:2d}. [{role:15s}] → {tid:30s} (score={score}){extra}")
    
print("\n" + "=" * 60)
