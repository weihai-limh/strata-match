#!/usr/bin/env python3
"""v0_1_1: Expert 预处理脚本 — 解析 manifest.json + agents/*.md + skills/*/SKILL.md → JSONL

用法（在 Expert 数据源目录下运行）:
    python scripts/ingest/parse_experts.py --expert-path /path/to/experts --output experts_skills.jsonl

输出：
    每行一条 JSONL: {"type": "prompt", "table": "prompts_role_play", "key": "...", "fields": {...}}
    或           {"type": "skill", "table": "skills_prompt", "key": "...", "fields": {...}}
"""
import argparse
import json
import os
import sys
from pathlib import Path


def parse_manifest(manifest_path: Path) -> list[dict]:
    """解析 manifest.json"""
    with open(manifest_path, "r", encoding="utf-8") as f:
        return json.load(f)


def parse_agent_md(agent_path: Path, agent_info: dict) -> list[dict]:
    """解析 agents/{name}.md → prompt entries"""
    if not agent_path.exists():
        return []

    with open(agent_path, "r", encoding="utf-8") as f:
        content = f.read()

    is_opc = agent_info.get("isOPC", False)
    review_status = "auto_verified" if is_opc else "auto_pending"

    entry = {
        "type": "prompt",
        "table": "prompts_role_play",
        "key": f"expert_{agent_info.get('id', agent_info.get('name', ''))}",
        "fields": {
            "type": "role_play",
            "tag": agent_info.get("tag", agent_info.get("name", "")),
            "name": agent_info.get("name", ""),
            "name_cn": agent_info.get("name_cn", agent_info.get("name", "")),
            "description": agent_info.get("description", ""),
            "description_cn": agent_info.get("descriptionCN", ""),
            "display_name": agent_info.get("displayName", ""),
            "profession": agent_info.get("profession", ""),
            "prompt": content,
            "content": content,
            "content_chars": len(content),
            "review_status": review_status,
            "applicable_subtypes": agent_info.get("applicableSubtypes", ""),
            "tags": agent_info.get("tags", ""),
            "weight": agent_info.get("weight", 1.0),
        }
    }
    return [entry]


def parse_skill_md(skill_path: Path) -> dict | None:
    """解析 skills/*/SKILL.md → skill entry"""
    if not skill_path.exists():
        return None

    with open(skill_path, "r", encoding="utf-8") as f:
        content = f.read()

    name = skill_path.parent.name
    return {
        "type": "skill",
        "table": "skills_prompt",
        "key": f"skill_{name}",
        "fields": {
            "key": f"skill_{name}",
            "name_cn": name,
            "name_en": name,
            "content": content,
            "content_chars": len(content),
            "review_status": "auto_pending",
            "is_active": 1,
            "weight": 1.0,
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Expert 预处理 → JSONL")
    parser.add_argument("--expert-path", required=True, help="Expert 数据源根目录")
    parser.add_argument("--output", default="experts_skills.jsonl", help="输出 JSONL 文件")
    args = parser.parse_args()

    expert_path = Path(args.expert_path)
    manifest_path = expert_path / "manifest.json"
    agents_dir = expert_path / "agents"
    skills_dir = expert_path / "skills"

    if not manifest_path.exists():
        print(f"manifest.json not found at {manifest_path}", file=sys.stderr)
        sys.exit(1)

    manifest = parse_manifest(manifest_path)
    output_lines = []

    for item in manifest:
        agent_name = item.get("name", "")
        agent_path = agents_dir / f"{agent_name}.md" if agents_dir.exists() else None

        if agent_path and agent_path.exists():
            entries = parse_agent_md(agent_path, item)
            for e in entries:
                output_lines.append(json.dumps(e, ensure_ascii=False))

    # 解析 skills 目录
    if skills_dir and skills_dir.exists():
        for skill_dir in skills_dir.iterdir():
            if skill_dir.is_dir():
                skill_md = skill_dir / "SKILL.md"
                if skill_md.exists():
                    entry = parse_skill_md(skill_md)
                    if entry:
                        output_lines.append(json.dumps(entry, ensure_ascii=False))

    with open(args.output, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines) + "\n")

    print(f"Output: {args.output} ({len(output_lines)} lines)")


if __name__ == "__main__":
    main()
