@echo off
title Adaptive Financial Fraud Detection System
cd /d "%~dp0"
echo ====================================================================
echo Starting Adaptive ^& Explainable AI Financial Fraud Detection System
echo ====================================================================
echo Opening http://localhost:5000 in your browser...
start http://localhost:5000
echo.
echo Running server... (Press Ctrl+C to stop)
".\venv\Scripts\python.exe" app.py
pause
