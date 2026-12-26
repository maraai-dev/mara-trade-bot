@echo off
rem Double-click: installs dependencies, starts the collector and the dashboard.
cd /d "%~dp0"
python -m pip install -q --disable-pip-version-check -r requirements.txt || (pause & exit /b 1)
start "Mara collector" /min python -u -m marabot.orderflow --top 30
start "" http://127.0.0.1:8777
python -m marabot
pause
