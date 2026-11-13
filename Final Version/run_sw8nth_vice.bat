@echo off
rem Sw8nth (Swinth for 8 SIDs), in VICE for Windows.
rem NTSC (the music was written on an NTSC C64), 8 SIDs at The Tuneful Eight's addresses,
rem 1 MB REU, true drive emulation, no autostart warp (so the loader and its jingles run at real speed).
rem
rem Finding VICE (first match wins):
rem   1. VICE_EXE below, if you fill it in
rem   2. x64sc.exe in this folder
rem   3. x64sc.exe on your PATH
rem Settings given here apply to this session only; your saved VICE settings are not changed.

setlocal
set "VICE_EXE="
rem Example: set "VICE_EXE=C:\Program Files\GTK3VICE-3.10-win64\bin\x64sc.exe"

if defined VICE_EXE if exist "%VICE_EXE%" goto run
if exist "%~dp0x64sc.exe" (
    set "VICE_EXE=%~dp0x64sc.exe"
    goto run
)
for %%I in (x64sc.exe) do set "VICE_EXE=%%~$PATH:I"
if defined VICE_EXE goto run

echo Could not find VICE (x64sc.exe).
echo Install VICE 3.x from https://vice-emu.sourceforge.io/ and then either
echo   - edit this file and set VICE_EXE to the full path of x64sc.exe, or
echo   - add VICE's bin folder to your PATH.
pause
exit /b 1

:run
start "" "%VICE_EXE%" -ntsc -sidextra 7 ^
  -sid2address 0xd420 -sid3address 0xd480 -sid4address 0xd4a0 ^
  -sid5address 0xd500 -sid6address 0xd520 -sid7address 0xd580 -sid8address 0xd5a0 ^
  -reu -reusize 1024 -drive8truedrive +autostart-warp %* ^
  -autostart "%~dp0sw8nth.d64"
