#!/usr/bin/env python3
"""
Stage 4: PREPARE — Split validated dataset into train/eval and format for Unsloth.

Usage:
    python scripts/prepare_training.py --client coachai
"""

import argparse
import json
import random
import sys
from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_CHAT_TEMPLATE = "chatml"  # Qwen's native template

def parse_args():
    p = argparse.ArgumentParser(description="Prepare train/eval splits")
    p.add_argument("--client", required=True, help="Client slug")
    p.add_argument("--split", type=float, default=0.9, help="Train fraction (default 0.9)")
    p.add_argument("--seed", type=int, default=42, help="Random seed")
    p.add_argument("--input", help="Override input file path")
    return p.parse_args()

def load_records(client: str, override_path: str | None = None) -> list[dict]:
    input_path = override_path or str(ROOT / "datasets" / "generated" / f"{client}_training_validated.jsonl")
    path = Path(input_path)
    if not path.exists():
        print(f"[ERROR] Validated dataset not found: {path}")
        sys.exit(1)
    records = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records

def format_alpaca(record: dict) -> str:
    """Format a record as Alpaca-style prompt."""
    instr = record.get("instruction", "")
    inp = record.get("input", "")
    out = record.get("output", "")

    if inp:
        prompt = f"Below is an instruction that describes a task, paired with an input that provides further context. Write a response that appropriately completes the request.\n\n### Instruction:\n{instr}\n\n### Input:\n{inp}\n\n### Response:\n{out}"
    else:
        prompt = f"Below is an instruction that describes a task. Write a response that appropriately completes the request.\n\n### Instruction:\n{instr}\n\n### Response:\n{out}"
    return prompt

def format_chatml(record: dict) -> str:
    """Format as ChatML (Qwen default)."""
    instr = record.get("instruction", "")
    inp = record.get("input", "")
    out = record.get("output", "")

    user_content = instr
    if inp:
        user_content = f"{instr}\n\nContext: {inp}"

    return f"<|im_start|>user\n{user_content}<|im_end|>\n<|im_start|>assistant\n{out}<|im_end|>"

def format_sharegpt(record: dict) -> dict:
    """Format as ShareGPT conversation."""
    instr = record.get("instruction", "")
    inp = record.get("input", "")
    out = record.get("output", "")

    user_content = instr
    if inp:
        user_content = f"{instr}\n\nContext: {inp}"

    return {
        "conversations": [
            {"from": "human", "value": user_content},
            {"from": "gpt", "value": out}
        ]
    }

FORMATTERS = {
    "alpaca": format_alpaca,
    "chatml": format_chatml,
    "sharegpt": format_sharegpt,
}

def load_brand_config(client: str) -> dict | None:
    path = ROOT / "brands" / f"{client}.brand.toml"
    if path.exists():
        with open(path, "rb") as f:
            return tomllib.load(f)
    return None

def main():
    args = parse_args()
    client = args.client

    print(f"\n{'='*60}")
    print(f"  🎯 TRAIN/EVAL SPLIT — {client}")
    print(f"{'='*60}\n")

    # Load records
    records = load_records(client, args.input)
    print(f"[LOADED] {len(records)} validated records")

    if len(records) < 50:
        print(f"[WARN] Only {len(records)} records — training may be ineffective.")
        print("  Minimum recommended is 500 records.")

    # Shuffle
    random.seed(args.seed)
    shuffled = records.copy()
    random.shuffle(shuffled)

    # Split
    split_idx = int(len(shuffled) * args.split)
    train = shuffled[:split_idx]
    eval_ = shuffled[split_idx:]

    print(f"\n[S2/4] Split: {len(train)} train / {len(eval_)} eval ({args.split:.0%}/{1-args.split:.0%})")

    # Determine format
    brand = load_brand_config(client)
    template_name = brand.get("brand", {}).get("training", {}).get("chat_template", "chatml") if brand else "chatml"
    formatter = FORMATTERS.get(template_name, format_chatml)
    print(f"[S3/4] Using chat template: {template_name}")

    # Format train
    output_dir = ROOT / "datasets" / "generated"
    train_path = output_dir / f"{client}_train.jsonl"
    eval_path = output_dir / f"{client}_eval.jsonl"

    with open(train_path, "w") as f:
        for r in train:
            if template_name == "sharegpt":
                f.write(json.dumps(formatter(r)) + "\n")
            else:
                f.write(json.dumps({"text": formatter(r)}) + "\n")

    with open(eval_path, "w") as f:
        for r in eval_:
            if template_name == "sharegpt":
                f.write(json.dumps(formatter(r)) + "\n")
            else:
                f.write(json.dumps({"text": formatter(r)}) + "\n")

    print(f"[S4/4] Wrote formatted splits:")
    print(f"  Train: {train_path} ({len(train)} records)")
    print(f"  Eval:  {eval_path} ({len(eval_)} records)")

    # Summary
    print(f"\n{'='*60}")
    print(f"  ✅ PREPARE COMPLETE")
    print(f"  Train: {len(train)} | Eval: {len(eval_)} | Template: {template_name}")
    print(f"{'='*60}")

    # Save config for next stage
    train_cfg = {
        "client": client,
        "train_records": len(train),
        "eval_records": len(eval_),
        "chat_template": template_name,
        "train_file": str(train_path),
        "eval_file": str(eval_path),
        "seed": args.seed
    }
    cfg_path = output_dir / f"{client}_train_config.json"
    with open(cfg_path, "w") as f:
        json.dump(train_cfg, f, indent=2)
    print(f"  Config saved: {cfg_path}")

if __name__ == "__main__":
    main()
