@echo off
setlocal
pushd "%~dp0" || exit /b 1
"C:\Program Files\QGIS 3.28.3\apps\Python39\python.exe" -B -I scripts\onz_window_tiles.py --sw12
set "result=%errorlevel%"
popd
pause
exit /b %result%
