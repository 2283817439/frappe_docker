app_name = "erpnext_barcode"
app_title = "条码扫码"
app_publisher = "Muse"
app_description = "条形码/二维码标签打印与扫码作业（入库/出库/盘点/调拨/查询）"
app_email = "muse@local"
app_license = "MIT"

# 新建/保存物料时自动生成条码（没维护条码时用物料编码）
doc_events = {
	"Item": {
		"validate": "erpnext_barcode.api.auto_barcode_for_item",
	},
}
