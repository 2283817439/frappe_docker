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

	if frappe.db.exists("Material Board Label", code):
		label = frappe.get_doc("Material Board Label", code)
		return {
			"found": True, "type": "board", "code": code,
			"label_code": label.name, "item_code": label.item_code,
			"item_name": label.item_name, "batch_no": label.batch_no,
			"warehouse": label.warehouse, "manufacturer": label.manufacturer,
			"production_date": str(label.production_date or ""),
			"expiry_date": str(label.expiry_date or ""),
			"board_no": label.board_no, "board_count": label.board_count,
			"board_weight_kg": label.board_weight_kg,
			"remaining_kg": label.remaining_kg, "status": label.status,
			"per_box_kg": label.per_box_kg,
		}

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


def _ean13_check_digit(twelve_digits):
	"""EAN-13 校验位：奇位×1 + 偶位×3，补到 10 的倍数。"""
	total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(twelve_digits))
	return str((10 - total % 10) % 10)


def auto_barcode_for_item(doc, method=None):
	"""新建/保存物料时自动生成条码：没维护条码就用物料编码（Code128）。

	挂在 Item 的 validate 事件上，保存前补上，不用人工维护。
	已有条码（比如厂家 EAN 码）不覆盖。
	"""
	if doc.get("barcodes"):
		return
	if doc.name and not frappe.db.get_value("Item Barcode", {"barcode": doc.name}, "parent"):
		doc.append("barcodes", {"barcode": doc.name, "barcode_type": "CODE-128"})


@frappe.whitelist()
def bulk_generate_barcodes():
	"""一键给所有没条码的物料补条码（物料编码，Code128）。"""
	if not frappe.has_permission("Item", "write"):
		frappe.throw(_("没有物料修改权限"), frappe.PermissionError)
	items = frappe.get_all("Item", filters={"disabled": 0}, pluck="name")
	with_barcode = set(frappe.get_all("Item Barcode", pluck="parent"))
	created = 0
	for item_code in items:
		if item_code in with_barcode:
			continue
		if frappe.db.get_value("Item Barcode", {"barcode": item_code}, "parent"):
			continue
		item = frappe.get_doc("Item", item_code)
		item.append("barcodes", {"barcode": item_code, "barcode_type": "CODE-128"})
		item.save(ignore_permissions=True)
		created += 1
	frappe.db.commit()
	return {"total_items": len(items), "created": created}


@frappe.whitelist()
def generate_ean13(item_code):
	"""给物料生成一个 EAN-13 数字条码（690 前缀店内码 + 流水号 + 校验位）。

	适合物料编码太长/含中文、标签想打纯数字条码的场景。
	"""
	if not frappe.has_permission("Item", "write"):
		frappe.throw(_("没有物料修改权限"), frappe.PermissionError)
	seq = frappe.db.count("Item Barcode", {"barcode": ["like", "690%"]}) + 1
	while True:
		base = "690" + str(seq).rjust(9, "0")
		code = base + _ean13_check_digit(base)
		if not frappe.db.get_value("Item Barcode", {"barcode": code}, "parent"):
			break
		seq += 1
	item = frappe.get_doc("Item", item_code)
	item.append("barcodes", {"barcode": code, "barcode_type": "EAN"})
	item.save()
	return {"item_code": item_code, "barcode": code, "created": True}


def compute_boards(total_kg, per_board_kg):
	"""总重 ÷ 每板重 → 每板重量列表，最后一板是余数。例：10500kg、每板1000 → 10板1000 + 1板500。"""
	import math

	total_kg = float(total_kg)
	per_board_kg = float(per_board_kg)
	if total_kg <= 0 or per_board_kg <= 0:
		frappe.throw(_("总重和每板重量必须大于 0"))
	count = math.ceil(total_kg / per_board_kg - 1e-9)
	boards = [per_board_kg] * (count - 1)
	boards.append(round(total_kg - per_board_kg * (count - 1), 3))
	return boards


@frappe.whitelist()
def create_board_labels(
	item_code, warehouse, total_tons, per_board_kg, per_box_kg=0,
	manufacturer="", production_date=None, shelf_life_days=0,
	supplier_barcode="", batch_no="", submit=1,
):
	"""来料建板：建批次 + 入库 + 逐板生成新二维码/条码标签。

	扫厂家条码得到物料后调用：填总吨数、每板公斤、每箱公斤、厂家、
	生产日期、保质期，自动算板数，每板一个唯一标签码
	（MB-日期-流水-板号），返回全部标签数据供打印。
	库存按公斤入账（物料库存单位须为公斤/Kg）。
	"""
	from frappe.utils import add_days, getdate, nowdate

	if not frappe.has_permission("Stock Entry", "create"):
		frappe.throw(_("没有入库创建权限"), frappe.PermissionError)
	item = frappe.get_cached_doc("Item", item_code)
	total_kg = float(total_tons) * 1000
	boards = compute_boards(total_kg, per_board_kg)
	prod_date = getdate(production_date) if production_date else getdate(nowdate())
	shelf = int(shelf_life_days or 0)
	expiry = add_days(prod_date, shelf) if shelf else None

	# 批次：没给批次号就自动生成
	if not batch_no:
		batch_no = "B" + prod_date.strftime("%Y%m%d") + "-" + item_code
	if item.has_batch_no and not frappe.db.exists("Batch", batch_no):
		batch = frappe.new_doc("Batch")
		batch.batch_id = batch_no
		batch.item = item_code
		if expiry:
			batch.expiry_date = expiry
		batch.insert(ignore_permissions=True)
	elif not item.has_batch_no:
		batch_no = ""

	# 入库单（物料移动-入库），按总公斤
	entry = frappe.new_doc("Stock Entry")
	entry.stock_entry_type = "Material Receipt"
	entry.purpose = "Material Receipt"
	row = {"item_code": item_code, "qty": total_kg, "t_warehouse": warehouse}
	if batch_no:
		row["batch_no"] = batch_no
		row["use_serial_batch_fields"] = 1
	entry.append("items", row)
	entry.insert()
	if int(submit or 0):
		entry.submit()

	# 逐板标签
	seq_base = frappe.db.count("Material Board Label") + 1
	labels = []
	for i, weight in enumerate(boards, start=1):
		code = "MB{}-{:04d}-{:02d}".format(prod_date.strftime("%y%m%d"), seq_base, i)
		label = frappe.new_doc("Material Board Label")
		label.label_code = code
		label.item_code = item_code
		label.item_name = item.item_name
		label.batch_no = batch_no or None
		label.warehouse = warehouse
		label.manufacturer = manufacturer
		label.supplier_barcode = supplier_barcode
		label.production_date = prod_date
		label.expiry_date = expiry
		label.shelf_life_days = shelf
		label.total_weight_kg = total_kg
		label.per_board_kg = float(per_board_kg)
		label.per_box_kg = float(per_box_kg or 0)
		label.board_no = i
		label.board_count = len(boards)
		label.board_weight_kg = weight
		label.remaining_kg = weight
		label.status = "在库"
		label.stock_entry = entry.name
		label.insert(ignore_permissions=True)
		labels.append({
			"label_code": code, "item_code": item_code, "item_name": item.item_name,
			"batch_no": batch_no, "manufacturer": manufacturer,
			"production_date": str(prod_date), "expiry_date": str(expiry or ""),
			"shelf_life_days": shelf, "total_tons": float(total_tons),
			"per_board_kg": float(per_board_kg), "per_box_kg": float(per_box_kg or 0),
			"board_no": i, "board_count": len(boards), "board_weight_kg": weight,
			"warehouse": warehouse,
		})
	frappe.db.commit()
	return {
		"stock_entry": entry.name, "batch_no": batch_no,
		"board_count": len(boards), "total_kg": total_kg, "labels": labels,
	}


@frappe.whitelist()
def pick_board(label_code, qty_kg=None, submit=1):
	"""生产领料：扫板标签扣库。qty_kg 不填 = 整板剩余全部领走。"""
	if not frappe.has_permission("Stock Entry", "create"):
		frappe.throw(_("没有领料创建权限"), frappe.PermissionError)
	label = frappe.get_doc("Material Board Label", label_code)
	if label.remaining_kg <= 0:
		frappe.throw(_("这板已用完：{0}").format(label_code))
	qty = float(qty_kg) if qty_kg not in (None, "") else float(label.remaining_kg)
	if qty <= 0 or qty > label.remaining_kg + 1e-9:
		frappe.throw(_("领料数量 {0} 公斤不对，本板剩余 {1} 公斤").format(qty, label.remaining_kg))

	entry = frappe.new_doc("Stock Entry")
	entry.stock_entry_type = "Material Issue"
	entry.purpose = "Material Issue"
	row = {"item_code": label.item_code, "qty": qty, "s_warehouse": label.warehouse}
	if label.batch_no:
		row["batch_no"] = label.batch_no
		row["use_serial_batch_fields"] = 1
	entry.append("items", row)
	entry.insert()
	if int(submit or 0):
		entry.submit()

	label.remaining_kg = round(label.remaining_kg - qty, 3)
	label.status = "已用完" if label.remaining_kg <= 0 else "部分领用"
	label.save(ignore_permissions=True)
	frappe.db.commit()
	return {
		"stock_entry": entry.name, "label_code": label_code,
		"picked_kg": qty, "remaining_kg": label.remaining_kg, "status": label.status,
	}
