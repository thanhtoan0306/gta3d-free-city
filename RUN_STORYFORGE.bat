@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
python storyforge.py
if errorlevel 1 (
  echo.
  echo Storyforge stopped. Keep this window open to see any error above.
  pause
)
