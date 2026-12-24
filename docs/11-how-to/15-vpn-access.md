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

## 花生壳内网穿透 + 打开 VPN 进不去

场景：ERPNext 用贝锐花生壳做内网穿透，平时用花生壳域名能进；
一打开 VPN（代理/加速类 VPN，或公司 VPN）就进不去，关掉又能进。
目标是开和关都能进。

原因：VPN 打开后，访问花生壳域名的流量被 VPN 劫持走了——
要么 DNS 被 VPN 换掉、解析到错误地址，要么流量绕到 VPN 出口
再回来被花生壳节点/公司防火墙挡掉，要么 VPN 客户端禁止访问
局域网地址。ERPNext 本身没问题，问题在客户端的流量分流。

### 服务器侧先这样配

叠加 `compose.vpn-access.yaml`，但绑定地址不要只绑 VPN 网卡，
花生壳客户端要能转发到这个端口：

```ini
FRAPPE_SITE_NAME=frontend
VPN_BIND_ADDRESS=0.0.0.0
HTTP_PUBLISH_PORT=8080
```

花生壳映射的内网地址填服务器局域网 IP:8080（或 127.0.0.1:8080，
看花生壳客户端装在哪台机器）。固定站点名后，花生壳域名、
局域网 IP、VPN IP 三种地址进的都是同一个站点。

### 客户端三选一（推荐第一种）

**一、VPN 里给花生壳域名加直连（分流）规则**，开和关都用同一个
花生壳地址，不用切换：

- Clash / Clash Verge / Mihomo 类，在规则里加（放在最前面）：

  ```yaml
  - DOMAIN-SUFFIX,goho.co,DIRECT
  - DOMAIN-SUFFIX,vicp.net,DIRECT
  - DOMAIN-SUFFIX,vicp.cc,DIRECT
  - DOMAIN-SUFFIX,oray.com,DIRECT
  - DOMAIN-SUFFIX,oray.net,DIRECT
  - DOMAIN-SUFFIX,vicp.fun,DIRECT
  ```

  用自己的域名时，把域名本身也加一条 `DOMAIN,你的域名,DIRECT`。
- Surge / Shadowrocket / Quantumult X 类：同理加 `DOMAIN-SUFFIX,...,DIRECT`。
- 365VPN 类一键 VPN：先把模式从「全局」切到「智能分流」，
  国内域名本应直连；还进不去就在它的路由/分流设置里给花生壳
  域名（如 `vicp.fun` 后缀）加自定义直连规则。没有这个设置时，
  用下面第二种双地址，或在 Windows 系统代理例外里加 `*.vicp.fun`。
- 公司 VPN（OpenVPN/WireGuard/AnyConnect 等）：改成分流模式，
  只把公司网段走隧道（WireGuard 是 `AllowedIPs` 只写公司网段，
  不要写 `0.0.0.0/0`）；公司 VPN 不允许改分流时，用下面第二种。

**二、双地址**：关 VPN 用花生壳域名，开 VPN 用服务器局域网 IP
（如 `http://192.168.1.100:8080`）。前提是 VPN 客户端允许访问
局域网——在 VPN 设置里关闭「阻止局域网/本地网络」或打开
「允许本地网络访问（Allow LAN）」。固定站点名后两个地址都能登录，
但浏览器 Cookie 按地址分开，切换地址要重新登录一次。

**三、hosts 固定解析**（DNS 被 VPN 污染时）：关 VPN 时
`nslookup 你的花生壳域名` 记下 IP，写进系统 hosts 文件
（Windows：`C:\Windows\System32\drivers\etc\hosts`）：

```text
<花生壳节点IP>  你的花生壳域名
```

花生壳节点 IP 可能变化，失效时重新查一次更新；能用第一种就别用这个。

### 怎么判断是哪一种原因

在出问题的电脑上，开和关 VPN 各跑一次，对比结果：

```bat
nslookup 你的花生壳域名
ping 你的花生壳域名
curl -I http://你的花生壳域名:映射端口
```

- 开 VPN 后 nslookup 结果变了/解析失败 → DNS 问题，用第一种或第三种；
- 解析一样但 ping/curl 超时 → 流量被 VPN 劫持或挡掉，用第一种或第二种；
- 能打开但报 404/Site not found → 站点名问题，服务器侧固定
  `FRAPPE_SITE_NAME`（见上）；
- 局域网 IP 也打不开 → VPN 禁止局域网访问，改 VPN 的 Allow LAN 设置。
