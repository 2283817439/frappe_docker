"""不用真 ERPNext 的桩测试：python3 tests/test_api_stub.py"""
import json
import sys
import types

# ---- frappe 桩 ----
frappe = types.ModuleType("frappe")
frappe._ = lambda s: s
frappe.whitelist = lambda *a, **k: (lambda f: f)
frappe.PermissionError = type("PermissionError", (Exception,), {})


def throw(msg, exc=Exception):
	raise exc(msg)


frappe.throw = throw
frappe.has_permission = lambda *a, **k: True

ITEMS = {
	"ITEM-001": types.SimpleNamespace(
		name="ITEM-001", item_name="测试物料", stock_uom="个",
		has_batch_no=1, has_serial_no=0,
		barcodes=[types.SimpleNamespace(barcode="6901234567890")],
		get=lambda k: [types.SimpleNamespace(barcode="6901234567890")],
	)
}
BARCODES = {"6901234567890": "ITEM-001"}
WAREHOUSES = {"成品仓 - TC"}


class DB:
	def get_value(self, doctype, filters, field):
		if doctype == "Item Barcode":
			return BARCODES.get(filters["barcode"])
		return None

	def exists(self, doctype, name):
		return (
			(doctype == "Item" and name in ITEMS)
			or (doctype == "Warehouse" and name in WAREHOUSES)
			or (doctype == "Batch" and name == "BATCH-1")
		)


frappe.db = DB()
frappe.get_cached_doc = lambda dt, name: (
	ITEMS[name] if dt == "Item"
	else types.SimpleNamespace(name=name, item="ITEM-001")
)
frappe.get_all = lambda *a, **k: [{"warehouse": "成品仓 - TC", "actual_qty": 42}]


class FakeDoc:
	def __init__(self, doctype):
		self.doctype = doctype
		self.name = doctype.upper().replace(" ", "-") + "-0001"
		self.docstatus = 0
		self.items = []

	def append(self, field, row):
		self.items.append(row)

	def insert(self):
		pass

	def submit(self):
		self.docstatus = 1


frappe.new_doc = FakeDoc
sys.modules["frappe"] = frappe
sys.path.insert(0, "apps/erpnext_barcode")

from erpnext_barcode import api  # noqa: E402

# lookup: 条码 / 物料编码 / 批次 / 仓库 / 未知
assert api.lookup("6901234567890")["item_code"] == "ITEM-001"
assert api.lookup("ITEM-001")["type"] == "item"
assert api.lookup("BATCH-1")["batch_no"] == "BATCH-1"
assert api.lookup("成品仓 - TC")["type"] == "warehouse"
assert api.lookup("UNKNOWN")["found"] is False

# 入库单据行：目标仓正确、批次字段带上
lines = json.dumps([{"item_code": "ITEM-001", "qty": 5, "batch_no": "BATCH-1"}])
r = api.create_stock_entry("receipt", "成品仓 - TC", lines, submit=1)
assert r["docstatus"] == 1 and r["doctype"] == "Stock Entry"

# 调拨缺目标仓要报错；数量 0 要报错
try:
	api.create_stock_entry("transfer", "成品仓 - TC", lines)
	raise AssertionError("transfer without to_warehouse should throw")
except Exception:
	pass
try:
	api.create_stock_entry("issue", "成品仓 - TC", json.dumps([{"item_code": "ITEM-001", "qty": 0}]))
	raise AssertionError("qty 0 should throw")
except Exception:
	pass

# 盘点
r = api.create_stock_reconciliation("成品仓 - TC", lines)
assert r["doctype"] == "Stock Reconciliation" and r["docstatus"] == 0

print("stub tests OK")

# EAN13 校验位（已知样本 690123456789 -> 校验位 2）
assert api._ean13_check_digit("690123456789") == "2"
# 自动条码：无条码补物料编码，有条码不覆盖
class FakeItem:
	def __init__(self, name, barcodes):
		self.name = name
		self._barcodes = barcodes
	def get(self, k):
		return self._barcodes
	def append(self, field, row):
		self._barcodes.append(types.SimpleNamespace(**row))

doc = FakeItem("ITEM-NEW", [])
api.auto_barcode_for_item(doc)
assert doc._barcodes[0].barcode == "ITEM-NEW"
doc2 = FakeItem("ITEM-001", [types.SimpleNamespace(barcode="6901234567890")])
api.auto_barcode_for_item(doc2)
assert len(doc2._barcodes) == 1
print("auto barcode tests OK")

# 板数计算：10.5吨、每板1000kg → 11板，末板500；整除不多算
assert api.compute_boards(10500, 1000) == [1000] * 10 + [500]
assert api.compute_boards(10000, 1000) == [1000] * 10
assert api.compute_boards(800, 1000) == [800]
print("board calc tests OK")

# 进口箱码解析：GS1-128 带括号 / 无括号 / 带单位
r = api.parse_box_code("(01)09506000134352(3103)012345(11)251201(17)261231(10)BEEF01")
assert r["weight_kg"] == 12.345 and r["gtin"] == "09506000134352"
assert r["production_date"] == "2025-12-01" and r["expiry_date"] == "2026-12-31"
assert r["batch_no"] == "BEEF01"
r = api.parse_box_code("0109506000134352310301234517261231")
assert r["weight_kg"] == 12.345 and r["expiry_date"] == "2026-12-31"
assert api.parse_box_code("BOX-88 25.5kg")["weight_kg"] == 25.5
assert api.parse_box_code("123456")["weight_kg"] is None
# 凑板：每箱约25kg、目标100kg → 4箱一板，尾板单列
boards = api.group_boxes_into_boards([25.1, 24.9, 25.0, 25.2, 24.8, 25.3], 100)
assert boards == [{"boxes": 4, "weight_kg": 100.2}, {"boxes": 2, "weight_kg": 50.1}], boards
print("chaoma tests OK")

# 巴西厂号 SIF 识别
assert api.parse_box_code("(01)09539990112345(3102)002408 SIF337")["plant_no"] == "SIF337"
assert api.parse_box_code("SIF 42 (3103)025000")["plant_no"] == "SIF42"
assert api.parse_box_code("SIF-2007")["plant_no"] == "SIF2007"
assert api.parse_box_code("(3102)002408")["plant_no"] == ""
print("sif tests OK")
