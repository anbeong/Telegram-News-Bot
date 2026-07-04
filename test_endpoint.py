from curl_cffi import requests
import json

url = 'https://gw.sosovalue.com/contentAndSocial/content/information/list'
params = {
    'pageNum': 1,
    'pageSize': 20,
    'type': 'research'
}
headers = {
    'Accept': 'application/json',
    'User-Agent': 'Mozilla/5.0'
}
try:
    r = requests.post(url, json=params, impersonate='chrome110', headers=headers)
    open('api_response.json', 'w', encoding='utf-8').write(r.text)
    print("POST", r.status_code)
    
    r2 = requests.get(url, params=params, impersonate='chrome110', headers=headers)
    open('api_response_get.json', 'w', encoding='utf-8').write(r2.text)
    print("GET", r2.status_code)
    
except Exception as e:
    print(e)
