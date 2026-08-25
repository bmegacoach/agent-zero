# Private LLM Trainer — Architecture

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                  CLIENT DATA INPUT                       │
│   (PDF, DOCX, TXT, MD, HTML, CSV, JSON, PPTX, XLSX)    │
└─────────────────────┬───────────────────────────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 1: GATHER       │
         │   gather_sources.sh     │
         │   • Index documents     │
         │   • Assess readiness    │
         │   • Generate index.json │
         └────────────┬────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 2: GENERATE     │
         │   generate_dataset.py   │
         │   • Chunk documents     │
         │   • Call teacher model  │
         │   • Generate QA pairs   │
         └────────────┬────────────┘
                      │
                      │  ┌─────────────────────┐
                      ├──►  OpenRouter API      │
                      │  │  • DeepSeek V4 Pro   │
                      │  │  • (teacher model)   │
                      │  └─────────────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 3: VALIDATE     │
         │   validate_dataset.py   │
         │   • Schema check        │
         │   • Deduplication       │
         │   • PII scan            │
         │   • Coverage check      │
         └────────────┬────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 4: PREPARE      │
         │   prepare_training.py   │
         │   • Shuffle & split     │
         │   • Format ChatML       │
         │   • 90% train, 10% eval │
         └────────────┬────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 5: TRAIN        │
         │   train_model.py        │
         │   • Load base model     │
         │   • Apply LoRA adapters │
         │   • Unsloth QLoRA       │
         │   • Save adapter weights│
         └────────────┬────────────┘
                      │
                      │  ┌─────────────────────┐
                      ├──►  Hugging Face Hub    │
                      │  │  • Qwen3.6-27B       │
                      │  │  • Qwen3.5-9B        │
                      │  └─────────────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 6: EVALUATE     │
         │   evaluate_model.py     │
         │   • Run eval dataset    │
         │   • Compare vs base     │
         │   • Generate report     │
         └────────────┬────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 7: EXPORT       │
         │   export_gguf.py        │
         │   • Merge LoRA into base│
         │   • Convert to GGUF     │
         │   • Q4_K_M quantization │
         └────────────┬────────────┘
                      │
                      │  ┌─────────────────────┐
                      ├──►  llama.cpp / Unsloth │
                      │  │  • GGUF conversion  │
                      │  └─────────────────────┘
                      │
         ┌────────────▼────────────┐
         │   STAGE 8: DEPLOY       │
         │   deploy_ollama.sh      │
         │   • Create Modelfile    │
         │   • Register w/ Ollama  │
         │   • Start API server    │
         └────────────┬────────────┘
                      │
                      │  ┌─────────────────────┐
                      ├──►  Ollama              │
                      │  │  • Model serving     │
                      │  │  • REST API :11434   │
                      │  │  • OpenAI-compatible │
                      │  └─────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────┐
│                  DEPLOYMENT OUTPUT                       │
│   • GGUF model file (4-8 GB)                            │
│   • Ollama endpoint (localhost:11434)                   │
│   • REST API (/v1/chat/completions)                     │
│   • CLI chat (ollama run)                               │
└─────────────────────────────────────────────────────────┘
```

## Data Flow

```
Source Documents  ──►  Text Extraction  ──►  Chunks (4K chars)
                                                   │
                                                   ▼
                                          Teacher Model (OpenRouter)
                                          • DeepSeek V4 Pro
                                          • Generates QA pairs
                                                   │
                                                   ▼
                                          QA Dataset (JSONL)
                                          • 500-10,000+ records
                                          • instruction/input/output
                                                   │
                                                   ▼
                                          Validation + Dedup
                                                   │
                                                   ▼
                                          Train/Eval Split (90/10)
                                                   │
                                                   ▼
                                          QLoRA Fine-Tuning (Unsloth)
                                          • Base: Qwen3.6-27B or 3.5-9B
                                          • 4-bit quantization
                                          • LoRA r=16, alpha=32
                                                   │
                                                   ▼
                                          LoRA Adapter Saved
                                                   │
                                                   ▼
                                          Merge + GGUF Export
                                          • Q4_K_M quantization
                                          • ~4-8 GB file
                                                   │
                                                   ▼
                                          Ollama Deployment
                                          • Local API server
                                          • OpenAI-compatible endpoint
```

## Configuration Layering

```
brands/{client}.brand.toml    ← Client-specific (tone, topics, model choice)
         │
         ▼
config/training_config.json   ← Training hyperparams (LoRA, epochs, batch)
config/distillation_config.json ← Teacher model settings (prompt, chunk size)
config/model_config.json      ← Base model selection (27B vs 9B)
```

## Security Model

| Layer | Data | Location |
|-------|------|----------|
| Source documents | Proprietary | Client infrastructure ONLY |
| Text extraction | Derived text | Client GPU machine |
| QA generation | Synthesized by teacher | OpenRouter API (synthetic, no PII) |
| Training data | Formatted QA pairs | Client GPU machine |
| Model weights | LoRA adapter + merged model | Client GPU machine |
| Inference | User queries → responses | Ollama (localhost only) |

**Key principle**: Source documents never leave the client machine. Only synthetic QA pairs generated by the teacher model touch external APIs — and those are filtered for PII before transmission.

## Scaling Considerations

### For multiple clients
- Each client gets its own brand config and dataset
- Training is serial (one at a time) on the same GPU
- LoRA adapters are small (~200-500 MB each) — easy to store and swap
- GGUF files are larger (4-8 GB each) but can be offloaded to network storage

### For faster iteration
- Use 9B fallback model for rapid prototyping (~2x faster training)
- Use 27B model for production deployment
- Start with 1,000 QA pairs, evaluate, then scale to 5,000+

### For inference at scale
- Ollama supports concurrent requests
- Multiple Ollama instances can run on different GPUs/ports
- Behind a load balancer (nginx), Ollama scales horizontally
- For cloud deployment, export GGUF → deploy on RunPod or Vast.ai
