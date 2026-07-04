from bs4 import BeautifulSoup
import re

path = r'C:\Users\B1\.gemini\antigravity-ide\brain\2cf3cf8d-5856-494b-8272-964281aee7ef\.system_generated\steps\124\content.md'
html = open(path, encoding='utf-8').read()
soup = BeautifulSoup(html, 'html.parser')

text = soup.get_text(separator=' ', strip=True)

# Find api endpoints in the text
endpoints = re.findall(r'(https?://[^\s]+)', text)
print("Endpoints:", list(set(endpoints)))

print("API text preview:", text[100:1500])

# Just dump all text to a file so we can read it easily
open('d:\\Telegram News Bot\\gitbook_text.txt', 'w', encoding='utf-8').write(text)
