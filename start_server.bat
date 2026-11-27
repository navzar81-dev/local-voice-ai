@echo off
title Local Voice AI Server
echo Starting Local Voice AI (http://127.0.0.1:8765)...
powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0scripts\start_server.ps1"
