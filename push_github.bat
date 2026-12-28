@echo off
cd /d "%~dp0"
git --version >nul 2>&1
if errorlevel 1 (
    echo Git install nahi hai! https://git-scm.com/downloads se install karo.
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
set /p REPO_URL=Apna GitHub Repo URL paste karo (https://github.com/...git): 
git init
git add .
git commit -m "Upgrade A.A.N.A modular AI desktop assistant with futuristic dashboard"
git branch -M main
git remote remove origin >nul 2>&1
git remote add origin "%REPO_URL%"
git push -u origin main
pause
