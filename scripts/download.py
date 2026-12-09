#!/usr/bin/env python3
"""下载 CS 服务端所需的第三方组件，按组件分目录展开，供 install.py 部署。

产出目录（--dest）：
    rehlds/      ReHLDS（bin/linux32）
    regamedll/   ReGameDLL_CS（bin/linux32/cstrike）
    metamod/     Metamod-R（addons）
    amxmodx/     AMX Mod X（addons）
    reapi/       ReAPI（addons）
    reunion/     ReUnion（addons、reunion.cfg）
    yapb/        YaPB（addons）
    easyhttp/    AmxxEasyHttp（addons）
    redm/        ReDeathmatch（cstrike，不含 addons/amxmodx/scripting）

用法：
    python3 download.py [--dest /deps]

各组件版本可用同名环境变量覆盖（REHLDS_VER、AMXX_VER 等）。
"""

from __future__ import annotations

import argparse
import os
import shutil
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

REHLDS_VER = os.environ.get("REHLDS_VER", "3.15.0.896")
REGAMEDLL_VER = os.environ.get("REGAMEDLL_VER", "5.30.0.814")
METAMOD_VER = os.environ.get("METAMOD_VER", "1.3.0.149")
AMXX_TAG = os.environ.get("AMXX_TAG", "1.10.0.5490")
AMXX_VER = os.environ.get("AMXX_VER", "1.10.0-git5490")
REAPI_VER = os.environ.get("REAPI_VER", "5.29.0.358")
REUNION_VER = os.environ.get("REUNION_VER", "0.2.0.34")
YAPB_VER = os.environ.get("YAPB_VER", "4.8.1435")
EASYHTTP_VER = os.environ.get("EASYHTTP_VER", "1.5.0")
REDM_VER = os.environ.get("REDM_VER") or "1.0.0-b11"

# ReDeathmatch 的脚本源码运行时用不到，下载时直接跳过
REDM_SKIP = "cstrike/addons/amxmodx/scripting"


def log(message: str) -> None:
    print(f"==> {message}", flush=True)


def fail(message: str) -> None:
    raise SystemExit(f"error: {message}")


def download(url: str, dest: Path, attempts: int = 3) -> None:
    log(f"downloading {url.rsplit('/', 1)[-1]}")
    request = urllib.request.Request(url, headers={"User-Agent": "cs16-component-downloader"})
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                with dest.open("wb") as file:
                    shutil.copyfileobj(response, file)
            return
        except OSError as error:
            if attempt == attempts:
                raise
            log(f"download failed ({error}), retry {attempt}/{attempts - 1}")
            time.sleep(2)


def extract_zip(archive: Path, dest: Path, skip_prefix: str = "") -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            if skip_prefix and info.filename.startswith(skip_prefix):
                continue
            path = Path(bundle.extract(info, dest))
            # zipfile 不恢复 Unix 权限，这里补回
            mode = info.external_attr >> 16
            if mode:
                os.chmod(path, mode)


def extract_tar(archive: Path, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as bundle:
        bundle.extractall(dest, filter="data")


def fetch_rehlds(dest: Path, workdir: Path) -> None:
    log(f"preparing ReHLDS {REHLDS_VER}")
    archive = workdir / "rehlds.zip"
    download(
        "https://github.com/rehlds/ReHLDS/releases/download/"
        f"{REHLDS_VER}/rehlds-bin-{REHLDS_VER}.zip",
        archive,
    )
    target = dest / "rehlds"
    extract_zip(archive, target)
    if not (target / "bin/linux32").is_dir():
        fail(f"unexpected ReHLDS layout, missing {target}/bin/linux32")


def fetch_regamedll(dest: Path, workdir: Path) -> None:
    log(f"preparing ReGameDLL_CS {REGAMEDLL_VER}")
    archive = workdir / "regamedll.zip"
    download(
        "https://github.com/rehlds/ReGameDLL_CS/releases/download/"
        f"{REGAMEDLL_VER}/regamedll-bin-{REGAMEDLL_VER}.zip",
        archive,
    )
    extract_zip(archive, dest / "regamedll")


def fetch_metamod(dest: Path, workdir: Path) -> None:
    log(f"preparing Metamod-R {METAMOD_VER}")
    archive = workdir / "metamod.zip"
    download(
        "https://github.com/rehlds/Metamod-R/releases/download/"
        f"{METAMOD_VER}/metamod-bin-{METAMOD_VER}.zip",
        archive,
    )
    extract_zip(archive, dest / "metamod")


def fetch_amxmodx(dest: Path, workdir: Path) -> None:
    log(f"preparing AMX Mod X {AMXX_VER}")
    base = workdir / "amxx-base.tar.gz"
    game = workdir / "amxx-cstrike.tar.gz"
    base_url = (
        "https://github.com/alliedmodders/amxmodx/releases/download/"
        f"{AMXX_TAG}/amxmodx-{AMXX_VER}-base-linux.tar.gz"
    )
    game_url = (
        "https://github.com/alliedmodders/amxmodx/releases/download/"
        f"{AMXX_TAG}/amxmodx-{AMXX_VER}-cstrike-linux.tar.gz"
    )
    download(base_url, base)
    download(game_url, game)
    target = dest / "amxmodx"
    extract_tar(base, target)
    extract_tar(game, target)  # cstrike 包覆盖同名文件


def fetch_reapi(dest: Path, workdir: Path) -> None:
    log(f"preparing ReAPI {REAPI_VER}")
    archive = workdir / "reapi.zip"
    download(
        "https://github.com/rehlds/ReAPI/releases/download/"
        f"{REAPI_VER}/reapi-bin-{REAPI_VER}.zip",
        archive,
    )
    extract_zip(archive, dest / "reapi")


def fetch_reunion(dest: Path, workdir: Path) -> None:
    log(f"preparing ReUnion {REUNION_VER}")
    archive = workdir / "reunion.zip"
    download(
        "https://github.com/rehlds/ReUnion/releases/download/"
        f"{REUNION_VER}/reunion-{REUNION_VER}.zip",
        archive,
    )
    extract_zip(archive, dest / "reunion")


def fetch_yapb(dest: Path, workdir: Path) -> None:
    log(f"preparing YaPB {YAPB_VER}")
    archive = workdir / "yapb-linux.tar.xz"
    download(
        "https://github.com/yapb/yapb/releases/download/continuous/"
        f"yapb-{YAPB_VER}-linux.tar.xz",
        archive,
    )
    extract_tar(archive, dest / "yapb")


def fetch_easyhttp(dest: Path, workdir: Path) -> None:
    log(f"preparing AmxxEasyHttp {EASYHTTP_VER}")
    archive = workdir / "easyhttp.zip"
    download(
        "https://github.com/Next21Team/AmxxEasyHttp/releases/download/"
        f"{EASYHTTP_VER}/AmxxEasyHttp-{EASYHTTP_VER}-linux-i386.zip",
        archive,
    )
    extract_zip(archive, dest / "easyhttp")


def fetch_redm(dest: Path, workdir: Path) -> None:
    log(f"preparing ReDeathmatch {REDM_VER}")
    archive = workdir / "redm.zip"
    download(
        "https://github.com/ReDeathmatch/ReDeathmatch_AMXX/releases/download/"
        f"{REDM_VER}/ReDeathmatch-{REDM_VER}.zip",
        archive,
    )
    extract_zip(archive, dest / "redm", skip_prefix=REDM_SKIP)


def main() -> None:
    parser = argparse.ArgumentParser(description="download CS server components")
    parser.add_argument(
        "--dest",
        default="/deps",
        help="component directory (default: %(default)s)",
    )
    args = parser.parse_args()

    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="cs-dl-") as tmp:
        workdir = Path(tmp)
        fetch_rehlds(dest, workdir)
        fetch_regamedll(dest, workdir)
        fetch_metamod(dest, workdir)
        fetch_amxmodx(dest, workdir)
        fetch_reapi(dest, workdir)
        fetch_reunion(dest, workdir)
        fetch_yapb(dest, workdir)
        fetch_easyhttp(dest, workdir)
        fetch_redm(dest, workdir)

    log(f"done: {dest}")


if __name__ == "__main__":
    main()
