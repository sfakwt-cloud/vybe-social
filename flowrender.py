"""Posts built from the Google Flow brand shoot in flow/ (photos, flat lays, videos).

Image names are relative to flow/ without extension, e.g. 'flatlays/flatlay-red-1' or 'photos/via-cafe-1'.
Video names are relative to flow/videos/ without extension, e.g. 'via-cafe'.
"""
import os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from render import (font, ar_draw, wrap, pill, rounded, cards_to_video, PAPER, INK, TERRA, MUTED)

ROOT = os.path.dirname(os.path.abspath(__file__))
FLOW = os.path.join(ROOT, 'flow')
WA = 'WHATSAPP  +965 6968 1878'


def load(name):
    return Image.open(os.path.join(FLOW, name + '.jpg')).convert('RGB')


def _shade(d, W, y0, y1, a0, a1):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0 - 1)
        d.line([(0, y), (W, y)], fill=(20, 20, 20, int(a0 + (a1 - a0) * t)))


def slide(name, out, headline=None, headline_ar=None, price=None):
    """Full-bleed 1080x1350 photo with the VYBE mark; optional headline + price band at the bottom."""
    W, H = 1080, 1350
    im = ImageOps.fit(load(name), (W, H), Image.LANCZOS, centering=(0.5, 0.5)).filter(ImageFilter.UnsharpMask(1.5, 50, 2))
    d = ImageDraw.Draw(im, 'RGBA')
    _shade(d, W, 0, 150, 110, 0)
    d.text((56, 66), 'VYBE', font=font('head', 46), fill=PAPER, anchor='lm')
    if headline:
        _shade(d, W, H - 420, H, 0, 205)
        hf = font('head', 62)
        lines = wrap(d, headline.upper(), hf, 960)[:2]
        y = H - 150 - 70 * len(lines) - (54 if headline_ar else 0)
        for line in lines:
            d.text((60, y), line, font=hf, fill=PAPER); y += 70
        if headline_ar:
            ar_draw(d, (W - 60, y + 4), headline_ar, 38, '#E9E5DC')
        if price:
            pill(d, 60, H - 104, price, font('bodyb', 28), PAPER, INK)
    im.convert('RGB').save(out, quality=93)
    return out


def cta_slide(product_line, out):
    W, H = 1080, 1350
    im = Image.new('RGB', (W, H), INK)
    d = ImageDraw.Draw(im)
    d.text((60, 62), 'VYBE', font=font('head', 54), fill=PAPER, anchor='lm')
    d.text((60, 400), 'HOW TO', font=font('head', 110), fill=PAPER)
    d.text((60, 520), 'ORDER', font=font('head', 110), fill=TERRA)
    ar_draw(d, (W - 60, 690), 'اطلب الحين عبر الواتساب', 52, PAPER)
    y = 810
    for r in [product_line, 'Matching lower 3.99 KWD', 'Delivery across Kuwait', 'Order and pay on WhatsApp']:
        d.text((60, y), r, font=font('body', 36), fill='#D9D5CB'); y += 62
    pill(d, 60, H - 150, WA, font('bodyb', 32), TERRA, '#FFFFFF', pad=(28, 18))
    im.save(out, quality=93)
    return out


def end_card(title, price, path):
    W, H = 1080, 1920
    im = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(im)
    d.text((W // 2, 560), 'VYBE', font=font('head', 150), fill=INK, anchor='mm')
    d.text((W // 2, 790), title.upper(), font=font('head2', 52), fill=INK, anchor='mm')
    lines = [l.strip() for l in price.split('·')]
    size = 80
    if len(lines) == 2 and not lines[0].lower().startswith('1 '):
        lines[0] = '1 for ' + lines[0]
    for i, l in enumerate(lines):
        size = 80
        size = 120
        while size > 50 and d.textlength(l.upper(), font=font('hook', size)) > W - 140:
            size -= 6
        d.text((W // 2, 930 + i * 125 - (len(lines) - 1) * 20), l.upper(), font=font('hook', size), fill=TERRA, anchor='mm')
    ar_draw(d, (W // 2, 1040 + 130 * (len(lines) > 1)), 'اطلب عبر الواتساب · توصيل لكل الكويت', 46, INK, anchor='mm')
    d.rounded_rectangle([140, 1160 + 130 * (len(lines) > 1), W - 140, 1280 + 130 * (len(lines) > 1)], 20, fill=INK)
    d.text((W // 2, 1220 + 130 * (len(lines) > 1)), 'WHATSAPP +965 6968 1878', font=font('bodyb', 40), fill=PAPER, anchor='mm')
    d.text((W // 2, 1370 + 130 * (len(lines) > 1)), 'Delivery across Kuwait · Order on WhatsApp', font=font('body', 32), fill=MUTED, anchor='mm')
    im.save(path)
    return path


def _source(n, W=1080, H=1920):
    """A photo name, or 'combo:a+b' (two photos side by side) or 'grid:a+b+...' (catalog grid)."""
    if n.startswith('combo:') or n.startswith('grid:'):
        parts = n.split(':', 1)[1].split('+')
        cols = 2 if n.startswith('combo:') or len(parts) <= 4 else 3
        rows = -(-len(parts) // cols)
        cw, ch = 1000 // cols, (1000 if n.startswith('combo:') else 1340) // rows
        im = Image.new('RGB', (cols * cw, rows * ch), PAPER)
        for i, p_ in enumerate(parts):
            t = ImageOps.fit(load(p_), (cw - 8, ch - 8), Image.LANCZOS)
            im.paste(t, ((i % cols) * cw + 4, (i // cols) * ch + 4))
        return im
    return load(n)


def slideshow(names, hook, hook_ar, title, price, out, secs_per=2.4, labels=None):
    """1080x1920 video: each photo whole on a blurred copy of itself, hook on the first frame, order card last.
    labels: optional per-slide [english, arabic] text shown as a big trend-style label."""
    W, H = 1080, 1920
    tmp = tempfile.mkdtemp()
    cards = []
    for i, n in enumerate(names):
        src = _source(n)
        bg = ImageOps.fit(src, (W, H), Image.LANCZOS).filter(ImageFilter.GaussianBlur(40))
        im = Image.blend(bg, Image.new('RGB', (W, H), INK), 0.35)
        pw = 1000; ph = int(src.height * pw / src.width)
        ph = min(ph, 1340)
        pic = ImageOps.fit(src, (pw, ph), Image.LANCZOS)
        im.paste(rounded(pic, 30), (40, 250), rounded(pic, 30))
        d = ImageDraw.Draw(im)
        d.text((W // 2, 150), 'VYBE', font=font('head', 64), fill=PAPER, anchor='mm')
        lab = labels[i] if labels and i < len(labels) else None
        if i == 0:
            sz = 104
            while sz > 64 and len(wrap(d, hook.upper(), font('hook', sz), 980)) > 2:
                sz -= 6
            hf = font('hook', sz); y = 400
            for line in wrap(d, hook.upper(), hf, 980)[:2]:
                d.text((W // 2, y), line, font=hf, fill=PAPER, anchor='mm', stroke_width=6, stroke_fill=INK); y += sz + 8
            ar_draw(d, (W // 2, y + 20), hook_ar, 52, PAPER, anchor='mm')
            ar_y = y + 20
        if lab and lab[0]:
            lf = font('hook', 84)
            tw = d.textlength(lab[0].upper(), font=lf)
            ly = 1400
            d.rounded_rectangle([W // 2 - tw / 2 - 36, ly - 62, W // 2 + tw / 2 + 36, ly + 62], 24, fill=TERRA)
            d.text((W // 2, ly), lab[0].upper(), font=lf, fill=PAPER, anchor='mm')
            if len(lab) > 1 and lab[1]:
                ar_draw(d, (W // 2, ly + 105), lab[1], 50, PAPER, anchor='mm')
        pth = os.path.join(tmp, f'{i}.png'); im.save(pth); cards.append(pth)
    cards.append(end_card(title, price, os.path.join(tmp, 'end.png')))
    return cards_to_video(cards, out, secs_per)


def reel(video, title, price, out, end_secs=2.5):
    """Flow clip upscaled to 1080x1920 with the order card added at the end (clip audio kept)."""
    tmp = tempfile.mkdtemp()
    card = end_card(title, price, os.path.join(tmp, 'end.png'))
    src = os.path.join(FLOW, 'videos', video + '.mp4')
    filt = ("[0:v]scale=1080:1920:flags=lanczos,setsar=1,fps=30,format=yuv420p[a];"
            f"[1:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p,trim=duration={end_secs}[b];"
            "[0:a]aresample=44100,aformat=channel_layouts=stereo[x];"
            f"[2:a]atrim=duration={end_secs}[y];"
            "[a][x][b][y]concat=n=2:v=1:a=1[v][au]")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src, '-loop', '1', '-i', card,
                    '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-filter_complex', filt,
                    '-map', '[v]', '-map', '[au]', '-c:v', 'libx264', '-preset', 'medium', '-crf', '20',
                    '-c:a', 'aac', '-movflags', '+faststart', out], check=True)
    return out


def drop(names, hook, hook_ar, title, price, out, bpm=128):
    """'Drop dump' reel (the format of top hoodie-shop reels): full-screen photos, hard cuts on the beat that
    speed up (4 beats, then 2, then 1), a short hook on the first shot only, order card at the end."""
    W, H = 1080, 1920
    beat = 60 / bpm
    tmp = tempfile.mkdtemp()
    segs = []
    for i, n in enumerate(names):
        im = ImageOps.fit(_source(n), (W, H), Image.LANCZOS, centering=(0.5, 0.45)).filter(ImageFilter.UnsharpMask(1.2, 40, 2))
        if i == 0 and hook:
            d = ImageDraw.Draw(im)
            sz = 110
            while sz > 64 and len(wrap(d, hook.upper(), font('hook', sz), 960)) > 2:
                sz -= 6
            y = 420
            for line in wrap(d, hook.upper(), font('hook', sz), 960)[:2]:
                d.text((W // 2, y), line, font=font('hook', sz), fill=PAPER, anchor='mm', stroke_width=7, stroke_fill=INK); y += sz + 8
            ar_draw(d, (W // 2, y + 24), hook_ar, 56, PAPER, anchor='mm')
        p = os.path.join(tmp, f'{i}.png'); im.save(p)
        beats = 4 if i == 0 else 2 if i <= 3 else 1
        segs.append((p, beats * beat))
    segs.append((end_card(title, price, os.path.join(tmp, 'end.png')), 4 * beat))
    lst = os.path.join(tmp, 'list.txt')
    with open(lst, 'w') as f:
        for p, dur in segs:
            f.write(f"file '{p}'\nduration {dur:.4f}\n")
        f.write(f"file '{segs[-1][0]}'\n")
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo',
                    '-vf', f'scale={W}:{H},setsar=1,fps=30,format=yuv420p', '-shortest',
                    '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-c:a', 'aac', '-movflags', '+faststart', out], check=True)
    return out
