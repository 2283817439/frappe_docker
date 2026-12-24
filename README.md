<div align="center">
  <img src="docs/public/panshu-logo.svg" alt="磐枢 Logo" width="120" />
  <h1>磐枢 Panshu</h1>
  <p>稳如磐石，枢纽全局 —— 面向食品/肉类加工仓储的 ERP 二次开发系统</p>
  <p>版本 0.2.0 · 全中文界面 · 电脑 / 手机 / PDA / 扫码枪多端共用</p>
</div>

## 这是什么

磐枢是基于开源 ERPNext / Frappe 的**二次开发**项目，仓库为上游
frappe_docker 的 fork，工作分支 `zh-cn-localization`。它在官方
Docker 部署之上，补齐了简体中文前端，并加入食品/肉类仓储专用的
条码与扫码功能：原料整板贴标、定重码板、进口抄码、生产领料扣库、
先进先出。

适合用它来：

- 用 Docker 部署一套全中文的 ERPNext
- 原料来料建板、逐板打印二维码/条码标签
- 国内定重箱/袋按几底几层码板，进口牛肉逐箱抄码
- PDA/扫码枪扫码入库、出库、盘点、生产领料（强制先进先出）
- 手机/PDA APP 移动作业

## 存储库结构

```
.
├── README.md                  # 本说明（磐枢）
├── VERSION                    # 磐枢版本 0.2.0
├── compose.yaml               # 基础 Docker Compose（上游）
├── overrides/                 # 部署覆盖：中文包、条码应用、数据库、代理等
├── localization/zh-cn/        # 磐枢中文包：4015 条翻译与导入脚本
├── apps/erpnext_barcode/      # 磐枢条码应用（标签/建板/抄码/扫码/领料）
├── mobile/android/            # 磐枢扫码安卓 APP
├── docs/                      # 文档，含《磐枢-项目介绍》
├── images/                    # Docker 镜像构建（上游）
└── development/               # 开发环境（上游）
```

命名约定：品牌名「磐枢」用于项目、仓库文档与 APP；代码内部标识
（模块名 `erpnext_barcode`、单据名、接口路径）保持英文，避免改名
破坏已装站点。新增功能直接提交到 `zh-cn-localization` 分支，
VPN 配置在独立分支 `vpn-access`，不合并。

## 关键组件

| 组件 | 位置 | 功能 |
|---|---|---|
| 中文包 | `localization/zh-cn/` | 补齐 frappe/erpnext 全部未译条目，前端全中文 |
| 磐枢条码应用 | `apps/erpnext_barcode/` | 条码自动生成、标签打印、来料建板、定重码板、进口抄码、OCR/AI 识别箱标、扫码作业、先进先出领料 |
| 板标签单据 | `Material Board Label` | 每板唯一标签码、批次、SIF 厂号、剩余公斤 |
| 部署覆盖 | `overrides/compose.zh-cn.yaml`、`overrides/compose.barcode.yaml` | 中文包与条码应用一键启用 |
| 磐枢扫码 APP | `mobile/android/` | 安卓 APP，30 个品牌 PDA 扫码广播适配 |
| 网页扫码端 | `/scan-app` | 手机浏览器/PWA 扫码作业 |

## 文档

- [磐枢项目介绍](docs/磐枢-项目介绍.md)：定位、模块、命名结构、
  功能、注意事项、版本、许可
- [简体中文前端](docs/11-how-to/14-chinese-localization.md)
- [条码/二维码与扫码](docs/11-how-to/16-barcode-scan.md)：
  来料建板、定重码板、进口抄码、OCR/AI 识别、先进先出
- [手机/PDA APP](docs/11-how-to/17-mobile-pda-app.md)
- 上游部署文档：`docs/` 目录其余章节

## 推荐入门点

### 先决条件

- 一台能跑 Docker 的服务器（Linux 推荐），已装 Docker 与
  Docker Compose
- 库存按公斤记账的物料设置，物料建议开启批次管理
- 可选：云端 AI 识别箱标需模型 API 密钥（填服务器 `.env` 的
  `AI_VISION_API_KEY`，不要提交到仓库）

### 演示设置

```bash
git clone -b zh-cn-localization https://github.com/2283817439/frappe_docker.git
cd frappe_docker
cp example.env .env   # 按需改站点名、端口、版本
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.noproxy.yaml \
  -f overrides/compose.zh-cn.yaml \
  -f overrides/compose.barcode.yaml up -d
```

启动后浏览器打开服务器地址登录 ERPNext，左侧搜索「来料建板」
「扫码作业」「标签打印」即可开始；手机打开 `/scan-app` 扫码。

## 贡献

- 新功能直接提交到 `zh-cn-localization` 分支，不新建分支
- 改动附带测试（`apps/erpnext_barcode/tests/`）与文档更新
- 密钥、账号等敏感信息不进仓库，走服务器 `.env`

## 资源

- 上游项目：[frappe_docker](https://github.com/frappe/frappe_docker)、
  [ERPNext](https://github.com/frappe/erpnext)、
  [Frappe](https://github.com/frappe/frappe)
- 本仓库分支：`zh-cn-localization`（磐枢主线）、`vpn-access`（VPN 备用）

## 许可

- 上游 frappe_docker：MIT License（见根目录 `LICENSE`）
- Frappe / ERPNext 本体：GPL-3.0，使用与分发须遵守其条款
- 磐枢二次开发代码（`apps/erpnext_barcode/`、`localization/`、
  `mobile/` 及新增文档）：MIT License
  （见 `apps/erpnext_barcode/LICENSE`）
- 内置 JsBarcode / qrcodejs：MIT；OCR 库 Tesseract.js：Apache-2.0
