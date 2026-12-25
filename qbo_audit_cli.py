#!/usr/bin/env python3
"""
qbo_audit_cli.py — Open-Source Offline .QBO Validator & Bank Statement Tie-Out CLI
Part of MetricSheet Studio (MIT License).
Zero external network calls. Exact Decimal cent arithmetic.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import List, Optional, Tuple

TWO_PLACES = Decimal("0.01")
BAL_OPEN_RE = re.compile(r"(?:beginning|opening|previous)\s+balance[:\s]*(\(?-?\$?[\d,]+\.\d{2}-?\)?)", re.I)
BAL_CLOSE_RE = re.compile(r"(?:ending|closing|new)\s+balance[:\s]*(\(?-?\$?[\d,]+\.\d{2}-?\)?)", re.I)


def parse_amount(raw: str) -> Optional[Decimal]:
    s = str(raw or "").strip()
    if not s:
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg, s = True, s[1:-1].strip()
    if s.endswith("-"):
        neg, s = True, s[:-1].strip()
    s = s.replace("$", "").replace(",", "").replace(" ", "")
    try:
        v = Decimal(s)
    except InvalidOperation:
        return None
    if neg and v > 0:
        v = -v
    return v.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def parse_dt(raw: str) -> Optional[date]:
    s = str(raw or "").strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def sanitize_qbo(text: str, max_len: int) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]+", " ", str(text or "")).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    esc = cleaned.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if len(esc) <= max_len:
        return esc
    cut = esc[:max_len]
    amp = cut.rfind("&")
    if amp != -1 and ";" not in cut[amp:]:
        cut = cut[:amp]
    return cut.rstrip()


def make_fitid(dt: date, amt: Decimal, desc: str, seq: int) -> str:
    cents = int((amt * 100).to_integral_value(rounding=ROUND_HALF_UP))
    norm = re.sub(r"[^a-z0-9]+", " ", desc.lower()).strip()
    digest = hashlib.sha256(f"{dt.isoformat()}|{cents}|{norm}|{seq}".encode("utf-8")).hexdigest()[:16].upper()
    return f"{dt.strftime('%Y%m%d')}{digest}"


def cmd_validate(qbo_path: Path) -> int:
    raw = qbo_path.read_text(encoding="ascii", errors="strict")
    errors: List[str] = []
    for req in ("OFXHEADER:100", "DATA:OFXSGML", "VERSION:102", "<INTU.BID>", "<OFX>", "</OFX>"):
        if req not in raw:
            errors.append(f"Missing required token: {req}")

    blocks = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", raw, re.S)
    fitids = set()
    net = Decimal("0.00")
    bad_amp = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;)")

    for i, blk in enumerate(blocks):
        m_dt = re.search(r"<DTPOSTED>(\d{8,14})", blk)
        m_amt = re.search(r"<TRNAMT>(-?\d+\.\d{2})", blk)
        m_fit = re.search(r"<FITID>([^\r\n<]+)", blk)
        m_name = re.search(r"<NAME>([^\r\n<]+)", blk)
        if not (m_dt and m_amt and m_fit and m_name):
            errors.append(f"STMTTRN #{i}: missing DTPOSTED/TRNAMT/FITID/NAME")
            continue
        fitid = m_fit.group(1).strip()
        if fitid in fitids:
            errors.append(f"Duplicate FITID detected: {fitid}")
        fitids.add(fitid)
        name = m_name.group(1).strip()
        if len(name) > 32:
            errors.append(f"STMTTRN #{i}: NAME exceeds 32 chars ({len(name)})")
        if bad_amp.search(name):
            errors.append(f"STMTTRN #{i}: unescaped '&' in NAME: {name}")
        net += Decimal(m_amt.group(1))

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):")
        for e in errors[:20]:
            print(f"  - {e}")
        return 1
    print(f"PASS: {qbo_path.name} | Transactions: {len(blocks)} | Unique FITIDs: {len(fitids)} | Exact Net: ${net:,.2f}")
    return 0


def cmd_audit(csv_path: Path, export_qbo_path: Optional[Path], acct_id: str) -> int:
    lines = csv_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    opening: Optional[Decimal] = None
    closing: Optional[Decimal] = None
    hdr_idx = 0
    for idx, line in enumerate(lines[:12]):
        m1 = BAL_OPEN_RE.search(line)
        if m1 and opening is None:
            opening = parse_amount(m1.group(1))
        m2 = BAL_CLOSE_RE.search(line)
        if m2 and closing is None:
            closing = parse_amount(m2.group(1))
        if "date" in line.lower() and any(k in line.lower() for k in ("desc", "memo", "payee")):
            hdr_idx = idx
            break

    reader = csv.reader(lines[hdr_idx:])
    hdrs = [h.strip().lower() for h in next(reader, [])]
    d_i = next((i for i, h in enumerate(hdrs) if "date" in h), 0)
    desc_i = next((i for i, h in enumerate(hdrs) if any(k in h for k in ("desc", "memo", "payee", "merchant"))), 1)
    amt_i = next((i for i, h in enumerate(hdrs) if any(k in h for k in ("amount", "total", "net"))), -1)

    txs: List[Tuple[date, str, Decimal]] = []
    for cols in reader:
        if len(cols) <= max(d_i, desc_i):
            continue
        dt = parse_dt(cols[d_i])
        desc = cols[desc_i].strip()
        amt = parse_amount(cols[amt_i] if amt_i >= 0 else cols[-1])
        if dt and desc and amt and amt != Decimal("0.00"):
            txs.append((dt, desc, amt))

    credits = sum((a for _, _, a in txs if a > 0), Decimal("0.00"))
    debits = sum((abs(a) for _, _, a in txs if a < 0), Decimal("0.00"))
    net = (credits - debits).quantize(TWO_PLACES)

    print(f"File       : {csv_path.name}")
    print(f"Rows Parsed: {len(txs)} | Credits: ${credits:,.2f} | Debits: ${debits:,.2f} | Net: ${net:,.2f}")
    if opening is not None and closing is not None:
        calc = (opening + net).quantize(TWO_PLACES)
        diff = (calc - closing).quantize(TWO_PLACES)
        status = "RECONCILED ($0.00 diff)" if diff == Decimal("0.00") else f"TIE_OUT_FAILED (${diff:+.2f})"
        print(f"Tie-Out    : Opening ${opening:,.2f} + Net ${net:,.2f} = ${calc:,.2f} vs Ending ${closing:,.2f} -> {status}")
    else:
        print("Tie-Out    : Opening/Ending balance comments not found in CSV header.")

    if export_qbo_path and txs:
        preview = txs[:25]
        now = datetime.now().strftime("%Y%m%d%H%M%S")
        dt_start = min(t[0] for t in preview).strftime("%Y%m%d") + "000000"
        dt_end = max(t[0] for t in preview).strftime("%Y%m%d") + "235959"
        ledger = closing if closing is not None else net
        seq_map = {}
        blocks = []
        for dt, desc, amt in preview:
            k = (dt, amt, desc.lower())
            seq_map[k] = seq_map.get(k, 0) + 1
            fitid = make_fitid(dt, amt, desc, seq_map[k])
            trntype = "CREDIT" if amt >= 0 else "DEBIT"
            blocks.append(
                f"<STMTTRN>\n<TRNTYPE>{trntype}\n<DTPOSTED>{dt.strftime('%Y%m%d')}120000\n"
                f"<TRNAMT>{amt:.2f}\n<FITID>{fitid}\n<NAME>{sanitize_qbo(desc, 32)}\n"
                f"<MEMO>{sanitize_qbo(desc, 255)}\n</STMTTRN>"
            )
        qbo_txt = (
            "OFXHEADER:100\nDATA:OFXSGML\nVERSION:102\nSECURITY:NONE\nENCODING:USASCII\n"
            "CHARSET:1252\nCOMPRESSION:NONE\nOLDFILEUID:NONE\nNEWFILEUID:NONE\n\n"
            f"<OFX>\n<SIGNONMSGSRSV1>\n<SONRS>\n<STATUS>\n<CODE>0\n<SEVERITY>INFO\n</STATUS>\n"
            f"<DTSERVER>{now}\n<LANGUAGE>ENG\n<FI>\n<ORG>JPMorgan Chase\n<FID>2430\n</FI>\n"
            f"<INTU.BID>2430\n</SONRS>\n</SIGNONMSGSRSV1>\n<BANKMSGSRSV1>\n<STMTTRNRS>\n"
            f"<TRNUID>1001\n<STATUS>\n<CODE>0\n<SEVERITY>INFO\n</STATUS>\n<STMTRS>\n<CURDEF>USD\n"
            f"<BANKACCTFROM>\n<BANKID>021000021\n<ACCTID>{acct_id}\n<ACCTTYPE>CHECKING\n</BANKACCTFROM>\n"
            f"<BANKTRANLIST>\n<DTSTART>{dt_start}\n<DTEND>{dt_end}\n" + "\n".join(blocks) + "\n"
            f"</BANKTRANLIST>\n<LEDGERBAL>\n<BALAMT>{ledger:.2f}\n<DTASOF>{dt_end}\n</LEDGERBAL>\n"
            "</STMTRS>\n</STMTTRNRS>\n</BANKMSGSRSV1>\n</OFX>\n"
        )
        export_qbo_path.write_text(qbo_txt, encoding="ascii", errors="replace")
        print(f"Exported   : {export_qbo_path} ({len(preview)} tx preview; full unlimited batch available in AutoBook Pro)")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Offline .QBO Validator & Bank Statement Tie-Out CLI (MIT)")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_val = sub.add_parser("validate", help="Validate an existing .QBO file against Intuit OFX 1.02 rules")
    p_val.add_argument("qbo_file", type=Path)

    p_aud = sub.add_parser("audit", help="Audit a bank CSV statement tie-out and optionally export a .QBO preview")
    p_aud.add_argument("csv_file", type=Path)
    p_aud.add_argument("--export-qbo", type=Path, default=None)
    p_aud.add_argument("--acct-id", default="4821")

    args = p.parse_args()
    if args.cmd == "validate":
        return cmd_validate(args.qbo_file)
    return cmd_audit(args.csv_file, args.export_qbo, args.acct_id)


if __name__ == "__main__":
    sys.exit(main())
