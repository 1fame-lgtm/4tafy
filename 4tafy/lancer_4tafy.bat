@echo off
rem Lance 4tafy : ce terminal se reduit tout de suite et se ferme, seule l'interface reste.
if not "%~1"=="__min" (
    start "4tafy" /min cmd /c ""%~f0" __min"
    exit /b
)
cd /d "%~dp0"
rem installe les composants seulement s'il en manque (demarrage plus rapide)
python -c "import PySide6, yt_dlp, mutagen, numpy, scipy, lameenc" 2>nul || python -m pip install -q -r requirements.txt
set FOURTAFY_HIDE_CONSOLE=1
start "" pythonw "%~dp0main.py"
exit /b
