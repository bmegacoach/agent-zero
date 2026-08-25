# Private LLM Trainer — System Orchestration

## Overview

This Hand orchestrates a complete private LLM fine-tuning pipeline for businesses. It takes raw proprietary documents and produces a deployed, domain-specialized model running on Ollama — with zero data leakage to public APIs during inference.

## Pipeline Stages

### Stage 1: GATHER — Knowledge Collection

**Input:** Client provides documents (PDF, DOCX, TXT, MD, HTML, CSV)

**Process:**
1. Load brand config (`brands/{client}.brand.toml`)
2. Scan `datasets/raw_sources/{client}/` for supported file types
3. Index documents with metadata (source, category, char count)
4. Report data readiness score:
   - **Excellent:** >500K chars across >20 files
   - **Adequate:** 100K–500K chars across 10–20 files
   - **Insufficient:** <100K chars or <10 files → HALT and request more data

**Output:** `datasets/raw_sources/{client}/index.json`

**Script:** `scripts/gather_sources.sh`

---

### Stage 2: GENERATE — Dataset Distillation

**Input:** Indexed source documents + brand config

**Process:**
1. For each document (or chunk if >4K chars):
   - Extract key concepts, facts, procedures
   - Generate 3–8 QA pairs per chunk using teacher model
   - Teacher model: DeepSeek V4 Pro via OpenRouter (configurable)
2. Format as JSONL: `{"instruction": "...", "input": "...", "output": "..."}`
3. Apply brand-specific rules:
   - Tone/voice from brand config
   - Domain vocabulary glossary
   - Restricted topics (compliance filter)
4. Target: 5,000+ QA pairs (minimum 500 for viable training)

**Output:** `datasets/generated/{client}_training_raw.jsonl`

**Script:** `scripts/generate_dataset.py`

**Cost Estimate:** ~$2–8 per 1K QA pairs via OpenRouter

---

### Stage 3: VALIDATE — Quality Control

**Input:** Raw generated JSONL dataset

**Process:**
1. **Schema check:** Every line is valid JSON with required fields
2. **Deduplication:** Remove near-identical QA (fuzzy match, >90% similarity)
3. **Length check:** Instruction 10–500 chars, Output 10–2000 chars
4. **Content policy:** Flag responses containing PII, sensitive data, or off-brand content
5. **PII scan:** Regex + keyword check for emails, phone numbers, SSNs, credit cards
6. **Coverage check:** Ensure all brand config topics are represented
7. **Quality score:** Pass rate must be ≥95%

**Output:** `datasets/generated/{client}_training_validated.jsonl` + validation report

**Script:** `scripts/validate_dataset.py`

---

### Stage 4: PREPARE — Train/Eval Split

**Input:** Validated JSONL dataset

**Process:**
1. Shuffle dataset (seeded for reproducibility)
2. Split: 90% train, 10% eval
3. Format for Unsloth:
   - Alpaca-style prompt template (instruction/input/output)
   - Apply chat template from base model config
4. Save splits

**Output:**
- `datasets/generated/{client}_train.jsonl`
- `datasets/generated/{client}_eval.jsonl`

**Script:** `scripts/prepare_training.py`

---

### Stage 5: TRAIN — QLoRA Fine-Tuning

**Input:** Prepared datasets + training config

**Process:**
1. Load base model via Unsloth:
   - Primary: `unsloth/Qwen3.6-27B` (if VRAM ≥ 32GB)
   - Fallback: `unsloth/Qwen3.5-9B` (if VRAM ≥ 24GB)
2. Apply LoRA adapters (config from `config/training_config.json`):
   - r=16, alpha=32, dropout=0.05
   - Target modules: q_proj, k_proj, v_proj, o_proj, gate_proj, up_proj, down_proj
3. Training arguments:
   - Epochs: 3
   - Batch size: 2 (with gradient accumulation 4)
   - Learning rate: 2e-4 (cosine schedule)
   - Max sequence length: 2048
   - Warmup steps: 50
   - Min steps: 500
4. Save LoRA adapter weights

**Output:** `models/{client}/lora_adapter/`

**Tool:** Unsloth Studio or `unsloth` Python library

---

### Stage 6: EVALUATE — Domain Benchmark

**Input:** Fine-tuned model + eval dataset + domain test prompts

**Process:**
1. Load fine-tuned model (base + LoRA)
2. Run eval dataset (10% held out):
   - Generate responses for each instruction
   - Compare with expected output (BLEU, ROUGE, semantic similarity)
3. Run domain test set (from `datasets/eval/{client}_test.jsonl`):
   - 50 brand-specific questions with known-good answers
   - Score: correct/total, hallucination rate, tone compliance
4. Compare against base model (unfine-tuned) on same test set
5. Generate evaluation report

**Output:** `models/{client}/evaluation_report.json`

**Script:** `scripts/evaluate_model.py`

**Pass Criteria:**
- Improvement over base: ≥15%
- Hallucination rate: <10%
- Tone compliance: ≥80%

---

### Stage 7: EXPORT — GGUF Conversion

**Input:** Fine-tuned model (LoRA adapter + base)

**Process:**
1. Merge LoRA adapter into base model
2. Convert to GGUF format (Q4_K_M quantization for Ollama)
3. Optional: Export multiple quantization levels (Q4_K_M, Q5_K_M, Q8_0)
4. Save to `models/{client}/gguf/`

**Output:** `models/{client}/gguf/{client}-q4_k_m.gguf`

**Tool:** `llama.cpp` convert script or Unsloth's built-in export

---

### Stage 8: DEPLOY — Ollama + API

**Input:** GGUF model file

**Process:**
1. Create Ollama Modelfile:
   ```dockerfile
   FROM ./gguf/{client}-q4_k_m.gguf
   TEMPLATE "{{ .Prompt }}"
   PARAMETER temperature 0.7
   PARAMETER num_ctx 2048
   PARAMETER stop "<|im_end|>"
   ```
2. Register with Ollama: `ollama create {client}-llm -f Modelfile`
3. Test inference: `ollama run {client}-llm "test question"`
4. Optional: Expose via REST API (Ollama serves on port 11434 by default)
5. Optional: Deploy behind OpenChief API gateway with auth

**Output:** Running Ollama model + API endpoint

**Script:** `scripts/deploy_ollama.sh`

---

## Orchestration Flow

```
[Client Onboarding]
      │
      ▼
[GATHER] ──► readiness score
      │
      ▼ (if ≥ Adequate)
[GENERATE] ──► raw JSONL
      │
      ▼
[VALIDATE] ──► pass rate ≥95%?
      │     ├─ No → back to GENERATE with adjusted params
      │     └─ Yes ↓
[PREPARE] ──► train/eval split
      │
      ▼
[TRAIN] ──► LoRA adapter
      │
      ▼
[EVALUATE] ──► improvement ≥15%?
      │        ├─ No → adjust hyperparams, retrain
      │        └─ Yes ↓
[EXPORT] ──► GGUF file
      │
      ▼
[DEPLOY] ──► Ollama endpoint
      │
      ▼
[Handoff] ──► API URL + playground link
```

## Error Handling

| Stage | Failure Mode | Recovery Action |
|-------|-------------|----------------|
| GATHER | No files found | Request client upload |
| GENERATE | OpenRouter API error | Retry with backoff, fallback teacher model |
| VALIDATE | Pass rate <95% | Regenerate failed chunks with stricter prompt |
| PREPARE | Insufficient data after split | Request more source documents |
| TRAIN | OOM / CUDA error | Reduce batch size, switch to fallback base model |
| EVALUATE | No improvement over base | Increase epochs, adjust learning rate, expand dataset |
| EXPORT | Conversion failure | Try alternative quantization, check merge |
| DEPLOY | Ollama not running | Start Ollama service, retry registration |

## Notifications

- **Telegram:** Send progress at each stage transition
- **OpenChief Dashboard:** Update pipeline status widget
- **Supabase:** Log all stage results for audit trail

## Security & Privacy

- All data processing happens on client or OpenChief-controlled infrastructure
- No proprietary data sent to public APIs during training (only generated QA pairs touch OpenRouter, which are synthetic)
- Inference runs entirely on-prem via Ollama
- Optional: PII scrubbing before dataset generation
- Model files encrypted at rest when stored