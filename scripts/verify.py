#!/usr/bin/env python3
"""Verify the portfolio from any directory. Pass --media for codec and size checks."""
import argparse
import json
import re
import shutil
import struct
import subprocess
import sys
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "livingscenes/index.html", "deflow/index.html")
ROUTES = ("/", "/livingscenes", "/livingscenes/", "/deflow", "/deflow/", "/projects/GaussFusion/")
errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


def words(value):
    return isinstance(value, str) and bool(value.strip())


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids = set()
        self.refs = []
        self.embeds = []
        self.path = path
        self.feed((ROOT / path).read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            name = values["id"]
            check(name not in self.ids, f"{self.path}: duplicate id {name}")
            self.ids.add(name)
        for key in ("src", "href", "poster", "data-original-src"):
            if key in values:
                self.refs.append(values[key])
        if tag == "img":
            check(words(values.get("alt")), f"{self.path}: missing image description")
        if tag == "iframe":
            check(words(values.get("title")), f"{self.path}: untitled embed")
            self.embeds.append(values.get("src", ""))


def local_file(path):
    # Check spelling and case even on case-insensitive developer filesystems.
    current = ROOT
    for part in Path(path).parts:
        if not current.is_dir() or part not in {entry.name for entry in current.iterdir()}:
            return False
        current /= part
    return current.is_file()


def reference(value, origin, pages):
    if not words(value):
        errors.append(f"{origin}: empty URL")
        return
    url = urlsplit(value)
    if url.scheme or url.netloc:
        valid = (url.scheme in ("http", "https") and url.hostname) or (
            url.scheme == "mailto" and "@" in url.path)
        check(valid, f"{origin}: invalid URL {value}")
        return
    target = urlsplit(urljoin("/" + origin, value))
    path = unquote(target.path.lstrip("/"))
    if (ROOT / path).is_dir():
        path = (path.rstrip("/") + "/index.html").lstrip("/")
    check(local_file(path), f"{origin}: missing {value}")
    if path in pages and target.fragment:
        check(unquote(target.fragment) in pages[path].ids, f"{origin}: unknown fragment {value}")


def rich(parts):
    check(isinstance(parts, list) and parts and all(
        isinstance(p, str) or (isinstance(p, dict) and words(p.get("text")) and words(p.get("href")))
        for p in parts), f"Invalid rich text: {parts}")


def link_list(items):
    check(isinstance(items, list) and items and all(
        isinstance(p, dict) and words(p.get("text")) and words(p.get("href"))
        for p in items), f"Invalid resource links: {items}")


def collect_refs(node):
    if isinstance(node, list):
        for element in node:
            yield from collect_refs(element)
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "sources":
                if isinstance(value, list) and value:
                    yield from value
                else:
                    errors.append("Expected a nonempty media sources list")
            elif key in ("href", "src", "poster", "localProject"):
                yield value
            else:
                yield from collect_refs(value)


def verify_media(src):
    path = ROOT / src
    if not path.is_file():
        return
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                            "-of", "json", str(path)], capture_output=True, text=True)
    if probe.returncode:
        errors.append(f"{src}: ffprobe could not read file")
        return
    streams = json.loads(probe.stdout)["streams"]
    check(len(streams) == 1, f"{src}: expected one image/video stream and no audio")
    if not streams:
        return
    stream = streams[0]
    check(stream["width"] * 9 == stream["height"] * 16, f"{src}: expected 16:9")
    if path.suffix == ".mp4":
        check(stream["codec_name"] == "h264" and stream["pix_fmt"] == "yuv420p",
              f"{src}: expected H.264 yuv420p")
        boxes = []
        payload = path.read_bytes()
        pos = 0
        while pos + 8 <= len(payload):
            size, box = struct.unpack_from(">I4s", payload, pos)
            boxes.append(box)
            if size < 8:
                break
            pos += size
        check(b"moov" in boxes and b"mdat" in boxes and boxes.index(b"moov") < boxes.index(b"mdat"),
              f"{src}: expected faststart")
    elif path.suffix == ".gif":
        check(stream["codec_name"] == "gif" and int(stream.get("nb_frames", 0)) > 1,
              f"{src}: expected an animated GIF")
        data = path.read_bytes()
        loop_forever = b"\x03\x01\x00\x00\x00"
        check(any(tag + loop_forever in data for tag in (b"NETSCAPE2.0", b"ANIMEXTS1.0")),
              f"{src}: expected a continuously looping GIF")
    else:
        check(stream["codec_name"] == "webp", f"{src}: expected WebP")


def portfolio(data, home, media):
    profile = data["profile"]
    check(words(profile["name"]) and words(profile["office"]), "Missing name or office")
    check(words(profile["avatar"]["alt"]) and profile["avatar"]["width"] > 0 and
          profile["avatar"]["height"] > 0, "Invalid portrait")
    for parts in profile["bio"]:
        rich(parts)
    link_list(profile["links"])
    groups = ("awards", "talks", "experience", "service")
    for key in ("profile", "research", *groups):
        if "legacyAnchor" in data[key]:
            home.ids.add(data[key]["legacyAnchor"])
    home.ids.update(("publications", *groups))
    check(words(data["research"]["heading"]) and words(data["research"]["note"]), "Missing research heading")
    for key in groups:
        group = data[key]
        check(words(group["heading"]) and group["items"], f"Empty section {key}")
        for parts in group["items"]:
            rich(parts)
    for paper in data["publications"]:
        slug = paper["slug"]
        check(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) and slug not in home.ids,
              f"Invalid or duplicate paper slug {slug}")
        home.ids.add(slug)
        check(words(paper["title"]) and paper["authors"] and all(words(a.get("name")) for a in paper["authors"]),
              f"{slug}: missing title or authors")
        link_list(paper["links"])
        if "venue" in paper:
            rich(paper["venue"])
        teaser = paper["teaser"]
        src = teaser["src"]
        base = f"assets/teasers/{slug}"
        check(src in (base + ".mp4", base + ".gif", base + ".webp") and words(teaser["alt"]),
              f"{slug}: invalid teaser path or description")
        sources = [src]
        if src.endswith((".mp4", ".gif")):
            poster = base + (".webp" if src.endswith(".gif") else "-poster.webp")
            check(teaser.get("poster") == poster, f"{slug}: invalid poster")
            path = ROOT / src
            check(path.is_file() and path.stat().st_size < 2_000_000, f"{slug}: missing or oversized animation")
            if teaser.get("poster"):
                sources.append(teaser["poster"])
        if media:
            for source in sources:
                verify_media(source)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def routes():
    handler = partial(QuietHandler, directory=str(ROOT))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for route in ROUTES:
                with urlopen(f"http://127.0.0.1:{server.server_port}{route}", timeout=5) as response:
                    body = response.read()
                    check(response.status == 200 and response.headers.get_content_type() == "text/html",
                          f"{route}: expected an HTML page")
                    check(b'http-equiv="refresh"' not in body.lower(), f"{route}: unexpected redirect page")
        finally:
            server.shutdown()
            thread.join()


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--media", action="store_true", help="check 16:9 media, animation codecs, GIF loops, and MP4 faststart")
    opts = args.parse_args()
    if opts.media and not shutil.which("ffprobe"):
        sys.exit("--media requires ffprobe (part of FFmpeg)")
    pages = {path: Page(path) for path in PAGES}
    data = json.loads((ROOT / "data/site.json").read_text(encoding="utf-8"))
    portfolio(data, pages["index.html"], opts.media)
    for ref in collect_refs(data):
        reference(ref, "index.html", pages)
    for path, page in pages.items():
        for ref in page.refs:
            reference(ref, path, pages)
        if path != "index.html":
            check(page.embeds, f"{path}: missing project video")
    css = "assets/site.css"
    for ref in re.findall(r'url\(["\']?([^)"\']+)', (ROOT / css).read_text(encoding="utf-8")):
        reference(ref, css, pages)
    routes()
    if errors:
        sys.exit("\n".join(errors))
    print(f"Verified {len(data['publications'])} publications, {len(PAGES)} pages and {len(ROUTES)} local URLs"
          + (", including teaser encoding." if opts.media else "."))


if __name__ == "__main__":
    main()
