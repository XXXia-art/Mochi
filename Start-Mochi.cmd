@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul
title Mochi - Mandarin lip reading
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
if exist "mochi_zh\.venv\Scripts\python.exe" goto existing
where py >nul 2>&1
if not errorlevel 1 (
  py -3.12 -c "import sys;sys.exit(sys.maxsize<2**32)" >nul 2>&1
  if not errorlevel 1 goto py312
  py -3.11 -c "import sys;sys.exit(sys.maxsize<2**32)" >nul 2>&1
  if not errorlevel 1 goto py311
)
python -c "import sys;sys.exit(sys.version_info[:2] not in ((3,11),(3,12)) or sys.maxsize<2**32)" >nul 2>&1
if not errorlevel 1 goto defaultpython
echo Mochi requires 64-bit Python 3.11 or 3.12. See https://www.python.org/downloads/
popd
pause
exit /b 2
:existing
"mochi_zh\.venv\Scripts\python.exe" -X utf8 mochi_zh\start.py --prepare-only
goto done
:py312
py -3.12 -X utf8 mochi_zh\start.py --prepare-only
goto done
:py311
py -3.11 -X utf8 mochi_zh\start.py --prepare-only
goto done
:defaultpython
python -X utf8 mochi_zh\start.py --prepare-only
:done
if not "%errorlevel%"=="0" goto failure
"mochi_zh\.venv\Scripts\python.exe" -X utf8 -u trial\server.py --port 0 --open
if not "%errorlevel%"=="0" goto failure
popd
exit /b 0
:failure
set "rc=1"
popd
if not "%rc%"=="0" (
  echo Launch failed. Please check the error above.
  pause
)
exit /b %rc%
