<div align="center">
  <img src="docs/public/panshu-logo.svg" alt="磐枢 Logo" width="120" />
  <h1>PANHUB・磐枢</h1>
  <p>磐固数据，枢控全局。</p>
</div>

磐枢（PANHUB）是一套面向食品工厂、仓储与生产现场的企业级业务扩展平台，基于 Frappe / ERPNext 构建，围绕物料、库存、批次、出入库、领料退料、现场台账、扫码作业与数据报表等场景，打通业务流程，让每一笔数量、每一个批次、每一次流转都有记录、可查询、可追溯。磐枢以稳定可靠为基础，以清晰高效为目标，为企业打造坚实的数据底座与业务中枢。

- **库存管理**：多仓库、出入库、调拨、盘点
- **批次管理**：批次信息、库存查询、流转追溯
- **现场业务**：领料、退料、台账、单据记录
- **扫码作业**：PDA、扫码、核对
- **数据报表**：库存汇总、流水、业务统计

本项目为独立扩展项目，并非 Frappe 或 ERPNext 官方产品，不使用其官方 Logo，也不代表官方立场。

项目仍处于开发阶段，正式使用前请做好数据备份、权限配置、安全加固与测试验证。

版本 0.2.0 · 全中文界面 · 电脑 / 手机 / PDA / 扫码枪多端共用

## 这是什么

本仓库为上游 frappe_docker 的 fork，工作分支 `zh-cn-localization`。
磐枢在官方 Docker 部署之上，补齐了简体中文前端，并加入食品/肉类
仓储专用的条码与扫码功能：原料整板贴标、定重码板、进口抄码、
生产领料扣库、先进先出。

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

## License / 许可说明

- Frappe、ERPNext 及其依赖的版权归相应权利人所有
- 本项目新增代码的许可证另行确定
- 使用、分发或商用前，应核对相关许可证、商标要求及代码来源
- 如需修改并分发 ERPNext 原有代码，应遵守对应开源许可
- 对外交付或销售前，建议进行版权与合同审查
- 不包含未经授权的第三方 Logo、图片或商业代码

> “基于 Frappe / ERPNext 构建” 是技术说明，不代表磐枢已经是完全独立的系统，也不代表可以不受限制地商用。
