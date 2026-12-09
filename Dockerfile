# =================
# Builder：下载服务端与组件，组装完整的 /app
# =================
FROM python:3.15-slim AS builder

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates wget unzip \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /opt/depot-downloader \
    && wget -qO /opt/depot-downloader/DepotDownloader-linux-x64.zip \
    https://github.com/SteamRE/DepotDownloader/releases/download/DepotDownloader_3.4.0/DepotDownloader-linux-x64.zip \
    && unzip /opt/depot-downloader/DepotDownloader-linux-x64.zip -d /opt/depot-downloader

# 1: Base Goldsrc Shared Content 
# 11: Counter-Strike Base Content
# 81: Condition Zero Base Content
# 4: Linux dedicated server
# 1006: Steamworks SDK Redist (LINUX32)
RUN /opt/depot-downloader/DepotDownloader -os linux -validate -dir /app -app 90 -depot 1 -manifest 5928322771446233610 \
    && /opt/depot-downloader/DepotDownloader -os linux -validate -dir /app -app 90 -depot 11 -manifest 4720911300072406946 \
    && /opt/depot-downloader/DepotDownloader -os linux -validate -dir /app -app 90 -depot 81 -manifest 3601230779843470737 \
    && /opt/depot-downloader/DepotDownloader -os linux -validate -dir /app -app 90 -depot 4 -manifest 8690279432129063737 \
    && /opt/depot-downloader/DepotDownloader -os linux -validate -dir /app -app 90 -depot 1006 -manifest 6403079453713498174 

COPY scripts/download.py /usr/local/bin/download.py
RUN python3 /usr/local/bin/download.py --dest /deps

COPY scripts/install.py /usr/local/bin/install.py
RUN python3 /usr/local/bin/install.py --dest /app --deps /deps

# 本地覆盖：_share 同时用于 cstrike 与 czero，mod 目录只放各自专属文件
COPY ["./patch/_share/", "/app/cstrike/"]
COPY ["./patch/_share/", "/app/czero/"]
COPY ["./patch/cstrike/", "/app/cstrike/"]
COPY ["./patch/czero/", "/app/czero/"]
COPY ["./patch/start-server.sh", "/app/start-server.sh"]

RUN chown -R 1000:1000 /app

# ===================
# 运行镜像
# ===================
FROM debian:trixie-slim AS base

ENV TZ=Asia/Shanghai \
    LANG=C.UTF-8

RUN dpkg --add-architecture i386 \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
    ca-certificates \
    libc6:i386 \
    libstdc++6:i386 \
    libgcc-s1:i386 \
    libcurl4:i386 \
    zlib1g:i386 \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -g 1000 gamesrv \
    && useradd --create-home --uid 1000 --gid 1000 --shell /usr/sbin/nologin gamesrv

COPY --from=builder --chown=1000:1000 ["/app", "/app"]
COPY --from=builder --chown=1000:1000 ["/app/steamclient.so", "/home/gamesrv/.steam/sdk32/steamclient.so"]

EXPOSE 27015/udp 27015/tcp

WORKDIR /app
USER 1000:1000
CMD ["bash", "/app/start-server.sh", "+map", "de_dust2"]
