#!/bin/sh
# Sw8nth (Swinth for 8 SIDs, sw8nth.d64) in VICE: NTSC (what Synth Sample was written on),
# 8 SIDs, 1 MB REU, true drive emulation (so the loader and its jingles behave like a real 1541).
# SID map = The Tuneful Eight's: left $D400 $D480 $D500 $D580, right $D420 $D4A0 $D520 $D5A0.
# REU 1 MB = the recommended size: the loader takes at most 99 songs (SONG-01..SONG-99) and a song
# file is at most $1FF0 bytes (8 KB), so 99 x 8 KB = 792 KB always fits. Today's 13 songs are ~40 KB,
# so any size from 128 KB up works for now.
# +autostart-warp: VICE warps while it autostarts a disk by default (AutostartWarp=1), so the
# loader, its jingles and the first song came up in warp. Off here, so everything runs at real speed.
# Command-line settings apply to this session only; your saved VICE config is not changed
# unless you save settings from the menu.
# VICE: $X64SC if set, else x64sc on your PATH.
# 2026-11-12 GitHub: was: exec /Games/Emulation/vice/bin/x64sc -ntsc ...
X64SC=${X64SC:-$(command -v x64sc || echo /Games/Emulation/vice/bin/x64sc)}
exec "$X64SC" -ntsc -sidextra 7 \
  -sid2address 0xd420 -sid3address 0xd480 -sid4address 0xd4a0 \
  -sid5address 0xd500 -sid6address 0xd520 -sid7address 0xd580 -sid8address 0xd5a0 \
  -reu -reusize 1024 -drive8truedrive +autostart-warp "$@" \
  -autostart "$(dirname "$0")/sw8nth.d64"
