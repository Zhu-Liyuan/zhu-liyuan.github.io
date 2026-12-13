# Maintaining Liyuan Zhu’s academic site

GitHub Pages serves this directory directly. Open the site through an HTTP server so the homepage can fetch its JSON. Publishing requires no build, package installation, or generated HTML.

## Content edits

- Edit `data/site.json` for the biography, contact information, publications, awards, talks, experience, service, and footer. Array order is display order. Preserve the author’s wording and the spelling, protocol, query string, and fragment of each supplied URL.
- Add a publication by copying the closest entry. Give it a unique, permanent lowercase hyphenated `slug`, a title, ordered `authors`, resource `links`, and a `teaser`. An author has a `name` and an optional `href`. Keep contribution marks in the name. Use `venue`, `summary`, and `authorNote` when the source supplies them. Preserve the source list order on edits.
- Use strings for plain text. A rich-text paragraph or list item is an array of strings and link objects with `text` and `href`. Spaces at the boundaries of linked phrases are intentional. Venue lines support the same format, including links to awards.
- `localProject` links a publication title to its directory in this repository. Resource buttons use the source URLs in `links`. Keep the names and case of the existing project paths, including `projects/GaussFusion/`.
- The two legacy project pages are hand-editable HTML. Edit the relevant `livingscenes/index.html` or `deflow/index.html` for abstracts, citations, and embeds. Keep the publisher’s figures in the adjacent `assets/` directory. Link each figure to its full-resolution file. Video players use the stable YouTube embed URL. The exact Google Sites iframe URL is recorded in `data-original-src`.
- `assets/site.js` renders the homepage from JSON with DOM text nodes. `assets/site.css` styles all three pages. Keep public paths, publication slugs, and `legacyAnchor` values stable so existing links and bookmarks resolve. The home navigation and page metadata are in `index.html`.
- Preserve `CNAME` and the existing `projects/GaussFusion/` tree during portfolio edits. Some checkouts include untracked experiments inside that tree. Stage only the files belonging to the requested change.

## Media

Use the full-resolution original. For a Google Sites image with a trailing width transform, request the original with `=s0`. Check CSS background images in carousels as well as ordinary images and iframes.

- Keep the portrait at `assets/avatar.jpg` and update its intrinsic dimensions in the data if the image changes.
- Store static teasers as `assets/teasers/<slug>.webp`, centered on a 16:9 canvas. Pad diagrams to preserve their labels. Give each entry descriptive alt text. For a replacement snapshot or video poster, record its original media in the teaser’s optional `sources` array. Include the timestamp for video frames (for example, `#t=3.1`).
- For MP4 teasers use `<slug>.mp4` and a matching `<slug>-poster.webp`. Keep the full sequence, a 16:9 frame, no audio, H.264, `yuv420p`, faststart, and a file size below 2,000,000 bytes. The renderer loops visible videos when the visitor’s motion preference allows it.
- For GIF teasers, store the looping clip at `<slug>.gif` and set `poster` to its static `<slug>.webp`. Keep the clip 16:9 and below 2,000,000 bytes. The page loads the GIF when the thumbnail is visible and motion is enabled. Reduced motion uses the still. Record the source clip’s start and end times in `sources`.
- Use this FFmpeg command as a starting point for MP4s. Adjust quality or dimensions to meet the limit, and choose a representative still for the poster.

```sh
ffmpeg -ignore_loop 1 -i input.gif -an \
  -vf "scale=640:360:force_original_aspect_ratio=decrease:force_divisible_by=2,pad=640:360:(ow-iw)/2:(oh-ih)/2:white,setsar=1" \
  -c:v libx264 -crf 24 -preset slow -pix_fmt yuv420p -fps_mode vfr \
  -movflags +faststart assets/teasers/example.mp4
ffmpeg -i assets/teasers/example.mp4 -frames:v 1 assets/teasers/example-poster.webp
```

## Local verification

Run these commands in the repository root.

```sh
python3 scripts/verify.py
python3 scripts/verify.py --media
python3 -m http.server 8000 --bind 127.0.0.1
```

The first command uses the Python standard library. It validates the JSON fields, references, case-sensitive file paths, local fragments, and directory URLs through a temporary HTTP server. The second also uses FFprobe to inspect teaser dimensions, codec, audio streams, and MP4 faststart. The third serves a preview at `http://127.0.0.1:8000/`.

Check the homepage on a narrow and a wide screen. Test resource and author links against the supplied source, check teasers with reduced motion enabled and disabled, and open both project pages using their slashless paths. Open full-size figures and compare the video IDs and citations. Review `git status --short` and `git diff HEAD -- CNAME projects/GaussFusion/` before committing.

## Separate www cutover

The migration retains the repository’s existing `research.zhuliyuan.net` CNAME. At migration time, `www` points to Google Sites. The same files can serve either hostname.

1. Record the current Pages custom domain and DNS values for `www`, the apex, and `research`. Arrange an HTTPS redirect for the research host that preserves the path and query string when forwarding to `www`. Existing GaussFusion paper links use that host.
2. For the scheduled cutover, configure `www.zhuliyuan.net` as the repository’s Pages custom domain, then point the DNS CNAME for `www` to `zhu-liyuan.github.io`. Keep the apex redirect path-preserving, including `https://zhuliyuan.net/deflow`. Confirm the Pages certificate covers the new host and the redirect service has a valid certificate for the old host. [GitHub Pages custom domain instructions](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)
3. From outside the repository, load `/`, `/livingscenes`, `/deflow`, and `/projects/GaussFusion/` over HTTPS. Follow an old research-host GaussFusion link and the apex DeFlow link to their final pages. Test the embeds from the public origin.
4. Keep the Google Site available through verification. To roll back, restore the recorded Pages and DNS settings and retest the same public URLs.
