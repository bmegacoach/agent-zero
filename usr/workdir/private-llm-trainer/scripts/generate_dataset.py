#!/usr/bin/env python3
"""
Stage 2: GENERATE — Distill source documents into QA training pairs.
Uses a teacher model (OpenRouter) to generate instruction-output pairs.

Usage:
    python scripts/generate_dataset.py --client coachai --records 5000
    python scripts/generate_dataset.py --client coachai --records 1000 --append
"""

import argparse
import json
import os
import sys
import time
import tomllib
from pathlib import Path

# ── Configuration ──────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# ── Argument Parser ────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Generate QA training dataset")
    p.add_argument("--client", required=True, help="Client slug (matches brand config)")
    p.add_argument("--records", type=int, default=5000, help="Target QA pair count")
    p.add_argument("--append", action="store_true", help="Append to existing dataset")
    p.add_argument("--dry-run", action="store_true", help="Validate setup without API calls")
    p.add_argument("--batch-delay", type=float, default=1.0, help="Seconds between API calls")
    return p.parse_args()

# ── Load Brand Config ──────────────────────────────────────────
def load_brand_config(client: str) -> dict:
    config_path = ROOT / "brands" / f"{client}.brand.toml"
    if not config_path.exists():
        print(f"[ERROR] Brand config not found: {config_path}")
        print(f"  Create from template: cp brands/template.brand.toml brands/{client}.brand.toml")
        sys.exit(1)
    with open(config_path, "rb") as f:
        return tomllib.load(f)

# ── Load Distillation Config ────────────────────────────────────
def load_distillation_config() -> dict:
    config_path = ROOT / "config" / "distillation_config.json"
    with open(config_path) as f:
        return json.load(f)

# ── Load Source Index ──────────────────────────────────────────
def load_source_index(client: str) -> dict:
    index_path = ROOT / "datasets" / "raw_sources" / client / "index.json"
    if not index_path.exists():
        print(f"[ERROR] Source index not found: {index_path}")
        print(f"  Run first: bash scripts/gather_sources.sh {client}")
        sys.exit(1)
    with open(index_path) as f:
        return json.load(f)

# ── Read Document Content ──────────────────────────────────────
def read_document(file_path: Path) -> str:
    """Read document content with basic format handling."""
    ext = file_path.suffix.lower()
    try:
        if ext in (".txt", ".md", ".html", ".csv", ".json"):
            return file_path.read_text(encoding="utf-8", errors="replace")
        elif ext == ".pdf":
            # Try pdftotext
            import subprocess
            result = subprocess.run(
                ["pdftotext", str(file_path), "-"],
                capture_output=True, text=True
            )
            if result.returncode == 0:
                return result.stdout
            return f"[PDF: {file_path.name} — text extraction unavailable]"
        elif ext == ".docx":
            try:
                import docx
                doc = docx.Document(str(file_path))
                return "\n".join(p.text for p in doc.paragraphs)
            except ImportError:
                return f"[DOCX: {file_path.name} — python-docx not installed]"
        else:
            return f"[{ext.upper()}: {file_path.name} — format not supported for text extraction]"
    except Exception as e:
        return f"[Error reading {file_path.name}: {e}]"

# ── Chunk Document ─────────────────────────────────────────────
def chunk_text(text: str, chunk_size: int = 4000, overlap: int = 200) -> list:
    """Split text into overlapping chunks."""
    if len(text) <= chunk_size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks

# ── Generate QA Pairs (Mock for dry-run, real with OpenRouter) ──
def generate_qa_pairs(
    document_chunk: str,
    brand_config: dict,
    distillation_config: dict,
    num_pairs: int = 5,
    dry_run: bool = False
) -> list:
    """Generate QA pairs from a document chunk using teacher model."""
    if dry_run:
        return _mock_generate(document_chunk, brand_config, num_pairs)
    return _openrouter_generate(document_chunk, brand_config, distillation_config, num_pairs)

def _mock_generate(document_chunk: str, brand_config: dict, num_pairs: int) -> list:
    """Generate mock QA pairs for testing/dry-run."""
    brand_name = brand_config.get("brand", {}).get("name", "Client")
    topics = brand_config.get("brand", {}).get("domain", {}).get("topics", [])
    topic_str = topics[0] if topics else "the business"

    pairs = []
    for i in range(num_pairs):
        pairs.append({
            "instruction": f"What does {brand_name} offer related to {topic_str}? (Mock #{i+1})",
            "input": "",
            "output": f"{brand_name} provides comprehensive {topic_str} solutions for businesses and individuals. (Mock response #{i+1})"
        })
    return pairs

def _openrouter_generate(
    document_chunk: str,
    brand_config: dict,
    distillation_config: dict,
    num_pairs: int
) -> list:
    """Generate QA pairs using OpenRouter API."""
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        print("[WARN] OPENROUTER_API_KEY not set — using mock generation")
        return _mock_generate(document_chunk, brand_config, num_pairs)

    import urllib.request

    brand = brand_config.get("brand", {})
    endpoint = distillation_config["endpoint"] + "/chat/completions"
    model = distillation_config["teacher_model"]
    gen_cfg = distillation_config["generation"]
    prompt_cfg = distillation_config["prompt_template"]

    # Build prompts
    system_prompt = prompt_cfg["system"]
    user_prompt = prompt_cfg["user"].format(
        brand_name=brand.get("name", "Client"),
        tone=brand.get("tone", "professional"),
        industry=brand.get("domain", {}).get("industry", "general"),
        topics=", ".join(brand.get("domain", {}).get("topics", ["general"])),
        restricted_topics=", ".join(brand.get("restricted_topics", {}).get("exclude", [])) or "None",
        document_chunk=document_chunk[:gen_cfg["chunk_size"]],
        num_pairs=num_pairs
    )

    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        "temperature": gen_cfg["temperature"],
        "max_tokens": gen_cfg["max_tokens"],
        "response_format": {"type": "json_object"}
    }).encode()

    for attempt in range(gen_cfg["max_retries"]):
        try:
            req = urllib.request.Request(
                endpoint,
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                }
            )
            with urllib.request.urlopen(req) as resp:
                result = json.loads(resp.read())
                content = result["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if isinstance(parsed, dict) and "qa_pairs" in parsed:
                    return parsed["qa_pairs"]
                elif isinstance(parsed, list):
                    return parsed
                else:
                    return [{"instruction": "Error", "input": "", "output": "Unexpected response format"}]
        except Exception as e:
            print(f"[RETRY {attempt+1}/{gen_cfg['max_retries']}] API error: {e}")
            if attempt < gen_cfg["max_retries"] - 1:
                time.sleep(gen_cfg["retry_backoff_seconds"])

    return [{"instruction": "API Error", "input": "", "output": f"Failed after {gen_cfg['max_retries']} retries"}]

# ── Main Pipeline ──────────────────────────────────────────────
def main():
    args = parse_args()
    client = args.client

    print(f"\n{'='*60}")
    print(f"  📚 DATASET GENERATION — {client}")
    print(f"{'='*60}\n")

    # Load configs
    print("[1/6] Loading configs...")
    brand_config = load_brand_config(client)
    distillation_config = load_distillation_config()
    source_index = load_source_index(client)

    brand = brand_config["brand"]
    print(f"  Brand: {brand['name']}")
    print(f"  Files: {source_index['file_count']}")
    print(f"  Readiness: {source_index['readiness']}")

    if source_index["readiness"] == "insufficient":
        print("\n[WARN] Data readiness is INSUFFICIENT. Results may be limited.")
        print("  Consider requesting more documents from the client.")

    # Read documents
    print(f"\n[2/6] Reading documents...")
    source_dir = ROOT / "datasets" / "raw_sources" / client
    documents = []
    for doc in source_index.get("documents", []):
        file_path = source_dir / doc["path"]
        content = read_document(file_path)
        if content and not content.startswith("["):
            documents.append({
                "path": doc["path"],
                "content": content
            })
    print(f"  Successfully read {len(documents)}/{source_index['file_count']} documents")

    if not documents:
        print("[ERROR] No readable documents found.")
        sys.exit(1)

    # Chunk documents
    print(f"\n[3/6] Chunking documents...")
    gen_cfg = distillation_config["generation"]
    all_chunks = []
    for doc in documents:
        chunks = chunk_text(doc["content"], gen_cfg["chunk_size"], gen_cfg["chunk_overlap"])
        for chunk in chunks:
            if len(chunk.strip()) > 100:
                all_chunks.append({"source": doc["path"], "chunk": chunk})
    print(f"  Created {len(all_chunks)} text chunks")

    # Estimate records per chunk
    records_per_chunk = max(1, args.records // len(all_chunks))
    print(f"\n[4/6] Target: {args.records} records from {len(all_chunks)} chunks")
    print(f"  ~{records_per_chunk} QA pairs per chunk")

    if args.dry_run:
        print("\n  [DRY RUN] Skipping API calls. Would generate ~%d records." % args.records)
        # Show one mock
        mock = generate_qa_pairs(all_chunks[0]["chunk"], brand_config, distillation_config, num_pairs=2, dry_run=True)
        print(f"\n  Example mock QA:\n  Q: {mock[0]['instruction'][:80]}...\n  A: {mock[0]['output'][:80]}...")
        return

    # Output file
    output_dir = ROOT / "datasets" / "generated"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{client}_training_raw.jsonl"
    mode = "a" if args.append else "w"

    # Generate
    print(f"\n[5/6] Generating QA pairs...")
    total_generated = 0
    with open(output_file, mode) as out:
        for i, chunk_data in enumerate(all_chunks):
            if total_generated >= args.records:
                break
            remaining = args.records - total_generated
            n = min(records_per_chunk, remaining)
            if n < 1:
                break

            print(f"  Chunk {i+1}/{len(all_chunks)}: requesting {n} pairs...", end=" ", flush=True)
            pairs = generate_qa_pairs(
                chunk_data["chunk"], brand_config, distillation_config,
                num_pairs=n, dry_run=args.dry_run
            )
            for pair in pairs:
                out.write(json.dumps(pair) + "\n")
                total_generated += 1
            print(f"got {len(pairs)}")
            if i < len(all_chunks) - 1:
                time.sleep(args.batch_delay)

    # Summary
    print(f"\n[6/6] Complete!")
    print(f"  Output: {output_file}")
    print(f"  Records: {total_generated}")

    # Write summary report
    report = {
        "client": client,
        "records_generated": total_generated,
        "target_records": args.records,
        "documents_used": len(documents),
        "chunks_processed": len(all_chunks),
        "output_file": str(output_file),
        "brand_config": str(ROOT / "brands" / f"{client}.brand.toml")
    }
    report_path = output_dir / f"{client}_generation_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  Report: {report_path}")

if __name__ == "__main__":
    main()
