@echo off
title ONEE DR9 - SCADA Telegestion (Marche 88/DR9/C/I/2026)
echo ======================================================================
echo   LANCEMENT DE LA PLATEFORME ONEE DR9 EN UNE COMMANDE
echo   Marche N 88/DR9/C/I/2026 - Lot 3 - Financement BAD - PDRAP
echo ======================================================================
echo.

cd /d "%~dp0"

echo Verification de l'environnement Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERREUR] Python n'est pas installe ou non accessible dans le PATH.
    echo Veuillez installer Python 3.10+ pour executer la plateforme.
    pause
    exit /b 1
)

echo Installation eventuelle des dependances necessaires...
pip install -r backend\requirements.txt --quiet --disable-pip-version-check

echo Demarrage complet de la solution locale On-Premise...
python run_local.py
pause
