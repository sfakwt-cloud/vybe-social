"""Publish one built day (out/<date>/post.json) to Instagram, Facebook and TikTok.

Instagram (and Facebook) go straight through Meta's Graph API when META_ACCESS_TOKEN is set
(see meta.py); otherwise Instagram goes through Buffer. TikTok goes through Buffer when
BUFFER_API_KEY is set, and is skipped otherwise.

Env:
  BUFFER_API_KEY   Buffer API key (Settings > API in Buffer, free plan is fine)
  MEDIA_BASE_URL   public URL where out/ is served (GitHub Pages), e.g. https://<user>.github.io/vybe-social
  BUFFER_IG_CHANNEL, BUFFER_TT_CHANNEL   optional channel ids; otherwise the one channel whose name
                   contains BUFFER_CHANNEL_MATCH (default 'wearvybe') is used, never any other brand's
  DRY_RUN=1        print what would be posted, post nothing
Usage: python publish.py DATE      post that day
       python publish.py --channels list the Buffer channels and Meta accounts the keys can post to
"""
import json, os, sys
import requests
import meta

ROOT = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.buffer.com'
DRY = os.environ.get('DRY_RUN') == '1'


def gql(query, variables=None):
    r = requests.post(API, json={'query': query, 'variables': variables or {}}, timeout=60,
                      headers={'Authorization': f"Bearer {os.environ['BUFFER_API_KEY']}"})
    if r.status_code >= 400:
        raise RuntimeError(f'Buffer HTTP {r.status_code}: {r.text[:800]}')
    j = r.json()
    if j.get('errors'):
        raise RuntimeError(f"Buffer error: {json.dumps(j['errors'])[:800]}")
    return j['data']


def channels():
    orgs = gql('query { account { organizations { id name } } }')['account']['organizations']
    out = []
    for o in orgs:
        q = 'query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service name } }'
        out += gql(q, {'o': o['id']})['channels']
    return out


def channel_id(service, env):
    if os.environ.get(env):
        return os.environ[env]
    # The Buffer account also holds other brands' channels, so only ever post to Vybe's.
    match = os.environ.get('BUFFER_CHANNEL_MATCH', 'wearvybe').lower()
    found = [c for c in channels() if c['service'].lower() == service and match in (c.get('name') or '').lower()]
    if len(found) != 1:
        raise RuntimeError(f'Expected exactly one {service} channel named like "{match}" in Buffer, found {len(found)}')
    return found[0]['id']


CREATE = '''mutation($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id } }
    ... on MutationError { message }
  }
}'''


def create(channel, text, assets, metadata):
    inp = dict(channelId=channel, text=text, assets=assets, metadata=metadata,
               mode='shareNow', schedulingType='automatic', needsApproval=False)
    if DRY:
        print('DRY RUN', json.dumps(inp, ensure_ascii=False, indent=1)); return 'dry-run'
    res = gql(CREATE, {'input': inp})['createPost']
    if 'message' in res and not res.get('post'):
        raise RuntimeError(f"Buffer refused the post: {res['message']}")
    return res['post']['id']


def main(date):
    post = json.load(open(os.path.join(ROOT, 'out', date, 'post.json')))
    base = os.environ['MEDIA_BASE_URL'].rstrip('/')
    url = lambda rel: f'{base}/{rel}'
    ai = bool(post.get('ai_generated'))
    errors = []

    media = [url(m) for m in post['ig_media']]
    kind = 'reel' if post['ig_format'] == 'reel' else ('carousel' if len(media) > 1 else 'post')
    use_meta = bool(os.environ.get('META_ACCESS_TOKEN'))
    use_buffer = bool(os.environ.get('BUFFER_API_KEY'))
    if not (use_meta or use_buffer):
        errors.append('No META_ACCESS_TOKEN or BUFFER_API_KEY secret, so nothing can be posted')

    if use_meta:
        try:
            print(f'Instagram {kind} (Meta):', meta.publish_instagram(kind, media, post['caption_ig'], DRY))
        except Exception as e:
            errors.append(f'Instagram: {e}')
        if os.environ.get('META_POST_FACEBOOK') == '1':
            try:
                print(f'Facebook {kind}:', meta.publish_facebook(kind, media, post['caption_ig'], DRY))
            except Exception as e:
                errors.append(f'Facebook: {e}')
    elif use_buffer:
        try:
            if kind == 'reel':
                assets = [{'video': {'url': media[0]}}]
            else:
                assets = [{'image': {'url': m}} for m in media]
            pid = create(channel_id('instagram', 'BUFFER_IG_CHANNEL'), post['caption_ig'], assets,
                         {'instagram': {'type': kind, 'shouldShareToFeed': True, 'isAiGenerated': ai}})
            print(f'Instagram {kind} (Buffer): {pid}')
        except Exception as e:
            errors.append(f'Instagram: {e}')

    if use_buffer:
        try:
            pid = create(channel_id('tiktok', 'BUFFER_TT_CHANNEL'), post['caption_tt'],
                         [{'video': {'url': url(post['tiktok_video'])}}], {'tiktok': {'isAiGenerated': ai}})
            print(f'TikTok video: {pid}')
        except Exception as e:
            errors.append(f'TikTok: {e}')
    else:
        print('TikTok skipped: no BUFFER_API_KEY')

    if errors:
        print('\n'.join(errors), file=sys.stderr); sys.exit(1)


if __name__ == '__main__':
    if sys.argv[1:] == ['--channels']:
        if os.environ.get('META_ACCESS_TOKEN'):
            meta.check()
        if os.environ.get('BUFFER_API_KEY'):
            for c in channels():
                print('Buffer:', c['service'], c['name'], c['id'])
    else:
        main(sys.argv[1])
