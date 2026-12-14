@echo off
setlocal
set "reader_adb=%LOCALAPPDATA%\ImmersionReader\platform-tools\adb.exe"
if not exist "%reader_adb%" set "reader_adb=adb"
curl.exe --fail --silent --output NUL http://127.0.0.1:8765/books
if errorlevel 1 (
  echo Start the reader on the PC first: python reader/serve.py
  pause
  exit /b 1
)
"%reader_adb%" -d reverse tcp:8765 tcp:8765
if errorlevel 1 (
  echo Connect one Android device by USB, enable USB debugging, and accept its authorization prompt.
  pause
  exit /b 1
)
"%reader_adb%" -d shell am start -a android.intent.action.VIEW -d http://127.0.0.1:8765/
