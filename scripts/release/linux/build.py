#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
strata-match Linux 源码分发构建脚本
=========================================================================
对标 text-cli/scripts/release/ubuntu/build.py，针对 strata-match 简化：

  - 运行时不依赖 build-all.py：src/ 本身就是自包含运行时。
  - 启动入口修正为真实可用命令：
        cd src && pip3 install -r requirements.txt && python3 -m app.main
    （旧 .dev/release-script 写成 `python3 -m strata-match.main`，路径错误。）
  - 源码分发：目标机 pip install，不做 PyInstaller 冻结二进制。

排除项（运行时库/缓存不随包分发，首次启动 init_db() 自动生成）：
    __pycache__  *.pyc  .venv  venv  *.db  *.db-shm  *.db-wal

用法：
    python scripts/release/linux/build.py
    python scripts/release/linux/build.py --version 0.2.0

产物：
    deploy/linux/strata-match-v{VERSION}/
    deploy/linux/strata-match-v{VERSION}.tar.gz
    deploy/linux/strata-match-v{VERSION}.tar.gz.sha256

包内仅含 src/ + start.sh + end.sh（不携带 README/LICENSE/CHANGELOG/docs 等额外 md）。
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile

# ---------------------------------------------------------------------------
# 路径锚定（脚本位于 scripts/release/linux/build.py → parents[3] = 仓库根）
# ---------------------------------------------------------------------------
REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
VERSION_FILE = REPO_ROOT / "VERSION"
SRC_DIR = REPO_ROOT / "src"
DEPLOY_ROOT = REPO_ROOT / "deploy" / "linux"

# 排除规则：运行时库与缓存不随包分发
IGNORE = shutil.ignore_patterns(
    "__pycache__", "*.pyc", ".venv", "venv",
    "*.db", "*.db-shm", "*.db-wal",
)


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


class LinuxReleaseBuilder:
    def __init__(self, version: str):
        self.version = version
        self.version_tag = f"strata-match-v{version}"
        self.output_dir = DEPLOY_ROOT / self.version_tag
        self.tar_path = DEPLOY_ROOT / f"{self.version_tag}.tar.gz"
        self._tar_sha: str | None = None
        self._tar_path = None

    # ------------------------------------------------------------------
    def run(self):
        self._check_prerequisites()
        self._clean_old()
        self._assemble_src()
        self._generate_start_sh()
        self._generate_end_sh()
        self._clean_descriptors()
        self._package_tar()
        self._report()

    # ------------------------------------------------------------------
    def _check_prerequisites(self):
        if not SRC_DIR.is_dir():
            sys.exit(f"[ERR] 源码目录不存在: {SRC_DIR}")

    def _clean_old(self):
        if self.output_dir.exists():
            shutil.rmtree(self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        print(f"[OK] 已清理输出目录: {self.output_dir}")

    def _assemble_src(self):
        dst = self.output_dir / "src"
        shutil.copytree(SRC_DIR, dst, ignore=IGNORE)
        n = sum(1 for _ in dst.rglob("*") if _.is_file())
        print(f"[OK] 源码 -> {dst.relative_to(REPO_ROOT)} ({n} 文件, 已排除 db/cache)")

    def _generate_start_sh(self):
        content = f"""#!/bin/bash
set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
VERSION="{self.version}"

echo "========================================"
echo "  strata-match v$VERSION - Linux"
echo "========================================"
echo ""

# API Key 透传（config.yaml 中 api_key 为占位符，真实 key 走环境变量）
if [ -z "$OPENAI_API_KEY" ] && [ -n "$DEEPSEEK_API_KEY" ]; then
    export OPENAI_API_KEY="$DEEPSEEK_API_KEY"
fi
if [ -n "$OPENAI_API_KEY" ]; then
    echo "[OK] OPENAI_API_KEY is set"
else
    echo "[WARN] OPENAI_API_KEY not set; LLM calls will fail. export OPENAI_API_KEY=sk-xxx"
fi

# python 检查
if ! command -v python3 &>/dev/null; then
    echo "[ERR] python3 not found or not in PATH"
    exit 1
fi

# 安装依赖（源码分发：目标机 pip install）
echo "[INFO] installing dependencies (src/requirements.txt)..."
pip3 install -r "$DIR/src/requirements.txt" --quiet
echo "[OK] dependencies ready"

# 启动服务（config.yaml 与 app/ 均在 src/ 下）
echo "[INFO] starting strata-match (http://0.0.0.0:13156)..."
cd "$DIR/src"
export PYTHONPATH="$DIR/src"
python3 -m app.main
"""
        start_sh = self.output_dir / "start.sh"
        start_sh.write_text(content, encoding="utf-8")
        start_sh.chmod(0o755)
        print("[OK] start.sh 已生成 (可执行)")

    def _generate_end_sh(self):
        """生成 end.sh，按端口优雅停止服务进程（对标 text-cli）。

        优先 lsof，回退 ss，再回退 fuser；先发 TERM，2s 超时后强制 KILL。
        """
        content = f"""#!/bin/bash
set -u
PORT=13156
echo "Stopping strata-match (port $PORT)..."

pids=""
if command -v lsof >/dev/null 2>&1; then
    pids=$(lsof -ti tcp:$PORT 2>/dev/null || true)
fi
if [ -z "$pids" ] && command -v ss >/dev/null 2>&1; then
    pids=$(ss -ltnp 2>/dev/null | grep -E ":$PORT\\\\b" | grep -oP 'pid=\\\\K[0-9]+' | sort -u)
fi
if [ -z "$pids" ] && command -v fuser >/dev/null 2>&1; then
    pids=$(fuser $PORT/tcp 2>/dev/null | tr -s ' ' || true)
fi

if [ -z "$pids" ]; then
    echo "  no process listening on $PORT"
    exit 0
fi

echo "  found PID(s): $pids"
for pid in $pids; do
    kill -TERM "$pid" 2>/dev/null && echo "  sent TERM to $pid"
done
sleep 2
for pid in $pids; do
    if kill -0 "$pid" 2>/dev/null; then
        kill -9 "$pid" 2>/dev/null && echo "  force killed $pid"
    fi
done
echo "Done."
"""
        end_sh = self.output_dir / "end.sh"
        end_sh.write_text(content, encoding="utf-8")
        end_sh.chmod(0o755)
        print("[OK] end.sh 已生成 (停止 13156)")

    def _clean_descriptors(self):
        for pyc in self.output_dir.rglob("__pycache__"):
            if pyc.is_dir():
                shutil.rmtree(pyc, ignore_errors=True)
        print("[OK] 清理 __pycache__ 残留")

    def _package_tar(self):
        if self.tar_path.exists():
            self.tar_path.unlink()
        try:
            with tarfile.open(self.tar_path, "w:gz") as tar:
                tar.add(self.output_dir, arcname=self.output_dir.name)
        except Exception as e:
            print(f"[WARN] tar 失败: {e}")
            self._tar_path = None
            self._tar_sha = None
            return
        sha = hashlib.sha256(self.tar_path.read_bytes()).hexdigest()
        (self.tar_path.parent / f"{self.version_tag}.sha256").write_text(sha, encoding="utf-8")
        self._tar_path = self.tar_path
        self._tar_sha = sha
        mb = self.tar_path.stat().st_size / (1024 * 1024)
        print(f"[OK] tar.gz -> {self.tar_path.name} ({mb:.1f} MB)")

    def _report(self):
        total = sum(1 for _ in self.output_dir.rglob("*") if _.is_file())
        mb = sum(f.stat().st_size for f in self.output_dir.rglob("*") if f.is_file()) / (1024 * 1024)
        print()
        print("=" * 50)
        print("  strata-match linux 构建完成")
        print("=" * 50)
        print(f"  version : v{self.version}")
        print(f"  output  : {self.output_dir}")
        print(f"  files   : {total}")
        print(f"  size    : {mb:.1f} MB")
        if self._tar_path:
            tmb = self._tar_path.stat().st_size / (1024 * 1024)
            print(f"  tar.gz  : {self._tar_path.name} ({tmb:.1f} MB)")
            print(f"  sha256  : {self._tar_sha[:16]}...")
        print("=" * 50)
        print("  启动：tar -xzf *.tar.gz && cd strata-match-v* && bash start.sh")
        print("  停止：bash end.sh (按端口 13156 优雅停止)")
        print("=" * 50)


def main():
    ap = argparse.ArgumentParser(description="strata-match Linux 源码分发构建")
    ap.add_argument("--version", type=str, default=None, help="覆盖 VERSION 文件中的版本号")
    args = ap.parse_args()
    version = read_version(args.version)
    LinuxReleaseBuilder(version).run()


if __name__ == "__main__":
    main()
