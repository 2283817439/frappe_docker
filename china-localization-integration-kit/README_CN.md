# Frappe 中国化集成代码模板

此目录包含三部分：

1. `frappe_docker/`：使用官方 `images/layered/Containerfile` 构建包含 `china_localization` App 和表单设计器资源的 ERPNext 镜像，并附站点迁移 Compose overlay。
2. `china_localization_app/`：表单设计器前端与受控保存接口的 Frappe App 代码骨架。先用 `bench new-app china_localization` 生成完整 App scaffold，再将此目录内容合并进去。
3. `pda_client/`：Android Flutter PDA 客户端示例和一次性 APK 构建 Dockerfile/Compose 配置。

**重要边界：**`flutter_plugin_pda_scanner` 是 Android Flutter 插件。它不能运行在 Frappe/Python、Nginx 或 ERPNext 容器中。Docker 在此处仅作为可重复的 Android 构建器；产出的 APK 另行签名、发布并安装到 PDA。表单设计器则编译成自定义 Frappe App 的前端资源，随 Frappe 镜像部署。

这些模板尚未对目标设备、私有镜像仓库或真实 Frappe Site 执行构建验收；占位仓库、站点、域名和认证方式必须替换。前端设计器依赖固定为 `@form-create/designer 3.6.0`、`@form-create/element-ui 3.3.8`、`element-plus 2.14.10`、`vue 3.5.12`。PDA 插件固定为 `flutter_plugin_pda_scanner 3.0.5+2`，其 pubspec 要求 Dart >=3.2.3。

## A. 准备自定义 Frappe App

先以 Frappe/ERPNext v16 创建代码仓库和 App：

```bash
bench new-app china_localization
```

将 `china_localization_app/` 内的包配置、页面、前端资源和 DocType/API 示例合入生成的 App。Frappe 资产构建使用 Yarn；在 App 目录安装节点依赖并生成、提交 lock 文件：

```bash
cd apps/china_localization
yarn install
```

生产分支必须提交 `yarn.lock`；构建时使用锁文件安装依赖。按目标 Frappe v16 环境完成 `bench build --apps china_localization`、页面权限、API 权限、DocType、数据库迁移和 XSS/JSON 规则校验测试。

自定义 Page 和 DocType 只授予 `System Manager` 示例角色。上线前请改为正式角色。设计器保存接口会拒绝带有可执行脚本、HTML、SQL 或事件回调字段的 JSON，作为第一道限制；这意味着 MVP 不支持可执行表单事件。若开放更多表单组件/功能，服务端必须维护组件和属性 allowlist，不能仅信任浏览器。

## B. 构建包含 App 的 Frappe 镜像

将 `frappe_docker/apps.json.example` 复制到目标 `frappe_docker` 仓库根目录的 `apps.json`，把 `<OWNER>/<APP_REPO>` 改成实际自定义 App 仓库地址，并提交明确 tag/ref。**不要**把私有 token 放在 URL、`ARG` 或 `--build-arg` 中。

从 `frappe_docker` 仓库根目录执行：

```bash
cp china-localization-integration-kit/frappe_docker/apps.json.example ./apps.json
cp china-localization-integration-kit/frappe_docker/.env.cn.example ./.env.cn
cp china-localization-integration-kit/frappe_docker/build-cn-image.sh ./build-cn-image.sh
chmod +x ./build-cn-image.sh
# 编辑 apps.json 和 .env.cn
IMAGE=registry.example.com/acme/erpnext-cn \
IMAGE_TAG=v16-rc1-gYOURSHA \
./build-cn-image.sh
```

该脚本调用仓库自带 `images/layered/Containerfile`，并通过 BuildKit secret `id=apps_json` 提供 App 清单。Frappe Framework tag 作为 `FRAPPE_BRANCH` 传入；ERPNext 与自定义 App 在 `apps.json` 中指定。流水线须确认当前 Containerfile 可检出所选 tag，并记录解析后的 commit SHA。生产部署只拉取已验收镜像，不在运行容器内执行 `bench get-app` 或重建前端资源。

若 GitHub App 仓库是私有的，按官方 Containerfile 的 secret 读取方式提供清单/认证材料；绝不把 GitHub PAT 保存到镜像层、构建参数、提交文件或 Compose 环境变量中。正式流水线应使用 BuildKit/Buildx secrets、私有仓库最小权限令牌和短期凭证。

## C. 首次安装和日常迁移

先依目标仓库官方生产说明组合基础 `compose.yaml` 与 MariaDB、Redis、代理/TLS 等适用的 overrides。不要把 `pwd.yml` 当生产环境。设置 `.env.cn` 中的 `CUSTOM_IMAGE` 与 `CUSTOM_TAG` 后检查最终配置：

```bash
docker compose --env-file .env.cn \
  -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  config
```

启动基础设施和 Frappe 服务后，按目标 `frappe_docker` 官方 Site 创建流程创建 Site 并安装 ERPNext；然后在 shell 中载入 `.env.cn`，再安装自定义 App：

```bash
set -a; . ./.env.cn; set +a
docker compose --env-file .env.cn \
  -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  exec backend bench --site "$SITE_NAME" install-app china_localization
```

日常发布时先构建、测试并推送新镜像，然后运行一次性迁移任务：

```bash
docker compose --env-file .env.cn \
  -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f compose.cn.migrate.yaml \
  --profile maintenance run --rm china-migrate
```

确认迁移成功并做好备份后，再更新服务镜像。数据库迁移不是一般意义上的可逆操作；回退前必须验证数据库备份和应用兼容方案。

## D. 构建 PDA APK

将 `pda_client/` 作为独立 Flutter 项目，并在目标 PDA 实机验证。运行：

```bash
cd ./china-localization-integration-kit/pda_client
docker compose -f compose.build.yaml --profile pda-build run --rm pda-apk-builder
```

APK 输出到 `pda_client/artifacts/pda-client.apk`。模板在容器内生成默认 Android 工程骨架（包名目前为 `com.example.frappe_pda_client`）；发布前替换正式 application ID、图标、权限和签名配置。Flutter builder 镜像应在 CI 中固定到经过验证的 tag/digest。生产 APK 应由 CI 注入 Android 签名密钥进行签名；不要把 keystore 或密码加入 Dockerfile、Compose、Git 或 `--dart-define`。

首次解析依赖后，应将 Flutter 生成的 `pubspec.lock` 检查并提交到客户端代码仓库，保证构建可复现；模板构建容器会使用工作区中存在的 lock 文件。

源码示例中的 OAuth access-token 获取函数是显式 stub。实际客户端应配置 Frappe OAuth/短期用户令牌，再调用自定义扫码接收 API。不得在 APK 中写入 Administrator API Key/Secret。服务端接口必须重新校验用户身份、角色、仓库权限、条码、幂等键和业务状态。

斑马设备可能还需要制造商的 EMDK JAR 和特定 Manifest 配置。该 JAR 不包含在模板中；取得厂商授权后，经私有 CI secret 挂载并按设备型号单独构建。插件 README 也提示可能需要额外 R8 规则。非斑马 PDA 要分别核验广播 Action、数据标签、Android 版本和固件。

## E. 已覆盖与尚未覆盖

模板覆盖 Docker 镜像构建方式、Compose 迁移任务、设计器依赖和挂载、表单规则草稿保存 API 骨架、PDA Flutter 插件引用、扫码 API 客户端示例和 APK 构建容器。

模板不包含可直接生产使用的中国 VAT 规则、官方税务平台接口、完整 Frappe OAuth 登录、PDA 扫码业务服务端、设备厂商 SDK、财务凭证 DocType 或生产级签名流水线。必须在版本 PoC、许可证审查、真实设备测试、业务财税口径确认和安全评审后再发布。

## 上游参考

- Frappe Docker layered image：<https://github.com/frappe/frappe_docker/tree/main/images/layered>
- Frappe Hooks 文档（`page_js`）：<https://docs.frappe.io/framework/user/en/python-api/hooks>
- FormCreate Designer 3.6.0：<https://www.npmjs.com/package/@form-create/designer/v/3.6.0>
- PDA Flutter 插件 3.0.5+2：<https://pub.dev/packages/flutter_plugin_pda_scanner/versions/3.0.5%2B2>
