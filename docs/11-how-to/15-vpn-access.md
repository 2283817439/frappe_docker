---
title: VPN 访问
---

# 打开 VPN 后访问 ERPNext

目标：电脑、手机、PDA 连上 VPN 后，打开内网地址就能进 ERPNext，
不连 VPN 的人进不来，ERP 不直接暴露到公网。

## 为什么连上 VPN 却进不去

常见三个原因，本仓库的两个 override 分别解决：

| 现象 | 原因 | 解法 |
| --- | --- | --- |
| 打开是 404 / Site not found | 站点按访问域名/IP 识别，VPN 地址对不上站点名 | `compose.vpn-access.yaml` 把站点名固定 |
| 连接被拒绝 / 一直转圈 | 前端端口没发布，或只绑了 127.0.0.1 | `compose.vpn-access.yaml` 发布端口并可绑定 VPN 网卡 IP |
| VPN 能连上但 ping 不通服务器内网地址 | 客户端路由没包含服务器网段（分流没配对） | 客户端 `AllowedIPs` 包含 VPN 网段（和需要的局域网网段） |

## 情况一：已有 VPN（公司 VPN / Tailscale / OpenVPN）

只叠加 `compose.vpn-access.yaml`（代替 `compose.noproxy.yaml`，
不要两个一起用，端口会冲突）：

```ini
# .env
FRAPPE_SITE_NAME=frontend
# 只监听 VPN 网卡，公网和局域网都扫不到；Tailscale 填 100.x.x.x，
# WireGuard 填 10.13.13.1。不确定就先留 0.0.0.0 并配防火墙（见下）。
VPN_BIND_ADDRESS=10.13.13.1
HTTP_PUBLISH_PORT=8080
```

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.zh-cn.yaml \
  -f overrides/compose.vpn-access.yaml \
  up -d
```

客户端连上 VPN 后访问 `http://<服务器VPN地址>:8080`。

## 情况二：没有 VPN，用自带 WireGuard

再叠加 `compose.wireguard.yaml`，它会起一个 WireGuard 服务端并
生成客户端配置：

```ini
# .env
WG_SERVER_URL=服务器公网IP或域名
WG_PEERS=phone,laptop,pda
# 默认只让 VPN 网段流量走隧道；还要访问服务器所在局域网时加上局域网网段
WG_ALLOWED_IPS=10.13.13.0/24
VPN_BIND_ADDRESS=10.13.13.1
```

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.zh-cn.yaml \
  -f overrides/compose.vpn-access.yaml \
  -f overrides/compose.wireguard.yaml \
  up -d
```

前置条件：

- 云服务器安全组放行 **UDP 51820** 入站；
- 服务器在家里/公司内网时，路由器要做 UDP 51820 端口转发到服务器，
  且宽带要有公网 IP；没有公网 IP 就改用 Tailscale（情况一）；
- 宿主机 Linux 内核 5.6+（自带 WireGuard 模块）。

给手机/PDA 导入配置（显示二维码，WireGuard App 扫码即可）：

```sh
docker compose exec wireguard /app/show-peer phone
docker compose exec wireguard /app/show-peer pda
```

电脑端配置文件在 `wireguard-config` 卷的 `peer_laptop/` 目录里，
用 WireGuard 客户端导入。连上后访问 `http://10.13.13.1:8080`。

客户端配置里有私钥：一人一份，不要转发、不要提交到 Git；
设备丢了就把对应 peer 从 `WG_PEERS` 里删掉并重建 wireguard 容器，
旧配置立即失效。

## 防火墙（VPN_BIND_ADDRESS=0.0.0.0 时必须配）

只允许 VPN 网段访问 8080，其它来源拒绝（ufw 示例）：

```sh
sudo ufw allow from 10.13.13.0/24 to any port 8080 proto tcp
sudo ufw deny 8080/tcp
```

## 验证

```sh
# 服务器上：端口在监听
curl -I http://10.13.13.1:8080
# 客户端连上 VPN 后：能打开登录页；断开 VPN 后应打不开（绑定 VPN IP 时）
```

## 排障

- **404 / Site not found**：站点名不对。`FRAPPE_SITE_NAME` 要和实际
  站点名一致（`docker compose exec backend ls sites` 看），改完
  `docker compose up -d frontend` 重建前端容器。
- **登录后跳回登录页 / 循环跳转**：多半是前面又套了反向代理且
  协议头不对。VPN 直连不要叠加 traefik/https override；
  要 HTTPS 就用域名 + `compose.https.yaml`，不要和 vpn-access 混用。
- **页面能开但实时通知/扫码枪回车没反应**：WebSocket 没通，
  检查 8080 是否被中间防火墙只放行了普通 HTTP（一般不会），
  或浏览器是否拦截了非安全上下文的功能（摄像头扫码需要 HTTPS
  或 localhost，VPN 内的 http 地址用不了摄像头扫码，
  PDA 硬件扫码头和扫码枪不受影响）。
- **WireGuard 握手不上**：先查 UDP 51820 是否真的通
  （安全组、路由器转发、运营商是否封 UDP），再看
  `docker compose logs wireguard`。
