import re
import json

path = r'C:\Users\B1\.gemini\antigravity-ide\brain\2cf3cf8d-5856-494b-8272-964281aee7ef\.system_generated\steps\124\content.md'
html = open(path, encoding='utf-8').read()

print("Checking API Docs...")

# Search for /api/v1 or similar endpoint paths
endpoints = re.findall(r'/api/[^\s\"\'<>]+', html)
print("Endpoints:", list(set(endpoints)))

# Search for the word 'url' or 'endpoint' in the text
blocks = re.findall(r'.{0,50}endpoint.{0,50}', html, re.IGNORECASE)
print("Endpoints blocks:", blocks)

urls = re.findall(r'https://[^\"\']+', html)
api_urls = [u for u in urls if 'api' in u]
print("API URLs:", list(set(api_urls))[:20])

