import json

import frappe
from frappe import _
from frappe.model.document import Document

MAX_RULE_BYTES = 1_000_000
BLOCKED_KEYS = {
    "__proto__",
    "prototype",
    "constructor",
    "javascript",
    "script",
    "html",
    "sql",
    "callback",
    "event",
    "events",
    "on",
}


def normalize_rules_json(rules_json: str) -> str:
    if not isinstance(rules_json, str):
        frappe.throw(_("表单规则必须是 JSON 字符串"))

    if len(rules_json.encode("utf-8")) > MAX_RULE_BYTES:
        frappe.throw(_("表单规则超过 1 MB 限制"))

    try:
        rules = json.loads(rules_json)
    except (TypeError, json.JSONDecodeError):
        frappe.throw(_("表单规则不是有效 JSON"))

    if not isinstance(rules, list):
        frappe.throw(_("表单规则根节点必须是数组"))

    def walk(value):
        if isinstance(value, dict):
            for key, child in value.items():
                if str(key).lower() in BLOCKED_KEYS:
                    frappe.throw(_("模板包含未开放的脚本、事件或 HTML 属性: {0}").format(key))
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)
        elif isinstance(value, str):
            lowered = value.lower()
            if "<script" in lowered or "javascript:" in lowered:
                frappe.throw(_("模板包含不允许的脚本内容"))

    walk(rules)
    return json.dumps(rules, ensure_ascii=False, separators=(",", ":"))


class CNFormTemplate(Document):
    def validate(self):
        self.rules_json = normalize_rules_json(self.rules_json)
