"""Vybe post renderer: branded feed images, carousels and vertical videos from real product photos."""
import json, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

ROOT = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(ROOT, 'fonts', n)
PHOTOS = os.path.join(ROOT, 'photos')

PAPER, INK, STONE, TERRA, SAGE, MUTED = '#F6F4EF', '#141414', '#E8E5DE', '#D94E34', '#4E5D52', '#6B665D'


def font(kind, size):
    return ImageFont.truetype(F({'head': 'Syne-ExtraBold.ttf', 'head2': 'Syne-Bold.ttf', 'body': 'Inter-Medium.otf',
                                 'bodyb': 'Inter-SemiBold.otf', 'ar': 'Cairo-Arabic-Bold.ttf', 'hook': 'Anton-Regular.ttf'}[kind]), size,
                              layout_engine=ImageFont.Layout.RAQM)


def ar_clean(text):
    # the Arabic Cairo subset has no Latin punctuation: use Arabic forms
    import re
    text = re.sub(r'(?<=[0-9٠-٩])\.(?=[0-9٠-٩])', '٫', text)
    text = text.replace('·', '،').replace('.', ' ').replace('  ', ' ').replace(' ،', '،')
    return re.sub(r'[\s،]+$', '', text.strip())


def ar_draw(d, xy, text, size, fill, anchor='ra'):
    text = ar_clean(text)
    stroke = dict(stroke_width=max(2, size // 18), stroke_fill=INK) if fill == PAPER else {}
    d.text(xy, text, font=font('ar', size), fill=fill, anchor=anchor, direction='rtl', language='ar', **stroke)


def photo(name):
    return Image.open(os.path.join(PHOTOS, name + '.jpg')).convert('RGB')


def rounded(img, r):
    m = Image.new('L', img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, *img.size], r, fill=255)
    out = Image.new('RGBA', img.size)
    out.paste(img, (0, 0), m)
    return out


def fit_cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def pill(d, x, y, text, fnt, bg, fg, pad=(22, 12), anchor_right=False):
    w = d.textlength(text, font=fnt)
    bw, bh = w + pad[0] * 2, fnt.size + pad[1] * 2
    if anchor_right:
        x -= bw
    d.rounded_rectangle([x, y, x + bw, y + bh], 14, fill=bg)
    d.text((x + pad[0], y + bh / 2), text, font=fnt, fill=fg, anchor='lm')
    return bw, bh


def wrap(d, text, fnt, maxw):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=fnt) <= maxw:
            cur = t
        else:
            lines.append(cur); cur = w
    lines.append(cur)
    return lines


def header(d, W, tag='DROP 01', dark=False):
    fg = PAPER if dark else INK
    d.text((60, 62), 'VYBE', font=font('head', 54), fill=fg, anchor='lm')
    pill(d, W - 60, 38, tag, font('bodyb', 22), TERRA, '#FFFFFF', anchor_right=True)


def price_text(p):
    return f"{p['price']:.2f} KWD"


# ---------- feed single (1080x1350) ----------
def feed_single(p, headline, headline_ar, out, img_name=None):
    W, H = 1080, 1350
    im = Image.new('RGB', (W, H), PAPER)
    d = ImageDraw.Draw(im)
    header(d, W, p.get('tag') and p['tag'].upper() + ' · DROP 01' or 'DROP 01')
    ph = fit_cover(photo(img_name or p['images'][0]), 960, 860)
    im.paste(rounded(ph, 28), (60, 116), rounded(ph, 28))
    y = 1010
    hf = font('head', 64)
    for line in wrap(d, headline.upper(), hf, 960)[:2]:
        d.text((60, y), line, font=hf, fill=INK)
        y += 70
    ar_draw(d, (W - 60, y + 6), headline_ar, 38, MUTED)
    by = H - 110
    bw, _ = pill(d, 60, by, price_text(p), font('bodyb', 28), INK, PAPER)
    pill(d, 60 + bw + 14, by, 'ORDER ON WHATSAPP', font('bodyb', 28), TERRA, '#FFFFFF')
    im.save(out, quality=95)


# ---------- carousel (1080x1350 slides) ----------
LABELS = {'design': ('The print', 'الطبعة'), 'fdesign': ('Front print', 'الطبعة الأمامية'), 'bdesign': ('Back crest', 'الشعار الخلفي'),
          'sleeve': ('Ribbed cuffs', 'أكمام مضلعة'), 'neck': ('Roomy hood', 'كابيشن واسع'), 'fabric': ('Heavyweight fleece', 'قماش ثقيل ناعم'),
          'Back': ('The back', 'من الخلف')}


def label_for(img):
    for k, v in LABELS.items():
        if img.endswith(k):
            return v
    return ('Detail', 'تفاصيل')


def carousel(p, headline, headline_ar, out_dir, n=4):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    first = os.path.join(out_dir, '01.jpg')
    feed_single(p, headline, headline_ar, first)
    paths.append(first)
    for i, img in enumerate(p['images'][1:n], start=2):
        W, H = 1080, 1350
        im = fit_cover(photo(img), W, H).filter(ImageFilter.UnsharpMask(2, 60, 2))
        d = ImageDraw.Draw(im, 'RGBA')
        d.rectangle([0, H - 260, W, H], fill=(20, 20, 20, 170))
        for yy in range(160):
            d.line([(0, yy), (W, yy)], fill=(20, 20, 20, int(120 * (1 - yy / 160))))
        en, ar = label_for(img)
        d.text((60, H - 200), en.upper(), font=font('head', 60), fill=PAPER)
        ar_draw(d, (W - 60, H - 118), ar, 40, PAPER)
        d.text((60, H - 95), p['name'], font=font('body', 30), fill='#D9D5CB', anchor='lm')
        d.text((60, 70), 'VYBE', font=font('head', 48), fill=PAPER, anchor='lm', stroke_width=0)
        pth = os.path.join(out_dir, f'{i:02d}.jpg'); im.convert('RGB').save(pth, quality=95); paths.append(pth)
    # CTA slide
    W, H = 1080, 1350
    im = Image.new('RGB', (W, H), INK)
    d = ImageDraw.Draw(im)
    header(d, W, dark=True)
    d.text((60, 420), 'HOW TO', font=font('head', 110), fill=PAPER)
    d.text((60, 540), 'ORDER', font=font('head', 110), fill=TERRA)
    ar_draw(d, (W - 60, 700), 'اطلب الحين عبر الواتساب', 52, PAPER)
    rows = [f"{p['name']}  ·  {price_text(p)}", 'Matching lower 3.99 KWD', 'Delivery across Kuwait', 'Order and pay on WhatsApp']
    y = 820
    for r in rows:
        d.text((60, y), r, font=font('body', 36), fill='#D9D5CB'); y += 62
    pill(d, 60, H - 150, 'WHATSAPP  +965 6968 1878', font('bodyb', 32), TERRA, '#FFFFFF', pad=(28, 18))
    pth = os.path.join(out_dir, f'{len(paths)+1:02d}.jpg'); im.save(pth, quality=95); paths.append(pth)
    return paths


# ---------- vertical video (1080x1920) ----------
def _frame_bg(img, W=1080, H=1920):
    bg = fit_cover(img, W, H).filter(ImageFilter.GaussianBlur(40))
    bg = Image.blend(bg, Image.new('RGB', (W, H), INK), 0.35)
    return bg


def video(p, hook, hook_ar, out, secs_per=2.2):
    """Ken-burns slideshow: hook card, product shots, price/CTA end card. Silent (add a trending sound in-app if wanted)."""
    W, H = 1080, 1920
    tmp = tempfile.mkdtemp()
    cards = []
    imgs = p['images'][:4]
    for i, img in enumerate(imgs):
        src = photo(img)
        im = _frame_bg(src)
        ph = fit_cover(src, 1000, 1100)
        im.paste(rounded(ph, 32), (40, 360), rounded(ph, 32))
        d = ImageDraw.Draw(im)
        d.text((W // 2, 150), 'VYBE', font=font('head', 64), fill=PAPER, anchor='mm')
        if i == 0:
            hf = font('head', 66)
            y = 1530
            for line in wrap(d, hook.upper(), hf, 1000)[:3]:
                d.text((W // 2, y), line, font=hf, fill=PAPER, anchor='mm', stroke_width=3, stroke_fill=INK); y += 76
            ar_draw(d, (W // 2, y + 20), hook_ar, 46, PAPER, anchor='mm')
        else:
            en, ar = label_for(img)
            d.text((W // 2, 1530), en.upper(), font=font('head', 72), fill=PAPER, anchor='mm', stroke_width=3, stroke_fill=INK)
            ar_draw(d, (W // 2, 1630), ar, 48, PAPER, anchor='mm')
        pth = os.path.join(tmp, f'{i}.png'); im.save(pth); cards.append(pth)
    # end card
    im = Image.new('RGB', (W, H), PAPER); d = ImageDraw.Draw(im)
    d.text((W // 2, 520), 'VYBE', font=font('head', 150), fill=INK, anchor='mm')
    d.text((W // 2, 760), p['name'].upper(), font=font('head2', 56), fill=INK, anchor='mm')
    d.text((W // 2, 860), price_text(p), font=font('head', 96), fill=TERRA, anchor='mm')
    ar_draw(d, (W // 2, 1000), 'اطلب عبر الواتساب · توصيل لكل الكويت', 46, INK, anchor='mm')
    d.rounded_rectangle([140, 1120, W - 140, 1240], 20, fill=INK)
    d.text((W // 2, 1180), 'WHATSAPP +965 6968 1878', font=font('bodyb', 40), fill=PAPER, anchor='mm')
    d.text((W // 2, 1330), 'Delivery across Kuwait · Order on WhatsApp', font=font('body', 32), fill=MUTED, anchor='mm')
    pth = os.path.join(tmp, 'end.png'); im.save(pth); cards.append(pth)
    return cards_to_video(cards, out, secs_per)


def cards_to_video(cards, out, secs_per=2.2):
    """Ken-burns each still card (the last one is held 0.6 s longer), crossfade, add a silent audio track."""
    W, H = 1080, 1920
    tmp = tempfile.mkdtemp()
    fps, parts = 30, []
    for i, c in enumerate(cards):
        dur = secs_per + (0.6 if i == len(cards) - 1 else 0)
        n = int(dur * fps)
        zoom = "min(zoom+0.0009,1.08)" if i % 2 == 0 else "if(eq(on,0),1.08,max(zoom-0.0009,1))"
        seg = os.path.join(tmp, f'seg{i}.mp4')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', c, '-vf',
                        f"scale=2160:-1,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={fps},format=yuv420p",
                        '-t', str(dur), '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', seg], check=True)
        parts.append(seg)
    # crossfade chain
    inputs, filt, last, off = [], '', '0:v', 0
    for p_ in parts:
        inputs += ['-i', p_]
    durs = [secs_per] * (len(parts) - 1) + [secs_per + 0.6]
    xf = 0.35
    acc = durs[0]
    for i in range(1, len(parts)):
        off = acc - xf
        filt += f"[{last}][{i}:v]xfade=transition=fade:duration={xf}:offset={off:.2f}[v{i}];"
        last = f'v{i}'
        acc = off + durs[i]
    # silent AAC track so platforms accept the file everywhere
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', *inputs, '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo',
           '-filter_complex', filt.rstrip(';'), '-map', f'[{last}]', '-map', f'{len(parts)}:a', '-shortest',
           '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags', '+faststart', out]
    subprocess.run(cmd, check=True)
    return out


def load_catalog():
    return json.load(open(os.path.join(ROOT, 'products.json')))
