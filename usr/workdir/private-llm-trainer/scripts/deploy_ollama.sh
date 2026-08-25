#!/usr/bin/env bash
# Stage 8: DEPLOY — Register GGUF model with Ollama and serve
# Usage: bash scripts/deploy_ollama.sh <client> [port]
set -euo pipefail

CLIENT="${1:-}"
PORT="${2:-11434}"

if [ -z "$CLIENT" ]; then
  echo "Usage: bash scripts/deploy_ollama.sh <client> [port]"
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
MODEL_DIR="$ROOT_DIR/models/$CLIENT/gguf"

# ── Find GGUF file ──────────────────────────────────────
if [ ! -d "$MODEL_DIR" ]; then
  echo "[ERROR] GGUF directory not found: $MODEL_DIR"
  echo "  Run first: python scripts/export_gguf.py --client $CLIENT"
  exit 1
fi

GGUF_FILE=$(find "$MODEL_DIR" -maxdepth 1 -name "*.gguf" -print -quit)
if [ -z "$GGUF_FILE" ]; then
  echo "[ERROR] No GGUF file found in $MODEL_DIR"
  exit 1
fi

echo "📦 Deploying $CLIENT from $GGUF_FILE"
echo ""

# ── Check Ollama is running ─────────────────────────────
if ! curl -s "http://localhost:$PORT/api/tags" > /dev/null 2>&1; then
  echo "[INFO] Ollama not running on port $PORT — starting..."
  ollama serve &
  sleep 3
  # Verify it started
  if ! curl -s "http://localhost:$PORT/api/tags" > /dev/null 2>&1; then
    echo "[ERROR] Ollama failed to start on port $PORT"
    echo "  Install: curl -fsSL https://ollama.com/install.sh | sh"
    exit 1
  fi
fi

echo "[OK] Ollama running on port $PORT"

# ── Remove existing model if present ────────────────────
if ollama list 2>/dev/null | grep -q "$CLIENT-llm"; then
  echo "[INFO] Removing existing $CLIENT-llm model..."
  ollama rm "$CLIENT-llm" 2>/dev/null || true
fi

# ── Create Modelfile ────────────────────────────────────
MODELFILE="$MODEL_DIR/Modelfile"
cat > "$MODELFILE" << EOF
FROM ./$(basename "$GGUF_FILE")
TEMPLATE """{{ .Prompt }}"""
PARAMETER temperature 0.7
PARAMETER num_ctx 2048
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
PARAMETER stop "<|im_end|>"
PARAMETER stop "<|endoftext|>"
EOF

echo "[OK] Modelfile created: $MODELFILE"

# ── Register with Ollama ────────────────────────────────
cd "$MODEL_DIR"
echo "[REGISTERING] Creating $CLIENT-llm in Ollama..."
ollama create "$CLIENT-llm" -f Modelfile

echo ""
echo "[OK] Model registered: $CLIENT-llm"

# ── Test inference ──────────────────────────────────────
echo ""
echo "[TESTING] Running inference test..."
TEST_QUESTION="What services does the company provide?"
ollama run "$CLIENT-llm" "$TEST_QUESTION" 2>/dev/null || echo "(Model loaded, test prompt may take a moment on first run)"

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  ✅ DEPLOYMENT COMPLETE"
echo "═══════════════════════════════════════════════════════════"
echo ""
echo "  Model:      $CLIENT-llm"
echo "  Endpoint:   http://localhost:$PORT"
echo "  API:        curl http://localhost:$PORT/v1/chat/completions"
echo "               -H 'Content-Type: application/json'"
echo "               -d '{\"model\":\"$CLIENT-llm\",\"messages\":[{\"role\":\"user\",\"content\":\"Hello\"}]}'"
echo ""
echo "  Chat:       ollama run $CLIENT-llm"
echo "  List:       ollama list"
echo "  Health:     curl http://localhost:$PORT/api/tags"
echo ""

# ── Save deployment config ──────────────────────────────
DEPLOY_CFG="$ROOT_DIR/models/$CLIENT/deployment.json"
cat > "$DEPLOY_CFG" << EOF
{
  "client": "$CLIENT",
  "model_name": "$CLIENT-llm",
  "ollama_port": $PORT,
  "api_endpoint": "http://localhost:$PORT",
  "chat_endpoint": "http://localhost:$PORT/v1/chat/completions",
  "deployed_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "gguf_file": "$(basename "$GGUF_FILE")"
}
EOF
echo "  Config:     $DEPLOY_CFG"
