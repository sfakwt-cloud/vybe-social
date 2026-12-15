"""Post to Instagram (and optionally the Facebook Page) directly through Meta's Graph API.

Same route as a Meta app with a Page token: no Buffer needed for Instagram.

Env:
  META_ACCESS_TOKEN   long-lived token with instagram_basic, instagram_content_publish,
                      pages_show_list, pages_read_engagement (+ pages_manage_posts for Facebook).
                      A Business Manager "system user" token never expires and is best.
  META_IG_USER_ID     optional; otherwise found from the Pages this token can see (only the
                      Instagram account whose username contains META_IG_MATCH, default 'wearvybe')
  META_PAGE_ID        optional Facebook Page id; with META_POST_FACEBOOK=1 the post also goes there
  META_GRAPH_VERSION  default v26.0
"""
import os, time
import requests

GRAPH = f"https://graph.facebook.com/{os.environ.get('META_GRAPH_VERSION', 'v26.0')}"


def _ok(r):
    if r.status_code >= 400:
        raise RuntimeError(f'Meta {r.request.method} {r.url.split("?")[0].split("/v")[-1]} -> {r.status_code}: {r.text[:600]}')
    return r.json()


def get(path, **params):
    params['access_token'] = os.environ['META_ACCESS_TOKEN']
    return _ok(requests.get(f'{GRAPH}/{path}', params=params, timeout=60))


def post(path, **data):
    data['access_token'] = os.environ['META_ACCESS_TOKEN']
    return _ok(requests.post(f'{GRAPH}/{path}', data=data, timeout=120))


def pages():
    """Pages this token manages, with their linked Instagram account."""
    out = get('me/accounts', fields='id,name,access_token,instagram_business_account{id,username}', limit=100).get('data', [])
    if not out and os.environ.get('META_PAGE_ID'):  # a Page token itself, not a user token
        p = get(os.environ['META_PAGE_ID'], fields='id,name,instagram_business_account{id,username}')
        out = [p]
    return out


def ig_account():
    if os.environ.get('META_IG_USER_ID'):
        return os.environ['META_IG_USER_ID'], None
    match = os.environ.get('META_IG_MATCH', 'wearvybe').lower()
    found = [p for p in pages() if match in ((p.get('instagram_business_account') or {}).get('username') or '').lower()]
    if len(found) != 1:
        raise RuntimeError(f'Expected exactly one Instagram account named like "{match}" on this Meta token, found {len(found)}')
    return found[0]['instagram_business_account']['id'], found[0]


def _wait(cid, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = get(cid, fields='status_code,status')
        if s.get('status_code') == 'FINISHED':
            return
        if s.get('status_code') in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram could not process the media: {s}')
        time.sleep(8)
    raise RuntimeError('Instagram media processing timed out')


def publish_instagram(fmt, urls, caption, dry=False):
    uid, _ = ig_account()
    if dry:
        print('DRY RUN Instagram', uid, fmt, urls); return 'dry-run'
    if fmt == 'reel':
        cid = post(f'{uid}/media', media_type='REELS', video_url=urls[0], caption=caption, share_to_feed='true')['id']
    elif len(urls) > 1:
        kids = []
        for u in urls[:10]:
            k = post(f'{uid}/media', image_url=u, is_carousel_item='true')['id']
            _wait(k); kids.append(k)
        cid = post(f'{uid}/media', media_type='CAROUSEL', children=','.join(kids), caption=caption)['id']
    else:
        cid = post(f'{uid}/media', image_url=urls[0], caption=caption)['id']
    _wait(cid)
    return post(f'{uid}/media_publish', creation_id=cid)['id']


def publish_facebook(fmt, urls, caption, dry=False):
    page_id = os.environ.get('META_PAGE_ID')
    if not page_id:
        _, page = ig_account()
        page_id = page and page['id']
    if not page_id:
        raise RuntimeError('No Facebook Page found; set META_PAGE_ID')
    if dry:
        print('DRY RUN Facebook', page_id, fmt, urls); return 'dry-run'
    # Posting to a Page needs that Page's own token; a user/system token can fetch it.
    tok = get(page_id, fields='access_token').get('access_token') or os.environ['META_ACCESS_TOKEN']
    send = lambda path, **d: _ok(requests.post(f'{GRAPH}/{path}', data={**d, 'access_token': tok}, timeout=300))
    if fmt == 'reel':
        return send(f'{page_id}/videos', file_url=urls[0], description=caption)['id']
    if len(urls) == 1:
        return send(f'{page_id}/photos', url=urls[0], caption=caption)['id']
    ids = [send(f'{page_id}/photos', url=u, published='false')['id'] for u in urls[:10]]
    data = {'message': caption}
    for i, pid in enumerate(ids):
        data[f'attached_media[{i}]'] = f'{{"media_fbid":"{pid}"}}'
    return send(f'{page_id}/feed', **data)['id']


def check():
    for p in pages():
        ig = p.get('instagram_business_account') or {}
        print(f"Facebook Page: {p.get('name')} ({p['id']})  Instagram: @{ig.get('username', '-')} ({ig.get('id', '-')})")
