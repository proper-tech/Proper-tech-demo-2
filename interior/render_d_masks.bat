@echo off
rem Renders the outside-glass masks of block D's floors 1-3 (tools\podium_window_masks.py) into
rem interior\hd\D<floor>\mask\, white where a stop looks out through the facade glass; frost_blockd.py then frosts
rem exactly that glass. A few seconds a stop. Uses the newest Blender in "C:\Program Files\Blender Foundation", or
rem BLENDER if set.
setlocal
cd /d "%~dp0\.."
if not defined BLENDER (
  for /d %%D in ("C:\Program Files\Blender Foundation\Blender*") do set "BLENDER=%%D\blender.exe"
)
if not exist "%BLENDER%" (
  echo Blender not found. Install it from https://www.blender.org/download/ or set BLENDER=C:\path\to\blender.exe
  pause
  exit /b 1
)
echo Using %BLENDER%
for %%F in (1 2 3) do (
  echo.
  echo ===== Block D, floor %%F: window masks =====
  "%BLENDER%" -b interior\D%%F.blend -P interior\tools\podium_window_masks.py -- D%%F
)
echo.
echo Done. The masks are in interior\hd\D1, D2 and D3\mask.
