@echo off
setlocal
title Arrow Exodus - build
cd /d "%~dp0"

echo ============================================================
echo  Arrow Exodus  -  build a standalone Windows exe
echo  (Chinese notes: see  build-readme-cn.txt )
echo ============================================================
echo.

echo [0/4] Checking files ...
if not exist "core\settings.py" goto INCOMPLETE
if not exist "core\levels.py" goto INCOMPLETE
if not exist "ui\render.py" goto INCOMPLETE
if not exist "main.py" goto INCOMPLETE
echo   OK - core\ and ui\ folders found.
echo.

echo [1/4] Checking Python ...
python --version
if errorlevel 1 goto NOPYTHON
echo.

echo [2/4] Installing dependencies ...
python -m pip install pygame numpy pyinstaller
if errorlevel 1 goto PIPFAIL
echo.

echo [3/4] Running self test (verifies all 80 levels) ...
python main.py --selftest
if errorlevel 1 goto TESTFAIL
echo.

echo [4/4] Packaging with PyInstaller ...
python -m PyInstaller --noconfirm --clean arrowexodus.spec
if errorlevel 1 goto BUILDFAIL
if not exist "dist\ArrowExodus.exe" goto BUILDFAIL
echo.
echo ============================================================
echo  DONE.  Your game:   dist\ArrowExodus.exe
echo  Single file, no Python needed. First launch takes 3-8 sec.
echo ============================================================
goto END

:INCOMPLETE
echo.
echo  ERROR: incomplete extraction.
echo  main.py needs the core\ and ui\ folders sitting next to it.
echo  Please extract the WHOLE zip again, keeping this layout:
echo.
echo      main.py
echo      core\   (settings.py board.py levels.py solver.py ...)
echo      ui\     (widgets.py render.py)
echo      build.bat  run.bat  arrowexodus.spec
goto END

:NOPYTHON
echo.
echo  ERROR: Python not found in PATH.
echo  Install Python 3.9-3.12 from https://www.python.org/downloads/
echo  and tick "Add Python to PATH" during setup.
goto END

:PIPFAIL
echo.
echo  ERROR: pip install failed. Try a mirror:
echo    python -m pip install pygame numpy pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
goto END

:TESTFAIL
echo.
echo  ERROR: self test failed.
echo  Run "python main.py --selftest" manually to see the traceback.
goto END

:BUILDFAIL
echo.
echo  ERROR: PyInstaller failed. Fallback one-liner:
echo    python -m PyInstaller --noconfirm --clean --onefile --windowed --name ArrowExodus main.py
goto END

:END
echo.
pause
