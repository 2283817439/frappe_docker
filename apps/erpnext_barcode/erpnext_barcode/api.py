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
			"plant_no": label.plant_no,
			"fifo": fifo_info(label.item_code, label.warehouse, label.batch_no),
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
	boxes_per_board=0, unit="箱", base_per_layer=0, layers=0, plant_no="",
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
		label.plant_no = plant_no
		label.unit = unit
		label.base_per_layer = int(base_per_layer or 0)
		label.layers = int(layers or 0)
		if int(boxes_per_board or 0):
			label.box_count = int(boxes_per_board) if weight >= float(per_board_kg) - 1e-9 else max(
				1, round(weight / float(per_box_kg))) if float(per_box_kg or 0) else int(boxes_per_board)
		label.insert(ignore_permissions=True)
		labels.append({
			"label_code": code, "item_code": item_code, "item_name": item.item_name,
			"batch_no": batch_no, "manufacturer": manufacturer,
			"production_date": str(prod_date), "expiry_date": str(expiry or ""),
			"shelf_life_days": shelf, "total_tons": float(total_tons),
			"per_board_kg": float(per_board_kg), "per_box_kg": float(per_box_kg or 0),
			"board_no": i, "board_count": len(boards), "board_weight_kg": weight,
			"warehouse": warehouse, "plant_no": plant_no, "unit": unit,
			"box_count": label.box_count, "base_per_layer": int(base_per_layer or 0),
			"layers": int(layers or 0),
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
	info = fifo_info(label.item_code, label.warehouse, label.batch_no)
	if not info["is_earliest"]:
		frappe.throw(_(
			"先进先出拦截：最早批次是 {0}（剩余 {1} 公斤，保质期至 {2}），"
			"必须先领最早批次，不能先领 {3}").format(
			info["earliest_batch"], info["earliest_remaining_kg"],
			info["earliest_expiry"] or "-", label.batch_no or "-"))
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


def parse_box_code(code):
	"""解析进口肉类箱码（抄码用），读出每箱净重等信息。

	支持 GS1-128 标准箱码：(01)GTIN (3103)净重公斤带3位小数
	(11)生产日期 (15)保质期至 (17)到期 (10)批次 (21)序列号，
	带括号和不带括号（扫码枪直出）两种都认；也认 "12.5kg" 这类
	带单位的重量。解析不到重量返回 weight_kg=None，由人工补填。
	"""
	import re

	raw = (code or "").strip()
	result = {"code": raw, "weight_kg": None, "gtin": "", "batch_no": "",
		"production_date": "", "expiry_date": "", "serial_no": "", "plant_no": ""}
	# 巴西牛肉厂号：箱标/码里带 SIF 编号，如 SIF42、SIF 337、SIF-2007
	m_sif = re.search(r"SIF[\s\-:]*(\d{1,5})", raw, re.IGNORECASE)
	if m_sif:
		result["plant_no"] = "SIF" + m_sif.group(1)

	def yymmdd(v):
		if len(v) == 6 and v.isdigit():
			return "20{}-{}-{}".format(v[0:2], v[2:4], v[4:6])
		return ""

	# 带括号的 GS1 格式：(01)09506000134352(3103)012345(17)261231(10)ABC
	pairs = re.findall(r"\((\d{2,4})\)([^(]+)", raw)
	elements = {ai: val.strip() for ai, val in pairs}
	if not elements and raw.isdigit() and len(raw) >= 20:
		# 扫码枪直出的无括号 GS1：按固定长度 AI 顺序切
		fixed = {"01": 14, "11": 6, "13": 6, "15": 6, "17": 6}
		rest = raw
		while rest:
			if rest[:4].startswith("310") and len(rest) >= 10:
				elements[rest[:4]] = rest[4:10]
				rest = rest[10:]
			elif rest[:2] in fixed:
				ai = rest[:2]
				elements[ai] = rest[2:2 + fixed[ai]]
				rest = rest[2 + fixed[ai]:]
			elif rest[:2] in ("10", "21"):
				elements[rest[:2]] = rest[2:]
				break
			else:
				break
	for ai, val in elements.items():
		if ai == "01":
			result["gtin"] = val
		elif ai.startswith("310") and len(ai) == 4 and val.isdigit():
			decimals = int(ai[3])
			result["weight_kg"] = int(val) / (10 ** decimals)
		elif ai in ("11", "13"):
			result["production_date"] = yymmdd(val)
		elif ai in ("15", "17"):
			result["expiry_date"] = yymmdd(val)
		elif ai == "10":
			result["batch_no"] = val
		elif ai == "21":
			result["serial_no"] = val
	if result["weight_kg"] is None:
		m = re.search(r"(\d+(?:\.\d+)?)\s*(?:kg|KG|公斤)", raw)
		if m:
			result["weight_kg"] = float(m.group(1))
	return result


@frappe.whitelist()
def parse_box(code):
	return parse_box_code(code)


def group_boxes_into_boards(box_weights, board_target_kg):
	"""逐箱抄码凑板：按顺序累加，达到/超过每板目标重量即封一板。

	返回 [{"boxes": 箱数, "weight_kg": 本板实际重量}, ...]，
	最后一板是没凑满的尾板。
	"""
	target = float(board_target_kg or 0)
	boards, cur_boxes, cur_weight = [], 0, 0.0
	for w in box_weights:
		cur_boxes += 1
		cur_weight += float(w)
		if target and cur_weight >= target:
			boards.append({"boxes": cur_boxes, "weight_kg": round(cur_weight, 3)})
			cur_boxes, cur_weight = 0, 0.0
	if cur_boxes:
		boards.append({"boxes": cur_boxes, "weight_kg": round(cur_weight, 3)})
	return boards


@frappe.whitelist()
def create_board_labels_from_boxes(
	item_code, warehouse, box_weights, board_target_kg,
	manufacturer="", production_date=None, expiry_date=None,
	batch_no="", supplier_codes="", plant_no="",
):
	"""进口抄码入库：逐箱重量列表 → 按目标板重凑板 → 入库 + 逐板标签。

	每板重量是实际抄码累加值（不是名义值），标签含本板箱数。
	"""
	import json

	from frappe.utils import getdate, nowdate

	if not frappe.has_permission("Stock Entry", "create"):
		frappe.throw(_("没有入库创建权限"), frappe.PermissionError)
	if isinstance(box_weights, str):
		box_weights = json.loads(box_weights)
	weights = [float(w) for w in box_weights if float(w) > 0]
	if not weights:
		frappe.throw(_("没有抄到箱子重量"))
	boards = group_boxes_into_boards(weights, board_target_kg)
	total_kg = round(sum(weights), 3)
	item = frappe.get_cached_doc("Item", item_code)
	prod_date = getdate(production_date) if production_date else getdate(nowdate())
	expiry = getdate(expiry_date) if expiry_date else None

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

	entry = frappe.new_doc("Stock Entry")
	entry.stock_entry_type = "Material Receipt"
	entry.purpose = "Material Receipt"
	row = {"item_code": item_code, "qty": total_kg, "t_warehouse": warehouse}
	if batch_no:
		row["batch_no"] = batch_no
		row["use_serial_batch_fields"] = 1
	entry.append("items", row)
	entry.insert()
	entry.submit()

	seq_base = frappe.db.count("Material Board Label") + 1
	labels = []
	for i, board in enumerate(boards, start=1):
		code = "MB{}-{:04d}-{:02d}".format(prod_date.strftime("%y%m%d"), seq_base, i)
		label = frappe.new_doc("Material Board Label")
		label.label_code = code
		label.item_code = item_code
		label.item_name = item.item_name
		label.batch_no = batch_no or None
		label.warehouse = warehouse
		label.manufacturer = manufacturer
		label.supplier_barcode = (supplier_codes or "")[:140]
		label.production_date = prod_date
		label.expiry_date = expiry
		label.total_weight_kg = total_kg
		label.per_board_kg = float(board_target_kg or 0)
		label.per_box_kg = round(board["weight_kg"] / board["boxes"], 3)
		label.box_count = board["boxes"]
		label.plant_no = plant_no
		label.board_no = i
		label.board_count = len(boards)
		label.board_weight_kg = board["weight_kg"]
		label.remaining_kg = board["weight_kg"]
		label.status = "在库"
		label.stock_entry = entry.name
		label.insert(ignore_permissions=True)
		labels.append({
			"label_code": code, "item_code": item_code, "item_name": item.item_name,
			"batch_no": batch_no, "manufacturer": manufacturer,
			"production_date": str(prod_date), "expiry_date": str(expiry or ""),
			"shelf_life_days": 0, "total_tons": round(total_kg / 1000, 3),
			"per_board_kg": float(board_target_kg or 0),
			"per_box_kg": round(board["weight_kg"] / board["boxes"], 3),
			"box_count": board["boxes"], "plant_no": plant_no,
			"board_no": i, "board_count": len(boards),
			"board_weight_kg": board["weight_kg"], "warehouse": warehouse,
		})
	frappe.db.commit()
	return {
		"stock_entry": entry.name, "batch_no": batch_no,
		"board_count": len(boards), "box_count": len(weights),
		"total_kg": total_kg, "labels": labels,
	}


@frappe.whitelist()
def ai_recognize_label(image_base64):
	"""云端AI视觉模型识别箱标照片。

	配置走环境变量（不写代码、不进仓库）：
	AI_VISION_API_KEY 必填；AI_VISION_BASE_URL 默认阿里云百炼
	OpenAI 兼容地址；AI_VISION_MODEL 默认 qwen-vl-plus。
	换 GPT/其他 OpenAI 兼容视觉模型只改这三个变量。
	返回 weight_kg/plant_no/production_date/expiry_date/batch_no/
	item_name/manufacturer，识别不到的字段为空。
	"""
	import json
	import os
	import re
	import urllib.request

	api_key = os.environ.get("AI_VISION_API_KEY", "")
	if not api_key:
		frappe.throw(_("还没配置云端AI密钥：服务器 .env 里填 AI_VISION_API_KEY 后重启"))
	base_url = os.environ.get(
		"AI_VISION_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
	model = os.environ.get("AI_VISION_MODEL", "qwen-vl-plus")
	prompt = (
		"你是进口肉类箱标识别助手。看这张箱子标签照片，提取字段，只输出JSON，不要解释："
		'{"weight_kg": 净重公斤数字或null, "plant_no": "厂号如SIF337或空", '
		'"production_date": "生产日期YYYY-MM-DD或空", "expiry_date": "保质期至YYYY-MM-DD或空", '
		'"batch_no": "批次号或空", "item_name": "品名或空", "manufacturer": "厂家或空"}。'
		"重量优先取净重NET WEIGHT，单位磅的换算成公斤。看不清的字段填空，不要猜。"
	)
	payload = {
		"model": model,
		"messages": [{
			"role": "user",
			"content": [
				{"type": "image_url",
				 "image_url": {"url": "data:image/jpeg;base64," + image_base64}},
				{"type": "text", "text": prompt},
			],
		}],
	}
	req = urllib.request.Request(
		base_url.rstrip("/") + "/chat/completions",
		data=json.dumps(payload).encode("utf-8"),
		headers={"Content-Type": "application/json",
			"Authorization": "Bearer " + api_key},
	)
	try:
		with urllib.request.urlopen(req, timeout=60) as resp:
			body = json.loads(resp.read().decode("utf-8"))
	except Exception as e:
		frappe.throw(_("云端AI识别请求失败：{0}").format(str(e)[:200]))
	content = body["choices"][0]["message"]["content"]
	m = re.search(r"\{.*\}", content, re.S)
	if not m:
		frappe.throw(_("AI没返回可识别结果，请重拍清楚些"))
	result = json.loads(m.group(0))
	plant = re.search(r"SIF[\s\-:]*(\d{1,5})", str(result.get("plant_no", "")), re.I)
	result["plant_no"] = "SIF" + plant.group(1) if plant else ""
	return result


def fifo_batches(item_code, warehouse=None):
	"""先进先出批次队列：有剩余的板标签按批次汇总，
	保质期最早优先，其次生产日期、入库时间。"""
	filters = {"item_code": item_code, "remaining_kg": [">", 0]}
	if warehouse:
		filters["warehouse"] = warehouse
	labels = frappe.get_all(
		"Material Board Label", filters=filters,
		fields=["batch_no", "remaining_kg", "expiry_date", "production_date",
			"plant_no", "manufacturer", "creation"],
		order_by="expiry_date asc, production_date asc, creation asc")
	batches = {}
	for row in labels:
		key = row.batch_no or ""
		b = batches.setdefault(key, {
			"batch_no": key, "remaining_kg": 0, "boards": 0,
			"expiry_date": str(row.expiry_date or ""),
			"production_date": str(row.production_date or ""),
			"plant_no": row.plant_no or "", "manufacturer": row.manufacturer or "",
			"_sort": (str(row.expiry_date or "9999"), str(row.production_date or "9999"),
				str(row.creation)),
		})
		b["remaining_kg"] = round(b["remaining_kg"] + row.remaining_kg, 3)
		b["boards"] += 1
	ordered = sorted(batches.values(), key=lambda b: b["_sort"])
	for b in ordered:
		b.pop("_sort")
	return ordered


def fifo_info(item_code, warehouse, batch_no):
	batches = fifo_batches(item_code, warehouse)
	if not batches:
		return {"is_earliest": True, "earliest_batch": batch_no or "",
			"earliest_remaining_kg": 0, "earliest_expiry": "", "batches": []}
	earliest = batches[0]
	return {
		"is_earliest": (batch_no or "") == earliest["batch_no"],
		"earliest_batch": earliest["batch_no"],
		"earliest_remaining_kg": earliest["remaining_kg"],
		"earliest_expiry": earliest["expiry_date"],
		"batches": batches,
	}


@frappe.whitelist()
def fifo_suggestion(item_code, warehouse=None):
	"""领料弹窗用：返回先进先出批次队列，最早批次排第一。"""
	return {"item_code": item_code, "batches": fifo_batches(item_code, warehouse)}
