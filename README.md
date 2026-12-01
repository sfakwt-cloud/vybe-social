# Vybe social autopilot

Builds and publishes one Vybe post a day to Instagram (@wearvybe.kw) and TikTok (@wearvybe.kw).

- `content/YYYY-MM.json`: the plan, one entry per day (product, format, English + Arabic copy).
- `render.py`: branded images, carousels and vertical videos from `photos/`.
- `build.py DATE`: renders `out/DATE/` with media and captions.
- `publish.py DATE`: posts to Instagram (Instagram API with Instagram Login) and TikTok (Content Posting API).
- `.github/workflows/post.yml`: runs daily at 19:30 Kuwait time. Media is served from the `gh-pages` branch.

Secrets: `IG_USER_ID`, `IG_ACCESS_TOKEN`, `TT_CLIENT_KEY`, `TT_CLIENT_SECRET`, `TT_REFRESH_TOKEN`, `GH_PAT`. Variable: `MEDIA_BASE_URL`.
