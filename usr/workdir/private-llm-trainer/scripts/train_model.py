#!/usr/bin/env python3
"""
Stage 5: TRAIN — QLoRA fine-tuning via Unsloth.
Loads a base model from Hugging Face, applies LoRA adapters, and trains
on the prepared dataset. Saves LoRA adapter weights.

Usage:
    python scripts/train_model.py --client coachai
    python scripts/train_model.py --client coachai --resume-from models/coachai/lora_adapter/
    python scripts/train_model.py --client coachai --dry-run  # validate without GPU
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def parse_args():
    p = argparse.ArgumentParser(description="QLoRA fine-tuning via Unsloth")
    p.add_argument("--client", required=True, help="Client slug")
    p.add_argument("--resume-from", help="Path to previous LoRA adapter for continued training")
    p.add_argument("--dry-run", action="store_true", help="Validate config without GPU")
    return p.parse_args()

def load_training_config() -> dict:
    path = ROOT / "config" / "training_config.json"
    with open(path) as f:
        return json.load(f)

def load_model_config() -> dict:
    path = ROOT / "config" / "model_config.json"
    with open(path) as f:
        return json.load(f)

def load_train_config(client: str) -> dict:
    path = ROOT / "datasets" / "generated" / f"{client}_train_config.json"
    if not path.exists():
        print(f"[ERROR] Train config not found: {path}")
        print(f"  Run first: python scripts/prepare_training.py --client {client}")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)

def main():
    args = parse_args()
    client = args.client

    print(f"\n{'='*60}")
    print(f"  🔥 QLoRA FINE-TUNING — {client}")
    print(f"{'='*60}\n")

    # Load configs
    print("[1/6] Loading configs...")
    train_cfg = load_train_config(client)
    training_config = load_training_config()
    model_config = load_model_config()

    print(f"  Base model: {training_config['base_model']}")
    print(f"  Fallback:  {training_config['base_model_fallback']}")
    print(f"  Train records: {train_cfg['train_records']}")
    print(f"  Eval records:  {train_cfg['eval_records']}")
    print(f"  Chat template: {train_cfg['chat_template']}")

    if args.dry_run:
        print("\n  [DRY RUN] Validating setup without GPU...\n")
        _dry_run_validate(client, train_cfg, training_config, model_config)
        return

    # Import Unsloth (may fail if not installed)
    print("\n[2/6] Loading Unsloth...")
    try:
        import torch
        from unsloth import FastLanguageModel
        from unsloth import is_bfloat16_supported
        print(f"  PyTorch: {torch.__version__}")
        print(f"  CUDA available: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            print(f"  GPU: {torch.cuda.get_device_name(0)}")
            print(f"  VRAM: {torch.cuda.get_device_properties(0).total_mem / 1e9:.1f} GB")
    except ImportError:
        print("\n[ERROR] Unsloth not installed.")
        print("  Install: pip install 'unsloth[cu121-torch240] @ git+https://github.com/unslothai/unsloth.git'")
        print("  Or use --dry-run to validate config first.")
        sys.exit(1)

    # Determine which base model to use
    vram = torch.cuda.get_device_properties(0).total_mem / 1e9 if torch.cuda.is_available() else 0
    base_model = training_config["base_model"]
    if vram < training_config["hardware"]["vram_required_27b"] and vram >= training_config["hardware"]["vram_required_9b"]:
        base_model = training_config["base_model_fallback"]
        print(f"\n[INFO] VRAM {vram:.1f}GB < {training_config['hardware']['vram_required_27b']}GB required for 27B")
        print(f"  Switching to fallback: {base_model}")
    elif vram < training_config["hardware"]["vram_required_9b"]:
        print(f"\n[ERROR] VRAM {vram:.1f}GB is below minimum {training_config['hardware']['vram_required_9b']}GB")
        sys.exit(1)

    lora_cfg = training_config["lora"]
    train_args = training_config["training"]

    # Load model
    print(f"\n[3/6] Loading model: {base_model}...")
    print("  This may take 10-30 minutes on first load (downloading ~51GB).")

    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=base_model,
        max_seq_length=train_args["max_seq_length"],
        dtype=None,  # auto-detect best dtype
        load_in_4bit=True,
    )

    # Apply LoRA
    print(f"\n[4/6] Applying LoRA adapters (r={lora_cfg['r']}, alpha={lora_cfg['alpha']})...")
    model = FastLanguageModel.get_peft_model(
        model,
        r=lora_cfg["r"],
        target_modules=lora_cfg["target_modules"],
        lora_alpha=lora_cfg["alpha"],
        lora_dropout=lora_cfg["dropout"],
        bias="none",
        use_gradient_checkpointing="unsloth",
        random_state=train_args["seed"],
    )

    # Load datasets
    print(f"\n[5/6] Loading datasets...")
    from datasets import load_dataset

    train_file = train_cfg["train_file"]
    eval_file = train_cfg["eval_file"]

    dataset = load_dataset("json", data_files={"train": train_file, "eval": eval_file})
    print(f"  Train: {len(dataset['train'])} records")
    print(f"  Eval:  {len(dataset['eval'])} records")

    # Format prompt
    def formatting_func(examples):
        return {"text": examples["text"]}

    # Training arguments
    from transformers import TrainingArguments
    from trl import SFTTrainer

    training_args = TrainingArguments(
        output_dir=str(ROOT / "models" / client),
        per_device_train_batch_size=train_args["batch_size"],
        gradient_accumulation_steps=train_args["gradient_accumulation_steps"],
        num_train_epochs=train_args["epochs"],
        learning_rate=train_args["learning_rate"],
        fp16=not is_bfloat16_supported(),
        bf16=is_bfloat16_supported(),
        logging_steps=train_args["logging_steps"],
        save_steps=train_args["save_steps"],
        warmup_steps=train_args["warmup_steps"],
        optim=train_args["optim"],
        weight_decay=train_args["weight_decay"],
        lr_scheduler_type=train_args["lr_scheduler"],
        seed=train_args["seed"],
        report_to="none",
    )

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset["train"],
        eval_dataset=dataset["eval"],
        formatting_func=formatting_func,
        args=training_args,
        max_seq_length=train_args["max_seq_length"],
    )

    # Train
    print(f"\n[6/6] Starting training...")
    print(f"  Epochs: {train_args['epochs']}")
    print(f"  Batch size: {train_args['batch_size']} x {train_args['gradient_accumulation_steps']} = {train_args['batch_size'] * train_args['gradient_accumulation_steps']} effective")
    print(f"  Learning rate: {train_args['learning_rate']}")
    print(f"  Steps: ~{len(dataset['train']) * train_args['epochs'] // (train_args['batch_size'] * train_args['gradient_accumulation_steps'])}")

    trainer.train()

    # Save LoRA adapter
    adapter_path = ROOT / "models" / client / "lora_adapter"
    adapter_path.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(str(adapter_path))
    tokenizer.save_pretrained(str(adapter_path))
    print(f"\n✅ Training complete!")
    print(f"  LoRA adapter saved: {adapter_path}")

    # Save training metadata
    meta = {
        "client": client,
        "base_model": base_model,
        "lora_r": lora_cfg["r"],
        "epochs": train_args["epochs"],
        "train_records": len(dataset["train"]),
        "eval_records": len(dataset["eval"]),
        "adapter_path": str(adapter_path),
    }
    meta_path = ROOT / "models" / client / "training_metadata.json"
    with open(meta_path, "w") as f:
        json.dump(meta, f, indent=2)
    print(f"  Metadata: {meta_path}")

def _dry_run_validate(client: str, train_cfg: dict, training_config: dict, model_config: dict):
    """Validate configuration without GPU."""
    issues = []

    # Check files exist
    train_file = Path(train_cfg.get("train_file", ""))
    eval_file = Path(train_cfg.get("eval_file", ""))

    if not train_file.exists():
        issues.append(f"Train file not found: {train_file}")
    if not eval_file.exists():
        issues.append(f"Eval file not found: {eval_file}")

    # Check record counts
    if train_cfg.get("train_records", 0) < 100:
        issues.append(f"Low train count: {train_cfg['train_records']} (<100 recommended min)")

    # Check VRAM estimate
    print(f"  VRAM min required: {training_config['hardware']['vram_required_9b']}GB (9B) / {training_config['hardware']['vram_required_27b']}GB (27B)")
    print(f"  RAM min required: {training_config['hardware']['ram_min']}GB")
    print(f"  Disk min required: {training_config['hardware']['disk_min']}GB")

    # Check Unsloth availability
    try:
        import unsloth
        print(f"  Unsloth: available")
    except ImportError:
        issues.append("Unsloth not installed — install before real training")

    # Check CUDA
    try:
        import torch
        if not torch.cuda.is_available():
            issues.append("CUDA not available — training requires NVIDIA GPU")
        else:
            print(f"  CUDA: available ({torch.cuda.get_device_name(0)})")
    except ImportError:
        issues.append("PyTorch not installed — install before real training")

    print(f"\n  {'='*50}")
    if issues:
        print(f"  ❌ {len(issues)} issue(s) found:")
        for i in issues:
            print(f"     - {i}")
    else:
        print(f"  ✅ All checks passed — ready for real training!")
    print(f"  {'='*50}")

if __name__ == "__main__":
    main()
