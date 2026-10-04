#!/usr/bin/env bash
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="${HOME}/.venvs/pathway-financial"
RUNTIME_INFO="$("${VENV}/bin/python" "${BACKEND_DIR}/scripts/verify_pathway_runtime.py")"
printf '%s\n' "${RUNTIME_INFO}"
grep -q 'has pathway.Schema=True' <<<"${RUNTIME_INFO}" || {
  echo "The configured interpreter does not have the real Pathway runtime." >&2
  exit 1
}
cd "${BACKEND_DIR}"
exec "${VENV}/bin/python" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
