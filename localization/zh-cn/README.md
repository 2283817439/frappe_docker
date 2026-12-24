# 简体中文前端（zh-CN）

让用本仓库部署的 Frappe / ERPNext 前端页面全部显示正确简体中文。

## 为什么需要这个包

前端页面不在本仓库里，而在镜像内的 `frappe` 和 `erpnext` 两个应用中。
上游自带的简体中文翻译（`frappe/locale/zh.po`、`erpnext/locale/zh.po`，
version-16 分支，2026-12-24 核查）覆盖率只有：

| 应用 | 字符串总数 | 已译 | 未译 | 覆盖率 |
| --- | ---: | ---: | ---: | ---: |
| frappe | 8021 | 6105 | 1916 | 76.1% |
| erpnext | 12724 | 10679 | 2045 | 83.9% |

未译的字符串在前端直接显示英文，所以界面是中英混排。另外已译条目里有
30 条占位符对不上（如译文丢了 `{0}`、`{1}`），显示时会缺信息甚至报错。

本目录的 `translations.csv` 补齐了全部未译字符串（去重后 3960 条，
另有 1 条纯空格字符串无需翻译），修正了那 30 条占位符错误的旧译文，
并补了 25 条上游未提取进翻译文件的核心词（如 Company=公司、
Approve=批准、Payroll=薪资），共 4015 条。导入后 frappe 覆盖率
8021/8021、erpnext 12723/12724（仅剩一条纯空格字符串）。

## 原理

Frappe 的翻译合并顺序是「应用自带翻译 < 站点 `Translation` 记录」
（`frappe/translate.py` 的 `get_all_translations`）。把本包写成
`language=zh` 的 Translation 记录即可覆盖上游未译/误译条目：

- 不需要重建镜像，已有站点也能直接应用；
- 升级 ERPNext 后重新运行一次，新增字符串继续补齐；
- 想改某条译文，直接在前端「翻译」列表里改，或改 CSV 后重新导入。

## 用法

### 方式一：compose override（推荐）

在 `.env` 里按需设置站点名（默认 `frontend`）：

```ini
ZH_SITE_NAME=frontend
```

启动时叠加 override（在仓库根目录执行）：

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.zh-cn.yaml \
  up -d
```

`zh-cn-localization` 是一次性服务：站点已存在时导入翻译、把站点默认
语言/国家/货币/时区/日期格式设为中文/中国/CNY/Asia/Shanghai/yyyy-mm-dd，
并把所有启用用户的界面语言设为中文，然后退出。重复运行是幂等的。

注意顺序：先按正常流程创建站点，再运行本服务；站点还不存在时它会
跳过并提示，建好站点后重新 `up` 一次即可。

### 方式二：手动在 backend 容器里运行

```sh
docker compose cp localization/zh-cn backend:/tmp/zh-cn
docker compose exec backend python /tmp/zh-cn/apply_zh_cn.py --site frontend --all-users
```

参数：`--all-users` 同时改所有启用用户的界面语言（默认只改
Administrator）；`--no-defaults` 只导入翻译、不改站点默认设置；
`--dry-run` 只统计条数不写库。

导入后刷新前端页面即可看到中文界面；已登录用户如仍显示英文，
到「用户」设置里把语言改为「中文（简体）」，或重新登录。

## 校验

```sh
python3 localization/zh-cn/check_translations.py
```

校验占位符 `{0}`/`%s`/`%(name)s`、HTML 标签与原文一致，译文非空、
无重复、无繁体字。

## 维护

上游新增字符串后，重新抽取未译条目、翻译、追加到 `translations.csv`
再重新导入即可。术语与上游已有译文保持一致（Item=物料、
Sales Invoice=销售发票、Stock Entry=物料移动、Work Order=生产工单等）。
