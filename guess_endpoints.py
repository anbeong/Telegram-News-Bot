from curl_cffi import requests
import json

base_urls = ["https://prod-gw.sosovalue.io", "https://gw.sosovalue.com"]
endpoints = [
    "/api/v1/research/list",
    "/api/v1/information/list",
    "/api/v1/news/list",
    "/api/v1/research",
    "/api/v1/news",
    "/api/v2/research/list",
    "/api/v2/information/list",
    "/api/v1/content/research",
    "/api/v1/content/list"
]

for base in base_urls:
    for ep in endpoints:
        url = base + ep
        try:
            r = requests.get(url, impersonate="chrome110")
            print(f"{url} -> {r.status_code}")
            if r.status_code == 200:
                print(r.text[:200])
        except Exception as e:
            print(f"{url} -> failed: {e}")
