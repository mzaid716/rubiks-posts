# Daily refresh of the Rubiks Social Calendar artifact

Artifact: https://claude.ai/artifact/RHMtRhih63Aw6v64ag44Dr (slug c4a4199a-bae6-4160-8b01-c8742f489e1d)
Buffer org: 698112a6059d5765f84dedb1 (account seo@rubikstechnology.com, timezone Asia/Karachi)

Steps (all in /home/claude):
1. Get the repo: add_repo mzaid716/rubiks-posts with access "push", clone it, then
   `git sparse-checkout add calendar-builder` (the repo is large; a sparse/blobless clone is fine).
2. Window start W = today (UTC) minus 10 days, as `YYYY-MM-DDT00:00:00Z`.
3. Buffer list_posts: organizationId above, first 100, sort dueAt asc, dueAt {start: W, end: W + 120 days}.
   Page with `after` = pageInfo.endCursor until hasNextPage is false. Each result is too big to show and
   is saved to a file; copy every saved file into /home/claude/pages/ (one file per page).
   If a page comes back inline (small result), write that JSON yourself to /home/claude/pages/pNN.json.
   If the whole window returns no posts, still run step 4 (it keeps older posts and records deletions).
   If get_account shows a different email than seo@rubikstechnology.com, STOP and report it.
4. `cd calendar-builder && python3 build.py /home/claude/pages W`
   It prints the number of posts, changed files and missing images, and writes out/changed.json.
5. Publish: get_artifact on the slug for base_version; then publish_files with slug, base_version,
   mode "patch", files = each path in out/changed.json as {"as": path, "path": abs path under out/}.
   Max 256 files / 64 MB per call: split into several calls if needed (use the new version each time).
   Never publish files that are not in out/changed.json; never use mode "replace".
6. Commit and push calendar-builder (state/, out/, cache/) with a short message.
7. Report in one or two lines: posts synced, new posts, moved/removed posts found (see state/history.json
   entries whose "seen" is today), and any missing images. Do not change anything in Buffer.

Notes (2026-12-16):
- Buffer's image host (buffer-media-uploads.s3.amazonaws.com) may be blocked by the session's network settings. build.py then
  reuses the art already on the artifact (cv/, k/, st/) through state/art.json, and prints it as "kept published art".
- web/index.html matches the live page as of 2026-12-16 (headline dates and month lists come from the posts). Other sessions also
  edit the live page, so if the tool needs the page, republish the live one unchanged. data/carousels.json, cv/, k/ and st/ exist
  only on the artifact.
