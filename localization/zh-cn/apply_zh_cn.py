#!/usr/bin/env python3
"""把简体中文翻译包导入 Frappe/ERPNext 站点，并把站点默认语言设为中文。

原理：Frappe 的翻译合并顺序是「应用自带翻译 < 站点 Translation 记录」
（见 frappe/translate.py 的 get_all_translations），所以把补译和纠错条目
写成 language=zh 的 Translation 记录，即可覆盖上游未译/误译的字符串，
不需要重建镜像，已有站点也能直接应用，升级后重新运行本脚本即可。

用法（在 backend 容器内，工作目录为 frappe-bench）：
    python /opt/zh-cn/apply_zh_cn.py --site frontend
    python /opt/zh-cn/apply_zh_cn.py --site frontend --all-users
    python /opt/zh-cn/apply_zh_cn.py --site frontend --dry-run

环境变量：SITE_NAME（默认 frontend）、SITES_PATH（默认
/home/frappe/frappe-bench/sites）。
"""

import argparse
import csv
import os
import sys

LANGUAGE = "zh"  # Frappe 内置的简体中文语言代码


def load_translations(csv_path):
    rows = []
    with open(csv_path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            source = row.get("source_text") or ""
            translated = row.get("translated_text") or ""
            context = (row.get("context") or "").strip()
            if source and translated:
                rows.append((source, translated, context))
    return rows


def main():
    parser = argparse.ArgumentParser(description="导入简体中文翻译包并设置站点默认中文")
    parser.add_argument("--site", default=os.environ.get("SITE_NAME", "frontend"))
    parser.add_argument(
        "--csv",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "translations.csv"),
    )
    parser.add_argument("--all-users", action="store_true", help="把所有启用用户的界面语言也设为中文")
    parser.add_argument("--no-defaults", action="store_true", help="只导入翻译，不改站点默认设置")
    parser.add_argument("--dry-run", action="store_true", help="只统计将要导入的条数，不写数据库")
    args = parser.parse_args()

    rows = load_translations(args.csv)
    print(f"[zh-cn] 翻译包共 {len(rows)} 条，目标站点：{args.site}")
    if args.dry_run:
        print("[zh-cn] dry-run，未写入数据库")
        return 0

    import frappe

    sites_path = os.environ.get("SITES_PATH", "/home/frappe/frappe-bench/sites")
    frappe.init(site=args.site, sites_path=sites_path)
    frappe.connect()
    frappe.set_user("Administrator")
    try:
        # 语言记录不存在时先建（正常安装都有 zh，这里兜底）
        if not frappe.db.exists("Language", LANGUAGE):
            frappe.get_doc(
                {
                    "doctype": "Language",
                    "language_code": LANGUAGE,
                    "language_name": "中文（简体）",
                    "enabled": 1,
                }
            ).insert(ignore_permissions=True)

        existing = {}
        for t in frappe.get_all(
            "Translation",
            fields=["name", "source_text", "translated_text", "context"],
            filters={"language": LANGUAGE},
        ):
            existing[(t.source_text, (t.context or "").strip())] = t

        inserted = updated = skipped = 0
        for i, (source, translated, context) in enumerate(rows, 1):
            current = existing.get((source, context))
            if current is None:
                frappe.get_doc(
                    {
                        "doctype": "Translation",
                        "language": LANGUAGE,
                        "source_text": source,
                        "translated_text": translated,
                        "context": context or None,
                    }
                ).insert(ignore_permissions=True)
                inserted += 1
            elif current.translated_text != translated:
                frappe.db.set_value(
                    "Translation", current.name, "translated_text", translated,
                    update_modified=False,
                )
                updated += 1
            else:
                skipped += 1
            if i % 500 == 0:
                frappe.db.commit()
                print(f"[zh-cn] 已处理 {i}/{len(rows)}")
        frappe.db.commit()
        print(f"[zh-cn] 翻译导入完成：新增 {inserted}，更新 {updated}，无变化 {skipped}")

        if not args.no_defaults:
            defaults = {
                "language": LANGUAGE,
                "country": "China",
                "currency": "CNY",
                "time_zone": "Asia/Shanghai",
                "date_format": "yyyy-mm-dd",
            }
            for field, value in defaults.items():
                # 国家/货币等主数据不存在时跳过，不让整个脚本失败
                if field == "country" and not frappe.db.exists("Country", value):
                    continue
                if field == "currency" and not frappe.db.exists("Currency", value):
                    continue
                frappe.db.set_single_value("System Settings", field, value)
            print("[zh-cn] 站点默认设置已设为中文/中国/CNY/Asia/Shanghai/yyyy-mm-dd")

            frappe.db.set_value("User", "Administrator", "language", LANGUAGE)
            if args.all_users:
                users = frappe.get_all(
                    "User",
                    filters={"enabled": 1, "name": ["not in", ["Administrator", "Guest"]]},
                    pluck="name",
                )
                for user in users:
                    frappe.db.set_value("User", user, "language", LANGUAGE)
                print(f"[zh-cn] 已把 {len(users)} 个启用用户的界面语言设为中文")
            frappe.db.commit()

        # 清翻译缓存，前端刷新即可看到中文
        from frappe.translate import clear_cache as clear_translation_cache

        clear_translation_cache()
        frappe.clear_cache()
        print("[zh-cn] 缓存已清除，刷新前端页面即可看到中文界面")
    finally:
        frappe.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
