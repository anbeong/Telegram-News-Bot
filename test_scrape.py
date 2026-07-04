import urllib.request
import re
import json

req = urllib.request.Request('https://sosovalue.com/research', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
html = urllib.request.urlopen(req).read().decode('utf-8')

m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.DOTALL)
if m:
    data = json.loads(m.group(1))
    print("Found NEXT_DATA. Keys:", data.keys())
    if "props" in data:
        print("Props keys:", data["props"].keys())
        if "pageProps" in data["props"]:
            print("PageProps keys:", data["props"]["pageProps"].keys())
else:
    print("No NEXT_DATA found")
