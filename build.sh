#!/usr/bin/env bash
set -e
python3 -m pip install -r requirements.txt
python3 main.py --selftest
python3 -m PyInstaller --noconfirm --clean arrowexodus.spec
echo "完成：dist/ArrowExodus"
