#!/usr/bin/env bash
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="${HOME}/.venvs/pathway-financial"
mkdir -p "${HOME}/.venvs"
python3 -m venv "${VENV}"
"${VENV}/bin/python" -m pip install --upgrade pip
"${VENV}/bin/python" -m pip install -r "${BACKEND_DIR}/requirements.txt"
"${VENV}/bin/python" "${BACKEND_DIR}/scripts/verify_pathway_runtime.py"
