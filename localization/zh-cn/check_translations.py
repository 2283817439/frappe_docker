#!/usr/bin/env python3
"""校验 translations.csv：占位符、HTML 标签、空译文、重复条目、繁体字。

用法：
    python3 check_translations.py [translations.csv]

退出码 0 表示通过，1 表示发现问题（逐条打印）。
"""

import csv
import os
import re
import sys

PLACEHOLDER = re.compile(r"\{\d+\}|\{\}|%\([^)]+\)[sd]|%[sd]")
HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
# 常见繁体字（简体文本里出现即视为误译；只列与简体字形不同的高频字）
TRADITIONAL = set("亂亞個們兩勞勢勵勸匯區協卻厭厲參喪喬單嘆嘔嘗嘩嘰嘴噸嚇嚕嚥嚮嚴嚶嚷囀囁囂囑國園圓圖團堅場塵墜墮墳壇壓壘壞壩壯壺壽夢夥夾奧奪奮女妝婦媽嬰孫學實審寫寬寵將專尋對導尤尷屍屢層屬岡島嶺巔巖巢帥師帳帶幀幣幫幹幾庫廟廠廢廣廳應敘於時書會東樂歷為烏無熱爭牆獎產疊發節義習聲臥臨與舉華萬藝蘇號虧衛裡親變豐買賣這連進運過達遞遠適遲選還邊鄉鄰醫釋雙雲麗麼點")


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "translations.csv"
    )
    problems = []
    seen = set()
    total = 0
    with open(path, encoding="utf-8", newline="") as f:
        for lineno, row in enumerate(csv.DictReader(f), 2):
            total += 1
            source = row.get("source_text") or ""
            translated = row.get("translated_text") or ""
            context = (row.get("context") or "").strip()
            key = (source, context)
            if key in seen:
                problems.append(f"第{lineno}行 重复条目: {source[:60]!r}")
            seen.add(key)
            if not translated.strip():
                problems.append(f"第{lineno}行 译文为空: {source[:60]!r}")
                continue
            if sorted(PLACEHOLDER.findall(source)) != sorted(PLACEHOLDER.findall(translated)):
                problems.append(
                    f"第{lineno}行 占位符不一致: {source[:60]!r} -> {translated[:60]!r}"
                )
            if sorted(HTML_TAG.findall(source)) != sorted(HTML_TAG.findall(translated)):
                problems.append(
                    f"第{lineno}行 HTML标签不一致: {source[:60]!r} -> {translated[:60]!r}"
                )
            trad = TRADITIONAL & set(translated)
            if trad:
                problems.append(
                    f"第{lineno}行 疑似繁体字 {''.join(sorted(trad))}: {translated[:60]!r}"
                )
    print(f"共 {total} 条，问题 {len(problems)} 处")
    for p in problems[:100]:
        print(" ", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
