# Guide Map Creator — Desktop (.exe) Guide

Run the whole app on your PC as a single `GuideMapCreator.exe` — **no MongoDB install needed**.
Desktop mode stores projects and map caches in a local SQLite file (`%USERPROFILE%\guide_map_creator.db`).

## Build the .exe (one time)
Prerequisites: Python 3.11+ and Node.js (+ `npm install -g yarn`). Then from the repo root:

```
build_desktop.bat
```

Output: `backend\dist\GuideMapCreator.exe`

## Run it
Double-click `GuideMapCreator.exe`. A console window opens (that's the server — keep it open),
and your browser opens at **http://127.0.0.1:8001** with the app. Close the console to quit.

Notes:
- Internet is required for building new maps (OpenStreetMap / Nominatim / elevation APIs).
- The first build of any road takes 30–90 s; repeats are instant (cached in the local DB).
- Your saved projects persist in `guide_map_creator.db` in your user folder.

## Run without packaging (dev mode)
```
cd backend
pip install fastapi uvicorn python-dotenv requests geopy shapely matplotlib pydantic bcrypt PyJWT
set USE_LOCAL_DB=1
python desktop.py
```
(Serves the frontend from `frontend\build` if you've run `yarn build` there; otherwise run the
React dev server separately with `REACT_APP_BACKEND_URL=http://localhost:8001` in `frontend\.env`.)

## Cloud vs desktop
Nothing changes for the cloud/preview version — it keeps using MongoDB via `MONGO_URL`.
Desktop mode activates only when the `USE_LOCAL_DB=1` environment variable is set
(the .exe sets it automatically).
