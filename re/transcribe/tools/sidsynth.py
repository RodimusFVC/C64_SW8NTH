"""sidsynth.py - approximate multi-SID renderer for register streams.

NOT cycle-exact. Purpose: audition arrangements (original 3-voice vs 8-SID drafts)
with SID-like oscillators, ADSR and filter. Fidelity vs real 6581/8580 is approximate.

Input per chip: list of (tick, reg, val) writes (reg 0..24 = $D400+reg), like the
emulator .sidlog files. Ticks are 1/60 s (NTSC jiffy, as Synth Sample was authored).
"""
import numpy as np
from numba import njit

SR = 44100
TICK_HZ = 60.0
SPT = int(round(SR / TICK_HZ))          # 735 samples per tick
CLK = 1022727.0                          # NTSC PHI2
CYC_PER_SAMPLE = CLK / SR

# SID ADSR rate periods (cycles per envelope step); decay/release add exponential divider
RATE = np.array([9, 32, 63, 95, 149, 220, 267, 313, 392, 977, 1954, 3126, 3907, 11720, 19532, 31251], dtype=np.float64)


def load_sidlog(path):
    ev = []
    for ln in open(path):
        if ln.startswith('#'):
            continue
        t, r, v = ln.split()
        ev.append((int(t), int(r), int(v)))
    return ev


def snapshots(events, nticks):
    """Per-tick register state (after that tick's writes) + per-voice retrigger flags
    (gate went 0 then 1 within one tick, or 1->0->1)."""
    R = np.zeros((nticks, 25), dtype=np.int64)
    retrig = np.zeros((nticks, 3), dtype=np.int64)
    cur = np.zeros(25, dtype=np.int64)
    cur[24] = 15
    ev = sorted(events, key=lambda e: e[0])  # stable: keeps in-tick order
    i = 0
    for t in range(nticks):
        sawoff = [False, False, False]
        while i < len(ev) and ev[i][0] <= t:
            _, r, v = ev[i]
            if r in (4, 11, 18):
                vi = (r - 4) // 7
                if (v & 1) == 0:
                    sawoff[vi] = True
                elif sawoff[vi] or (cur[r] & 1) == 0:
                    pass
                if (v & 1) and sawoff[vi] and (cur[r] & 1) == 0:
                    retrig[t, vi] = 1
            cur[r] = v
            i += 1
        R[t] = cur
    return R, retrig


@njit(cache=True)
def _render_chip(R, retrig, gains, out, cyc_per_sample, spt, rate, fc_lo_hz, fc_hi_hz):
    nt = R.shape[0]
    acc = np.zeros(3)                    # 24-bit phase accumulators (float)
    lfsr = np.array([0x7FFFF8, 0x7FFFF8, 0x7FFFF8], dtype=np.int64)
    env = np.zeros(3)                    # 0..255
    state = np.zeros(3, dtype=np.int64)  # 0 attack, 1 decay/sustain, 2 release
    prevgate = np.zeros(3, dtype=np.int64)
    ratecnt = np.zeros(3)
    lp = 0.0
    bp = 0.0
    n = 0
    for t in range(nt):
        for v in range(3):
            ctrl = R[t, 4 + 7 * v]
            g = ctrl & 1
            if retrig[t, v] == 1 or (g == 1 and prevgate[v] == 0):
                state[v] = 0
            elif g == 0 and prevgate[v] == 1:
                state[v] = 2
            prevgate[v] = g
        fc = (R[t, 21] & 7) | (R[t, 22] << 3)          # 11-bit cutoff
        res = (R[t, 23] >> 4) & 15
        route = R[t, 23] & 7
        mode = (R[t, 24] >> 4) & 7                      # bit0 LP, bit1 BP, bit2 HP
        vol = (R[t, 24] & 15) / 15.0
        v3off = (R[t, 24] >> 7) & 1
        fhz = fc_lo_hz + (fc_hi_hz - fc_lo_hz) * (fc / 2047.0)
        # FIX 2026-11-07: the Chamberlin SVF is unstable when f > 2 - q (high cutoff + low resonance:
        # Enola Gay's renders ran to infinity -> unplayable WAVs). Now: 2x oversampled filter, f clamped
        # below the stability limit.
        # was: f = 2.0 * np.sin(np.pi * fhz / 44100.0); if f > 1.2: f = 1.2  (one SVF step per sample)
        q = 1.0 / (0.707 + res / 15.0 * 1.6)           # damping
        f = 2.0 * np.sin(np.pi * fhz / 88200.0)
        if f > 0.9 * (2.0 - q):
            f = 0.9 * (2.0 - q)
        for s in range(spt):
            direct = 0.0
            filt_in = 0.0
            for v in range(3):
                b = 7 * v
                freq = R[t, b] | (R[t, b + 1] << 8)
                pw = (R[t, b + 2] | (R[t, b + 3] << 8)) & 0xFFF
                ctrl = R[t, b + 4]
                ad = R[t, b + 5]
                sr_ = R[t, b + 6]
                old = acc[v]
                if ctrl & 8:                            # TEST bit
                    acc[v] = 0.0
                else:
                    acc[v] = (acc[v] + freq * cyc_per_sample) % 16777216.0
                # noise LFSR clocked on bit 19 rising
                if (int(old) & 0x80000) == 0 and (int(acc[v]) & 0x80000) != 0:
                    bit = ((lfsr[v] >> 22) ^ (lfsr[v] >> 17)) & 1
                    lfsr[v] = ((lfsr[v] << 1) | bit) & 0x7FFFFF
                a12 = int(acc[v]) >> 12
                wv = 4095
                any_w = False
                if ctrl & 0x10:                         # triangle
                    tri = a12 << 1
                    if a12 & 0x800:
                        tri = tri ^ 0xFFF
                    tri &= 0xFFF
                    wv &= tri
                    any_w = True
                if ctrl & 0x20:                         # saw
                    wv &= a12
                    any_w = True
                if ctrl & 0x40:                         # pulse
                    pv = 4095 if a12 >= pw else 0
                    wv &= pv
                    any_w = True
                if ctrl & 0x80:                         # noise
                    l = lfsr[v]
                    nz = (((l >> 20) & 1) << 11) | (((l >> 18) & 1) << 10) | (((l >> 14) & 1) << 9) | (((l >> 11) & 1) << 8) \
                        | (((l >> 9) & 1) << 7) | (((l >> 5) & 1) << 6) | (((l >> 2) & 1) << 5) | ((l & 1) << 4)
                    wv &= nz
                    any_w = True
                if not any_w:
                    wv = 2048
                # envelope
                st = state[v]
                if st == 0:
                    per = rate[(ad >> 4) & 15]
                elif st == 1:
                    per = rate[ad & 15]
                else:
                    per = rate[sr_ & 15]
                if st != 0:                              # exponential decay/release divider
                    e = env[v]
                    if e < 7:
                        per *= 30.0
                    elif e < 15:
                        per *= 16.0
                    elif e < 27:
                        per *= 8.0
                    elif e < 55:
                        per *= 4.0
                    elif e < 94:
                        per *= 2.0
                ratecnt[v] += cyc_per_sample
                steps = int(ratecnt[v] / per)
                if steps > 0:
                    ratecnt[v] -= steps * per
                    if st == 0:
                        env[v] += steps
                        if env[v] >= 255.0:
                            env[v] = 255.0
                            state[v] = 1
                    elif st == 1:
                        sus = ((sr_ >> 4) & 15) * 17.0
                        if env[v] > sus:
                            env[v] -= steps
                            if env[v] < sus:
                                env[v] = sus
                    else:
                        env[v] -= steps
                        if env[v] < 0.0:
                            env[v] = 0.0
                smp = (wv - 2048) / 2048.0 * (env[v] / 255.0) * gains[v]
                if (route >> v) & 1:
                    filt_in += smp
                elif not (v == 2 and v3off == 1):
                    direct += smp
            # Chamberlin SVF, 2x oversampled (see FIX above)
            for _k in range(2):
                hp = filt_in - lp - q * bp
                bp += f * hp
                lp += f * bp
            fo = 0.0
            if mode & 1:
                fo += lp
            if mode & 2:
                fo += bp
            if mode & 4:
                fo += hp
            out[n] += (direct + fo) * vol
            n += 1


def render_chip(events, nticks, gains=(1.0, 1.0, 1.0), fc_range=(220.0, 12000.0)):
    """Render one SID chip -> mono float array. fc_range: cutoff Hz at FC=0 and FC=2047
    (default ~6581-like floor; 8580 floor would be ~30 Hz)."""
    R, retrig = snapshots(events, nticks)
    out = np.zeros(nticks * SPT)
    _render_chip(R, retrig, np.asarray(gains, dtype=np.float64), out, CYC_PER_SAMPLE, SPT, RATE, fc_range[0], fc_range[1])
    return out


def write_wav(path, chans, peak=0.89):
    """chans: list of (mono_array, pan -1..1, gain). Writes 16-bit stereo WAV, normalised."""
    import soundfile as sf
    n = max(len(c[0]) for c in chans)
    L = np.zeros(n)
    Rr = np.zeros(n)
    for x, pan, g in chans:
        a = np.zeros(n)
        a[:len(x)] = x * g
        L += a * np.sqrt((1 - pan) / 2)
        Rr += a * np.sqrt((1 + pan) / 2)
    st = np.stack([L, Rr], 1)
    assert np.isfinite(st).all(), 'render produced non-finite samples: %s' % path
    st -= st.mean(0)
    m = np.abs(st).max()
    if m > 0:
        st *= peak / m
    sf.write(path, st, SR, subtype='PCM_16')
    return m
