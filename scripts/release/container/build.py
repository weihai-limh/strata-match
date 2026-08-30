#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
strata-match 容器分发构建脚本
=========================================================================
按你的选择，容器构建直接走 `docker compose build`（绑定 deploy/container
的 docker-compose.yml），不再像 text-cli 那样「装配 .build 上下文 + docker
build」。

设计铁律（沿用 text-cli 结论）：
  - 本脚本【只读】 deploy/container/，【绝不修改】它。
  - 真实 API Key 通过环境变量 OPENAI_API_KEY 注入（见 docker-compose.yml）。
  - 运行时库（src/data/*.db）由容器内 init_db() 在首次启动生成，并经由
    compose 的 strata-match-data 卷持久化，不进镜像。

产物：
    docker 镜像 strata-match:latest
    docker 镜像 strata-match:{VERSION}      （默认；--no-tag 时跳过）

用法：
    python scripts/release/container/build.py            # 构建并打版本 tag
    python scripts/release/container/build.py --no-tag   # 仅 :latest

运行约束（沿用现有 compose）：
    docker run -d -p 13156:13156 -e OPENAI_API_KEY=sk-xxx -v <host>:/app/src/data strata-match:{V}
    或：docker compose -f deploy/container/docker-compose.yml up -d
"""

from __future__ import annotations

import argparse
import pathlib
import re
import shutil
import subprocess
import sys

# ---------------------------------------------------------------------------
# 路径锚定（脚本位于 scripts/release/container/build.py → parents[3] = 仓库根）
# ---------------------------------------------------------------------------
REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
VERSION_FILE = REPO_ROOT / "VERSION"
COMPOSE_FILE = REPO_ROOT / "deploy" / "container" / "docker-compose.yml"
IMAGE_NAME = "strata-match"


def read_version(override: str | None = None) -> str:
    if override:
        v = override.strip()
    else:
        if not VERSION_FILE.is_file():
            sys.exit(f"[ERR] VERSION 文件未找到: {VERSION_FILE}")
        v = VERSION_FILE.read_text(encoding="utf-8").strip()
    if not re.match(r"^\d+\.\d+\.\d+$", v):
        sys.exit(f"[ERR] 版本号格式非法: {v!r}（应为 x.y.z）")
    return v


def find_compose() -> str:
    """优先 docker compose（v2），回退 docker-compose（v1）。"""
    # v2: `docker compose`
    try:
        r = subprocess.run(
            ["docker", "compose", "--version"], capture_output=True, text=True
        )
        if r.returncode == 0:
            return "docker compose"
    except FileNotFoundError:
        pass
    # v1: `docker-compose`
    try:
        r = subprocess.run(
            ["docker-compose", "--version"], capture_output=True, text=True
        )
        if r.returncode == 0:
            return "docker-compose"
    except FileNotFoundError:
        pass
    sys.exit("[ERR] 未找到 docker compose / docker-compose，请先安装 Docker。")


def check_docker_running() -> None:
    """docker 守护进程不可达时给出清晰提示，不静默失败。"""
    try:
        r = subprocess.run(
            ["docker", "info"], capture_output=True, text=True
        )
        if r.returncode != 0:
            print("[ERR] Docker 守护进程未运行或不可达：")
            print(r.stderr.strip() or "（docker info 返回非零）")
            sys.exit(1)
    except FileNotFoundError:
        sys.exit("[ERR] 未找到 docker 可执行文件。")


def main():
    ap = argparse.ArgumentParser(description="strata-match 容器分发构建 (docker compose build)")
    ap.add_argument("--version", type=str, default=None, help="覆盖 VERSION 文件中的版本号")
    ap.add_argument("--no-tag", action="store_true", help="只构建 :latest，不打版本 tag")
    args = ap.parse_args()

    version = read_version(args.version)
    if not COMPOSE_FILE.is_file():
        sys.exit(f"[ERR] docker-compose.yml 未找到: {COMPOSE_FILE}")

    compose = find_compose()
    check_docker_running()

    # 构建（context=仓库根，dockerfile=deploy/container/Dockerfile）
    build_cmd = compose.split() + ["-f", str(COMPOSE_FILE), "build"]
    print(f"[*] {compose} build (context={REPO_ROOT}) ...")
    subprocess.run(build_cmd, check=True)

    # 打版本 tag（latest → {VERSION}）
    if not args.no_tag:
        tag_cmd = ["docker", "tag", f"{IMAGE_NAME}:latest", f"{IMAGE_NAME}:{version}"]
        subprocess.run(tag_cmd, check=True)
        print(f"[OK] tagged {IMAGE_NAME}:{version}")

    print()
    print("=" * 50)
    print("  strata-match 容器构建完成")
    print("=" * 50)
    print(f"  version : v{version}")
    print(f"  image   : {IMAGE_NAME}:latest" + ("" if args.no_tag else f", {IMAGE_NAME}:{version}"))
    print("=" * 50)
    print("  运行：")
    print(f"    docker run -d -p 13156:13156 -e OPENAI_API_KEY=sk-xxx \\")
    print(f"      -v <host_path>:/app/src/data {IMAGE_NAME}:{version}")
    print(f"  或：")
    print(f"    docker compose -f {COMPOSE_FILE} up -d")
    print("=" * 50)


if __name__ == "__main__":
    main()
