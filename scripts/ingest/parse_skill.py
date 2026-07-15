#!/usr/bin/env python3
"""v0_1_1: Skill 预处理脚本 — 解析单个 SKILL.md → JSONL

用法:
    python scripts/ingest/parse_skill.py --input /path/to/SKILL.md --output skills.jsonl --skill-name "my_skill"

输出：
    单行 JSONL: {"type": "skill", "table": "skills_prompt", "key": "skill_xxx", "fields": {...}}
"""
import argparse
import json
import sys
from pathlib import Path


def parse_skill(input_path: Path, skill_name: str) -> dict:
    """解析 SKILL.md → entry"""
    with open(input_path, "r", encoding="utf-8") as f:
        content = f.read()

    return {
        "type": "skill",
        "table": "skills_prompt",
        "key": f"skill_{skill_name}",
        "fields": {
            "key": f"skill_{skill_name}",
            "name_cn": skill_name,
            "name_en": skill_name,
            "content": content,
            "content_chars": len(content),
            "review_status": "auto_pending",
            "is_active": 1,
            "weight": 1.0,
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Skill → JSONL")
    parser.add_argument("--input", required=True, help="SKILL.md 文件路径")
    parser.add_argument("--output", default="skills.jsonl", help="输出 JSONL 文件")
    parser.add_argument("--skill-name", required=True, help="Skill 名称")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"SKILL.md not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    entry = parse_skill(input_path, args.skill_name)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"Output: {args.output} (1 line)")


if __name__ == "__main__":
    main()
