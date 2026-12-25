# qbo-statement-audit (Offline `.QBO` Validator & Bank Statement Tie-Out CLI)

100% offline Python CLI & open-source validator for US bookkeepers, solo CPAs, and accounting automation engineers. Verify QuickBooks Web Connect (`.QBO` / OFX 1.02 SGML) files before import, audit bank CSV/PDF opening & closing balances to `$0.00`, and preview `.QBO` exports locally without uploading client PII to the cloud.

![License: MIT](https://img.shields.io/badge/License-MIT-0f6e4a.svg)
![100% Offline](https://img.shields.io/badge/Privacy-100%25%20Offline-14261e.svg)

---

## Why This Exists

- **QuickBooks Online cannot natively import raw PDF bank statements.**
- Cloud converters like DocuClipper (`$111/mo` / `$1,332/yr`) and legacy tools like MoneyThumb (`$549–$699`) either require uploading sensitive client bank statements to third-party servers or charge steep annual fees.
- Senior bookkeepers never trust blind OCR — every statement must tie out (`Beginning Balance + Credits - Debits == Ending Balance`) to `$0.00` before touching a client's QuickBooks ledger.

---

## What This Open-Source Tool Does

1. **Validate Any `.QBO` File (`validate`)**: Checks `OFXHEADER:100`, `INTU.BID`, XML entity safety (`& < >`), `NAME <= 32` / `MEMO <= 255` limits, `FITID` uniqueness (preventing duplicate QBO imports), and exact cent-level net transaction totals.
2. **Audit Statement Tie-Out (`audit`)**: Reads a digital bank CSV or text PDF, computes exact `Decimal` credits/debits, and flags even a **`$0.01` balance discrepancy** before import.
3. **Preview `.QBO` Export**: Exports a QuickBooks-ready `.QBO` preview (first 25 rows in the open CLI) using deterministic SHA-256 `FITID` keys.

---

## Quick Start

```bash
pip install pypdf
python qbo_audit_cli.py audit samples/sample_chase_2026_01.csv --export-qbo preview.qbo
python qbo_audit_cli.py validate preview.qbo
```

---

## Need Unlimited Multi-Year Batch PDFs (12–36 Months) + Windows Desktop GUI + 4-Tab CPA Audit Excel?

- **Free Browser CSV → `.QBO` Converter (Zero Install, 100% Client-Side):**
  Test your Chase, BofA, Wells Fargo, or Amex CSV directly in your browser tab — nothing leaves your computer.
  👉 https://wealthpersonlab-dot.github.io/rental-deal-calculator/bank-csv-to-qbo.html

- **MetricSheet AutoBook Pro (Offline Desktop App — `$0` Beta Trial / `$79` Founding One-Time License):**
  Drop an entire 12–36 month client folder of digital PDFs and CSVs, automatically catch missing months, duplicate files, and `$0.01` variances (stress-tested on **36 months / 5,220 transactions in 0.39 seconds**), and export unlimited `.QBO` + QBO 3-column CSV + formula-verified 4-tab CPA Audit `.xlsx`.
  👉 https://wealthlab765.gumroad.com/l/autobook-pro-qbo-bookkeeper

- **More Free Open-Source Finance Tools by MetricSheet Studio:**
  - [Free n8n Finance & Bookkeeping Workflows (MIT)](https://github.com/wealthpersonlab-dot/n8n-finance-workflows)
  - [Free Bank CSV → IRS Schedule E & C Preview](https://wealthpersonlab-dot.github.io/rental-deal-calculator/bank-csv-to-schedule-e.html)
  - [2026 US Freelance 1099 & Quarterly Tax Estimator](https://wealthpersonlab-dot.github.io/rental-deal-calculator/freelance-1099-tax-estimator.html)

---

## Disclaimer & License

Bookkeeping utility only; verify imports against official bank statements. Not affiliated with Intuit Inc.
Released under the [MIT License](./LICENSE) &copy; 2026 MetricSheet Studio.
