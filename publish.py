"""Publish one built day (out/<date>/post.json) to Instagram and TikTok through Buffer's API.

Env:
  BUFFER_API_KEY   Buffer API key (Settings > API in Buffer, free plan is fine)
  MEDIA_BASE_URL   public URL where out/ is served (GitHub Pages), e.g. https://<user>.github.io/vybe-social
  BUFFER_IG_CHANNEL, BUFFER_TT_CHANNEL   optional channel ids; otherwise the one channel whose name
                   contains BUFFER_CHANNEL_MATCH (default 'wearvybe') is used, never any other brand's
  DRY_RUN=1        print what would be posted, post nothing
Usage: python publish.py DATE      post that day
       python publish.py --channels list the Buffer channels this key can post to
"""
import json, os, sys
import requests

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
    meta = json.load(open(os.path.join(ROOT, 'out', date, 'post.json')))
    base = os.environ['MEDIA_BASE_URL'].rstrip('/')
    url = lambda rel: f'{base}/{rel}'
    ai = bool(meta.get('ai_generated'))
    errors = []

    try:
        media = meta['ig_media']
        if meta['ig_format'] == 'reel':
            assets, kind = [{'video': {'url': url(media[0])}}], 'reel'
        else:
            assets = [{'image': {'url': url(m)}} for m in media]
            kind = 'carousel' if len(assets) > 1 else 'post'
        pid = create(channel_id('instagram', 'BUFFER_IG_CHANNEL'), meta['caption_ig'], assets,
                     {'instagram': {'type': kind, 'shouldShareToFeed': True, 'isAiGenerated': ai}})
        print(f'Instagram {kind}: {pid}')
    except Exception as e:
        errors.append(f'Instagram: {e}')

    try:
        pid = create(channel_id('tiktok', 'BUFFER_TT_CHANNEL'), meta['caption_tt'],
                     [{'video': {'url': url(meta['tiktok_video'])}}], {'tiktok': {'isAiGenerated': ai}})
        print(f'TikTok video: {pid}')
    except Exception as e:
        errors.append(f'TikTok: {e}')

    if errors:
        print('\n'.join(errors), file=sys.stderr); sys.exit(1)


if __name__ == '__main__':
    if sys.argv[1:] == ['--channels']:
        for c in channels():
            print(c['service'], c['name'], c['id'])
    else:
        main(sys.argv[1])
