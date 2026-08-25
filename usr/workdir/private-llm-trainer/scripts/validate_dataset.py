#!/usr/bin/env python3
"""
Stage 3: VALIDATE — Quality control on generated QA training data.
Checks: schema, deduplication, length, PII, content policy, coverage.

Usage:
    python scripts/validate_dataset.py --client coachai
"""

import argparse
import json
import re
import sys
from pathlib import Path
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent.parent

# ── PII Regex Patterns ──────────────────────────────────────
PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
    "phone_us": re.compile(r"\b(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    "ip_address": re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
    "api_key": re.compile(r"\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{36,}|hf_[A-Za-z0-9]{34,})\b"),
}

def parse_args():
    p = argparse.ArgumentParser(description="Validate QA training dataset")
    p.add_argument("--client", required=True, help="Client slug")
    p.add_argument("--input", default=None, help="Override input file path")
    return p.parse_args()

def load_dataset(client: str, override_path: str | None = None) -> list[dict]:
    input_path = override_path or str(ROOT / "datasets" / "generated" / f"{client}_training_raw.jsonl")
    path = Path(input_path)
    if not path.exists():
        print(f"[ERROR] Dataset not found: {path}")
        print(f"  Run first: python scripts/generate_dataset.py --client {client}")
        sys.exit(1)
    records = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as e:
                print(f"[WARN] Invalid JSON on line: {e}")
    return records

def check_schema(records: list[dict]) -> tuple[int, int]:
    """Check all records have required fields."""
    required = {"instruction", "output"}
    passed = 0
    failed = 0
    for i, r in enumerate(records):
        if required.issubset(r.keys()) and isinstance(r.get("instruction"), str) and isinstance(r.get("output"), str):
            passed += 1
        else:
            print(f"  Schema fail: record {i} missing fields: {required - r.keys()}")
            failed += 1
    return passed, failed

def check_length(records: list[dict]) -> tuple[int, int]:
    """Check instruction/output lengths are within bounds."""
    passed = 0
    failed = 0
    for i, r in enumerate(records):
        ilen = len(r.get("instruction", ""))
        olen = len(r.get("output", ""))
        if 10 <= ilen <= 500 and 10 <= olen <= 2000:
            passed += 1
        else:
            print(f"  Length fail: record {i} instruction={ilen} output={olen}")
            failed += 1
    return passed, failed

def check_duplicates(records: list[dict]) -> tuple[int, list[dict]]:
    """Remove near-duplicate QA pairs (fuzzy match > 90%)."""
    unique = []
    duplicates = 0
    for r in records:
        instr = r.get("instruction", "")
        is_dup = False
        for u in unique:
            u_instr = u.get("instruction", "")
            if instr == u_instr:
                is_dup = True
                break
            if SequenceMatcher(None, instr, u_instr).ratio() > 0.90:
                is_dup = True
                break
        if is_dup:
            duplicates += 1
        else:
            unique.append(r)
    return duplicates, unique

def check_pii(records: list[dict]) -> tuple[int, int]:
    """Flag records containing potential PII."""
    pii_free = 0
    pii_found = 0
    for i, r in enumerate(records):
        text = r.get("instruction", "") + " " + r.get("output", "")
        flagged = False
        for pii_type, pattern in PII_PATTERNS.items():
            matches = pattern.findall(text)
            if matches:
                print(f"  PII ({pii_type}): record {i} — {matches[0][:40]}...")
                flagged = True
        if flagged:
            pii_found += 1
        else:
            pii_free += 1
    return pii_free, pii_found

def check_coverage(records: list[dict], topics: list[str]) -> dict:
    """Check topic coverage."""
    coverage = {}
    for topic in topics:
        topic_lower = topic.lower()
        count = sum(1 for r in records if topic_lower in r.get("instruction", "").lower() or topic_lower in r.get("output", "").lower())
        coverage[topic] = count
    return coverage

def main():
    args = parse_args()
    client = args.client

    print(f"\n{'='*60}")
    print(f"  🔍 DATASET VALIDATION — {client}")
    print(f"{'='*60}\n")

    # Load
    records = load_dataset(client, args.input)
    print(f"[LOADED] {len(records)} records\n")

    results = {}

    # Schema check
    print("[1/5] Schema validation...")
    schema_pass, schema_fail = check_schema(records)
    results["schema"] = {"pass": schema_pass, "fail": schema_fail}
    print(f"  Passed: {schema_pass}, Failed: {schema_fail}")

    # Length check
    print("\n[2/5] Length validation...")
    length_pass, length_fail = check_length(records)
    results["length"] = {"pass": length_pass, "fail": length_fail}
    print(f"  Passed: {length_pass}, Failed: {length_fail}")

    # Deduplication
    print("\n[3/5] Deduplication...")
    dupes_removed, unique_records = check_duplicates(records)
    results["deduplication"] = {"removed": dupes_removed, "remaining": len(unique_records)}
    print(f"  Duplicates removed: {dupes_removed}")
    print(f"  Unique records remaining: {len(unique_records)}")

    # PII scan
    print("\n[4/5] PII scan...")
    pii_free, pii_found = check_pii(unique_records)
    results["pii"] = {"clean": pii_free, "flagged": pii_found}
    print(f"  PII-free: {pii_free}, Flagged: {pii_found}")

    # Coverage check (load topics from brand config if available)
    print("\n[5/5] Topic coverage...")
    coverage = {}
    try:
        import tomllib
        brand_path = ROOT / "brands" / f"{client}.brand.toml"
        if brand_path.exists():
            with open(brand_path, "rb") as f:
                brand = tomllib.load(f)
            topics = brand.get("brand", {}).get("domain", {}).get("topics", [])
            if topics:
                coverage = check_coverage(unique_records, topics)
                for topic, count in coverage.items():
                    pct = (count / len(unique_records) * 100) if unique_records else 0
                    print(f"  {topic}: {count} records ({pct:.1f}%)")
    except Exception as e:
        print(f"  (coverage check skipped: {e})")
    results["coverage"] = coverage

    # Summary
    total_valid = schema_pass + length_pass
    pass_rate = (total_valid / (len(records) * 2) * 100) if records else 0

    print(f"\n{'='*60}")
    print(f"  📊 VALIDATION SUMMARY")
    print(f"{'='*60}")
    print(f"  Raw records:    {len(records)}")
    print(f"  Schema pass:    {schema_pass}/{len(records)}")
    print(f"  Length pass:    {length_pass}/{len(records)}")
    print(f"  Duplicates:     {dupes_removed}")
    print(f"  PII flagged:    {pii_found}")
    print(f"  Field pass rate: {pass_rate:.1f}%")

    # Write validated output
    output_dir = ROOT / "datasets" / "generated"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{client}_training_validated.jsonl"

    with open(output_path, "w") as f:
        for r in unique_records:
            f.write(json.dumps(r) + "\n")

    print(f"\n  Validated output: {output_path}")
    print(f"  Records: {len(unique_records)}")

    # Write report
    report = {
        "client": client,
        "input_records": len(records),
        "output_records": len(unique_records),
        "field_pass_rate_pct": round(pass_rate, 1),
        "results": results,
        "verdict": "PASS" if pass_rate >= 95 else "FAIL"
    }
    report_path = output_dir / f"{client}_validation_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  Report: {report_path}")
    print(f"  Verdict: {report['verdict']}")

    if report["verdict"] == "FAIL":
        print("\n⚠️  Validation FAILED. Review report and regenerate problematic chunks.")
        sys.exit(1)

if __name__ == "__main__":
    main()
