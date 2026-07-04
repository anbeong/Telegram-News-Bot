import re
import json

try:
    with open('sosovalue.html', encoding='utf-8') as f:
        html = f.read()
    
    out = []
    out.append(f'Size: {len(html)}')
    scripts = re.findall(r'<script.*?</script>', html, re.DOTALL)
    out.append(f'Found {len(scripts)} scripts')
    
    m = re.search(r'<script id="__NEXT_DATA__".*?>(.*?)</script>', html, re.DOTALL)
    if m:
        out.append(f'NEXT_DATA len: {len(m.group(0))}')
        data = json.loads(m.group(1))
        s = json.dumps(data)
        out.append(f"NEXT_DATA snippet: {s[:1000]}")
        out.append(f"Does NEXT_DATA contain 'research'? {'research' in s.lower()}")
        
        # let's look for titles in the html
        titles = re.findall(r'<div[^>]*title=["\'](.*?)["\']', html)
        out.append(f"Found {len(titles)} div titles")
        if titles:
            out.append(f"Some titles: {titles[:5]}")
            
        # Or look for api endpoints in NEXT_DATA
        endpoints = re.findall(r'https://[^"\']*?api[^"\']*', html)
        out.append(f"API endpoints found: {list(set(endpoints))[:10]}")
    else:
        out.append('No NEXT_DATA found')
        
    with open('analysis_output.txt', 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
        
except Exception as e:
    with open('analysis_output.txt', 'w', encoding='utf-8') as f:
        f.write(f"Error: {e}")
