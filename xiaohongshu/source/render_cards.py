#!/usr/bin/env python3
"""Render the Xiaohongshu card HTML files to 1080×1440 PNGs with local Chrome."""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
OUTPUT = SOURCE.parent / "images"


def find_chrome() -> Path:
    candidates = [
        os.environ.get("CHROME_PATH", ""),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    raise SystemExit("找不到 Chrome/Edge。请设置环境变量 CHROME_PATH 后重试。")


def render_one(chrome: Path, html: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        output.unlink()
    profile = tempfile.mkdtemp(prefix="demand-radar-xhs-")
    args = [
        str(chrome),
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        "--window-size=1080,1440",
        "--virtual-time-budget=2500",
        f"--user-data-dir={profile}",
        f"--screenshot={output.resolve()}",
        html.resolve().as_uri(),
    ]
    process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 35
    try:
        while time.time() < deadline:
            if process.poll() is not None and output.exists() and output.stat().st_size > 10_000:
                break
            time.sleep(0.2)
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=4)
            except subprocess.TimeoutExpired:
                process.kill()
            raise RuntimeError(f"渲染超时：{html.name}")
        if process.returncode not in (0, None):
            raise RuntimeError(f"Chrome 渲染失败（exit {process.returncode}）：{html.name}")
        # Give Chrome's screenshot writer a brief moment to flush on slower disks.
        for _ in range(20):
            if output.exists() and output.stat().st_size > 10_000:
                break
            time.sleep(0.15)
        if not output.exists() or output.stat().st_size <= 10_000:
            raise RuntimeError(f"没有生成有效截图：{html.name}")
        print(f"rendered {output.name} ({output.stat().st_size:,} bytes)")
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", nargs="*", help="卡片文件名或前缀；省略则渲染全部 HTML")
    parser.add_argument("--output-dir", default=str(OUTPUT))
    args = parser.parse_args()
    chrome = find_chrome()
    output_dir = Path(args.output_dir)
    files = sorted(SOURCE.glob("[0-9][0-9]_*.html"))
    if args.cards:
        selected = []
        for wanted in args.cards:
            match = [f for f in files if f.name == wanted or f.stem == wanted or f.stem.startswith(wanted)]
            if not match:
                raise SystemExit(f"找不到卡片：{wanted}")
            selected.extend(match)
        files = selected
    for html in files:
        render_one(chrome, html, output_dir / f"{html.stem}.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
