import re, json
html = open('sosovalue.html', encoding='utf-8').read()
m = re.search(r'<script id="__NEXT_DATA__".*?>(.*?)</script>', html, re.DOTALL)
if m:
    with open('next_data.json', 'w', encoding='utf-8') as f:
        f.write(json.dumps(json.loads(m.group(1)), indent=2))
