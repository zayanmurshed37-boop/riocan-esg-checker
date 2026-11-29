#!/bin/sh
# Mac / Linux: start with sh run_mac.sh
cd "$(dirname "$0")" || exit 1

if [ -x .venv/bin/python ] &&
   .venv/bin/python -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
  PYTHON=.venv/bin/python
else
  PYTHON=""
  for candidate in python3.13 python3.12 python3.11 python3 ../.venv/bin/python; do
    if command -v "$candidate" >/dev/null 2>&1 &&
       "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
      PYTHON="$candidate"
      break
    fi
  done
  if [ -z "$PYTHON" ]; then
    echo "Python 3.11 or newer is required. Install it, then run this script again."
    exit 1
  fi
  "$PYTHON" -m venv .venv || exit 1
  PYTHON=.venv/bin/python
fi

"$PYTHON" -m pip install -q -r requirements.txt || exit 1
mkdir -p data
( sleep 6; (open http://localhost:8501 2>/dev/null || xdg-open http://localhost:8501 2>/dev/null) ) &
exec "$PYTHON" -m streamlit run app.py --server.headless true --server.address 127.0.0.1
