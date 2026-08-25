#!/usr/bin/env bash
# Stage 1: GATHER — Collect and index source documents
# Usage: bash scripts/gather_sources.sh <client>
set -euo pipefail

CLIENT="${1:-}"
if [ -z "$CLIENT" ]; then
  echo "Usage: bash scripts/gather_sources.sh <client>"
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE_DIR="$ROOT_DIR/datasets/raw_sources/$CLIENT"
OUTPUT_FILE="$SOURCE_DIR/index.json"
BRAND_CONFIG="$ROOT_DIR/brands/$CLIENT.brand.toml"

# ── Validate brand config exists ─────────────────────────────
if [ ! -f "$BRAND_CONFIG" ]; then
  echo "[ERROR] Brand config not found: $BRAND_CONFIG"
  echo "  Create it from template: cp brands/template.brand.toml brands/$CLIENT.brand.toml"
  exit 1
fi
echo "[OK] Brand config loaded: $BRAND_CONFIG"

# ── Check source directory ───────────────────────────────────
mkdir -p "$SOURCE_DIR"
FILE_COUNT=$(find "$SOURCE_DIR" -type f \
  -regextype posix-extended \
  -regex '.*\.(pdf|docx|txt|md|html|csv|json|pptx|xlsx)' | wc -l)

if [ "$FILE_COUNT" -eq 0 ]; then
  echo ""
  echo "╔══════════════════════════════════════════════════════════╗"
  echo "║  ⚠️  NO DOCUMENTS FOUND                                ║"
  echo "╚══════════════════════════════════════════════════════════╝"
  echo ""
  echo "  Place documents in: $SOURCE_DIR"
  echo "  Supported formats:  PDF, DOCX, TXT, MD, HTML, CSV, JSON, PPTX, XLSX"
  echo ""
  echo '{"status": "empty", "file_count": 0, "total_chars": 0, "readiness": "insufficient"}' > "$OUTPUT_FILE"
  exit 0
fi

# ── Index each document ──────────────────────────────────────
echo "[SCANNING] $FILE_COUNT files in $SOURCE_DIR"

TOTAL_CHARS=0
declare -a DOCS_JSON

while IFS= read -r -d '' file; do
  rel="${file#$SOURCE_DIR/}"
  ext="${file##*.}"
  size=$(stat -c%s "$file" 2>/dev/null || stat -f%z "$file" 2>/dev/null || echo 0)
  mod=$(date -r "$file" -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || echo "unknown")

  # Extract text for char count (approximate)
  chars=0
  case "$ext" in
    txt|md|html|csv|json)
      chars=$(wc -m < "$file" 2>/dev/null || echo 0)
      ;;
    pdf)
      # Try pdftotext if available
      if command -v pdftotext &>/dev/null; then
        chars=$(pdftotext "$file" - 2>/dev/null | wc -m || echo 0)
      else
        chars=$((size / 3))  # rough estimate
      fi
      ;;
    docx|pptx|xlsx)
      chars=$((size / 3))  # rough estimate for compressed formats
      ;;
    *)
      chars=$((size / 2))
      ;;
  esac

  TOTAL_CHARS=$((TOTAL_CHARS + chars))

  DOCS_JSON+=("$(printf '{"path": "%s", "format": "%s", "size_bytes": %s, "char_estimate": %s, "modified": "%s"}' "$rel" "$ext" "$size" "$chars" "$mod")")

done < <(find "$SOURCE_DIR" -type f \
  -regextype posix-extended \
  -regex '.*\.(pdf|docx|txt|md|html|csv|json|pptx|xlsx)' -print0)

# ── Calculate readiness ──────────────────────────────────────
if [ "$FILE_COUNT" -ge 20 ] && [ "$TOTAL_CHARS" -ge 500000 ]; then
  READINESS="excellent"
elif [ "$FILE_COUNT" -ge 10 ] && [ "$TOTAL_CHARS" -ge 100000 ]; then
  READINESS="adequate"
else
  READINESS="insufficient"
fi

# ── Write index JSON ─────────────────────────────────────────
DOCS_LIST=$(IFS=,; echo "[${DOCS_JSON[*]}]")

jq -n \
  --arg status "indexed" \
  --argjson fc "$FILE_COUNT" \
  --argjson tc "$TOTAL_CHARS" \
  --arg readiness "$READINESS" \
  --argjson docs "$DOCS_LIST" \
  '{
    status: $status,
    file_count: $fc,
    total_chars_estimate: $tc,
    readiness: $readiness,
    documents: $docs
  }' > "$OUTPUT_FILE"

echo ""
echo "═══════════════════════════════════════════════════════════"
echo "  📊 DATA READINESS REPORT"
echo "═══════════════════════════════════════════════════════════"
echo "  Client:      $CLIENT"
echo "  Files:       $FILE_COUNT"
echo "  Total chars: $TOTAL_CHARS (estimated)"
echo "  Readiness:   $READINESS"
echo "  Index:       $OUTPUT_FILE"
echo "═══════════════════════════════════════════════════════════"
echo ""

case "$READINESS" in
  excellent)
    echo "✅ READY TO PROCEED — Data is excellent. Start generation."
    ;;
  adequate)
    echo "⚠️  ADEQUATE — Can proceed, but more data would improve results."
    ;;
  insufficient)
    echo "❌ INSUFFICIENT DATA — Request more documents before proceeding."
    echo "   Minimum: 10 files and 100,000 characters of text."
    ;;
esac
