from curl_cffi import requests
import re
import urllib.parse

html = open('sosovalue.html', encoding='utf-8').read()
js_files = set(re.findall(r'src="(/_next/static/chunks/.*?\.js)"', html))

endpoints = set()

for js in js_files:
    url = f"https://sosovalue.com{js}"
    try:
        r = requests.get(url, impersonate='chrome110')
        if r.status_code == 200:
            content = r.text
            # Find any string containing 'api' or 'research' or 'news'
            matches = re.findall(r'[\"\']([^\"\']*?/api/[^\"\']*?)[\"\']', content)
            endpoints.update(matches)
            matches2 = re.findall(r'[\"\']([^\"\']*?research[^\"\']*?)[\"\']', content)
            endpoints.update(matches2)
    except Exception as e:
        pass

for ep in sorted(endpoints):
    if len(ep) > 3 and len(ep) < 100:
        print(ep)

