#!/usr/bin/env python3
"""Publish the next queued blog article.

Run from the repo root (GitHub Actions runs it once a day, see
.github/workflows/publish-blog.yml):

    python3 tools/publish-next-post.py            # publish 1 article dated today (Toronto time)
    python3 tools/publish-next-post.py --date 2026-12-20
    python3 tools/publish-next-post.py --dry-run  # show what would be published

Queue layout (blog-queue/ is excluded from the Vercel deploy by .vercelignore):

    blog-queue/NN-slug.html      article, with __DATE__ / __DATE_LONG__ placeholders
    blog-queue/img/slug.webp     hero image, 1600x900

Publishing one article:
  1. fills in the date placeholders and moves the article to blog/slug.html,
  2. moves the hero image to assets/img/blog/slug.webp,
  3. adds a card at the top of the blog index (blog/index.html),
  4. regenerates sitemap.xml, llms.txt and llms-full.txt (tools/build-seo.py).

An empty queue is not an error: the script prints a note and exits 0.
"""
import argparse
import datetime
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, 'blog-queue')


def toronto_today():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo('America/Toronto')).date()
    except Exception:
        return datetime.date.today()


def next_item():
    items = sorted(f for f in glob.glob(os.path.join(QUEUE, '*.html'))
                   if re.match(r'^\d{2,3}-[a-z0-9-]+\.html$', os.path.basename(f)))
    return items[0] if items else None


def card_html(src, slug, date):
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', src, re.S).group(1).strip()
    desc = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', src).group(1)
    crumbs = re.search(r'<div class="crumbs">(.*?)</div>', src, re.S).group(1)
    cat = re.sub(r'<[^>]+>', '', crumbs).split('/')[-1].strip()
    mins = re.search(r'(\d+)\s*min read', src)
    kicker = '%s · %s min read' % (cat, mins.group(1)) if mins else cat
    return (
        '  <a class="post-card has-img" href="/blog/%(slug)s.html">\n'
        '    <img class="thumb" src="/assets/img/blog/%(slug)s.webp" width="400" height="250" alt="" loading="lazy" decoding="async"/>\n'
        '    <div>\n'
        '      <div class="kicker">%(kicker)s</div>\n'
        '      <h2>%(h1)s</h2>\n'
        '      <p class="dek">%(desc)s</p>\n'
        '      <div class="meta">Updated %(month)s<span class="sep">·</span>Mike, Drivee Editorial</div>\n'
        '    </div>\n'
        '  </a>\n\n'
    ) % {'slug': slug, 'kicker': kicker, 'h1': h1, 'desc': desc, 'month': date.strftime('%B %Y')}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', help='publish date YYYY-MM-DD (default: today in Toronto)')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    date = datetime.date.fromisoformat(args.date) if args.date else toronto_today()
    item = next_item()
    if not item:
        print('blog-queue is empty, nothing to publish')
        return 0

    slug = re.sub(r'^\d+-', '', os.path.basename(item))[:-len('.html')]
    dest = os.path.join(ROOT, 'blog', slug + '.html')
    img_src = os.path.join(QUEUE, 'img', slug + '.webp')
    img_dest = os.path.join(ROOT, 'assets', 'img', 'blog', slug + '.webp')

    if os.path.exists(dest):
        sys.exit('blog/%s.html already exists - rename or remove %s' % (slug, item))
    if not os.path.exists(img_src):
        sys.exit('missing hero image %s' % img_src)

    with open(item, encoding='utf-8') as f:
        src = f.read()
    if '__DATE__' not in src:
        sys.exit('%s has no __DATE__ placeholder' % item)
    long_date = '%s %d, %d' % (date.strftime('%B'), date.day, date.year)
    src = src.replace('__DATE_LONG__', long_date).replace('__DATE__', date.isoformat())
    if '__DATE' in src:
        sys.exit('unknown date placeholder left in %s' % item)

    print('publishing %s as blog/%s.html dated %s' % (os.path.basename(item), slug, date))
    if args.dry_run:
        return 0

    index_path = os.path.join(ROOT, 'blog', 'index.html')
    with open(index_path, encoding='utf-8') as f:
        index = f.read()
    marker = '<section class="index-grid">\n\n'
    if marker not in index:
        sys.exit('blog/index.html: index-grid marker not found')
    if 'href="/blog/%s.html"' % slug not in index:
        index = index.replace(marker, marker + card_html(src, slug, date), 1)

    with open(dest, 'w', encoding='utf-8') as f:
        f.write(src)
    os.replace(img_src, img_dest)
    os.remove(item)
    with open(index_path, 'w', encoding='utf-8') as f:
        f.write(index)

    subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'build-seo.py')], cwd=ROOT, check=True)
    left = len(glob.glob(os.path.join(QUEUE, '[0-9]*.html')))
    print('done, %d left in the queue' % left)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write('url=https://www.drivee.ca/blog/%s.html\n' % slug)
    return 0


if __name__ == '__main__':
    sys.exit(main())
