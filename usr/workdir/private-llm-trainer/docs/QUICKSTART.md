# Private LLM Trainer — Quickstart Guide

## 5-Minute Pilot

This guide gets you from zero to a trained custom LLM in the fastest possible path.

### Prerequisites

- [ ] GPU machine with ≥24GB VRAM (check: `nvidia-smi`)
- [ ] Python 3.10+
- [ ] Ollama installed (`ollama --version`)
- [ ] OpenRouter API key ([get one](https://openrouter.ai/keys))
- [ ] Unsloth installed (`pip install 'unsloth[cu121] @ git+https://github.com/unslothai/unsloth.git'`)

### Step 1: Clone & Setup

```bash
git clone <repo-url> private-llm-trainer
cd private-llm-trainer
export OPENROUTER_API_KEY="sk-or-v1-..."
pip install -r requirements.txt  # if available, or install unsloth separately
```

### Step 2: Create Brand Config

```bash
cp brands/template.brand.toml brands/my-company.brand.toml
```

Edit `brands/my-company.brand.toml`:

```toml
[brand]
name = "My Company"
client_id = "my-company"
description = "We provide industry-leading widget solutions"

[brand.domain]
industry = "manufacturing"
topics = ["widgets", "supply chain", "quality control"]

[brand.training]
teacher_model = "deepseek/deepseek-v4-pro"
base_model = "unsloth/Qwen3.6-27B"
target_qa_pairs = 1000

[brand.deployment]
ollama_model_name = "my-company-llm"
```

### Step 3: Add Documents

```bash
mkdir -p datasets/raw_sources/my-company
# Copy your PDFs, DOCXs, TXTs into this folder
cp /path/to/your/docs/*.pdf datasets/raw_sources/my-company/
```

### Step 4: Run Pipeline

```bash
# Stage 1: Gather & Index
bash scripts/gather_sources.sh my-company

# Stage 2: Generate QA Dataset (dry-run first)
python3 scripts/generate_dataset.py --client my-company --records 1000 --dry-run

# Stage 2: Real generation
python3 scripts/generate_dataset.py --client my-company --records 1000

# Stage 3: Validate
python3 scripts/validate_dataset.py --client my-company

# Stage 4: Prepare
python3 scripts/prepare_training.py --client my-company

# Stage 5: Train (this is the GPU-intensive part)
python3 scripts/train_model.py --client my-company

# Stage 6: Evaluate
python3 scripts/evaluate_model.py --client my-company --dry-run

# Stage 7: Export to GGUF
python3 scripts/export_gguf.py --client my-company

# Stage 8: Deploy to Ollama
bash scripts/deploy_ollama.sh my-company
```

### Step 5: Test Your Model

```bash
# Chat with your custom LLM
ollama run my-company-llm "What widgets do we manufacture?"

# Or via API
curl http://localhost:11434/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"my-company-llm","messages":[{"role":"user","content":"Tell me about our quality control process"}]}'
```

### Step 6: Share

Send the GGUF file and Modelfile to any machine with Ollama:

```bash
# On deployment machine
ollama create my-company-llm -f Modelfile
```

---

## Common Issues

| Issue | Fix |
|-------|-----|
| "OPENROUTER_API_KEY not set" | Run: `export OPENROUTER_API_KEY="sk-or-v1-..."` |
| "CUDA not available" | Ensure NVIDIA drivers + CUDA toolkit installed |
| "OOM during training" | Reduce batch_size in config or use 9B fallback model |
| "No GGUF file found" | Run export_gguf.py — Unsloth export may need CUDA |
| "Ollama not running" | Run: `ollama serve` in another terminal |

## Next Steps

- Add more documents and retrain for better coverage
- Create a domain test set at `datasets/eval/my-company_test.jsonl`
- Set up Telegram notifications for pipeline status
- Integrate with OpenChief CEO Hand for automated orchestration
