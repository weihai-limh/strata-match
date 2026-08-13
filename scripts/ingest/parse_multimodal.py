#!/usr/bin/env python3
"""V0.1.2: Multimodal 模板预处理脚本 — JSON → JSONL

用法:
    python scripts/ingest/parse_multimodal.py --input template.json --output multimodal.jsonl

输入 JSON 格式:
{
  "tag": "通用",
  "subtypes": null,
  "name": "General Image Prompt Generator",
  "name_cn": "通用图像提示词生成器",
  "described": "A general image prompt generator",
  "described_cn": "通用图像提示词生成器",
  "prompt": "Generate an image prompt based on the description: {user_ask}",
  "prompt_cn": "根据描述生成图像提示词：{user_ask}",
  "user_ask": "Generate an image",
  "user_ask_cn": "生成一张图片",
  "weight": 0.1,
  "is_fallback": 1,
  "is_template": 1
}

输出：
    单行 JSONL: {"type": "multimodal", "table": "prompts_multimodal", "fields": {...}}
"""
import argparse
import json
import sys
from pathlib import Path


def parse_multimodal(input_path: Path) -> dict:
    """解析 JSON 模板 → entry"""
    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    required = ["tag", "name", "prompt"]
    for field in required:
        if field not in data:
            print(f"缺少必填字段: {field}", file=sys.stderr)
            sys.exit(1)

    return {
        "type": "multimodal",
        "table": "prompts_multimodal",
        "fields": {
            "type": "multimodal",
            "tag": data["tag"],
            "subtypes": data.get("subtypes"),
            "name": data["name"],
            "name_cn": data.get("name_cn", ""),
            "described": data.get("described", ""),
            "described_cn": data.get("described_cn", ""),
            "prompt": data["prompt"],
            "prompt_cn": data.get("prompt_cn", ""),
            "user_ask": data.get("user_ask", ""),
            "user_ask_cn": data.get("user_ask_cn", ""),
            "weight": data.get("weight", 1.0),
            "is_fallback": data.get("is_fallback", 0),
            "is_template": data.get("is_template", 0),
            "review_status": "auto_pending",
            "is_active": 1,
        }
    }


def main():
    parser = argparse.ArgumentParser(description="Multimodal 模板 → JSONL")
    parser.add_argument("--input", required=True, help="JSON 模板文件路径")
    parser.add_argument("--output", default="multimodal.jsonl", help="输出 JSONL 文件")
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Template not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    entry = parse_multimodal(input_path)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"Output: {args.output} (1 line)")


if __name__ == "__main__":
    main()
