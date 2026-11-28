# FireTwins website (static, no framework)

- `site/` is the finished website: plain HTML, CSS and a little JavaScript. Open `site/index.html` in a browser, or preview with
  `python -m http.server 8000 --directory webpage/site` and visit http://localhost:8000.
- `tools/build_site.py` writes every `.html` page, `css/style.css`, `js/main.js`, the logo, `sitemap.xml` and `robots.txt`.
  Edit page text, domain, contact email and repository address there, then run `python webpage/tools/build_site.py`.
- `site/assets/media/` holds the animations (WebM and MP4 with a JPG poster each), made from our own FDS runs with ffmpeg.
- `site/assets/img/` holds the logo, the Aalto Woods plot and an editor screenshot.
- `site/validation/files/` holds the comparison material copied from the project's `validation/` folder (inputs, diffs, reports).
- `website_dev_plan/` holds the planning documents.

Not decided yet: hosting. Owner to do before launch: add a short factual biography on `about.html` (marked in the source),
confirm the repository address, run the FireTwins name-clearance check, review the Aalto Woods results comparison.
