# Counter-Strike Server

## 1. 简述

CS 1.6 / CSCZ 插件服务器。

**特点：**

- 基于 steam_legacy (Pre-25th Anniversary Build) 版本的服务端
- ReHLDS + ReGameDLL_CS + Metamod-R + AMX Mod X 基架
- 使用 ReDeathmatch 实现死斗模式，可在运行时通过 rcon 切换为常规模式
- 使用 YaPB 实现 Bot 功能
- 使用 ReUnion 实现跨联机协议（47/48）以及非 Steam 客户端之间的互通联机

镜像内同时部署 `cstrike` 和 `czero`，通过 `-game` 选择：

```bash
# CS 1.6（默认死斗）
bash /app/start-server.sh +map de_dust2

# Condition Zero
bash /app/start-server.sh -game czero +map de_dust2_cz
```

死斗与常规模式共享同一套服务端，运行时用 rcon 切换：

```bash
# 常规模式（关闭 ReDeathmatch，保留 10 个 Bot）
rcon exec cfg/gamemode_vanilla.cfg

# 切回死斗
rcon exec cfg/gamemode_deathmatch.cfg
```

**可用版本：**

| 镜像 tag | target | 说明                       |
| -------- | ------ | -------------------------- |
| `latest` | `base` | CS 1.6 / CZ 服务端，默认死斗 |
| `1.6-dm` | `base` | 同上，沿用历史 tag           |

**组件版本：**

| 组件          | 版本             |
| ------------- | ---------------- |
| ReHLDS        | 3.15.0.896       |
| ReGameDLL_CS  | 5.30.0.814       |
| Metamod-R     | 1.3.0.149        |
| AMX Mod X     | 1.10.0-git5490   |
| ReAPI         | 5.29.0.358       |
| ReUnion       | 0.2.0.34         |
| YaPB          | 4.8.1435         |
| AmxxEasyHttp  | 1.5.0            |
| ReDeathmatch  | 1.0.0-b11        |

## 2. 资源占用信息

### 2.1. 端口

| 端口号 | 协议 | 说明         |
| ------ | ---- | ------------ |
| 27015  | UDP  | 游戏联机端口 |
| 27015  | TCP  | RCON 端口    |

## 3. 构建与运行

### 3.1. 构建并运行（Docker）

例：CS1.6 死亡竞赛：

```bash
docker build --target base -t counter-strike:1.6-dm-temp . && \
    docker run --rm -it \
        -p 27015:27015/udp \
        -p 27015:27015/tcp \
        counter-strike:1.6-dm-temp
```

镜像启动时执行 `cfg/gamemode_deathmatch.cfg`，默认死斗；用 rcon `exec cfg/gamemode_vanilla.cfg` 切到常规模式：`redm_active 0`、`mp_freeforall 0`、`yb_csdm_mode 0`，保留 10 个 Bot，再 `exec cfg/gamemode_deathmatch.cfg` 切回。

### 3.2. 运行服务器（Podman）

例：CS1.6 死亡竞赛（1.6-dm-latest）：

```bash
IMAGE=ghcr.io/hm-gamesrv/counter-strike:1.6-dm-latest

if ! podman pull "$IMAGE"; then
    exit 1
fi

podman run --rm -it \
    --name counter-strike-1.6-dm \
    --userns keep-id \
    --network pasta \
    -p 27015:27015/udp \
    -p 27015:27015/tcp \
    "$IMAGE"
```

## 4. 目录结构

| 路径           | 说明                                                         |
| -------------- | ------------------------------------------------------------ |
| `Dockerfile`   | builder 下载并组装完整的 `/app`，运行镜像只复制 `/app`         |
| `scripts/download.py` | 下载 ReHLDS / ReGameDLL / Metamod / AMXX / ReAPI / ReUnion / YaPB / AmxxEasyHttp / ReDeathmatch，按组件分目录展开 |
| `scripts/install.py` | 把已下载组件（含 ReDeathmatch）部署到服务端，改写 `liblist`、`modules.ini`、`plugins.ini`、`reunion.cfg` 并裁剪冗余文件 |
| `patch/start-server.sh` | 启动脚本                                            |
| `patch/_share`  | 同时覆盖 `cstrike` 与 `czero`：`server.cfg`、`cfg/gamemode_*.cfg`、AMXX/YaPB 配置、出生点、导航图 |
| `patch/cstrike` | 仅 CS 1.6：`mapcycle.txt`、地图                              |
| `patch/czero`  | 仅 Condition Zero：`mapcycle.txt`                            |
