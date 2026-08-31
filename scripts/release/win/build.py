#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
strata-match Windows 源码分发构建脚本
=========================================================================
对标 text-cli/scripts/release/win/build.py，但针对 strata-match 简化：

  - 运行时不依赖 build-all.py：src/ 本身就是自包含运行时（app/ + config.yaml
    + requirements.txt），无需「骨架 → 运行时」转换。
  - 启动入口修正为真实可用命令：
        cd src && pip install -r requirements.txt && python -m app.main
    （旧 .dev/release-script 写成 `python -m strata-match.main`，路径错误，
     真实包是 `app.main`，且 config.yaml 位于 src/ 根。）
  - 源码分发：目标机 pip install，不做 PyInstaller 冻结二进制。

排除项（运行时库/缓存不随包分发，首次启动 init_db() 自动生成）：
    __pycache__  *.pyc  .venv  venv  *.db  *.db-shm  *.db-wal

用法：
    python scripts/release/win/build.py
    python scripts/release/win/build.py --version 0.2.0

产物：
    deploy/win/strata-match-v{VERSION}/
    deploy/win/strata-match-v{VERSION}.zip
    deploy/win/strata-match-v{VERSION}.zip.sha256

包内仅含 src/ + start.bat + end.bat（不携带 README/LICENSE/CHANGELOG/docs 等额外 md）。
"""

from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import shutil
import subprocess
import sys

# ---------------------------------------------------------------------------
# 路径锚定（脚本位于 scripts/release/win/build.py → parents[3] = 仓库根）
# ---------------------------------------------------------------------------
REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
VERSION_FILE = REPO_ROOT / "VERSION"
SRC_DIR = REPO_ROOT / "src"
DEPLOY_ROOT = REPO_ROOT / "deploy" / "win"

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


class WinReleaseBuilder:
    def __init__(self, version: str):
        self.version = version
        self.version_tag = f"strata-match-v{version}"
        self.output_dir = DEPLOY_ROOT / self.version_tag
        self.zip_path = DEPLOY_ROOT / f"{self.version_tag}.zip"
        self._zip_sha: str | None = None
        self._zip_path = None

    # ------------------------------------------------------------------
    def run(self):
        self._check_prerequisites()
        self._clean_old()
        self._assemble_src()
        self._generate_start_bat()
        self._generate_end_bat()
        self._clean_descriptors()
        self._package_zip()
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
        """拷贝 src/ 为运行时根，排除 db/cache。"""
        dst = self.output_dir / "src"
        shutil.copytree(SRC_DIR, dst, ignore=IGNORE)
        n = sum(1 for _ in dst.rglob("*") if _.is_file())
        print(f"[OK] 源码 -> {dst.relative_to(REPO_ROOT)} ({n} 文件, 已排除 db/cache)")

    def _generate_start_bat(self):
        content = f"""@echo off
chcp 65001 >nul
title strata-match v{self.version} - Windows

echo ========================================
echo   strata-match v{self.version} - Windows
echo ========================================
echo.

:: API Key 透传（config.yaml 中 api_key 为占位符，真实 key 走环境变量）
if "%OPENAI_API_KEY%"=="" (
    if not "%DEEPSEEK_API_KEY%"=="" set "OPENAI_API_KEY=%DEEPSEEK_API_KEY%"
)
if not "%OPENAI_API_KEY%"=="" (
    echo [OK] OPENAI_API_KEY set
) else (
    echo [WARN] OPENAI_API_KEY not set; LLM calls will fail. set OPENAI_API_KEY=sk-xxx
)

:: python 检查
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERR] Python not found or not in PATH
    pause
    exit /b 1
)

:: 安装依赖（源码分发：目标机 pip install）
echo [INFO] Installing dependencies (src/requirements.txt)...
pip install -r "%~dp0src\\requirements.txt" --quiet
if %errorlevel% neq 0 (
    echo [ERR] pip install failed
    pause
    exit /b 1
)
echo [OK] Dependencies ready

:: 启动服务（config.yaml 与 app/ 均在 src/ 下）
echo [INFO] Starting strata-match (http://0.0.0.0:13156)...
cd /d "%~dp0src"
python -m app.main

pause
"""
        (self.output_dir / "start.bat").write_text(content, encoding="utf-8")
        print("[OK] start.bat 已生成")

    def _generate_end_bat(self):
        """生成 end.bat，按端口优雅停止服务进程（对标 text-cli）。"""
        content = """@echo off
chcp 65001 >nul
title strata-match stop

echo Stopping strata-match (port 13156)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :13156 ^| findstr LISTENING') do (
    taskkill /PID %%a /F >nul 2>&1
    if not errorlevel 1 echo   stopped PID %%a
)
echo Done.
pause
"""
        (self.output_dir / "end.bat").write_text(content, encoding="utf-8")
        print("[OK] end.bat 已生成 (停止 13156)")

    def _clean_descriptors(self):
        """清除 copytree 可能残留的 __pycache__。"""
        for pyc in self.output_dir.rglob("__pycache__"):
            if pyc.is_dir():
                shutil.rmtree(pyc, ignore_errors=True)
        print("[OK] 清理 __pycache__ 残留")

    def _package_zip(self):
        if self.zip_path.exists():
            self.zip_path.unlink()
        cmd = [
            "powershell", "-NoProfile", "-Command",
            f"Compress-Archive -Path '{self.output_dir}' -DestinationPath '{self.zip_path}'"
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"[WARN] zip 失败: {result.stderr.strip()}")
            self._zip_path = None
            self._zip_sha = None
            return
        sha = hashlib.sha256(self.zip_path.read_bytes()).hexdigest()
        (self.zip_path.parent / f"{self.version_tag}.sha256").write_text(sha, encoding="utf-8")
        self._zip_path = self.zip_path
        self._zip_sha = sha
        mb = self.zip_path.stat().st_size / (1024 * 1024)
        print(f"[OK] zip -> {self.zip_path.name} ({mb:.1f} MB)")

    def _report(self):
        total = sum(1 for _ in self.output_dir.rglob("*") if _.is_file())
        mb = sum(f.stat().st_size for f in self.output_dir.rglob("*") if f.is_file()) / (1024 * 1024)
        print()
        print("=" * 50)
        print("  strata-match win 构建完成")
        print("=" * 50)
        print(f"  version : v{self.version}")
        print(f"  output  : {self.output_dir}")
        print(f"  files   : {total}")
        print(f"  size    : {mb:.1f} MB")
        if self._zip_path:
            zmb = self._zip_path.stat().st_size / (1024 * 1024)
            print(f"  zip     : {self._zip_path.name} ({zmb:.1f} MB)")
            print(f"  sha256  : {self._zip_sha[:16]}...")
        print("=" * 50)
        print("  启动：解压后双击 start.bat")
        print("  或手动：cd src && pip install -r requirements.txt && python -m app.main")
        print("=" * 50)


def main():
    ap = argparse.ArgumentParser(description="strata-match Windows 源码分发构建")
    ap.add_argument("--version", type=str, default=None, help="覆盖 VERSION 文件中的版本号")
    args = ap.parse_args()
    version = read_version(args.version)
    WinReleaseBuilder(version).run()


if __name__ == "__main__":
    main()
