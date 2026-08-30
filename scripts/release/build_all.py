#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
strata-match 全平台分发构建入口
=========================================================================
一站式触发 win / linux / container 三个平台构建脚本，对标 text-cli 的
build-all 思路（但 strata-match 无需「源码 → 运行时」转换，直接调各平台
脚本即可）。

用法：
    python scripts/release/build_all.py
    python scripts/release/build_all.py --version 0.2.0
    python scripts/release/build_all.py --skip-container   # 只构建 win/linux 包
    python scripts/release/build_all.py --only win         # 只构建单个平台

说明：
    - win/linux 在本地直接产出 zip/tar.gz 包（可离线分发）。
    - container 需要本机有 docker + 守护进程在运行，否则会跳过并提示。
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]  # scripts/release → repo root
PLATFORMS = ("win", "linux", "container")


def run_platform(platform: str, version: str, skip_container: bool) -> int:
    if platform == "container" and skip_container:
        print(f"\n[skip] container（--skip-container）")
        return 0
    script = REPO_ROOT / "scripts" / "release" / platform / "build.py"
    if not script.is_file():
        print(f"[ERR] 平台脚本不存在: {script}")
        return 1
    cmd = [sys.executable, str(script), "--version", version]
    if platform == "container":
        cmd.append("--no-tag")  # build_all 阶段只确保 :latest 可构建；tag 在脚本内默认打
    print(f"\n########## build {platform} ##########")
    try:
        return subprocess.run(cmd, cwd=str(REPO_ROOT)).returncode
    except FileNotFoundError:
        print(f"[ERR] 无法启动 python: {sys.executable}")
        return 1


def main():
    ap = argparse.ArgumentParser(description="strata-match 全平台分发构建")
    ap.add_argument("--version", type=str, default=None, help="覆盖 VERSION 文件中的版本号")
    ap.add_argument("--skip-container", action="store_true", help="跳过容器构建（需 docker）")
    ap.add_argument("--only", type=str, choices=PLATFORMS, default=None,
                    help="只构建指定平台：win / linux / container")
    args = ap.parse_args()

    version = args.version
    if not version:
        vf = REPO_ROOT / "VERSION"
        if not vf.is_file():
            sys.exit(f"[ERR] VERSION 文件未找到: {vf}")
        version = vf.read_text(encoding="utf-8").strip()

    targets = (args.only,) if args.only else PLATFORMS
    failures = []
    for p in targets:
        rc = run_platform(p, version, args.skip_container)
        if rc != 0:
            failures.append(p)

    print("\n" + "=" * 50)
    print("  strata-match 全平台构建汇总")
    print("=" * 50)
    if failures:
        print(f"  失败平台: {', '.join(failures)}")
        print("=" * 50)
        sys.exit(1)
    print("  全部平台构建完成。")
    print("=" * 50)


if __name__ == "__main__":
    main()
