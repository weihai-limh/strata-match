"""skills-tags 二级匹配查询示例 —— strata-match"""

import requests

BASE_URL = "http://localhost:13156/api/v1"

# 带 types 和 subtypes 的精确匹配
response = requests.post(
    f"{BASE_URL}/query",
    json={
        "user_ask": "帮我设计一个用户认证模块",
        "types": "code_generation",
        "subtypes": "authentication"
    }
)

result = response.json()
print(f"匹配 Prompt: {result['primary_prompt'][:100]}...")
print(f"Skills Tags: {result.get('matched_skills_tags', [])}")
print(f"分类: {result['category']}")
