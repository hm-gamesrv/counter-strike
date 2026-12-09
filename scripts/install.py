#!/usr/bin/env python3
"""把 download.py 展开的组件部署到 CS 1.6 / Condition Zero 服务端目录。

服务端原文件由 Dockerfile 的 DepotDownloader 步骤下载，本脚本只做本地文件操作：
    1. 用 ReHLDS 覆盖根级引擎文件；
    2. 把 ReGameDLL / Metamod-R / AMX Mod X / ReAPI / ReUnion / YaPB / AmxxEasyHttp
       合并成一份公共 share，再分别部署到 cstrike 与 czero；
    3. 把 ReDeathmatch 的插件与数据叠加到两个游戏目录；
    4. 改写 liblist.gam / liblist.gmm、modules.ini、plugins.ini、reunion.cfg；
    5. 清理多余地图与无用库。

用法：
    python3 install.py [--dest /app] [--deps /download/deps]
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path

REUNION_SALT = os.environ.get("REUNION_SALT", "cs16-dm-default-salt-change-me")


def log(message: str) -> None:
    print(f"==> {message}", flush=True)


def fail(message: str) -> None:
    raise SystemExit(f"error: {message}")


def merge_tree(source: Path, dest: Path) -> None:
    if not source.is_dir():
        fail(f"missing directory: {source}")
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, dest, dirs_exist_ok=True)


def ensure_amxx_module(cfg: Path, name: str) -> None:
    """确保 AMX Mod X 的 modules.ini 启用了指定模块。"""
    text = cfg.read_text(encoding="utf-8", errors="surrogateescape")
    if re.search(rf"(?m)^\s*{re.escape(name)}\s*$", text):
        return
    text = re.sub(rf"(?m)^\s*;+\s*{re.escape(name)}\s*$", "", text)
    text = text.rstrip("\n") + "\n" + name + "\n"
    cfg.write_text(text, encoding="utf-8", errors="surrogateescape")


def set_metamod_gamedll(game: Path) -> None:
    """让 liblist.gmm / liblist.gam 指向 Metamod（两种布局都可能出现）。"""
    changed = 0
    for name in ("liblist.gmm", "liblist.gam"):
        path = game / name
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="surrogateescape")
        updated, count = re.subn(
            r"(?m)^\s*gamedll_linux\s+.*$",
            'gamedll_linux "addons/metamod/metamod_i386.so"',
            text,
        )
        if count == 0:
            fail(f"no gamedll_linux line in {name}")
        path.write_text(updated, encoding="utf-8", errors="surrogateescape")
        changed += 1
    if changed == 0:
        fail("liblist.gam or liblist.gmm not found")


def configure_reunion(cfg: Path) -> None:
    """允许协议 47/48 的非 Steam 客户端，并满足 AuthVersion >= 3 对 salt 的要求。

    cid_NoSteam47/48 用 3（按客户端 IP 生成 STEAM_ 标识符）；值为 1 会被 ReUnion 判为非法。
    AuthVersion 为 4 时 SteamIdHashSalt 不能为空，否则 ReUnion 初始化失败。
    """
    text = cfg.read_text(encoding="utf-8", errors="surrogateescape")
    for key in (47, 48):
        pattern = re.compile(rf"(?m)^\s*#?\s*cid_NoSteam{key}\s*=.*$")
        line = f"cid_NoSteam{key} = 3"
        if pattern.search(text):
            text = pattern.sub(line, text, count=1)
        else:
            text = text.rstrip("\n") + "\n" + line + "\n"

    salt_pattern = re.compile(r"(?m)^\s*#?\s*SteamIdHashSalt\s*=.*$")
    salt_line = f"SteamIdHashSalt = {REUNION_SALT}"
    if salt_pattern.search(text):
        text = salt_pattern.sub(salt_line, text, count=1)
    else:
        text = text.rstrip("\n") + "\n" + salt_line + "\n"

    cfg.write_text(text, encoding="utf-8", errors="surrogateescape")


def write_metamod_plugins(share: Path) -> None:
    """按加载顺序写 Metamod 插件列表。"""
    plugins = share / "addons/metamod/plugins.ini"
    plugins.parent.mkdir(parents=True, exist_ok=True)
    plugins.write_text(
        "linux addons/reunion/reunion_mm_i386.so\n"
        "linux addons/yapb/bin/yapb.so\n"
        "linux addons/amxmodx/dlls/amxmodx_mm_i386.so\n",
        encoding="utf-8",
    )


def prepare_share(deps: Path, workdir: Path) -> tuple[Path, Path]:
    """从 deps 组装公共 share 与 ReHLDS 引擎目录。

    share 可直接叠加到 cstrike 或 czero：
        addons/      Metamod-R + AMX Mod X + ReAPI + ReUnion + YaPB + AmxxEasyHttp
        dlls/cs.so   ReGameDLL_CS
        delta.lst / game.cfg / game_init.cfg
        reunion.cfg  ReUnion 配置

    engine 是 ReHLDS 解压目录，由 install_engine 覆盖到服务端根级。
    """
    engine = deps / "rehlds/bin/linux32"
    if not engine.is_dir():
        fail(f"missing ReHLDS engine: {engine}; run download.py first")

    share = workdir / "share"
    share.mkdir(parents=True)
    merge_tree(deps / "regamedll/bin/linux32/cstrike", share)
    merge_tree(deps / "metamod/addons", share / "addons")
    merge_tree(deps / "amxmodx/addons", share / "addons")
    merge_tree(deps / "reapi/addons", share / "addons")

    modules = share / "addons/amxmodx/configs/modules.ini"
    if not modules.exists():
        fail(f"missing AMX Mod X modules config: {modules}")
    ensure_amxx_module(modules, "reapi")

    merge_tree(deps / "reunion/addons", share / "addons")
    shutil.copy2(deps / "reunion/reunion.cfg", share / "reunion.cfg")
    configure_reunion(share / "reunion.cfg")

    merge_tree(deps / "yapb/addons", share / "addons")
    merge_tree(deps / "easyhttp/addons", share / "addons")
    ensure_amxx_module(modules, "easy_http")

    write_metamod_plugins(share)
    return share, engine


def install_engine(dest: Path, engine: Path) -> None:
    """用 ReHLDS 覆盖根级引擎文件。"""
    log("deploying ReHLDS engine")
    merge_tree(engine, dest)
    for name in ("hlds_linux", "hlds_run"):
        (dest / name).chmod(0o755)


def install_cstrike(dest: Path, share: Path) -> None:
    """把公共组件部署到 cstrike。"""
    log("deploying cstrike")
    game = dest / "cstrike"
    if not game.is_dir():
        fail(f"missing cstrike directory: {game}")
    merge_tree(share, game)
    set_metamod_gamedll(game)


def install_czero(dest: Path, share: Path) -> None:
    """把公共组件部署到 czero，不读取 cstrike 的部署结果。"""
    log("deploying czero")
    game = dest / "czero"
    if not game.is_dir():
        fail(f"missing czero directory: {game}")
    merge_tree(share, game)
    set_metamod_gamedll(game)


def install_redm(dest: Path, deps: Path) -> None:
    """把 ReDeathmatch 的插件与数据叠加到 cstrike 和 czero。"""
    log("deploying ReDeathmatch")
    source = deps / "redm/cstrike"
    if not source.is_dir():
        fail(f"missing ReDeathmatch: {source}; run download.py first")
    for game in ("cstrike", "czero"):
        target = dest / game
        if not target.is_dir():
            fail(f"missing {game} directory: {target}")
        merge_tree(source, target)


def prune(dest: Path) -> None:
    """cstrike 保留 de_dust2，czero 保留 de_dust2_cz，删除 64 位库与 DepotDownloader 缓存。"""
    log("pruning extra files")
    keep = {"cstrike": "de_dust2.", "czero": "de_dust2_cz."}
    for mod, prefix in keep.items():
        maps = dest / mod / "maps"
        if not maps.is_dir():
            continue
        for entry in maps.iterdir():
            if entry.name.startswith(prefix):
                continue
            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()

    shutil.rmtree(dest / "valve/maps", ignore_errors=True)
    for name in (
        "libsteamwebrtc.so",
        "linux64/steamclient.so",
        "linux64/libsteamwebrtc.so",
    ):
        (dest / name).unlink(missing_ok=True)
    shutil.rmtree(dest / ".DepotDownloader", ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="deploy CS 1.6 / Condition Zero server components")
    parser.add_argument(
        "--dest",
        default=os.environ.get("CS_DIR", "/app"),
        help="server directory (default: %(default)s)",
    )
    parser.add_argument(
        "--deps",
        default="/deps",
        help="component directory produced by download.py (default: %(default)s)",
    )
    args = parser.parse_args()

    dest = Path(args.dest).resolve()
    deps = Path(args.deps).resolve()
    if not (dest / "hlds_linux").exists():
        fail(f"server files not found: {dest}/hlds_linux; run the Dockerfile DepotDownloader step first")
    if not deps.is_dir():
        fail(f"component directory not found: {deps}; run download.py first")

    with tempfile.TemporaryDirectory(prefix="cs-") as tmp:
        share, engine = prepare_share(deps, Path(tmp))
        install_engine(dest, engine)
        install_cstrike(dest, share)
        install_czero(dest, share)
        install_redm(dest, deps)
        prune(dest)

    log(f"done: {dest}")


if __name__ == "__main__":
    main()
