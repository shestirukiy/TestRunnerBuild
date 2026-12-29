@echo off
title Spine 3.8 Animation Viewer
python "%~dp0spine_viewer\server.py" --open
if %errorlevel% neq 0 (
    echo.
    echo [Error] Failed to start Python. Check PATH.
    pause
)
