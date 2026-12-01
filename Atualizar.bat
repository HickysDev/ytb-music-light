@echo off
rem Puxa as novidades do git (use ao chegar no trabalho ou em casa). Duplo clique ou pelo terminal.
rem   Atualizar.bat            atualiza (para se houver alteracoes nao salvas)
rem   Atualizar.bat --guardar  guarda as alteracoes locais, atualiza e devolve
rem   Atualizar.bat --verificar so mostra se ha novidades
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (set "PY=.venv\Scripts\python.exe") else (set "PY=python")
"%PY%" -m ytmusic_leve.updater %*
echo.
pause
