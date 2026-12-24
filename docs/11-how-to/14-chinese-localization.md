---
title: 简体中文前端
---

# 简体中文前端（zh-CN）

上游 `frappe` 和 `erpnext` 自带的简体中文翻译覆盖率只有约 76% 和 84%
（version-16），未译的字符串在前端直接显示英文，界面中英混排。
本仓库的 `localization/zh-cn/` 翻译包补齐了全部未译条目并修正了
占位符错误的旧译文，共 4015 条，导入后前端全部显示简体中文。

原理：把翻译包写成站点 `language=zh` 的 Translation 记录，
Frappe 的翻译合并中它优先于应用自带翻译，所以不需要重建镜像，
已有站点也能直接应用。

## 用法

先按正常流程创建站点，然后在仓库根目录叠加 override 启动一次：

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.zh-cn.yaml \
  up -d
```

`zh-cn-localization` 是一次性服务，导入翻译并把站点默认语言、国家、
货币、时区设为中文/中国/CNY/Asia/Shanghai，同时把所有启用用户的
界面语言设为中文。站点名默认 `frontend`，可用 `.env` 里的
`ZH_SITE_NAME` 修改。重复运行是幂等的，升级 ERPNext 后重新运行
一次即可。

详细说明、手动导入方式和校验方法见
[`localization/zh-cn/README.md`](../../localization/zh-cn/README.md)。
