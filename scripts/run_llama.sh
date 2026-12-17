#!/usr/bin/env bash
# Launch llama-server for a Kairos95 model profile.
#
# Usage: scripts/run_llama.sh [cpu_small|cpu_tiny|gpu_quality]
#
# Environment:
#   LLAMA_SERVER    path or name of the llama-server binary (default: llama-server)
#   DIALOGUE_MODEL  explicit dialogue GGUF path (skips discovery)
#   ANALYST_MODEL   explicit analyst GGUF path (gpu_quality)
#   MODELS_DIR      local model directory (default: ./models)
#   HF_HOME         Hugging Face cache root (default: ~/.cache/huggingface)
#   DRY_RUN=1       print the resolved models and exit
set -euo pipefail

PROFILE="${1:-cpu_small}"
MODELS_DIR="${MODELS_DIR:-models}"
HF_HOME="${HF_HOME:-$HOME/.cache/huggingface}"
HF_HUB_DIR="$HF_HOME/hub"
LLAMA_SERVER="${LLAMA_SERVER:-llama-server}"
DIALOGUE_MODEL="${DIALOGUE_MODEL:-}"
ANALYST_MODEL="${ANALYST_MODEL:-}"
CTX=4096

if ! command -v "$LLAMA_SERVER" >/dev/null 2>&1; then
  echo "llama-server not found (looked for: $LLAMA_SERVER)." >&2
  echo "Put it on PATH or set LLAMA_SERVER=/path/to/llama-server." >&2
  exit 1
fi

find_hf_model() {
  local pattern hit filtered
  local -a hits
  [[ -d "$HF_HUB_DIR" ]] || return 1
  for pattern in "$@"; do
    # HF cache snapshots are symlinks into blobs/, so match files and links.
    mapfile -t hits < <(
      find "$HF_HUB_DIR" \( -type f -o -type l \) -iname "$pattern" 2>/dev/null || true
    )
    [[ ${#hits[@]} -eq 0 ]] && continue
    # Prefer chat/instruct variants over code-specialized or uncensored ones.
    filtered="$(printf '%s\n' "${hits[@]}" | grep -viE 'coder|uncensored|base' || true)"
    hit="$(printf '%s\n' "$filtered" | head -n1)"
    [[ -z "$hit" ]] && hit="${hits[0]}"
    printf '%s\n' "$hit"
    return 0
  done
  return 1
}

# Resolve an explicit path, then a local filename, then the HF cache snapshots.
# Usage: locate_model "$EXPLICIT" local-name... -- hf-glob...
locate_model() {
  local explicit="$1"
  shift
  local local_names=()
  while [[ $# -gt 0 && "$1" != "--" ]]; do
    local_names+=("$1")
    shift
  done
  if [[ $# -gt 0 && "$1" == "--" ]]; then
    shift
  fi

  if [[ -n "$explicit" ]]; then
    if [[ -f "$explicit" ]]; then
      printf '%s\n' "$explicit"
      return 0
    fi
    echo "Model not found: $explicit" >&2
    return 1
  fi

  local name
  for name in "${local_names[@]}"; do
    if [[ -f "$MODELS_DIR/$name" ]]; then
      printf '%s\n' "$MODELS_DIR/$name"
      return 0
    fi
  done

  find_hf_model "$@"
}

case "$PROFILE" in
  cpu_small)
    if ! DIALOGUE_MODEL="$(locate_model "$DIALOGUE_MODEL" \
      "qwen2.5-1.5b-instruct-q4_k_m.gguf" \
      -- "*qwen2.5*1.5b*instruct*.gguf" "*1.5b*instruct*.gguf")"; then
      echo "No cpu_small model found in $MODELS_DIR or $HF_HUB_DIR." >&2
      echo "Set DIALOGUE_MODEL=/path/to/model.gguf or download a GGUF." >&2
      exit 1
    fi
    ;;
  cpu_tiny)
    if ! DIALOGUE_MODEL="$(locate_model "$DIALOGUE_MODEL" \
      "qwen2.5-0.5b-instruct-q4_k_m.gguf" \
      -- "*qwen2.5*0.5b*instruct*.gguf" "*0.5b*instruct*.gguf")"; then
      echo "No cpu_tiny model found in $MODELS_DIR or $HF_HUB_DIR." >&2
      echo "Set DIALOGUE_MODEL=/path/to/model.gguf or download a GGUF." >&2
      exit 1
    fi
    CTX=2048
    ;;
  gpu_quality)
    if ! DIALOGUE_MODEL="$(locate_model "$DIALOGUE_MODEL" \
      "qwen2.5-7b-instruct-q4_k_m.gguf" \
      -- "*qwen2.5*7b*instruct*.gguf" "*7b*instruct*.gguf")"; then
      echo "No gpu_quality dialogue model found in $MODELS_DIR or $HF_HUB_DIR." >&2
      echo "Set DIALOGUE_MODEL=/path/to/model.gguf." >&2
      exit 1
    fi
    if ! ANALYST_MODEL="$(locate_model "$ANALYST_MODEL" \
      "qwen2.5-14b-instruct-q4_k_m.gguf" \
      -- "*qwen2.5*14b*instruct*.gguf" "*14b*instruct*.gguf")"; then
      echo "No gpu_quality analyst model found in $MODELS_DIR or $HF_HUB_DIR." >&2
      echo "Set ANALYST_MODEL=/path/to/model.gguf." >&2
      exit 1
    fi
    CTX=8192
    ;;
  *)
    echo "Unknown profile: $PROFILE" >&2
    exit 2
    ;;
esac

if [[ "${DRY_RUN:-0}" == "1" ]]; then
  echo "profile=$PROFILE ctx=$CTX"
  echo "dialogue=$DIALOGUE_MODEL"
  if [[ -n "$ANALYST_MODEL" ]]; then
    echo "analyst=$ANALYST_MODEL"
  fi
  exit 0
fi

COMMON=(--ctx-size "$CTX" --host 127.0.0.1 --jinja)

if [[ -n "$ANALYST_MODEL" ]]; then
  echo "Starting dialogue model on :8080"
  "$LLAMA_SERVER" -m "$DIALOGUE_MODEL" --port 8080 "${COMMON[@]}" --n-gpu-layers 999 &
  DIALOGUE_PID=$!
  echo "Starting analyst model on :8081"
  "$LLAMA_SERVER" -m "$ANALYST_MODEL" --port 8081 "${COMMON[@]}" --n-gpu-layers 999 &
  ANALYST_PID=$!
  trap 'kill "$DIALOGUE_PID" "$ANALYST_PID" 2>/dev/null || true' INT TERM
  wait
else
  echo "Starting dialogue model on :8080 (low-CPU mode)"
  exec "$LLAMA_SERVER" -m "$DIALOGUE_MODEL" --port 8080 "${COMMON[@]}" --n-gpu-layers 0
fi
