# erpnext_barcode 条码扫码

给 ERPNext 加条形码/二维码标签打印和扫码作业，中文界面。

## 功能

- **标签打印**（Desk 搜索「标签打印」）：物料 / 批次 / 序列号 / 库位标签，
  条形码（Code128）+ 二维码，60×40、40×30、80×50、100×60mm 四种尺寸，
  份数可调，浏览器直接打印到标签打印机。物料没维护条码时用物料编码，
  页面上有「给物料补条码」一键写入。
- **扫码作业**（Desk 搜索「扫码作业」）：扫码入库 / 出库 / 调拨 / 盘点 / 查询。
  识别物料条码、物料编码、批次号、序列号、库位标签；重复扫同一物料
  数量自动累加（序列号不累加）；扫库位标签自动切换仓库。
  生成标准单据：入库/出库/调拨是「物料移动」，盘点是「库存盘点」，
  默认草稿核对后再提交，也可生成并直接提交。
- **扫码方式**：USB/蓝牙扫码枪、PDA 硬件扫码头（键盘模式，光标放扫码框
  直接扫，自动回车）；手机/电脑摄像头扫码（需要 HTTPS 或局域网
  localhost，花生壳 HTTPS 地址可以用，局域网 http 地址摄像头会被
  浏览器拦，这时用扫码枪）。

## 安装（Docker 快速试用）

在 frappe_docker 目录叠加 override 启动：

```sh
docker compose -f compose.yaml \
  -f overrides/compose.mariadb.yaml \
  -f overrides/compose.redis.yaml \
  -f overrides/compose.noproxy.yaml \
  -f overrides/compose.barcode.yaml \
  up -d
```

一次性服务会自动在站点上安装应用（站点名不是 `frontend` 时设
`BARCODE_SITE_NAME`）。装完刷新 ERPNext，搜索「扫码作业」。

长期生产建议把应用打进自定义镜像（`images/layered`），
挂载方式适合先试用。

## 权限

页面对 Stock User / Stock Manager / System Manager 开放；
生成单据按单据本身的创建权限校验，补条码需要物料修改权限。

## 测试

```sh
python3 tests/test_api_stub.py   # 不依赖真 ERPNext 的逻辑桩测试
```
