# PDF to QA Dataset Recipe

## Overview

This recipe describes how to convert a corpus of PDF documents into a high-quality QA training dataset for LLM fine-tuning.

## Prerequisites

- Python 3.10+
- `pdftotext` command (from poppler-utils) or `pdfplumber` Python library
- `python-docx` for DOCX files
- OPENROUTER_API_KEY for the teacher model

## Step 1: Extract Text

```bash
# Install text extraction tools
sudo apt-get install -y poppler-utils  # for pdftotext
pip install pdfplumber python-docx

# Extract all PDFs in a directory
for f in datasets/raw_sources/{client}/*.pdf; do
    pdftotext -layout "$f" "${f%.pdf}.txt"
done
```

## Step 2: Clean Text

- Remove headers/footers (page numbers, URLs)
- Fix encoding issues (smart quotes, em dashes)
- Strip excessive whitespace
- Aim for 4K character chunks with 200 char overlap

## Step 3: Generate QA Pairs

The teacher model (DeepSeek V4 Pro) reads each chunk and produces instruction-output pairs.

### Prompt Template

```
You are a domain expert creating training data. Generate diverse QA pairs.

Brand: {brand}
Tone: {tone}
Topics: {topics}

Document:
---
{chunk}
---

Generate {n} QA pairs. Return JSON.
```

### Quality Filters

1. Remove QAs with responses <10 chars or >2000 chars
2. Deduplicate (>90% similarity)
3. Scan for PII (emails, phones, SSNs)
4. Verify brand tone compliance

## Step 4: Format for Training

Convert validated QA pairs to ChatML format:

```
<|im_start|>user
{instruction}

Context: {input}
<|im_end|>
<|im_start|>assistant
{output}
<|im_end|>
```

## Step 5: Train/Evaluate Split

- Shuffle with seed 42
- 90% train, 10% eval
- Save as separate JSONL files

## Minimum Viable Dataset

- 500 QA pairs: borderline viable
- 1,000 QA pairs: decent for simple domains
- 5,000 QA pairs: good for complex domains
- 10,000+ QA pairs: excellent coverage

## Cost Estimates

| Pairs | Teacher Model | Estimated Cost |
|-------|--------------|----------------|
| 500 | DeepSeek V4 Pro | ~$2.50 |
| 1,000 | DeepSeek V4 Pro | ~$5.00 |
| 5,000 | DeepSeek V4 Pro | ~$25.00 |
| 10,000 | DeepSeek V4 Pro | ~$50.00 |

*Via OpenRouter, pricing as of Q3 2026*
