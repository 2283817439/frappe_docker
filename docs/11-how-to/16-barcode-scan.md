---
title: 条码/二维码与扫码
---

# 条形码/二维码 + 扫码作业

`apps/erpnext_barcode` 是给 ERPNext 的条码扫码应用，中文界面：

- **标签打印**：物料/批次/序列号/库位标签，条形码（Code128）+二维码，
  四种常用尺寸，浏览器直打标签打印机。条码自动生成：
新建/保存物料时没维护条码会自动用物料编码生成（Code128），
已有厂家条码不覆盖；标签页可一键批量补齐所有物料条码，
也可给单个物料生成 EAN-13 数字条码。二维码内容与条码一致，
打印标签时自动生成，不用单独维护。
- **扫码作业**：扫码入库/出库/调拨/盘点/查询，生成标准
  物料移动/库存盘点单据，默认草稿。识别物料条码、物料编码、
  批次号、序列号、库位标签；重复扫自动累加数量。
- **扫码方式**：USB/蓝牙扫码枪、PDA 硬件扫码头（键盘模式）直接扫；
  摄像头扫码需要 HTTPS 或 localhost。

安装（叠加 override，一次性服务自动装到站点）：

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.noproxy.yaml \
  -f overrides/compose.barcode.yaml \
  up -d
```

站点名不是 `frontend` 时在 `.env` 设 `BARCODE_SITE_NAME`。
装完在 ERPNext 搜索「扫码作业」「标签打印」。
长期生产建议把应用打进自定义镜像（`images/layered`），
挂载方式适合先试用。细节见 `apps/erpnext_barcode/README.md`。
