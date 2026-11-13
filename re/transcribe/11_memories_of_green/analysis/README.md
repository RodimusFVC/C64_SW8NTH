# Memories of Green: analysis (2026-11-11)

- `mog_dtw.py`: pace of a render vs the recording, per 20 s (DTW on chroma). It showed that the MIDI as performed was 8 % slower, with the drag in the opening, 3:00-4:00 and 4:20-4:40. To check the retimed version, point it at `11_memories_of_green_retimed_prg_preview.wav`.
- The time map itself is built by `../../tools/mog_timemap.py`, which writes `../mog_full_timemap.npy`. `arrange.memories_full(retime=True)` uses that map.
- Renders were deleted at closeout; regenerate them with arrange.py.
