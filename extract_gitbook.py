import re

path = r'C:\Users\B1\.gemini\antigravity-ide\brain\2cf3cf8d-5856-494b-8272-964281aee7ef\.system_generated\steps\124\content.md'
html = open(path, encoding='utf-8').read()

# Extract all url-like strings from the raw html, including ones that might be API endpoints
endpoints = re.findall(r'[\"\'](https?://[^\"\']*?sosovalue[^\"\']*?)[\"\']', html)
endpoints += re.findall(r'[\"\'](/api/[^\"\']*?)[\"\']', html)

# Print unique endpoints
for ep in sorted(set(endpoints)):
    print(ep)

# Search for any string containing 'research' nearby 'url' or 'endpoint'
blocks = re.findall(r'.{0,50}research.{0,50}', html, re.IGNORECASE)
for b in set(blocks):
    if 'api' in b.lower() or 'url' in b.lower():
        print("Block:", b)
