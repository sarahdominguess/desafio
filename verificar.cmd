@echo off
rem Imprime os pontos de atencao de uma escala em JSON. Uso: verificar.cmd saida\escala.json
python "%~dp0app\verificar.py" %*
