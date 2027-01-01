#!/usr/bin/env python3
"""Build the installable Demand Radar skill and combined DSH plugin archives."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "demand-radar"
WORKBENCH = ROOT / "workbench"
DIST = ROOT / "dist"
SKIP_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".tmp"}
FIXED_TIME = (2026, 12, 19, 0, 0, 0)


def skill_version() -> str:
    sys.path.insert(0, str(SOURCE / "scripts"))
    from demandradar.constants import VERSION

    return VERSION


def is_included(path: Path, source: Path = SOURCE) -> bool:
    rel = path.relative_to(source)
    if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
        return False
    if path.suffix.lower() in {".pyc", ".pyo"} or path.name == ".DS_Store":
        return False
    return path.is_file()


def workbench_version() -> str:
    return json.loads((WORKBENCH / "package.json").read_text(encoding="utf-8"))["version"]


def pack_plugin_tarball(version: str) -> Path:
    """Build the DSH tarball from the repository root, which bundles the skill."""
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise SystemExit("npm 未找到；无法生成 DSH tarball")
    subprocess.run(
        [npm, "pack", "--pack-destination", str(DIST), "--json"],
        cwd=ROOT,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    target = DIST / f"dsh-plugin-demand-radar-workbench-{version}.tgz"
    if not target.is_file():
        raise SystemExit(f"npm pack 未生成 {target.name}")
    return target


def write_archive(target: Path, source: Path, prefix: str) -> tuple[int, str]:
    files = sorted(
        (p for p in source.rglob("*") if is_included(p, source)),
        key=lambda p: p.relative_to(source).as_posix(),
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in files:
            rel = path.relative_to(source).as_posix()
            info = zipfile.ZipInfo(f"{prefix}/{rel}", date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            archive.writestr(info, path.read_bytes())
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"built {target.relative_to(ROOT)}")
    print(f"files={len(files)} bytes={target.stat().st_size}")
    print(f"sha256={digest}")
    return len(files), digest


def build() -> list[Path]:
    version = skill_version()
    wb_version = workbench_version()
    root_manifest = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    if root_manifest.get("version") != wb_version:
        raise SystemExit("根目录 package.json 与 workbench/package.json 版本不一致")
    if not (SOURCE / "SKILL.md").is_file():
        raise SystemExit("缺少 demand-radar/SKILL.md，拒绝打包")
    if not (WORKBENCH / "client.js").is_file() or not (WORKBENCH / "package.json").is_file():
        raise SystemExit("workbench 源码不完整，拒绝打包")
    root_files = root_manifest.get("files", [])
    if "workbench" not in root_files or "demand-radar" not in root_files:
        raise SystemExit("根目录 package.json files 必须同时包含 workbench 和 demand-radar")
    DIST.mkdir(parents=True, exist_ok=True)
    skill_archive = DIST / f"demand-radar-skill-v{version}.zip"
    _, skill_digest = write_archive(skill_archive, SOURCE, "demand-radar")
    tarball = pack_plugin_tarball(wb_version)
    tarball_digest = hashlib.sha256(tarball.read_bytes()).hexdigest()
    print(f"built {tarball.relative_to(ROOT)}")
    print(f"bytes={tarball.stat().st_size}")
    print(f"sha256={tarball_digest}")
    checksum = DIST / "SHA256SUMS.txt"
    checksum.write_text(
        f"{skill_digest}  {skill_archive.name}\n"
        f"{tarball_digest}  {tarball.name}\n",
        encoding="utf-8",
        newline="\n",
    )
    return [skill_archive, tarball]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    build()
