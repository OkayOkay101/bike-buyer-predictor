@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Bike Buyer Predictor (KNN)

set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY (
    where python >nul 2>&1 && set "PY=python"
)
if not defined PY (
    where py >nul 2>&1 && set "PY=py -3"
)
if not defined PY goto :no_python

echo Checking required packages (streamlit, pandas, scikit-learn)...
%PY% -c "import streamlit, pandas, sklearn" >nul 2>&1
if errorlevel 1 goto :install_deps
goto :run_app

:install_deps
echo Packages missing. Setting up environment...
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment ^(.venv^)...
    %PY% -m venv .venv
    if errorlevel 1 goto :install_fail
)
set "PY=.venv\Scripts\python.exe"
echo Installing packages from requirements.txt...
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :install_fail
goto :run_app

:run_app
echo.
echo Starting Bike Buyer Predictor ^(KNN^)...
echo Browser will open automatically. Keep this window open while using the app.
echo.
%PY% -m streamlit run app.py
if errorlevel 1 goto :run_fail
exit /b 0

:no_python
echo.
echo [ERROR] Python 3.12+ not found on this computer.
echo Please install Python from https://www.python.org/downloads/
echo Make sure to check "Add python.exe to PATH" during installation.
echo.
pause
exit /b 1

:install_fail
echo.
echo [ERROR] Failed to install required packages.
echo Please check your internet connection and try again.
echo.
pause
exit /b 1

:run_fail
echo.
echo [ERROR] The app exited with an error.
echo.
pause
exit /b 1
