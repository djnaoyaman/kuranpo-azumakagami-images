#!/usr/bin/env python3
"""Build the gallery catalog from a deployed Kuranpo repository commit."""

import argparse
import json
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit


SITE = "https://djnaoyaman.github.io"
MAIN_ROOT = "/kuranpo/"
IMAGE_ROOT = re.compile(r"/kuranpo-azumakagami-images(?:-[0-9]{1,3})?/")
ARTICLE_PATH = re.compile(r"azumakagami/([0-9]+)\.html")
MEDIA_PATH = re.compile(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_.-]+\.(?:webp|jpe?g|png)", re.I)
PERIOD = re.compile(r"巻([0-9一二三四五六七八九十]+)・(.+)")
STORY_PREFIX = re.compile(r"^第[0-9０-９〇零一二三四五六七八九十百千万]+話[\s　]*")
KANJI_DIGITS = {char: index for index, char in enumerate("〇一二三四五六七八九")}


def plain(value):
    return " ".join(value.split())


def volume_number(label):
    if label.isdecimal():
        return int(label)
    if "十" in label:
        tens, ones = label.split("十")
        return KANJI_DIGITS[tens or "一"] * 10 + KANJI_DIGITS[ones or "〇"]
    return KANJI_DIGITS[label]


class Story(HTMLParser):
    def __init__(self):
        super().__init__()
        self.attributes = {}
        self.canonical = None
        self.thumbnail = None
        self.illustration = {}
        self.in_illustration = False
        self.in_caption = False
        self.caption = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "article" and attributes.get("data-episode"):
            if self.attributes:
                raise ValueError("multiple story articles")
            self.attributes = attributes
        elif tag == "link" and attributes.get("rel") == "canonical":
            self.canonical = attributes.get("href")
        elif tag == "meta" and attributes.get("property") == "og:image":
            self.thumbnail = attributes.get("content")
        elif tag == "figure" and "episode-print" in attributes.get("class", "").split():
            self.in_illustration = True
        elif self.in_illustration and tag == "img":
            if self.illustration:
                raise ValueError("multiple story illustrations")
            self.illustration = attributes
        elif self.in_illustration and tag == "figcaption":
            self.in_caption = True

    def handle_endtag(self, tag):
        if tag == "figcaption":
            self.in_caption = False
        elif tag == "figure":
            self.in_illustration = False
            self.in_caption = False

    def handle_data(self, data):
        if self.in_caption:
            self.caption.append(data)


def image_url(source, canonical, tracked_paths):
    url = urljoin(canonical, source)
    parsed = urlsplit(url)
    if (
        (parsed.scheme, parsed.netloc) != ("https", "djnaoyaman.github.io")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError(f"image URL outside the approved publishing sites: {url}")
    if parsed.path.startswith(MAIN_ROOT):
        image_path = parsed.path.removeprefix(MAIN_ROOT)
        if not image_path.startswith("azumakagami/") or image_path not in tracked_paths:
            raise ValueError(f"image is not in deployed Git tree: {url}")
    else:
        host = IMAGE_ROOT.match(parsed.path)
        if not host:
            raise ValueError(f"image URL outside the approved publishing sites: {url}")
        image_path = parsed.path[host.end():]
    if not MEDIA_PATH.fullmatch(image_path):
        raise ValueError(f"invalid image path: {url}")
    return url


def parse_entry(path, html, tracked_paths):
    story = Story()
    story.feed(html)
    story.close()
    canonical = SITE + MAIN_ROOT + path
    if story.canonical != canonical or story.attributes.get("data-episode") != Path(path).name:
        raise ValueError("canonical article URL or story number does not match its deployed path")

    date = PERIOD.fullmatch(story.attributes.get("data-date", ""))
    if not date:
        raise ValueError("article lacks a volume and date")
    title = STORY_PREFIX.sub("", plain(story.attributes.get("data-title", ""))).strip()
    alt = plain(story.illustration.get("alt", ""))
    width = int(story.illustration.get("width", 0))
    height = int(story.illustration.get("height", 0))
    raw_image = story.illustration.get("src")
    if not title or not alt or width < 1 or height < 1 or not raw_image:
        raise ValueError("incomplete story or illustration metadata")

    illustration = image_url(raw_image, canonical, tracked_paths)
    thumbnail = illustration
    if story.thumbnail:
        try:
            thumbnail = image_url(story.thumbnail, canonical, tracked_paths)
        except ValueError:
            pass

    caption = plain("".join(story.caption)).removesuffix(" 創作挿絵")
    return {
        "number": int(ARTICLE_PATH.fullmatch(path)[1]),
        "volume": volume_number(date[1]),
        "title": title,
        "period": plain(date[2]),
        "caption": caption,
        "alt": alt,
        "image": illustration,
        "thumbnail": thumbnail,
        "article": canonical,
        "width": width,
        "height": height,
    }


def build_catalog(repository, revision):
    git = ["git", "-C", str(repository)]
    commit = subprocess.check_output(
        git + ["rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"],
        text=True,
    ).strip()
    tracked_paths = set(
        subprocess.check_output(
            git + ["ls-tree", "-rz", "--name-only", "--full-tree", commit]
        ).decode("utf-8").rstrip("\0").split("\0")
    )
    articles = sorted(
        (path for path in tracked_paths if ARTICLE_PATH.fullmatch(path)),
        key=lambda path: int(ARTICLE_PATH.fullmatch(path)[1]),
    )
    if not articles:
        raise ValueError(f"no numbered articles at {commit}")
    entries = []
    with subprocess.Popen(
        git + ["cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as stream, stream.stdin, stream.stdout:
        for path in articles:
            stream.stdin.write(f"{commit}:{path}\n".encode("ascii"))
            stream.stdin.flush()
            header = stream.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError(f"missing regular Git blob: {path}")
            size = int(header[2])
            blob = stream.stdout.read(size)
            if len(blob) != size or stream.stdout.read(1) != b"\n":
                raise ValueError(f"incomplete Git blob: {path}")
            try:
                entry = parse_entry(path, blob.decode("utf-8"), tracked_paths)
            except (KeyError, ValueError) as error:
                raise ValueError(f"{path}: {error}") from error
            entries.append(entry)
    if stream.returncode != 0:
        raise ValueError("git cat-file failed")
    if len({entry["number"] for entry in entries}) != len(entries):
        raise ValueError("duplicate story numbers in the deployed tree")
    return {"schema": 1, "source_commit": commit, "entries": entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Kuranpo Git repository")
    parser.add_argument("commit", help="verified deployed Pages commit")
    parser.add_argument("output", type=Path, help="path for compact UTF-8 JSON")
    args = parser.parse_args()
    try:
        result = build_catalog(args.repo, args.commit)
        data = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        args.output.write_text(data + "\n", encoding="utf-8")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(result['entries'])} stories from {result['source_commit']}")


if __name__ == "__main__":
    main()
