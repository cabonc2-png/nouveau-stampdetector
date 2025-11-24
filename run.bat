@echo off
REM Script de lancement rapide pour StampDetector NG

echo ========================================
echo   StampDetector NG - Lancement
echo ========================================
echo.

REM Vérifier si venv existe
if not exist "venv\" (
    echo [ERREUR] Environnement virtuel non trouvé !
    echo.
    echo Veuillez d'abord installer :
    echo   1. python -m venv venv
    echo   2. venv\Scripts\activate
    echo   3. pip install -r requirements.txt
    echo.
    pause
    exit /b 1
)

REM Activer venv et lancer l'application
echo [INFO] Activation de l'environnement virtuel...
call venv\Scripts\activate.bat

echo [INFO] Lancement de StampDetector NG...
echo.
python src\main.py

REM En cas d'erreur
if errorlevel 1 (
    echo.
    echo [ERREUR] L'application s'est terminée avec une erreur.
    echo Consultez les logs dans : %USERPROFILE%\.stampdetector\stampdetector.log
    echo.
    pause
)
