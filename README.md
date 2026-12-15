# Vybe social autopilot

Builds and publishes one Vybe post a day to Instagram (@wearvybe.kw) and TikTok (@wearvybe.kw).

- `content/YYYY-MM.json`: the plan, one entry per day (product, format, English + Arabic copy).
- `render.py`: branded images, carousels and vertical videos from `photos/`.
- `build.py DATE`: renders `out/DATE/` with media and captions.
- `flowrender.py`: posts from the Google Flow brand shoot in `flow/` (photos, flat lays, clips).
- `publish.py DATE`: posts Instagram (and optionally the Facebook Page) straight through Meta's Graph API (`meta.py`), and TikTok through Buffer if a Buffer key exists. Without a Meta token, Instagram falls back to Buffer. `python publish.py --channels` lists connected accounts.
- `.github/workflows/post.yml`: runs daily at 19:30 Kuwait time. Media is served from the `gh-pages` branch.

Secrets: `META_ACCESS_TOKEN` (Meta system user or long-lived Page token with instagram_basic, instagram_content_publish, pages_show_list, pages_read_engagement, pages_manage_posts) and/or `BUFFER_API_KEY`.
Optional variables: `MEDIA_BASE_URL`, `META_IG_USER_ID`, `META_PAGE_ID`, `META_POST_FACEBOOK=1`, `BUFFER_IG_CHANNEL`, `BUFFER_TT_CHANNEL`.
