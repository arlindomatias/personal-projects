@echo off
cd /d "%~dp0"
echo Abrindo o painel do Ibovespa no navegador...
echo Para fechar o painel, feche esta janela.
py ibovespa.py
pause
