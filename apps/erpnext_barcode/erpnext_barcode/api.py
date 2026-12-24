"""条码/二维码 + 扫码作业 API。

扫码识别顺序：物料条码（Item Barcode）→ 物料编码 → 批次号 →
序列号 → 仓库。扫码作业生成的是标准单据（物料移动 / 库存盘点），
默认草稿，人工核对后再提交；也可选择生成并直接提交。
"""

import json

import frappe
from frappe import _


def _parse_lines(lines):
	if isinstance(lines, str):
		lines = json.loads(lines or "[]")
	if not isinstance(lines, list) or not lines:
		frappe.throw(_("没有扫码明细"))
	return lines


def _item_info(item_code):
	item = frappe.get_cached_doc("Item", item_code)
	stock = frappe.get_all(
		"Bin",
		filters={"item_code": item_code, "actual_qty": [">", 0]},
		fields=["warehouse", "actual_qty"],
		order_by="actual_qty desc",
		limit=10,
	)
	return {
		"item_code": item.name,
		"item_name": item.item_name,
		"stock_uom": item.stock_uom,
		"has_batch_no": bool(item.has_batch_no),
		"has_serial_no": bool(item.has_serial_no),
		"barcodes": [b.barcode for b in item.get("barcodes") or []],
		"stock": stock,
	}


@frappe.whitelist()
def lookup(code):
	"""扫到一个码，返回它是什么。找不到返回 found=False。"""
	code = (code or "").strip()
	if not code:
		frappe.throw(_("条码为空"))

	parent = frappe.db.get_value("Item Barcode", {"barcode": code}, "parent")
	if parent:
		return {"found": True, "type": "item", "code": code, **_item_info(parent)}

	if frappe.db.exists("Item", code):
		return {"found": True, "type": "item", "code": code, **_item_info(code)}

	if frappe.db.exists("Batch", code):
		batch = frappe.get_cached_doc("Batch", code)
		return {
			"found": True,
			"type": "batch",
			"code": code,
			"batch_no": batch.name,
			**_item_info(batch.item),
		}

	if frappe.db.exists("Serial No", code):
		serial = frappe.get_cached_doc("Serial No", code)
		return {
			"found": True,
			"type": "serial",
			"code": code,
			"serial_no": serial.name,
			"warehouse": serial.warehouse,
			**_item_info(serial.item_code),
		}

	if frappe.db.exists("Warehouse", code):
		return {"found": True, "type": "warehouse", "code": code, "warehouse": code}

	return {"found": False, "code": code}


@frappe.whitelist()
def ensure_barcode(item_code, barcode=None):
	"""给物料补一个条码（默认用物料编码，Code128 可直接扫）。"""
	if not frappe.has_permission("Item", "write"):
		frappe.throw(_("没有物料修改权限"), frappe.PermissionError)
	barcode = (barcode or item_code or "").strip()
	if not barcode:
		frappe.throw(_("条码为空"))
	existing = frappe.db.get_value("Item Barcode", {"barcode": barcode}, "parent")
	if existing:
		if existing != item_code:
			frappe.throw(_("条码 {0} 已属于物料 {1}").format(barcode, existing))
		return {"item_code": item_code, "barcode": barcode, "created": False}
	item = frappe.get_doc("Item", item_code)
	item.append("barcodes", {"barcode": barcode, "barcode_type": "CODE-128"})
	item.save()
	return {"item_code": item_code, "barcode": barcode, "created": True}


_PURPOSES = {
	"receipt": "Material Receipt",
	"issue": "Material Issue",
	"transfer": "Material Transfer",
}


@frappe.whitelist()
def create_stock_entry(mode, warehouse, lines, to_warehouse=None, submit=0):
	"""扫码入库/出库/调拨 → 物料移动单据。lines: [{item_code, qty, batch_no, serial_no}]"""
	if mode not in _PURPOSES:
		frappe.throw(_("作业类型不正确：{0}").format(mode))
	if not frappe.has_permission("Stock Entry", "create"):
		frappe.throw(_("没有物料移动创建权限"), frappe.PermissionError)
	if not warehouse or not frappe.db.exists("Warehouse", warehouse):
		frappe.throw(_("仓库不存在：{0}").format(warehouse))
	if mode == "transfer" and (not to_warehouse or not frappe.db.exists("Warehouse", to_warehouse)):
		frappe.throw(_("调拨需要目标仓库"))

	doc = frappe.new_doc("Stock Entry")
	doc.stock_entry_type = _PURPOSES[mode]
	doc.purpose = _PURPOSES[mode]
	for line in _parse_lines(lines):
		qty = float(line.get("qty") or 0)
		if qty <= 0:
			frappe.throw(_("数量必须大于 0：{0}").format(line.get("item_code")))
		row = {"item_code": line["item_code"], "qty": qty}
		if mode in ("issue", "transfer"):
			row["s_warehouse"] = warehouse
		if mode in ("receipt", "transfer"):
			row["t_warehouse"] = to_warehouse if mode == "transfer" else warehouse
		if line.get("batch_no"):
			row["batch_no"] = line["batch_no"]
			row["use_serial_batch_fields"] = 1
		if line.get("serial_no"):
			row["serial_no"] = line["serial_no"]
			row["use_serial_batch_fields"] = 1
		doc.append("items", row)
	doc.insert()
	if int(submit or 0):
		doc.submit()
	return {"doctype": "Stock Entry", "name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist()
def create_stock_reconciliation(warehouse, lines, submit=0):
	"""扫码盘点 → 库存盘点单据，qty 为实盘数量。"""
	if not frappe.has_permission("Stock Reconciliation", "create"):
		frappe.throw(_("没有库存盘点创建权限"), frappe.PermissionError)
	if not warehouse or not frappe.db.exists("Warehouse", warehouse):
		frappe.throw(_("仓库不存在：{0}").format(warehouse))
	doc = frappe.new_doc("Stock Reconciliation")
	doc.purpose = "Stock Reconciliation"
	doc.set_warehouse = warehouse
	for line in _parse_lines(lines):
		row = {
			"item_code": line["item_code"],
			"warehouse": warehouse,
			"qty": float(line.get("qty") or 0),
		}
		if line.get("batch_no"):
			row["batch_no"] = line["batch_no"]
			row["use_serial_batch_fields"] = 1
		if line.get("serial_no"):
			row["serial_no"] = line["serial_no"]
			row["use_serial_batch_fields"] = 1
		doc.append("items", row)
	doc.insert()
	if int(submit or 0):
		doc.submit()
	return {"doctype": "Stock Reconciliation", "name": doc.name, "docstatus": doc.docstatus}


@frappe.whitelist()
def label_data(doctype, name):
	"""标签打印数据：标题、副标题、条码内容。"""
	if doctype not in ("Item", "Batch", "Serial No", "Warehouse"):
		frappe.throw(_("不支持的标签类型：{0}").format(doctype))
	if not frappe.has_permission(doctype, "read", name):
		frappe.throw(_("没有读取权限"), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	if doctype == "Item":
		barcodes = [b.barcode for b in doc.get("barcodes") or []]
		return {
			"title": doc.item_name or doc.name,
			"subtitle": doc.name,
			"code": barcodes[0] if barcodes else doc.name,
			"has_barcode": bool(barcodes),
		}
	if doctype == "Batch":
		return {"title": doc.item, "subtitle": "批次", "code": doc.name, "has_barcode": True}
	if doctype == "Serial No":
		return {"title": doc.item_code, "subtitle": "序列号", "code": doc.name, "has_barcode": True}
	return {"title": doc.warehouse_name or doc.name, "subtitle": "库位", "code": doc.name, "has_barcode": True}
