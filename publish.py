"""Publish one built day (out/<date>/post.json) to Instagram and TikTok.

Env:
  MEDIA_BASE_URL     public URL where out/ is served (GitHub Pages), e.g. https://<user>.github.io/vybe-social
  IG_USER_ID, IG_ACCESS_TOKEN                      Instagram API with Instagram Login (long-lived token)
  TT_CLIENT_KEY, TT_CLIENT_SECRET, TT_REFRESH_TOKEN TikTok Content Posting API
  TT_PRIVACY         optional override; default = PUBLIC_TO_EVERYONE if allowed, else SELF_ONLY
  DRY_RUN=1          print what would be posted, post nothing
Writes new tokens (if refreshed) to tokens.out so the workflow can save them back as secrets.
"""
import json, os, sys, time
import requests

ROOT = os.path.dirname(os.path.abspath(__file__))
IG = 'https://graph.instagram.com/v21.0'
TT = 'https://open.tiktokapis.com/v2'
DRY = os.environ.get('DRY_RUN') == '1'
new_tokens = {}


def ok(r):
    if r.status_code >= 400:
        raise RuntimeError(f'{r.request.method} {r.url.split("?")[0]} -> {r.status_code}: {r.text[:500]}')
    return r.json()


# ---------------- Instagram ----------------
def ig_refresh(token):
    j = ok(requests.get(f'{IG.rsplit("/", 1)[0]}/refresh_access_token',
                        params={'grant_type': 'ig_refresh_token', 'access_token': token}))
    new_tokens['IG_ACCESS_TOKEN'] = j['access_token']
    return j['access_token']


def ig_wait(cid, token, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = ok(requests.get(f'{IG}/{cid}', params={'fields': 'status_code,status', 'access_token': token}))
        if s.get('status_code') == 'FINISHED':
            return
        if s.get('status_code') == 'ERROR':
            raise RuntimeError(f'IG container error: {s}')
        time.sleep(8)
    raise RuntimeError('IG container timed out')


def ig_publish(post, base):
    uid, token = os.environ['IG_USER_ID'], os.environ['IG_ACCESS_TOKEN']
    token = ig_refresh(token)
    url = lambda p: f'{base}/{p}'
    cap = post['caption_ig']
    fmt = post['ig_format']
    if DRY:
        print('[IG dry-run]', fmt, [url(m) for m in post['ig_media']]); return
    if fmt == 'single':
        cid = ok(requests.post(f'{IG}/{uid}/media', data={'image_url': url(post['ig_media'][0]), 'caption': cap, 'access_token': token}))['id']
    elif fmt == 'carousel':
        kids = []
        for m in post['ig_media']:
            k = ok(requests.post(f'{IG}/{uid}/media', data={'image_url': url(m), 'is_carousel_item': 'true', 'access_token': token}))['id']
            ig_wait(k, token); kids.append(k)
        cid = ok(requests.post(f'{IG}/{uid}/media', data={'media_type': 'CAROUSEL', 'children': ','.join(kids), 'caption': cap, 'access_token': token}))['id']
    else:
        cid = ok(requests.post(f'{IG}/{uid}/media', data={'media_type': 'REELS', 'video_url': url(post['ig_media'][0]), 'caption': cap, 'share_to_feed': 'true', 'access_token': token}))['id']
    ig_wait(cid, token)
    pid = ok(requests.post(f'{IG}/{uid}/media_publish', data={'creation_id': cid, 'access_token': token}))['id']
    print('Instagram published:', pid)


# ---------------- TikTok ----------------
def tt_token():
    j = ok(requests.post(f'{TT}/oauth/token/', headers={'Content-Type': 'application/x-www-form-urlencoded'}, data={
        'client_key': os.environ['TT_CLIENT_KEY'], 'client_secret': os.environ['TT_CLIENT_SECRET'],
        'grant_type': 'refresh_token', 'refresh_token': os.environ['TT_REFRESH_TOKEN']}))
    if j.get('refresh_token') and j['refresh_token'] != os.environ['TT_REFRESH_TOKEN']:
        new_tokens['TT_REFRESH_TOKEN'] = j['refresh_token']
    return j['access_token']


def tt_publish(post):
    path = os.path.join(ROOT, post['tiktok_video'])
    if DRY:
        print('[TikTok dry-run]', path); return
    at = tt_token()
    H = {'Authorization': f'Bearer {at}', 'Content-Type': 'application/json; charset=UTF-8'}
    info = ok(requests.post(f'{TT}/post/publish/creator_info/query/', headers=H))['data']
    opts = info.get('privacy_level_options', [])
    privacy = os.environ.get('TT_PRIVACY') or ('PUBLIC_TO_EVERYONE' if 'PUBLIC_TO_EVERYONE' in opts else 'SELF_ONLY')
    size = os.path.getsize(path)
    init = ok(requests.post(f'{TT}/post/publish/video/init/', headers=H, json={
        'post_info': {'title': post['caption_tt'], 'privacy_level': privacy, 'disable_comment': False,
                      'disable_duet': False, 'disable_stitch': False, 'video_cover_timestamp_ms': 1000},
        'source_info': {'source': 'FILE_UPLOAD', 'video_size': size, 'chunk_size': size, 'total_chunk_count': 1}}))['data']
    with open(path, 'rb') as f:
        r = requests.put(init['upload_url'], data=f.read(), headers={
            'Content-Type': 'video/mp4', 'Content-Range': f'bytes 0-{size-1}/{size}', 'Content-Length': str(size)})
    if r.status_code >= 400:
        raise RuntimeError(f'TikTok upload failed {r.status_code}: {r.text[:300]}')
    for _ in range(40):
        s = ok(requests.post(f'{TT}/post/publish/status/fetch/', headers=H, json={'publish_id': init['publish_id']}))['data']
        if s.get('status') == 'PUBLISH_COMPLETE':
            print(f'TikTok published ({privacy}):', init['publish_id']); return
        if s.get('status') == 'FAILED':
            raise RuntimeError(f'TikTok failed: {s}')
        time.sleep(6)
    print('TikTok still processing:', init['publish_id'])


if __name__ == '__main__':
    date = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else 'all'
    post = json.load(open(os.path.join(ROOT, 'out', date, 'post.json')))
    errors = []
    if only in ('all', 'instagram') and os.environ.get('IG_ACCESS_TOKEN'):
        try: ig_publish(post, os.environ['MEDIA_BASE_URL'].rstrip('/'))
        except Exception as e: errors.append(f'Instagram: {e}')
    if only in ('all', 'tiktok') and os.environ.get('TT_REFRESH_TOKEN'):
        try: tt_publish(post)
        except Exception as e: errors.append(f'TikTok: {e}')
    if new_tokens:
        open(os.path.join(ROOT, 'tokens.out'), 'w').write(json.dumps(new_tokens))
    if errors:
        print('\n'.join(errors)); sys.exit(1)
