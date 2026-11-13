# Buckaroo Banzai: analysis scripts (2026-11-11)

These scripts measured the old SONG-10 against the recording, which led to `arrange.buckaroo(cand=True)`. The results are recorded in `../../../DECISIONS.md` ("Buckaroo Banzai (SONG-10) candidate"). They read preview renders, which were deleted at closeout. Regenerate them first with `arrange.buckaroo()` (old version) and `arrange.buckaroo(cand=True)`.

| Script | What it measures |
|---|---|
| `bb_cmp.py` | Band energy and chroma per 20 s window, recording vs render (found the balance problem). |
| `bb_chroma.py` | Chroma in the bass and mid bands per window. |
| `bb_beat.py` | Beat-synchronous chroma alignment (record beat i = our beat i+4). Saves `bb_*_R/Q.npy`. |
| `bb_missing.py` | Record notes (basic-pitch) that the arrangement does not play; bass beat by beat; the B-section figure per 8th. |
| `bb_bands.py` | Band shares, recording vs renders (used to tune the lead level). |
| `bb_bsec.py` | B-section match, old vs candidate (needs `bb_beat.py`). |
