"""Job 管理示例 —— strata-match"""

import requests

BASE_URL = "http://localhost:13156/api/v1"

# 查询所有 Jobs
response = requests.get(f"{BASE_URL}/jobs")
jobs = response.json()

print(f"共 {len(jobs.get('items', []))} 个 Job")
for job in jobs.get("items", []):
    print(f"  - {job['id']}: {job.get('source_type', 'unknown')} / {job.get('status', 'unknown')}")

# 查询特定来源的 Jobs
response = requests.get(f"{BASE_URL}/jobs?source_type=strata-match")
print(f"strata-match 来源的 Jobs: {len(response.json().get('items', []))}")
