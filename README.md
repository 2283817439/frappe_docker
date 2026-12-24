# 磐枢 Panshu

> 基于开源 ERPNext / Frappe 的二次开发项目，面向食品/肉类加工仓储：
> 原料整板贴标、进口抄码（巴西 SIF 厂号）、扫码领料扣库、先进先出，
> 电脑 / 手机 / PDA / 扫码枪多端共用一套系统，界面全中文。

- **项目名**：磐枢（Panshu），版本 **0.2.0**（见根目录 `VERSION`）
- **仓库**：`2283817439/frappe_docker`，工作分支 `zh-cn-localization`
  （上游 frappe/frappe_docker 的 fork；VPN 配置在独立分支 `vpn-access`，不合并）
- **移动 APP**：磐枢扫码（安卓 `mobile/android/`，版本 0.2.0）；
  网页扫码端 `/scan-app`
- **项目介绍**：[docs/磐枢-项目介绍.md](docs/磐枢-项目介绍.md)
  （定位 / 模块 / 命名结构 / 功能 / 注意事项 / 版本 / 许可）

## 磐枢功能（本分支新增）

| 模块 | 位置 | 功能 |
|---|---|---|
| 中文包 | `localization/zh-cn/` | 4015 条简体中文翻译，前端全中文 |
| 磐枢条码应用 | `apps/erpnext_barcode/` | 标签打印、来料建板、定重码板（几底几层）、进口抄码、OCR/AI 识别箱标、扫码作业、生产领料先进先出 |
| 部署覆盖 | `overrides/compose.zh-cn.yaml`、`overrides/compose.barcode.yaml` | 中文包与条码应用一键启用 |
| 安卓 APP | `mobile/android/` | 磐枢扫码，30 个品牌 PDA 扫码广播适配 |

命名约定：品牌名「磐枢」用于项目、仓库文档、APP；代码内部标识
（模块名 `erpnext_barcode`、单据名、接口路径）保持英文，避免改名
破坏已装站点。新增功能直接提交到 `zh-cn-localization` 分支。

许可：上游 frappe_docker 为 MIT（根目录 `LICENSE`）；Frappe/ERPNext
本体 GPL-3.0；磐枢二次开发代码 MIT（`apps/erpnext_barcode/LICENSE`）。

---

以下为上游 frappe_docker 原始说明（英文）。

<div align="center">
  <img src="docs/public/frappe-docker.png" alt="Frappe Docker" width="80" />
  <h1>Frappe Docker</h1>
  <p>Docker images and orchestration for Frappe applications.</p>
  <p>
    <a href="https://github.com/frappe/frappe_docker/actions/workflows/core-build-stable.yml">
      <img src="https://img.shields.io/github/actions/workflow/status/frappe/frappe_docker/core-build-stable.yml?branch=main&label=Build%20Stable" alt="Build Stable" />
    </a>
    <a href="https://github.com/frappe/frappe_docker/actions/workflows/core-build-develop.yml">
      <img src="https://img.shields.io/github/actions/workflow/status/frappe/frappe_docker/core-build-develop.yml?branch=main&label=Build%20Develop" alt="Build Develop" />
    </a>
    <a href="https://frappe.github.io/frappe_docker/">
      <img src="https://img.shields.io/badge/Docs-Open%20Site-0A7EA4" alt="Docs" />
    </a>
  </p>
</div>

## What is this?

This repository is the official container setup for Frappe applications.

It provides Docker images, Compose configurations, and documentation for running Frappe applications, including ERPNext, CRM, Helpdesk, and other Frappe apps, in containers.

Use it if you want to:

- run ERPNext, CRM, Helpdesk, or other Frappe apps with Docker
- start from a quick demo setup
- use production-ready Docker images and Compose setups
- build custom app images
- deploy and operate Frappe in production

## Repository Structure

```bash
frappe_docker/
├── docs/                 # Complete documentation
├── overrides/            # Docker Compose configurations for different scenarios
├── compose.yaml          # Base Compose File for production setups
├── pwd.yml               # Single Compose File for quick disposable demo
├── images/               # Dockerfiles for building Frappe images
├── development/          # Development environment configurations
├── devcontainer-example/ # VS Code devcontainer setup
└── resources/            # Helper scripts and configuration templates
```

> This section describes the structure of **this repository**, not the Frappe framework itself.

### Key Components

- `docs/` - Canonical documentation for all deployment and operational workflows
- `overrides/` - Opinionated Compose overrides for common deployment patterns
- `compose.yaml` - Base compose file for production setups (production)
- `pwd.yml` - Disposable demo environment (non-production)

## Documentation

The full `frappe_docker` documentation is available in [`docs/`](docs/) and published at [frappe.github.io/frappe_docker](https://frappe.github.io/frappe_docker/).

Documentation is gradually being organized into [Tutorials](docs/10-tutorials/index.md), [How-to Guides](docs/11-how-to/index.md), [Reference](docs/12-reference/index.md), and [Explanation](docs/13-explanation/index.md). The category indexes explain each category's purpose. To help, see the [documentation contribution guide](docs/11-how-to/01-contribute-documentation.md).

### Recommended entry points:

- **New here:** [Getting Started Guide](docs/getting-started.md)
- **Choosing a setup:** [Deployment methods](docs/01-getting-started/01-choosing-a-deployment-method.md)
- **ARM64 notes:** [ARM64](docs/01-getting-started/03-arm64.md)
- **Container setup overview:** [Container Setup Overview](docs/02-setup/01-overview.md)
- **Running in production:** [Deployment how-to guides](docs/11-how-to/)
- **Operating a deployment:** [Operations docs](docs/04-operations/)
- **Development workflows:** [Development](docs/05-development/01-development.md)
- **FAQ:** [Frequently Asked Questions](https://github.com/frappe/frappe_docker/wiki/Frequently-Asked-Questions)

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/)
- [Docker Compose v2](https://docs.docker.com/compose/)
- [git](https://docs.github.com/en/get-started/getting-started-with-git/set-up-git)

> For Docker basics and best practices refer to Docker's [documentation](http://docs.docker.com)

## Demo setup

The fastest way to try Frappe locally is with the single-file demo setup in `pwd.yml`.

### Try on your environment

> **⚠️ Disposable demo only**
>
> **This setup is intended for short-lived evaluation only.** You will not be able to install custom apps to this setup. For production deployments, custom configurations, and detailed explanations, see the full documentation.

First clone the repo:

```sh
git clone https://github.com/frappe/frappe_docker
cd frappe_docker
```

Then run:

```sh
docker compose -f pwd.yml up -d
```

Wait for a couple of minutes for ERPNext site to be created or check `create-site` container logs before opening browser on port `8080`. (username: `Administrator`, password: `admin`)

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

See the [repository versioning policy](docs/12-reference/01-repository-versioning-policy.md) for release classification, compatibility boundaries, and build-tool minimum changes.

This repository is only for container related stuff. You also might want to contribute to:

## Resources

- [Frappe framework](https://github.com/frappe/frappe),
- [ERPNext](https://github.com/frappe/erpnext),
- [Frappe Bench](https://github.com/frappe/bench).

## License

This repository is licensed under the MIT License. See [LICENSE](LICENSE) for details.
