# Frappe/ERPNext 中国本土化规划与 Docker 集成方案

**规划日期：** 2026-12-31

**目标仓库：** `2283817439/frappe_docker`
**范围：** 版本基线建议、中国本土化功能清单、自定义 Frappe App 与前端表单设计器的镜像及编排方案。

## 版本基线建议

若这是新建部署，建议采用 Frappe Framework 16 与 ERPNext 16 主版本线。官方支持表将 v16 的计划 EOL 列为 2029 年底，v15 列为 2027 年底。[1]

截至 2026-12-31，本次核验到的最新官方发布标签为 Frappe `v16.69.1` 和 ERPNext `v16.64.2`。两者的版本号独立演进，不应要求补丁号相同。将这两个标签作为首轮集成候选，在测试环境验证后，再锁定生产镜像所包含的确切源码版本。[2] [3]

建议将 v16 作为新部署默认值；如果现有环境或关键第三方 App 仍运行 v15，应先保留 v15 分支完成兼容性盘点，再规划升级，不要在实施本土化时同时盲目升级主版本。Frappe 与 ERPNext 的 App 分支均应选同一主版本线，例如 `version-16`；生产构建需记录源码 tag/commit 并构建不可变镜像。不要把 `develop` 当作生产依赖。

### 需要确认的版本信息

- 新建站点，还是已有 Frappe/ERPNext 升级？若为已有环境，请提供 `bench version`、已装 Apps、数据库类型和自定义分支。
- 确认是否接受新部署采用 v16，并以官方最新 v16 patch 作为 PoC 起点。
- 确认服务器架构。目标仓库当前 `compose.yaml` 中多个服务指定 `linux/amd64`；若目标是 ARM64 或国产 CPU，需单独评估镜像支持和跨架构构建。[4]

## 自定义 App 与表单设计器架构

建议新建一个独立代码仓库，例如 `china_erp_localization`，实现 Frappe App `china_localization`。不要把财务 DocType、税务规则、发票流程或表单业务源码直接写进 `frappe_docker`。Frappe App 本身可包含 Python 模块、DocType、迁移补丁、权限、翻译和前端静态资源；通过 `bench install-app` 安装到具体 Site。[5]

建议 App 内部先按模块组织，避免初期拆成多套服务：

```text
china_localization/
├── china_localization/
│   ├── cn_core/          # 企业配置、地区数据、公共规则
│   ├── cn_accounting/    # 科目、凭证、报表与核算扩展
│   ├── cn_tax/           # 税务分类、有效期规则、申报对账
│   ├── cn_einvoice/      # 电子发票网关适配、状态与回执
│   ├── cn_evoucher/      # 电子凭证接收、验签、解析、归档
│   ├── cn_forms/         # 设计器页面、模板与提交记录
│   ├── hooks.py
│   └── translations/
└── public/
    └── js/               # 经 Frappe 构建的设计器资源
```

### 表单设计器的集成原则

将 `form-create-designer` 作为自定义 App 的前端依赖，而不是单独运行的 Docker 服务。上游 v3.6.0 于 2026-11-05 发布；仓库的 Vue 3 文档使用 Element Plus 组件，并以 JSON 规则描述表单。[6] [7]

把设计器挂在 Frappe 已登录用户可访问的专用页面或路由中。由自定义 App 的 `package.json` 管理前端依赖，使用 Frappe bundler 编译 Vue/JS 资产，再由 `hooks.py` 或专用页面加载构建产物。Frappe 的资产构建器支持 `.vue`、TypeScript、JavaScript、CSS 等文件，也支持通过 `app_include_js`/`app_include_css` 引入自定义 App 资源。[8]

PoC 应优先使用独立页面挂载 Vue 应用，避免将 Element Plus 全局样式和组件注入整个 ERPNext Desk。固定设计器版本和其 Vue/FormCreate/Element Plus 依赖，不使用浮动的 `next` 依赖。授权由 Frappe 角色和服务端接口控制，不能只依赖前端隐藏按钮。

设计器只负责可配置业务表单，不负责生成任意 SQL，也不直接修改财务核心 DocType 的数据库结构。将表单规则以版本化 JSON 保存到 `CN Form Template`，服务端按允许字段、数据类型、字段映射、必填规则和权限再次验证。提交内容存放在受控的业务 DocType 中；需要审计、会计分录、税务处理的事项必须使用明确的 Frappe/ERPNext DocType 和服务端业务逻辑。

## Dockerfile 与生产编排方案

官方 `frappe_docker` 已提供 `images/layered/Containerfile`、`images/custom/Containerfile` 与自定义镜像流程。推荐复用官方 `images/layered/Containerfile` 构建包含 ERPNext 与自定义 App 的镜像，不另起一个只做 `FROM frappe/erpnext` 的薄 Dockerfile，也不在运行中的容器里 `bench get-app` 或 `bench build`。官方部署说明要求生产 App 进入镜像后再部署，容器重建时运行时修改不会保留。[9] [10]

在 Docker build 所需上下文中维护锁定版本的 `apps.json`。Frappe Framework 通过 `FRAPPE_PATH`/`FRAPPE_BRANCH` 构建参数选择；ERPNext 和自定义 App 由 `apps.json` 列出。初始候选配置如下，构建流水线必须验证 release tag 能被当前上游 Containerfile 正确检出：

```json
[
  {
    "url": "https://github.com/frappe/erpnext",
    "branch": "v16.64.2"
  },
  {
    "url": "https://github.com/2283817439/china_erp_localization",
    "branch": "v0.1.0"
  }
]
```

Frappe Framework 的起始构建参数建议为 `FRAPPE_PATH=https://github.com/frappe/frappe` 和 `FRAPPE_BRANCH=v16.69.1`。正式流水线还要保存每个依赖的解析后 commit SHA、Python/Node 依赖锁文件、镜像 digest 和 SBOM。若上游构建路径不接受 tag 字符串，应在 CI 中检出并锁定不可变 commit，再按该版本支持的构建接口传入。不要静默跟随可移动分支重建生产镜像。

官方当前指南要求将 `apps.json` 作为 BuildKit secret 挂载读取，不要用 `--build-arg` 传递。Build args 会记录在镜像历史中；私有仓库 token 可能因此泄露。[9]

建议的构建命令形式：

```bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg FRAPPE_PATH=https://github.com/frappe/frappe \
  --build-arg FRAPPE_BRANCH=v16.69.1 \
  --secret id=apps_json,src=apps.json \
  -f images/layered/Containerfile \
  -t registry.example.com/acme/erpnext-cn:<immutable-tag> \
  --push .
```

镜像应由 CI 构建并推送到组织控制的镜像仓库。生产主机只拉取已验收的不可变 tag 或 digest，不在主机上重新解析 Git 分支。任何 Python 或 Node 系统依赖应在镜像构建阶段纳入，并纳入安全扫描和依赖锁定。

Compose 编排沿用目标仓库的 `compose.yaml`：它将 backend、frontend、websocket、scheduler、queue-short 和 queue-long 等服务复用同一镜像锚点。通过环境变量切换到自定义镜像，再叠加适合生产的 MariaDB、Redis、反向代理/TLS 等官方 override。数据库和 Redis 不应直接暴露公网；`sites`、数据库和备份应配置持久卷与独立备份策略。`pwd.yml` 是一次性评估环境，不作为生产部署起点。[4] [10]

部署变量示例：

```dotenv
CUSTOM_IMAGE=registry.example.com/acme/erpnext-cn
CUSTOM_TAG=<immutable-tag>
PULL_POLICY=always
```

首次安装自定义 App 时，先确保镜像已包含 App，再在目标 Site 执行：

```bash
bench --site <site-name> install-app china_localization
bench --site <site-name> migrate
```

后续每次发布使用同一镜像完成数据库迁移后滚动重建相关服务。生产 Compose 文件通过 `docker compose ... config` 生成并审阅，CI 对构建镜像、Site 迁移、回滚和备份恢复执行测试。应用发布失败时回滚镜像不能自动回滚数据库；迁移必须设计为可向前修复，并保留经验证的数据库备份。

## 中国本土化核心模块清单

ERPNext 已有双重记账、总账、应收应付、发票、收付款、税务模板、银行对账、资产和财务报表等通用框架。自定义 App 应补中国规则和接口，尽量复用标准 Sales Invoice、Purchase Invoice、Payment Entry、Journal Entry、GL Entry 与其审计链，避免重复造账套与账簿。[11] [12]

| 模块 | 实施范围 | 验收要点 |
|---|---|---|
| 中文界面与基础资料 | 简体中文翻译、术语表、人民币、时区/日期/数字格式、中文打印模板、行政区划和常用计量单位 | Frappe、ERPNext、自定义 App 和已选第三方 App 的用户可见文本覆盖率有清单；关键页面、报表、邮件和打印件由业务用户抽测。v16 支持 GNU gettext PO 翻译；新 App 以 PO 为主，保留旧 CSV 翻译兼容性评估。[13] |
| 企业与账套配置 | 公司、统一社会信用代码、纳税人类型、主管税务区域、会计制度、会计期间、人民币本位币、科目模板与辅助核算维度 | 每个公司有经财务负责人签字的科目映射、期初余额和维度方案；试算平衡且报表可对账。 |
| 中国会计科目与凭证 | 版本化科目表、凭证类别与编号规则、凭证打印格式、附件、审批、过账、冲销和期间锁定 | 业务单据生成的会计影响与标准 ERPNext 账簿一致；借贷平衡；提交、取消、红冲/更正保留可追溯审计记录。Journal Entry 只用于适当的手工调整；销售、采购、收付款沿用各自标准业务单据。[11] [14] |
| 增值税规则 | 销项/进项、税收分类与税率映射、一般/简易计税、免税/零税率、抵扣资格、税额舍入、有效期、税务报表与申报数据对账 | 规则按公司、业务类型、商品/服务、交易日期、票据和税务身份进行版本化；用真实匿名化样例测试，不将税率硬编码到单一常量。增值税法已于 2026-01-01 施行，生产规则需由税务负责人依据适用法规和后续政策签核。[15] |
| 数电发票开具与收取 | 关联销售/采购单据；开具请求、受理状态、唯一外部号码、回执、重试、作废/红字流程；进项票匹配；结构化原件存储 | 对接经企业授权且具备正式接口的税务平台/服务商；使用幂等请求和签名回调；覆盖蓝票、红字确认、失败重试、重复回调和金额不一致。不得用网页自动化代替正式接口。数电发票全国推广公告规定票面信息和红字处理等流程。[16] |
| 电子凭证与电子档案 | 接收、验签/验真、结构化解析、报销审批、会计入账、归档、查阅和审计导出 | 按财政部公布的电子凭证会计数据标准处理格式与配套实例；保存原始文件、解析版本、校验结果、哈希/签名资料和处理流水。财政部列出的标准包括数电发票、铁路/航空电子客票、财政电子票据、银行回单/对账单等，并要求形成接收至归档流程。[17] [18] |
| 银行与支付对账 | CNY 银行账户、银行流水导入/接口、收付款匹配、手续费和差异处理 | 账单行与 Payment Entry/发票匹配，未匹配项可追踪，避免重复生成现金流。对接方式按目标银行的授权 API 或标准文件确定。 |
| 报表与审计 | 总账、科目余额、试算平衡、资产负债表、利润表、现金流量、应收应付、税务明细与期间结账 | 报表口径由财务负责人签认；抽样单据能从原始单据追到凭证、GL Entry 与报表，也能从报表追溯回单据。 |
| 权限、日志与迁移 | 岗位职责分离、审批矩阵、税务操作权限、配置变更记录、期初迁移和历史数据映射 | 关键操作有角色授权、服务端校验和审计记录；迁移后余额、未清项和票据可核对。 |

## 财税、发票和凭证的实施路线

**阶段 0：业务与合规基线。** 确认公司类型、行业、地区、纳税人类型、适用会计制度、现有发票平台、银行、已有系统和数据迁移范围。由企业财务/税务负责人提供科目表、税率及优惠口径、样例发票、凭证模板、申报表口径和业务审批路径。没有这些输入时，只能完成技术 PoC，不能定版财税规则。

**阶段 1：通用 ERPNext 账务基线。** 配置公司、会计期间、CNY、科目树、客户供应商、项目/成本中心/辅助核算、税务账户和标准 Sales/Purchase Invoice、Payment Entry、Journal Entry 流程。用草稿和受控测试验证每类交易的借贷分录、税额、应收应付和库存价值，再导入期初余额。ERPNext 的 Tax Category、Tax Rule 与税模板可作为配置层基础；本土化 App 只添加缺少的中国业务选择条件和校验。[11] [12]

**阶段 2：基础汉化与中国凭证。** 为 Frappe、ERPNext、自定义 App 维护简体中文 PO 文件和统一术语表。新增中国凭证类别、编号、打印、附件、审批及冲销规则。必须沿用 ERPNext 服务端会计过账，不允许由浏览器设计器直接写 GL Entry。

**阶段 3：税务和发票。** 先实现税务身份、有效期税则、进销项票据台账、发票与业务单据匹配、税务报表和申报前对账。再通过 `InvoiceGateway` 接口层对接经企业确认的开票/受票平台。将业务单据与外部开票状态分开保存，统一记录请求、外部 ID、回执、错误、重试次数和红字关联。具体税率、优惠和申报映射由财税负责人维护并审批。

**阶段 4：电子凭证标准化。** 选择业务量最大的凭证类型先做，建议从数电发票 XML 与银行回单开始，再按需要加入铁路/航空客票、财政电子票据和银行对账单。实现标准文件解析、校验、审批、入账、归档及导出；以财政部公开的元素清单、指南和实例文件建立自动化测试。[17] [18]

**阶段 5：报表、迁移与验收。** 完成科目映射、期初余额、未清应收应付、固定资产、库存估值和历史发票的迁移演练。对典型销售、采购、退款、红字发票、收款付款、银行对账、凭证更正和期末结账执行端到端回归。财务负责人签署账务结果，税务负责人签署税务映射，运维负责人签署备份恢复和升级方案。

## 首期范围建议

首期建议限定为：**v16 新建/兼容性 PoC、中文基础、CNY 与账套、科目和凭证、基础 VAT 模板、财务报表、表单设计器隔离页面、发票接口 PoC**。发票平台生产直连、全面电子凭证解析归档和自动申报放在接口授权、规则确认与安全审查之后。

以下内容应作为决策门槛，而不是默认假设：

1. 单体公司还是多公司/集团；制造、贸易、服务还是其他行业。
2. 一般纳税人、小规模纳税人或多主体并存；适用地区及税务主管区域。
3. 需要开具、接收、红冲、验真、申报导出中的哪些发票流程；指定的官方平台或服务商及其正式接口文档。
4. 适用的会计制度、科目模板来源、凭证类别和报表口径。
5. 是否需要薪资社保、银行 API、电子档案、离线 PDA、生产工单或其他非财务模块。
6. 服务器 CPU 架构、数据库选择、镜像仓库、网络访问限制、数据备份周期与恢复目标。

## 关键参考资料

[1]: https://frappe.io/support-versions "Frappe 产品支持版本与计划 EOL"
[2]: https://github.com/frappe/frappe/releases/tag/v16.69.1 "Frappe Framework v16.69.1 发布"
[3]: https://github.com/frappe/erpnext/releases/tag/v16.64.2 "ERPNext v16.64.2 发布"
[4]: https://raw.githubusercontent.com/2283817439/frappe_docker/main/compose.yaml "目标 frappe_docker 的 Compose 服务配置"
[5]: https://docs.frappe.io/framework/user/en/basics/apps "Frappe Apps 与 Site 安装"
[6]: https://github.com/xaboy/form-create-designer/releases/tag/v3.6.0 "form-create-designer v3.6.0 发布"
[7]: https://raw.githubusercontent.com/xaboy/form-create-designer/next/README.md "form-create-designer 安装与 Vue 集成说明"
[8]: https://docs.frappe.io/framework/user/en/basics/asset-bundling "Frappe 前端资产打包"
[9]: https://github.com/frappe/frappe_docker/blob/main/docs/02-setup/02-build-setup.md "官方 frappe_docker 自定义 App 镜像构建"
[10]: https://frappe.github.io/frappe_docker/01-getting-started/01-choosing-a-deployment-method.html "frappe_docker 部署方法与生产建议"
[11]: https://docs.frappe.io/erpnext/accounting-introduction "ERPNext 会计模块"
[12]: https://docs.frappe.io/erpnext/tax-category "ERPNext Tax Category 与 Tax Rule"
[13]: https://docs.frappe.io/framework/user/en/bench/frappe-commands "Frappe v16 gettext PO 翻译命令"
[14]: https://docs.frappe.io/erpnext/journal-entry "ERPNext Journal Entry 凭证流程"
[15]: https://shanghai.chinatax.gov.cn/sjtax/ztzl/yshj/ldjj/202412/t474700.html "中华人民共和国增值税法及施行日期"
[16]: https://fgk.chinatax.gov.cn/zcfgk/c100012/c5236067/content.html "国家税务总局关于推广应用全面数字化电子发票的公告"
[17]: https://www.mof.gov.cn/jrttts/202505/t20250521_3964264.htm "关于推广应用电子凭证会计数据标准的通知"
[18]: https://kjs.mof.gov.cn/zt/kuaijixinxihuajianshe/dzpzkjsjbzshsd/sjbz/202505/t20250519_3964020.htm "电子凭证会计数据标准推广应用版"
