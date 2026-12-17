@echo off
REM ============================================================
REM  Guide Map Creator - Desktop .exe build script (Windows)
REM  Requires: Python 3.11+, Node.js + yarn  (no MongoDB needed)
REM  Run from the repo root:  build_desktop.bat
REM  Output: backend\dist\GuideMapCreator.exe
REM ============================================================
cd /d %~dp0

echo [1/3] Building frontend...
cd frontend
set REACT_APP_BACKEND_URL=
call yarn install
if errorlevel 1 goto :fail
call yarn build
if errorlevel 1 goto :fail
cd ..

echo [2/3] Installing backend deps + PyInstaller...
cd backend
python -m pip install fastapi uvicorn python-dotenv requests geopy shapely matplotlib pydantic pymupdf qrcode pillow pyinstaller bcrypt PyJWT
if errorlevel 1 goto :fail

echo [3/3] Packaging GuideMapCreator.exe ...
python -m PyInstaller --noconfirm --onefile --name GuideMapCreator ^
  --icon icon.ico ^
  --add-data "../frontend/build;frontend_build" ^
  --add-data "demo_pack.json;." ^
  --collect-data matplotlib ^
  --collect-all shapely ^
  --collect-all pymupdf ^
  --hidden-import uvicorn.logging ^
  --hidden-import uvicorn.loops.auto ^
  --hidden-import uvicorn.protocols.http.auto ^
  --hidden-import uvicorn.protocols.websockets.auto ^
  --hidden-import uvicorn.lifespan.on ^
  --hidden-import bcrypt ^
  --hidden-import jwt ^
  desktop.py
if errorlevel 1 goto :fail

echo.
echo DONE! Your app is at:  backend\dist\GuideMapCreator.exe
echo Double-click it - the app opens in your browser at http://127.0.0.1:8001
pause
exit /b 0

:fail
echo.
echo BUILD FAILED - scroll up for the error, or run the app without packaging:
echo   cd backend ^&^& set USE_LOCAL_DB=1 ^&^& python desktop.py
pause
exit /b 1
