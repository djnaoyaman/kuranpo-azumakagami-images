#!/usr/bin/env python3
"""Build crawlable volume pages and the image sitemap from the gallery catalogue."""

import argparse
from collections import defaultdict
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


PAGES = "https://djnaoyaman.github.io"
GALLERY = PAGES + "/kuranpo-azumakagami-images/"
KURANPO = PAGES + "/kuranpo/"
EDITOR = KURANPO + "profile.html"
SERIES = KURANPO + "azumakagami/"
SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
IMAGES = "http://www.google.com/schemas/sitemap-image/1.1"
DIGITS = "〇一二三四五六七八九"


def volume_name(volume):
    if volume < 10:
        return "巻" + DIGITS[volume]
    if volume < 100:
        tens, ones = divmod(volume, 10)
        return "巻" + (DIGITS[tens] if tens > 1 else "") + "十" + (DIGITS[ones] if ones else "")
    return "巻" + str(volume)


def alt_text(entry):
    return f'『吾妻鏡』第{entry["number"]}話「{entry["title"]}」の挿絵。{entry["alt"]}'


def site_url(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.netloc != "djnaoyaman.github.io" or parts.query or parts.fragment:
        raise ValueError(f"Unexpected published URL: {url}")
    return url


def image_properties(entry):
    title = f'吾妻鏡 第{entry["number"]}話「{entry["title"]}」の挿絵'
    return {
        "@type": "ImageObject",
        "name": title,
        "contentUrl": site_url(entry["image"]),
        "caption": entry["caption"] or entry["alt"],
        "width": entry["width"],
        "height": entry["height"],
        "creditText": "くらんぽ版『吾妻鏡』／編集 クランポック",
        "isPartOf": {"@type": "Article", "url": site_url(entry["article"])},
    }


def shell(name, description, canonical, body, entries=()):
    page = {
        "@context": "https://schema.org",
        "@type": "ImageGallery" if entries else "CollectionPage",
        "name": name,
        "url": canonical,
        "inLanguage": "ja",
        "publisher": {"@type": "Organization", "name": "くらんぽ", "url": KURANPO},
        "editor": {"@type": "Person", "name": "クランポック", "url": EDITOR},
        "isPartOf": {"@type": "WebSite", "name": "吾妻鏡 挿絵ギャラリー", "url": GALLERY},
    }
    if entries:
        page["image"] = [image_properties(entry) for entry in entries]
    structured = json.dumps(page, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{escape(description)}">
  <meta name="robots" content="max-image-preview:large">
  <meta name="author" content="クランポック">
  <link rel="canonical" href="{escape(canonical)}">
  <link rel="stylesheet" href="../gallery.css">
  <link rel="stylesheet" href="./volume.css">
  <title>{escape(name)}｜くらんぽ</title>
  <script type="application/ld+json">{structured}</script>
</head>
<body>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="../" aria-label="吾妻鏡 挿絵ギャラリーのトップ">
        <span class="seal" aria-hidden="true">鏡</span>
        <span><strong>吾妻鏡</strong><small>くらんぽ版</small></span>
      </a>
      <nav aria-label="主なリンク">
        <a href="../">ギャラリー</a>
        <a href="{SERIES}">連載を読む <span aria-hidden="true">↗</span></a>
      </nav>
    </div>
  </header>
  <main class="wrap">
{body}
  </main>
  <footer class="site-footer">
    <div class="wrap footer-inner">
      <span class="footer-credits"><a href="{KURANPO}">くらんぽ</a> ・ 編集 <a href="{EDITOR}">クランポック</a></span>
      <a href="../">ギャラリーへ <span aria-hidden="true">↑</span></a>
    </div>
  </footer>
</body>
</html>
"""


def volume_links(volumes, selected=None):
    links = []
    for volume in volumes:
        current = ' aria-current="page"' if selected == volume else ""
        links.append(f'<a href="{volume:02d}.html"{current}>{volume_name(volume)}</a>')
    return "".join(links)


def card(entry):
    title = escape(entry["title"])
    alt = escape(alt_text(entry))
    original = escape(site_url(entry["image"]))
    story = escape(site_url(entry["article"]))
    width, height = int(entry["width"]), int(entry["height"])
    return f"""      <article class="artwork" id="episode-{entry['number']}">
        <a class="artwork-image" href="{original}" aria-label="第{entry['number']}話「{title}」の原画を開く">
          <img src="{original}" width="{width}" height="{height}" loading="lazy" decoding="async" alt="{alt}">
        </a>
        <div class="artwork-copy">
          <p class="artwork-label">第{entry['number']}話</p>
          <h2 class="artwork-title">{title}</h2>
          <p class="artwork-date">{escape(entry['period'])}</p>
          <a class="artwork-reading" href="{story}">本文を読む <span aria-hidden="true">↗</span></a>
        </div>
      </article>"""


def build(catalog_path, site_root):
    catalogue = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = catalogue.get("entries")
    if catalogue.get("schema") != 1 or not isinstance(entries, list) or not entries:
        raise ValueError("Expected a nonempty schema 1 gallery catalogue")
    groups = defaultdict(list)
    numbers = set()
    for entry in entries:
        number, volume = entry["number"], entry["volume"]
        if type(number) is not int or number < 1 or number in numbers or type(volume) is not int or volume < 1:
            raise ValueError(f"Invalid episode number or volume: {number}, {volume}")
        numbers.add(number)
        groups[volume].append(entry)

    target = site_root / "volumes"
    target.mkdir(exist_ok=True)
    volumes = sorted(groups)
    directory = f"""    <section class="gallery">
      <h1 class="volume-title">巻ごとの挿絵目録</h1>
      <p class="gallery-message">くらんぽ版『吾妻鏡』の{len(entries):,}点の創作挿絵を巻ごとに掲載しています。</p>
      <nav class="volume-directory" aria-label="巻を選ぶ">{volume_links(volumes)}</nav>
    </section>"""
    (target / "index.html").write_text(shell(
        "吾妻鏡 巻ごとの挿絵目録", "クランポック編集のくらんぽ版『吾妻鏡』。巻ごとの創作挿絵と各話の本文へのリンク。",
        GALLERY + "volumes/", directory,
    ), encoding="utf-8")

    ET.register_namespace("", SITEMAP)
    ET.register_namespace("image", IMAGES)
    sitemap = ET.Element(f"{{{SITEMAP}}}urlset")
    for page_url in (GALLERY, GALLERY + "volumes/"):
        node = ET.SubElement(sitemap, f"{{{SITEMAP}}}url")
        ET.SubElement(node, f"{{{SITEMAP}}}loc").text = page_url
    for volume in volumes:
        name = volume_name(volume)
        items = sorted(groups[volume], key=lambda entry: entry["number"])
        canonical = GALLERY + f"volumes/{volume:02d}.html"
        node = ET.SubElement(sitemap, f"{{{SITEMAP}}}url")
        ET.SubElement(node, f"{{{SITEMAP}}}loc").text = canonical
        for entry in items:
            image = ET.SubElement(node, f"{{{IMAGES}}}image")
            ET.SubElement(image, f"{{{IMAGES}}}loc").text = site_url(entry["image"])
        cards = "\n".join(card(entry) for entry in items)
        body = f"""    <section class="gallery">
      <h1 class="volume-title">{name}の挿絵</h1>
      <p class="gallery-message">第{items[0]['number']}〜{items[-1]['number']}話・{len(items)}点。絵を選ぶと原画を開けます。</p>
      <nav class="volume-directory" aria-label="巻を選ぶ">{volume_links(volumes, volume)}</nav>
      <div class="gallery-grid">{cards}
      </div>
    </section>"""
        description = f"クランポック編集のくらんぽ版『吾妻鏡』{name}。第{items[0]['number']}〜{items[-1]['number']}話の創作挿絵と本文。"
        (target / f"{volume:02d}.html").write_text(
            shell(f"吾妻鏡 {name}の挿絵", description, canonical, body, items), encoding="utf-8",
        )
    ET.indent(sitemap, space="  ")
    ET.ElementTree(sitemap).write(site_root / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    print(f"{len(entries):,} images in {len(volumes)} volumes")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("catalogue", type=Path)
    cli.add_argument("site_root", type=Path)
    args = cli.parse_args()
    build(args.catalogue, args.site_root)


if __name__ == "__main__":
    main()
