"""Build the media and captions for one day (or a range) from content/*.json.

Usage: python build.py 2026-12-08            # one day
       python build.py 2026-12-08 2026-12-14 # range
Output: out/<date>/{ig_*.jpg|ig.mp4, tiktok.mp4, caption_ig.txt, caption_tt.txt, post.json}
"""
import datetime as dt, glob, json, os, sys
import render

ROOT = os.path.dirname(os.path.abspath(__file__))
TAGS_IG = '#vybe #wearvybe #kuwait #q8 #kuwaitstreetwear #streetwearkuwait #hoodie #hoodies #الكويت #ستريت_وير #هودي #موضة_الكويت'
TAGS_TT = '#vybe #kuwait #q8 #hoodie #streetwear #الكويت #هودي #fyp'


def load_days():
    days = {}
    for f in sorted(glob.glob(os.path.join(ROOT, 'content', '*.json'))):
        for d in json.load(open(f))['days']:
            days[d['date']] = d
    return days


def captions(day, p, brand):
    price = f"{p['price']:.2f} KWD"
    wa = f"wa.me/{brand['whatsapp']}"
    body = (f"{day['caption']}\n\n{day['caption_ar']}\n\n"
            f"{p['name']} · {price}\n"
            f"Order on WhatsApp / اطلب عبر الواتساب: {wa}\n"
            f"Delivery across Kuwait · توصيل لكل الكويت\n")
    ig = body + "\n" + TAGS_IG
    tt = (f"{day['hook']} | {day['hook_ar']}\n{p['name']} · {price}\n"
          f"Order on WhatsApp: +{brand['whatsapp'][:3]} {brand['whatsapp'][3:]}\n" + TAGS_TT)
    return ig, tt[:2200]


def build(date):
    cat = render.load_catalog()
    prods = {p['id']: p for p in cat['products']}
    day = load_days().get(date)
    if not day:
        print(f'{date}: no content planned'); return None
    p = prods[day['product']]
    out = os.path.join(ROOT, 'out', date)
    os.makedirs(out, exist_ok=True)
    vid = os.path.join(out, 'video.mp4')
    render.video(p, day['hook'], day['hook_ar'], vid)
    ig_media = []
    if day['ig_format'] == 'single':
        f = os.path.join(out, 'ig_01.jpg'); render.feed_single(p, day['headline'], day['headline_ar'], f); ig_media = [f]
    elif day['ig_format'] == 'carousel':
        ig_media = render.carousel(p, day['headline'], day['headline_ar'], out)
        for i, f in enumerate(ig_media, 1):
            n = os.path.join(out, f'ig_{i:02d}.jpg'); os.replace(f, n); ig_media[i - 1] = n
    else:
        ig_media = [vid]
    ig_cap, tt_cap = captions(day, p, cat['brand'])
    open(os.path.join(out, 'caption_ig.txt'), 'w').write(ig_cap)
    open(os.path.join(out, 'caption_tt.txt'), 'w').write(tt_cap)
    meta = dict(date=date, product=p['id'], ig_format=day['ig_format'],
                ig_media=[os.path.relpath(m, ROOT) for m in ig_media], tiktok_video=os.path.relpath(vid, ROOT),
                caption_ig=ig_cap, caption_tt=tt_cap)
    json.dump(meta, open(os.path.join(out, 'post.json'), 'w'), ensure_ascii=False, indent=1)
    print(f'{date}: built {day["ig_format"]} for {p["name"]}')
    return meta


if __name__ == '__main__':
    a = sys.argv[1] if len(sys.argv) > 1 else (dt.datetime.utcnow() + dt.timedelta(hours=3)).date().isoformat()
    b = sys.argv[2] if len(sys.argv) > 2 else a
    d = dt.date.fromisoformat(a)
    while d <= dt.date.fromisoformat(b):
        build(d.isoformat()); d += dt.timedelta(days=1)
