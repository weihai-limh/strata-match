"""基础查询示例 —— strata-match"""

import requests

BASE_URL = "http://localhost:13156/api/v1"

response = requests.post(
    f"{BASE_URL}/query",
    json={
        "user_ask": "帮我写一份商业计划书"
    }
)

result = response.json()
print(f"匹配 Prompt: {result['primary_prompt'][:100]}...")
print(f"匹配标签: {result['matched_tags']}")
print(f"分类: {result['category']}")
