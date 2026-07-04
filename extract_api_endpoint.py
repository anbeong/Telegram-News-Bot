from curl_cffi import requests
import re

html = open('sosovalue.html', encoding='utf-8').read()
js_files = set(re.findall(r'src="(/_next/static/chunks/.*?\.js)"', html))

found_endpoints = set()

for js in js_files:
    url = f"https://sosovalue.com{js}"
    try:
        r = requests.get(url, impersonate='chrome110')
        if r.status_code == 200:
            content = r.text
            # Search for api endpoints
            endpoints = re.findall(r'[\"\'](https://[^\"\']*?sosovalue[^\"\']*?)[\"\']', content)
            for ep in endpoints:
                if 'api' in ep or 'gw' in ep:
                    found_endpoints.add(ep)
                    
            # Also search for relative endpoints like /api/v1/research
            rel_endpoints = re.findall(r'[\"\'](/api/[^\"\']*?)[\"\']', content)
            for ep in rel_endpoints:
                found_endpoints.add(ep)
    except Exception as e:
        print(f"Failed to fetch {url}: {e}")

print("Endpoints found:", found_endpoints)
