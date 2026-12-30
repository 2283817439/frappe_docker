from frappe import _
import frappe

from china_localization.doctype.cn_form_template.cn_form_template import (
    normalize_rules_json,
)


@frappe.whitelist(methods=["POST"])
def save_draft(title: str, rules_json: str, name: str | None = None):
    """Persist a restricted form-template draft.

    Dynamic event/HTML/SQL fields are intentionally rejected. Add only reviewed,
    allow-listed capabilities after a security review.
    """
    clean_rules = normalize_rules_json(rules_json)
    clean_title = (title or "").strip()
    if not clean_title:
        frappe.throw(_("模板名称不能为空"))

    if name:
        doc = frappe.get_doc("CN Form Template", name)
        doc.check_permission("write")
    else:
        doc = frappe.new_doc("CN Form Template")
        doc.check_permission("create")

    doc.title = clean_title
    doc.rules_json = clean_rules
    doc.save()
    return {"name": doc.name}
