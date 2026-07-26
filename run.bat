@echo off
setlocal
title Arrow Exodus
cd /d "%~dp0"
python -m pip install pygame numpy -q
python main.py
if errorlevel 1 pause
