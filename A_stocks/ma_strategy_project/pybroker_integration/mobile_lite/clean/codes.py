# -*- coding: utf-8 -*-
"""股票代码清洗。规则与 workflow-platform/src/api/filterStockCodes.ts 一致。"""
from __future__ import annotations

EXCLUDED_CODE_PREFIXES = ("300", "301", "688", "920")


def parse_pure_six_digit_codes(text: str) -> list[str]:
    parts = []
    buf: list[str] = []
    for ch in str(text or ""):
        if ch in " \t\r\n,;，；":
            if buf:
                parts.append("".join(buf))
                buf = []
            continue
        buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return [item.strip() for item in parts if len(item.strip()) == 6 and item.strip().isdigit()]


def con_code_to_symbol6(con_code: str) -> str:
    raw = str(con_code or "").strip().upper()
    if not raw:
        return ""
    pre = raw.split(".", 1)[0]
    digits = "".join(ch for ch in pre if ch.isdigit())
    if len(digits) < 6:
        return ""
    return digits[-6:].zfill(6)


def _split_csv_line(line: str) -> list[str]:
    cells: list[str] = []
    cur: list[str] = []
    in_quote = False
    index = 0
    while index < len(line):
        ch = line[index]
        if ch == '"':
            if in_quote and index + 1 < len(line) and line[index + 1] == '"':
                cur.append('"')
                index += 2
                continue
            in_quote = not in_quote
            index += 1
            continue
        if ch == "," and not in_quote:
            cells.append("".join(cur))
            cur = []
            index += 1
            continue
        cur.append(ch)
        index += 1
    cells.append("".join(cur))
    return cells


def extract_symbols_from_members_csv(csv_text: str) -> list[str]:
    lines = str(csv_text or "").lstrip("\ufeff").splitlines()
    lines = [line for line in lines if line.strip()]
    if len(lines) < 2:
        return []
    headers = [cell.strip().lower() for cell in _split_csv_line(lines[0])]
    col = headers.index("con_code") if "con_code" in headers else -1
    if col < 0:
        for index, name in enumerate(headers):
            if "con_code" in name or name in {"symbol", "ts_code"}:
                col = index
                break
    if col < 0:
        return []
    out: list[str] = []
    seen: set[str] = set()
    for line in lines[1:]:
        cells = _split_csv_line(line)
        raw = cells[col] if col < len(cells) else ""
        symbol = con_code_to_symbol6(raw)
        if not symbol or symbol in seen:
            continue
        seen.add(symbol)
        out.append(symbol)
    return out


def filter_stock_codes(text: str) -> dict:
    tokens = parse_pure_six_digit_codes(text)
    seen: set[str] = set()
    codes: list[str] = []
    dup_skipped = 0
    prefix_skipped = 0
    for code in tokens:
        if code in seen:
            dup_skipped += 1
            continue
        seen.add(code)
        if code[:3] in EXCLUDED_CODE_PREFIXES:
            prefix_skipped += 1
            continue
        codes.append(code)
    return {
        "codes": codes,
        "input_count": len(tokens),
        "dup_skipped": dup_skipped,
        "prefix_skipped": prefix_skipped,
        "output_count": len(codes),
    }


def build_vp_six_combo_symbols_file(codes: list[str]) -> str:
    header = "\n".join(
        [
            "# 由 fetch_dc_concept_ma5 → 股票代码清洗 自动生成",
            "# 供 fetch_vp_six_combo 作为自定义股票列表",
            "",
        ]
    )
    body = "\n".join(codes)
    if codes:
        body += "\n"
    return header + body
