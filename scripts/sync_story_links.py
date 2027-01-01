#!/usr/bin/env python3
"""Sync story-to-event links from published theBizdom posts into Timelines data.

When a published story links to an event page (timelines.thebizdom.in/<event_id>/),
the event page lists that story at its next build.

Outputs:
  data/story-event-links.json  event_id -> [story_url, ...] (auto-discovered)
  data/posts.json              story metadata used for cards (merged, never shrinks)
  static/covers/<file>         cover images for newly linked stories

Safe to run offline or in CI: on network failure it keeps committed data and exits 0.
"""
import argparse
import os
import concurrent.futures
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
DATA = HERE / 'data'
COVERS = HERE / 'static' / 'covers'
UA = 'timelines-story-link-sync/1.0 (+https://timelines.thebizdom.in)'


def fetch(url, timeout=25):
    headers = {'User-Agent': UA, 'Accept': 'application/vnd.github+json'}
    tok = os.environ.get('GITHUB_TOKEN')
    if tok and 'api.github.com' in url:
        headers['Authorization'] = 'Bearer ' + tok
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def unquote_scalar(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ('"', "'"):
        inner = v[1:-1]
        return inner.replace("''", "'") if v[0] == "'" else inner.replace('\\"', '"')
    return v


def parse_post(text, fname):
    if not text.startswith('---'):
        return None
    end = text.find('\n---', 3)
    if end == -1:
        return None
    fm = text[3:end]
    body = text[end + 4:]
    fields = {}
    for line in fm.splitlines():
        m = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
        if m and m.group(1) not in fields:
            fields[m.group(1)] = unquote_scalar(m.group(2))
    slug = fields.get('slug') or re.sub(r'^\d{4}-\d{2}-\d{2}-', '', Path(fname).stem)
    slug = slug.strip('/')
    title = fields.get('title', '').strip()
    if not slug or not title:
        return None
    desc = (fields.get('description') or fields.get('subtitle') or '').strip()
    img = (fields.get('optimized_image') or fields.get('image') or '').strip()
    plain = re.sub(r'!\[[^\]]*\]\([^)]*\)', ' ', body)
    plain = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', plain)
    words = len(re.findall(r'\S+', plain))
    mins = max(1, round(words / 200))
    events = sorted(set(re.findall(r'https?://(?:www\.)?timelines\.thebizdom\.in/([a-z0-9-]+)/?', text)))
    return {
        'url': 'https://www.thebizdom.in/' + slug + '/',
        'title': title,
        'desc': desc,
        'mins': mins,
        'img_path': img if img.startswith('/') else '',
        'events': events,
    }


def load_posts_local(posts_dir):
    out = []
    for f in sorted(Path(posts_dir).glob('*.md')):
        try:
            p = parse_post(f.read_text(encoding='utf-8'), f.name)
            if p:
                out.append(p)
        except Exception as ex:  # noqa: BLE001
            print(f'skip {f.name}: {ex}', file=sys.stderr)
    return out


def load_posts_remote():
    tree_url = 'https://api.github.com/repos/sidart/bizdom/git/trees/master?recursive=1'
    tree = json.loads(fetch(tree_url, timeout=40).decode('utf-8'))
    paths = [it['path'] for it in tree.get('tree', []) if it['path'].startswith('_posts/') and it['path'].endswith('.md')]
    out = []

    def one(p):
        raw = 'https://raw.githubusercontent.com/sidart/bizdom/master/' + p
        try:
            return parse_post(fetch(raw).decode('utf-8'), p.split('/')[-1])
        except Exception:
            return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
        for p in ex.map(one, paths):
            if p:
                out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--posts-dir', default='', help='Local _posts directory (optional, mainly for local runs)')
    args = ap.parse_args()

    own_events = set()
    import csv
    with open(DATA / 'timelines-final-events.csv', encoding='utf-8-sig') as fh:
        for row in csv.DictReader(fh):
            if row['own_page'] == 'Yes':
                own_events.add(row['event_id'])

    posts_json_path = DATA / 'posts.json'
    POST = json.loads(posts_json_path.read_text(encoding='utf-8'))
    story_links_path = DATA / 'story-event-links.json'
    extra_path = DATA / 'extra-story-links.json'
    extra = json.loads(extra_path.read_text(encoding='utf-8')) if extra_path.exists() else {}

    try:
        posts = load_posts_local(args.posts_dir) if args.posts_dir else load_posts_remote()
    except Exception as ex:  # noqa: BLE001
        print(f'story link sync skipped (network/source error): {ex}', file=sys.stderr)
        return 0

    auto = {}
    meta_by_url = {}
    for p in posts:
        meta_by_url[p['url']] = p
        for ev in p['events']:
            if ev in own_events:
                auto.setdefault(ev, [])
                if p['url'] not in auto[ev]:
                    auto[ev].append(p['url'])

    # Include metadata for the explicit 5a links too
    for ev, urls in extra.items():
        for u in urls:
            slug = u.strip('/').split('/')[-1]
            if u not in meta_by_url:
                try:
                    raw_posts = None
                    # try local file by slug first, then remote raw via API-free raw guess
                    if args.posts_dir:
                        for f in Path(args.posts_dir).glob(f'*-{slug}.md'):
                            raw_posts = parse_post(f.read_text(encoding='utf-8'), f.name)
                            if raw_posts:
                                meta_by_url[u] = raw_posts
                                break
                except Exception:  # noqa: BLE001
                    pass

    all_urls = set(u for urls in auto.values() for u in urls)
    for urls in extra.values():
        all_urls.update(urls)

    changed_covers = 0
    for u in sorted(all_urls):
        meta = meta_by_url.get(u)
        if not meta:
            continue
        slug = u.strip('/').split('/')[-1]
        entry = POST.get(u, {})
        cover_name = Path(meta['img_path']).name if meta['img_path'] else entry.get('cover', '')
        if cover_name:
            dest = COVERS / cover_name
            if not dest.exists() and meta['img_path']:
                try:
                    blob = fetch('https://www.thebizdom.in' + meta['img_path'], timeout=30)
                    dest.write_bytes(blob)
                    changed_covers += 1
                except Exception as ex:  # noqa: BLE001
                    print(f'cover download failed for {u}: {ex}', file=sys.stderr)
                    cover_name = entry.get('cover', '')
            if cover_name and not dest.exists():
                cover_name = ''
        else:
            cover_name = ''
        POST[u] = {
            'title': meta['title'],
            'desc': meta['desc'] or entry.get('desc', ''),
            'mins': meta['mins'],
            'cover': cover_name,
        }

    # Keep previously committed auto links if a post fetch hiccup dropped them? Only overwrite with fresh full run results.
    story_links_path.write_text(json.dumps(dict(sorted(auto.items())), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    posts_json_path.write_text(json.dumps(dict(sorted(POST.items())), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'synced {sum(len(v) for v in auto.values())} story links across {len(auto)} events; added {changed_covers} covers')
    return 0


if __name__ == '__main__':
    sys.exit(main())
