"""Original, royalty-free background music for Vybe videos, synthesised from scratch (no samples).

python music.py        -> writes music/track_*.m4a (4 upbeat loops, ~32 s each)
add_music(video, date) -> replaces/underlays the video's audio with a track picked by date
"""
import hashlib, os, subprocess, tempfile, wave
import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(ROOT, 'music')
SR = 44100

# name, bpm, root midi note, minor-key chord roots (semitones from root), swing
TRACKS = [
    ('deep_house', 122, 45, [0, 8, 3, 10]),   # A minor: i VI III VII
    ('lofi_glow', 92, 48, [0, 5, 8, 7]),      # C minor: i iv VI V
    ('night_drive', 116, 43, [0, 10, 8, 10]), # G minor
    ('sunset_pop', 104, 50, [0, 8, 3, 10]),   # D minor
]


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def lowpass(x, k):
    if k <= 1:
        return x
    return np.convolve(x, np.ones(k) / k, mode='same')


def env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-t / r)
    return e


def saw(f, n, detune=0.0):
    t = np.arange(n) / SR
    return sum(2 * ((t * f * (1 + d)) % 1) - 1 for d in (-detune, 0, detune)) / 3


def kick(n):
    t = np.arange(n) / SR
    f = 50 + 90 * np.exp(-t * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)


def hat(n, rng):
    x = rng.standard_normal(n)
    x = x - lowpass(x, 6)
    return x * np.exp(-np.arange(n) / SR * 60) * 0.35


def clap(n, rng):
    x = rng.standard_normal(n)
    x = lowpass(x, 3) - lowpass(x, 30)
    return x * np.exp(-np.arange(n) / SR * 18) * 0.6


def make(name, bpm, root, prog, secs=32, seed=1):
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    n = int(secs * SR)
    mix = np.zeros((n, 2))
    bar = 4 * beat
    nb = int(secs / beat)
    def add(sig, start, pan=0.0, vol=1.0):
        i = int(start * SR)
        if i >= n:
            return
        sig = sig[: n - i] * vol
        mix[i:i + len(sig), 0] += sig * (1 - max(pan, 0))
        mix[i:i + len(sig), 1] += sig * (1 + min(pan, 0))
    lofi = bpm < 100
    for b in range(nb):
        t0 = b * beat
        add(kick(int(0.4 * SR)), t0, vol=0.9 if not lofi or b % 2 == 0 else 0.0)
        if lofi and b % 4 == 3:
            add(kick(int(0.3 * SR)), t0 + beat * 0.5, vol=0.6)
        if b % 2 == 1:
            add(clap(int(0.3 * SR), rng), t0, vol=0.5)
        add(hat(int(0.08 * SR), rng), t0 + beat / 2 + (0.03 if lofi else 0), pan=0.3, vol=0.7)
        if not lofi:
            add(hat(int(0.04 * SR), rng), t0 + beat * 0.25, pan=-0.3, vol=0.25)
            add(hat(int(0.04 * SR), rng), t0 + beat * 0.75, pan=-0.3, vol=0.25)
    for bi in range(int(secs / bar) + 1):
        r = root + prog[bi % len(prog)]
        t0 = bi * bar
        # bass: offbeat eighths
        for k in range(8):
            if k % 2 == 1 or lofi:
                L = int(beat / 2 * SR * 0.9)
                s = lowpass(saw(midi(r - 12), L), 12) * env(L, 0.003, 0.18)
                add(s, t0 + k * beat / 2, vol=0.55)
        # chord stabs / pads (minor triad + 7th)
        chord = [r + 12, r + 15, r + 19, r + 22]
        if lofi:
            L = int(bar * SR)
            pad = sum(lowpass(saw(midi(c), L, 0.004), 40) for c in chord) / 4
            pad *= np.minimum(1, np.arange(L) / (0.3 * SR)) * np.exp(-np.arange(L) / SR / 3)
            add(pad, t0, vol=0.5)
        else:
            for k in (1.5, 3.5) if bi % 2 else (0.5, 2.5, 3.5):
                L = int(0.35 * SR)
                st = sum(lowpass(saw(midi(c), L, 0.006), 8) for c in chord) / 4
                add(st * env(L, 0.004, 0.12), t0 + k * beat, pan=0.2 if k > 2 else -0.2, vol=0.45)
        # simple melody pluck on the top of the chord
        for k, step in enumerate([0, 3, 7, 10, 7, 3, 12, 10]):
            if rng.random() < 0.55:
                L = int(0.25 * SR)
                nn = r + 24 + step
                pl = np.sin(2 * np.pi * midi(nn) * np.arange(L) / SR) * env(L, 0.002, 0.09)
                add(pl, t0 + k * beat / 2, pan=0.4 * (1 if k % 2 else -1), vol=0.18)
    # sidechain-ish pump for house tracks
    if not lofi:
        ph = (np.arange(n) / SR % beat) / beat
        pump = 0.55 + 0.45 * np.minimum(1, ph * 4)
        mix[:, :] *= pump[:, None] ** 0.5
    mix /= np.percentile(np.abs(mix), 99.5) + 1e-9
    mix = np.tanh(mix * 1.2)  # gentle limiter so it sounds full on phone speakers
    mix *= 0.89 / (np.max(np.abs(mix)) + 1e-9)
    fade = int(1.0 * SR)
    mix[:fade] *= np.linspace(0, 1, fade)[:, None]
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    os.makedirs(DIR, exist_ok=True)
    wav = os.path.join(tempfile.mkdtemp(), name + '.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype('<i2').tobytes())
    out = os.path.join(DIR, f'track_{name}.m4a')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-c:a', 'aac', '-b:a', '192k', out], check=True)
    return out


TREND = ['phonk', 'afro_house', 'jersey_club', 'uk_garage', 'deep_house', 'sunset_pop', 'night_drive']


BPM = {'phonk': 128, 'jersey_club': 142, 'afro_house': 122, 'uk_garage': 132, 'deep_house': 122,
       'lofi_glow': 92, 'night_drive': 116, 'sunset_pop': 104}


def bpm(date):
    return BPM[os.path.basename(pick(date))[6:-4]]


def pick(date):
    """A different track each day, rotating through the trend-style tracks first."""
    import datetime as dt
    i = dt.date.fromisoformat(date).toordinal()
    return os.path.join(DIR, f'track_{TREND[(i + 1) % len(TREND)]}.m4a')


def add_music(video, date, keep_clip_audio=0.25):
    """Lay a Vybe track under the video (clip's own sound kept quietly), fading out at the end."""
    track = pick(date)
    dur = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video],
                               capture_output=True, text=True, check=True).stdout.strip())
    tmp = video + '.music.mp4'
    filt = (f"[1:a]atrim=0:{dur},afade=t=in:d=0.4,afade=t=out:st={max(dur - 1.2, 0)}:d=1.2,volume=0.9[m];"
            f"[0:a]volume={keep_clip_audio}[c];[c][m]amix=inputs=2:duration=first:normalize=0[a]")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', video, '-stream_loop', '-1', '-i', track,
                    '-filter_complex', filt, '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac',
                    '-b:a', '192k', '-movflags', '+faststart', tmp], check=True)
    os.replace(tmp, video)
    return track


if __name__ == '__main__':
    for i, (name, bpm, root, prog) in enumerate(TRACKS):
        print(make(name, bpm, root, prog, seed=i + 1))


# ---- trend-style tracks (the genres behind most fashion TikToks/Reels right now) ----

def _sq(f, n):
    t = np.arange(n) / SR
    return np.sign(np.sin(2 * np.pi * f * t))


def _808(f0, n, glide_to=None):
    t = np.arange(n) / SR
    f = np.full(n, f0) if glide_to is None else f0 + (glide_to - f0) * np.minimum(1, t / 0.12)
    f = f * (1 + 1.5 * np.exp(-t * 40))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    return np.tanh(x * 2.5)


def _cowbell(f, n):
    t = np.arange(n) / SR
    x = (_sq(f, n) + _sq(f * 1.48, n)) * 0.5
    return lowpass(x, 3) * np.exp(-t * 14)


def _tom(f, n):
    t = np.arange(n) / SR
    ff = f * (1 + 0.6 * np.exp(-t * 30))
    return np.sin(2 * np.pi * np.cumsum(ff) / SR) * np.exp(-t * 9)


def _log(f, n):
    t = np.arange(n) / SR
    ff = f * (1 + 0.8 * np.exp(-t * 25))
    x = np.sin(2 * np.pi * np.cumsum(ff) / SR) + 0.3 * np.sin(4 * np.pi * np.cumsum(ff) / SR)
    return np.tanh(1.8 * x * np.exp(-t * 6))


def _mallet(f, n):
    t = np.arange(n) / SR
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 30)) * np.exp(-t * 8)


def _finish(name, mix):
    n = len(mix)
    mix /= np.percentile(np.abs(mix), 99.5) + 1e-9
    mix = np.tanh(mix * 1.3)
    mix *= 0.89 / (np.max(np.abs(mix)) + 1e-9)
    fade = int(0.8 * SR)
    mix[-fade:] *= np.linspace(1, 0, fade)[:, None]
    os.makedirs(DIR, exist_ok=True)
    wav = os.path.join(tempfile.mkdtemp(), name + '.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype('<i2').tobytes())
    out = os.path.join(DIR, f'track_{name}.m4a')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', wav, '-c:a', 'aac', '-b:a', '192k', out], check=True)
    return out


def make_trend(style, secs=32, seed=7):
    rng = np.random.default_rng(seed)
    bpm = {'phonk': 128, 'jersey_club': 142, 'afro_house': 122, 'uk_garage': 132}[style]
    beat = 60 / bpm; s16 = beat / 4
    n = int(secs * SR); mix = np.zeros((n, 2))
    def add(sig, start, pan=0.0, vol=1.0):
        i = int(start * SR)
        if i >= n: return
        sig = sig[: n - i] * vol
        mix[i:i + len(sig), 0] += sig * (1 - max(pan, 0)); mix[i:i + len(sig), 1] += sig * (1 + min(pan, 0))
    bars = int(secs / (4 * beat)) + 1
    root = {'phonk': 37, 'jersey_club': 41, 'afro_house': 45, 'uk_garage': 43}[style]
    prog = {'phonk': [0, 0, 3, 1], 'jersey_club': [0, 8, 3, 10], 'afro_house': [0, 5, 3, 7], 'uk_garage': [0, 8, 10, 5]}[style]
    for b in range(bars):
        t0 = b * 4 * beat; r = root + prog[b % 4]
        if style == 'phonk':
            for k in (0, 6, 10):
                add(_808(midi(r), int(0.45 * SR), midi(r - 2) if k == 10 else None), t0 + k * s16, vol=0.9)
            add(kick(int(0.25 * SR)), t0, vol=0.6)
            for k in (4, 12): add(clap(int(0.25 * SR), rng), t0 + k * s16, vol=0.7)
            for k in range(16):
                add(hat(int(0.03 * SR), rng), t0 + k * s16, pan=0.2, vol=0.35 if k % 2 else 0.5)
                if b % 2 and k in (13, 14, 15):
                    add(hat(int(0.02 * SR), rng), t0 + k * s16 + s16 / 2, pan=0.2, vol=0.3)
            mel = [0, 0, 7, 0, 5, 0, 3, 5, 0, 0, 7, 0, 10, 7, 5, 3]
            for k, st in enumerate(mel):
                if k % 4 != 1:
                    add(_cowbell(midi(r + 36 + st), int(0.14 * SR)), t0 + k * s16, pan=-0.2, vol=0.28)
        elif style == 'jersey_club':
            for k in (0, 3, 6, 8, 10, 13, 14) if b % 2 == 0 else (0, 3, 6, 8, 11, 12, 14):
                add(kick(int(0.22 * SR)), t0 + k * s16, vol=0.85)
            for k in (4, 12): add(clap(int(0.3 * SR), rng), t0 + k * s16, vol=0.75)
            for k in range(16):
                if k % 2: add(hat(int(0.03 * SR), rng), t0 + k * s16, pan=0.3, vol=0.35)
            chord = [r + 24, r + 27, r + 31]
            for k in (0, 3, 6, 10, 12):
                L = int(0.18 * SR)
                st = sum(lowpass(saw(midi(c), L, 0.01), 5) for c in chord) / 3
                add(st * env(L, 0.003, 0.08), t0 + k * s16, pan=0.25 if k % 2 else -0.25, vol=0.45)
            add(lowpass(saw(midi(r), int(4 * beat * SR)), 20) * 0.3, t0, vol=0.6)
        elif style == 'afro_house':
            for k in range(4): add(kick(int(0.35 * SR)), t0 + k * beat, vol=0.8)
            for k in (4, 12): add(clap(int(0.2 * SR), rng), t0 + k * s16, vol=0.35)
            for k in range(16):
                add(hat(int(0.05 * SR), rng), t0 + k * s16, pan=-0.35, vol=0.45 if k % 4 == 2 else 0.22)
            for k, f in ((3, 220), (6, 165), (7, 196), (11, 220), (14, 147)):
                add(_tom(f, int(0.25 * SR)), t0 + k * s16, pan=0.4, vol=0.35)
            for k, st in ((0, 0), (3, 0), (6, 7), (10, 5), (12, 3)):
                add(_log(midi(r - 12 + st), int(0.3 * SR)), t0 + k * s16, vol=0.55)
            for k, st in enumerate([12, 15, 19, 22, 19, 15, 24, 19]):
                if rng.random() < 0.7:
                    add(_mallet(midi(r + 12 + st), int(0.3 * SR)), t0 + k * 2 * s16 + s16, pan=0.3 * (-1) ** k, vol=0.22)
        else:  # uk_garage 2-step
            sw = s16 * 0.18
            for k in (0, 10): add(kick(int(0.3 * SR)), t0 + k * s16, vol=0.85)
            for k in (4, 12): add(clap(int(0.3 * SR), rng), t0 + k * s16, vol=0.7)
            for k in range(16):
                add(hat(int(0.04 * SR), rng), t0 + k * s16 + (sw if k % 2 else 0), pan=0.3, vol=0.3 if k % 2 else 0.4)
            chord = [r + 12, r + 15, r + 19, r + 22, r + 26]
            for k in (2, 7, 11):
                L = int(0.25 * SR)
                st = sum(np.sin(2 * np.pi * midi(c) * np.arange(L) / SR) + 0.3 * saw(midi(c), L) for c in chord) / 5
                add(st * env(L, 0.004, 0.12), t0 + k * s16 + sw, pan=-0.2, vol=0.5)
            for k in (0, 3, 8, 11, 14):
                L = int(0.3 * SR)
                add(np.sin(2 * np.pi * midi(r - 12) * np.arange(L) / SR) * env(L, 0.005, 0.2), t0 + k * s16, vol=0.8)
    ph = (np.arange(n) / SR % beat) / beat
    if style != 'phonk':
        mix *= (0.6 + 0.4 * np.minimum(1, ph * 4))[:, None] ** 0.5
    return _finish(style, mix)
