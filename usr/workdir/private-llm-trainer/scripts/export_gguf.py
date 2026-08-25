#!/usr/bin/env python3
"""
Stage 7: EXPORT — Convert fine-tuned LoRA adapter to GGUF for Ollama.
Merges adapter into base model, converts to GGUF Q4_K_M quantization.

Usage:
    python scripts/export_gguf.py --client coachai
    python scripts/export_gguf.py --client coachai --quant Q5_K_M
"""

import argparse
import json
import sys
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def parse_args():
    p = argparse.ArgumentParser(description="Export model to GGUF")
    p.add_argument("--client", required=True, help="Client slug")
    p.add_argument("--quant", default="Q4_K_M",
                   choices=["Q4_K_M", "Q5_K_M", "Q8_0", "F16"],
                   help="Quantization level (default Q4_K_M)")
    p.add_argument("--dry-run", action="store_true", help="Show commands without running")
    return p.parse_args()

def load_training_config() -> dict:
    path = ROOT / "config" / "training_config.json"
    with open(path) as f:
        return json.load(f)

def load_model_config() -> dict:
    path = ROOT / "config" / "model_config.json"
    with open(path) as f:
        return json.load(f)

def load_training_metadata(client: str) -> dict:
    path = ROOT / "models" / client / "training_metadata.json"
    if not path.exists():
        print(f"[ERROR] Training metadata not found: {path}")
        print(f"  Run first: python scripts/train_model.py --client {client}")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)

def find_llama_cpp() -> Path | None:
    """Try to find llama.cpp installation."""
    search_paths = [
        Path.home() / "llama.cpp",
        Path.home() / "src" / "llama.cpp",
        Path("/opt/llama.cpp"),
        Path("/usr/local/bin"),
    ]
    for p in search_paths:
        convert = p / "convert_hf_to_gguf.py"
        if convert.exists():
            return p
    # Check if available in PATH
    try:
        result = subprocess.run(["which", "convert_hf_to_gguf.py"],
                               capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            return Path(result.stdout.strip()).parent
    except:
        pass
    return None

def main():
    args = parse_args()
    client = args.client

    print(f"\n{'='*60}")
    print(f"  📦 GGUF EXPORT — {client}")
    print(f"{'='*60}\n")

    # Load configs
    print("[1/5] Loading configs...")
    training_config = load_training_config()
    model_config = load_model_config()
    meta = load_training_metadata(client)

    base_model = meta.get("base_model", training_config["base_model"])
    adapter_path = ROOT / "models" / client / "lora_adapter"
    output_dir = ROOT / "models" / client / "gguf"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"  Base model: {base_model}")
    print(f"  Adapter: {adapter_path}")
    print(f"  Quantization: {args.quant}")
    print(f"  Output: {output_dir}")

    # Try Unsloth's built-in export first
    print("\n[2/5] Attempting Unsloth export...")
    try:
        from unsloth import FastLanguageModel
        from unsloth import save_pretrained_gguf
        import torch

        if torch.cuda.is_available():
            print("  CUDA available — loading adapter...")
            model, tokenizer = FastLanguageModel.from_pretrained(
                model_name=str(adapter_path),
                max_seq_length=2048,
                dtype=None,
                load_in_4bit=True,
            )

            print(f"  Saving GGUF {args.quant}...")
            save_pretrained_gguf(
                str(output_dir),
                tokenizer,
                quantization_method=args.quant.lower(),
            )
            print("  ✅ GGUF export complete via Unsloth")
        else:
            raise RuntimeError("CUDA not available")

    except Exception as e:
        print(f"  Unsloth export failed: {e}")
        print("  Falling back to manual GGUF conversion...")

        # Fallback: use llama.cpp convert script
        llama_cpp = find_llama_cpp()
        if not llama_cpp:
            print("\n[ERROR] llama.cpp not found.")
            print("  Install: git clone https://github.com/ggerganov/llama.cpp")
            print("           cd llama.cpp && make")
            print("  Or use Unsloth Studio's export feature.")
            sys.exit(1)

        convert_script = llama_cpp / "convert_hf_to_gguf.py"
        if not convert_script.exists():
            print(f"[ERROR] convert_hf_to_gguf.py not found at {llama_cpp}")
            sys.exit(1)

        print(f"\n[3/5] Running llama.cpp conversion...")
        # Step A: Merge LoRA into base (using PEFT)
        try:
            from peft import PeftModel
            from transformers import AutoModelForCausalLM, AutoTokenizer
            import torch

            print("  Merging LoRA into base model...")
            merged_path = output_dir / "merged"
            merged_path.mkdir(exist_ok=True)

            base = AutoModelForCausalLM.from_pretrained(
                base_model,
                torch_dtype=torch.float16,
                device_map="auto"
            )
            model = PeftModel.from_pretrained(base, str(adapter_path))
            model = model.merge_and_unload()
            model.save_pretrained(str(merged_path))
            tokenizer = AutoTokenizer.from_pretrained(base_model)
            tokenizer.save_pretrained(str(merged_path))
            print(f"  Merged model saved to: {merged_path}")

            # Step B: Convert to GGUF
            print(f"\n[4/5] Converting to GGUF {args.quant}...")
            out_file = output_dir / f"{client}-{args.quant.lower()}.gguf"
            cmd = [
                sys.executable, str(convert_script),
                str(merged_path),
                "--outfile", str(out_file),
                "--outtype", args.quant.lower().replace("_", ""),
            ]
            print(f"  Running: {' '.join(cmd)}")
            if not args.dry_run:
                subprocess.run(cmd, check=True)
            print(f"  GGUF saved: {out_file}")

        except Exception as e2:
            print(f"[ERROR] Manual conversion failed: {e2}")
            print("  Please use Unsloth Studio for GPU-accelerated export.")
            sys.exit(1)

    # Verify output
    print(f"\n[5/5] Verifying export...")
    gguf_files = list(output_dir.glob("*.gguf"))
    if gguf_files:
        for f in gguf_files:
            size_mb = f.stat().st_size / (1024 * 1024)
            print(f"  ✅ {f.name} ({size_mb:.0f} MB)")
    else:
        print("  ⚠️  No GGUF files found.")
        sys.exit(1)

    # Export metadata
    export_meta = {
        "client": client,
        "base_model": base_model,
        "quantization": args.quant,
        "adapter_source": str(adapter_path),
        "gguf_files": [str(f) for f in gguf_files],
        "model_config": model_config["deployment"]
    }
    meta_path = output_dir / "export_metadata.json"
    with open(meta_path, "w") as f:
        json.dump(export_meta, f, indent=2)

    print(f"\n{'='*60}")
    print(f"  ✅ EXPORT COMPLETE")
    print(f"  Output: {output_dir}")
    print(f"  Files: {len(gguf_files)}")
    print(f"  Metadata: {meta_path}")
    print(f"{'='*60}")

if __name__ == "__main__":
    main()
