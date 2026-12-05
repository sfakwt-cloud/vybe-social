# Vybe social autopilot

Builds and publishes one Vybe post a day to Instagram (@wearvybe.kw) and TikTok (@wearvybe.kw).

- `content/YYYY-MM.json`: the plan, one entry per day (product, format, English + Arabic copy).
- `render.py`: branded images, carousels and vertical videos from `photos/`.
- `build.py DATE`: renders `out/DATE/` with media and captions.
- `flowrender.py`: posts from the Google Flow brand shoot in `flow/` (photos, flat lays, clips).
- `publish.py DATE`: posts to Instagram and TikTok through Buffer's API (`python publish.py --channels` lists connected accounts).
- `.github/workflows/post.yml`: runs daily at 19:30 Kuwait time. Media is served from the `gh-pages` branch.

Secret: `BUFFER_API_KEY`. Optional variables: `MEDIA_BASE_URL`, `BUFFER_IG_CHANNEL`, `BUFFER_TT_CHANNEL`.
