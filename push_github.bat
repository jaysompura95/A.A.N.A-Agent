@echo off
cd /d "%~dp0"

(
echo venv/
echo __pycache__/
echo *.pyc
echo *.mp3
echo aana_screenshot.png
echo model/
) > .gitignore

(
echo PyQt6
echo edge-tts
echo pygame-ce
echo pyttsx3
echo sounddevice
echo SpeechRecognition
echo psutil
echo pyautogui
echo requests
echo Pillow
) > requirements.txt

(
echo # A.A.N.A AI Desktop Agent
echo Voice-controlled female AI laptop assistant with animated orb UI and web dashboard.
) > README.md

git --version >nul 2>&1
if errorlevel 1 (
    echo Git install nahi hai! Pehle https://git-scm.com/downloads se install karo.
    pause
    exit /b
)

git config user.name >nul 2>&1
if not errorlevel 1 goto has_user
set /p GNAME=Apna Naam likho (GitHub ke liye): 
set /p GEMAIL=Apna GitHub Email likho: 
git config --global user.name "%GNAME%"
git config --global user.email "%GEMAIL%"

:has_user
set /p REPO_URL=Apna GitHub Repo URL paste karo: 

git init
git add .
git commit -m "Add AANA AI Desktop Agent and Web Dashboard"
git branch -M main
git remote remove origin >nul 2>&1
git remote add origin "%REPO_URL%"
git push -u origin main
pause