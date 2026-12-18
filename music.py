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


def pick(date):
    files = sorted(f for f in os.listdir(DIR) if f.startswith('track_'))
    return os.path.join(DIR, files[int(hashlib.md5(date.encode()).hexdigest(), 16) % len(files)])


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
