@echo off
rem Construit 4tafy.exe + la version portable (.zip) + l'installateur (si Inno Setup 6 est installe).
rem Resultat dans packaging\dist\
cd /d "%~dp0.."
python packaging\build.py
echo.
pause
