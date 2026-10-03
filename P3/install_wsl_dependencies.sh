#!/usr/bin/env bash
set -eux
python3 -m pip install --break-system-packages --upgrade pip setuptools wheel
python3 -m pip install --break-system-packages --upgrade "git+https://github.com/pathwaycom/pathway.git"
python3 -m pip install --break-system-packages numpy pandas lightgbm river scikit-learn rapidfuzz pyyaml python-dotenv pydantic requests httpx joblib pytest
