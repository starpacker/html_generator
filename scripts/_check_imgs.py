import re
with open('outputs/showcase_deep_sea.html', 'r', encoding='utf-8') as f:
    html = f.read()
imgs = re.findall(r'src="data:image([^"]+)"', html)
print(f"Found {len(imgs)} base64 images in HTML")
