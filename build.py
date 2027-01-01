#!/usr/bin/env python3
"""Builds timelines.thebizdom.in from data/. Python 3 only, nothing to install.
Run: python3 build.py   Output: dist/ (upload the folder as it is)."""
import csv, html, json, re, shutil
from pathlib import Path
from urllib.parse import urlparse, unquote, quote

SHOW_UNSOURCED = False    # every effect on the site has a link. True also shows the ones marked "Source needed"
SITE = 'https://timelines.thebizdom.in'
HERE = Path(__file__).parent; OUT = HERE / 'dist'
rd = lambda n: list(csv.DictReader(open(HERE / 'data' / n, encoding='utf-8-sig')))
split = lambda s: [x.strip() for x in s.split(' ; ') if x.strip()]
e = lambda s: html.escape(str(s), quote=True)
ERAS = ['Before 1500', '1500 to 1756', '1757 to 1857', '1858 to 1913', '1914 to 1946', '1947 to 1990', '1991 to 2007', '2008 to now']
LINK = {'Direct': 'd', 'Contributing': 'c', 'Made possible later': 'm', 'Debated': 'x', '': 'd'}
EFFECT = {'Gained': ('Gained', 'g'), 'Lost': ('Lost', 'l'), 'Mixed': ('Gained and lost', 'b'), 'India was the source': ('India gave', 's'), 'Unclear': ('Unclear', 'u')}
MEAN = {'Direct': 'A source says the event caused the effect.', 'Contributing': 'One of several causes.', 'Made possible later': 'The effect needed this event, and much else besides.', 'Debated': 'Historians disagree.'}
slug = lambda s: re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')

# ---------- load and check ----------
EV = rd('timelines-final-events.csv'); PW = rd('timelines-final-pathways.csv')
POST = json.load(open(HERE / 'data' / 'posts.json', encoding='utf-8'))
EXTRA_LINKS = json.loads((HERE / 'data' / 'extra-story-links.json').read_text(encoding='utf-8')) if (HERE / 'data' / 'extra-story-links.json').exists() else {}
AUTO_LINKS = json.loads((HERE / 'data' / 'story-event-links.json').read_text(encoding='utf-8')) if (HERE / 'data' / 'story-event-links.json').exists() else {}
ORDER_LINKS = json.loads((HERE / 'data' / 'order-round-links.json').read_text(encoding='utf-8')) if (HERE / 'data' / 'order-round-links.json').exists() else {}
by = {}
for x in EV:
    assert x['event_id'] not in by, 'repeated event_id ' + x['event_id']
    by[x['event_id']] = x
    x['y'] = int(x['sort_year'])
    assert not x['india_first_year'] or int(x['india_first_year']) >= x['y'], 'India date before world date: ' + x['event_id']
    x['own'] = x['own_page'] == 'Yes'; x['src'] = split(x['sources']); x['posts'] = split(x['bizdom_posts'])
    for u in EXTRA_LINKS.get(x['event_id'], []) + AUTO_LINKS.get(x['event_id'], []):
        if u not in x['posts'] and u in POST: x['posts'].append(u)
    for p in x['posts']: assert p in POST, 'no title for post ' + p
    for n in ('first', 'second', 'third'):
        assert bool(x[n + '_read']) == (x[n + '_evidence'] in ('Source opened', 'theBizdom post')), 'link and evidence do not match: ' + x['event_id']
        for u in split(x[n + '_read']): assert u in x['src'] + x['posts'], 'link not listed for the event: ' + u
    x['steps'] = [(n, x[n + '_effect'], x[n + '_link'], x[n + '_evidence']) for n in ('first', 'second', 'third')
                  if x[n + '_effect'] and (SHOW_UNSOURCED or x[n + '_evidence'] != 'Source needed')]
if not SHOW_UNSOURCED: EV = [x for x in EV if x['first_evidence'] != 'Source needed']
EV.sort(key=lambda x: x['y']); ok = {x['event_id'] for x in EV}
PATHS = []; pid = {}
for r in PW:
    assert r['event_id'] in by, 'pathway names a missing event ' + r['event_id']
    if r['pathway_id'] not in pid:
        pid[r['pathway_id']] = dict(id=r['pathway_id'], t=r['pathway_title'], q=r['question'], st=[]); PATHS.append(pid[r['pathway_id']])
    if r['event_id'] in ok: pid[r['pathway_id']]['st'].append((by[r['event_id']], r['step_line']))
for x in EV: x['paths'] = [p for p in PATHS if any(s[0] is x for s in p['st'])]

# ---------- pieces ----------
pages = {}
NAV = [('/pathways/', 'Pathways'), ('/timeline/', 'Timeline'), ('/how-we-check/', 'How we check')]
LISTS = [('/gained/', 'What India gained'), ('/lost/', 'What India lost'), ('/gave/', 'What India gave')]
LABS = [('https://datalab.affluenceq.com/', 'Datalab'), ('https://www.getintel.in/', 'GetIntel'), ('https://fw.greyswanlabs.com/', 'Frameworks'), ('https://thegreyswan.substack.com/', 'TheGreySwan'), ('https://thecuriosity.substack.com/', 'TheCuriosity')]
FAM = [('/' if False else 'https://www.thebizdom.in/', 'Stories'), ('https://timelines.thebizdom.in/', 'Timelines'), ('https://play.thebizdom.in/', 'Play'), ('https://ask.thebizdom.in/', 'Ask'), ('https://www.thebizdom.in/collections/', 'Collections')]
FAM_FOOT = FAM + [('https://www.thebizdom.in/newsletter/', 'Newsletter'), ('https://www.thebizdom.in/contact/', 'Contact')]
def add(path, title, desc, body, cur='', ld=None):
    pages[path] = dict(title=title, desc=desc, body=body, cur=cur or path, pic=(re.findall(r'/static/covers/[^"]+', body) or ['/static/covers/the-bank-of-bombay-and-the-cotton-bubble.jpg'])[0], ld=ld)
def fam_html(items, cur_label):
    return ''.join(f'<a href="{u}"{" aria-current=page" if t == cur_label else ""}>{t}</a>' for u, t in items)
def header(cur):
    sub = ''.join(f'<a href="{u}"{" aria-current=page" if u == cur else ""}>{t}</a>' for u, t in NAV)
    menu_a = fam_html(FAM, 'Timelines') + sub + '<a href="https://www.thebizdom.in/">Read theBizdom</a>'
    net_a = fam_html(FAM, 'Timelines')
    return f'<a class="skip" href="#main">Skip to content</a><header class="top"><div class="wrap top-bar"><a class="brand" href="/">Timelines<small>by theBizdom</small></a><nav class="net-nav" aria-label="theBizdom network">{net_a}</nav><details class="menu"><summary>Menu</summary><div>{menu_a}</div></details></div><div class="wrap top-sub"><nav class="sub-nav" aria-label="Main">{sub}</nav></div></header>'
lk = lambda xs, end='': ''.join(f'<a href="{u}">{t}{end}</a>' for u, t in xs)
FOOT = f'<footer><div class="wrap"><div><strong>theBizdom</strong><p>Every business was something else first. Stories from Indian business history, from colonial trading houses to this year\'s IPOs.</p><p style="margin-top:10px"><a href="https://www.thebizdom.in/">Read theBizdom</a> · <a href="https://www.thebizdom.in/contact/">Contact and corrections</a></p><nav aria-label="theBizdom sites and newsletter">{lk(FAM_FOOT)}</nav></div><div><b>Timelines</b><nav aria-label="Timelines">{lk(NAV + LISTS)}</nav><b>Grey Swan Labs</b><nav aria-label="Grey Swan Labs">{lk(LABS, " ↗")}</nav></div></div></footer>'
def tag(x): t, c = EFFECT[x['effect_on_india']]; return f'<span class="tag {c}">{t}</span>'
NAMES = json.load(open(HERE / 'data' / 'source-names.json', encoding='utf-8'))    # a readable name for each outside source
def host(u):
    if u in NAMES: return NAMES[u]
    h = urlparse(u).netloc.replace('www.', '')
    return 'Wikipedia: ' + unquote(urlparse(u).path.split('/wiki/')[-1]).replace('_', ' ') if 'wikipedia.org' in h else h + ': ' + (unquote(urlparse(u).path).strip('/').split('/')[-1].replace('-', ' ') or 'home page')
def proof(x, n):
    """One line under an effect: the links that back it. No link, no line."""
    a = [f'<a href="{e(u)}">theBizdom: {e(POST[u]["title"])}</a>' if u in POST else f'<a href="{e(u)}" rel="noopener">{e(host(u))}</a>' for u in split(x[n + '_read'])]
    return f'<p class="read">{" ".join(a)}</p>' if a else ''
line = lambda l: f'<i class="ln {LINK[l]}" title="{e(l)}"></i>'
KEY = '<ul class="key">' + ''.join(f'<li>{line(k)}{k}</li>' for k in MEAN) + '</ul>'
ORDERS = '<p class="orders"><b>First</b> is direct and immediate. <b>Second</b> comes out of the first. <b>Third</b> comes later, and changes how a system, a habit or a whole trade works.</p>'
NAME = {'first': 'First effect', 'second': 'Second effect', 'third': 'Third effect'}
name = lambda x, n: 'Later effect' if n == 'third' and not any(s[0] == 'second' for s in x['steps']) else NAME[n]    # the second effect has no source yet
title = lambda x: f'<a href="/{x["event_id"]}/">{e(x["world_event"])}</a>' if x['own'] else e(x['world_event'])
yr = lambda y: f'{-y} BCE' if y < 0 else str(y)
def chain(x):
    st = x['steps']; go = lambda l: f'<div class="go">{line(l)}</div>'
    o = f'<li class="w">{go(st[0][2])}<b>{e(x["world_date"])}</b><h2>{title(x)}</h2></li>'
    for i, (n, t, l, ev) in enumerate(st): o += f'<li>{go(st[i+1][2]) if i + 1 < len(st) else ""}<b>{name(x, n)}</b><p>{e(t)}</p></li>'
    return f'<ol class="chain">{o}</ol>'
def spine(x):
    o = f'<li><div class="anchor"><b>In the world, {e(x["world_date"])}</b><p>{e(x["world_event"])}</p></div></li>'
    for i, (n, t, l, ev) in enumerate(x['steps']):
        o += f'<li class="s{i+1}"><div class="link {LINK[l]}"><i title="{e(l)}"></i></div><div class="step"><b>{name(x, n)}{", " + e(x["india_date"]) if n == "first" else ""}</b><p>{e(t)}</p>{proof(x, n)}</div></li>'
    return f'<ol class="spine">{o}</ol>'
def more(x):
    r = x['steps'][1:]
    if not r: return ''
    return f'<details class="more"><summary><span class="more-closed">{len(r)} more step{"s" if len(r) > 1 else ""}</span><span class="more-open">Show fewer steps</span></summary><ol class="mini">' + ''.join(f'<li><b>{name(x, n)}</b><p>{e(t)}</p>{proof(x, n)}</li>' for n, t, l, ev in r) + '</ol></details>'
def dots(p):
    ys = [s[0]['y'] for s in p['st']]; a, b = min(ys), max(ys); w = max(1, b - a)
    c = ''.join(f'<circle cx="{7 + 386 * (y - a) / w:.1f}" cy="8" r="5"/>' for y in ys)
    return f'<svg class="dots" viewBox="0 0 400 16" aria-hidden="true"><path d="M7 8H393" stroke="#C9D6D2" stroke-width="2"/><g fill="#23786D">{c}</g></svg><div class="span"><span>{yr(a)}</span><span>{len(ys)} events</span><span>{yr(b)}</span></div>'
def cover(u, alt=''): return f'<img src="/static/covers/{POST[u]["cover"]}" alt="{e(alt)}" width="560" height="315" loading="lazy">' if POST[u].get('cover') else ''
def index(ps): return '<div class="index">' + ''.join(f'<div><a href="/path/{p["id"]}/"><h3>{e(p["t"])}</h3><span>{yr(p["st"][0][0]["y"])} to {yr(p["st"][-1][0]["y"])}</span><p>{e(p["q"])}</p><span>{len(p["st"])} events</span></a></div>' for p in ps) + '</div>'
def story(u):
    p = POST[u]; return f'<a class="story" href="{e(u)}">{cover(u)}<div><h3>{e(p["title"])}</h3><p>{e(re.sub(r"\s*[—–]\s*", ", ", p["desc"]))}</p><span>{p["mins"]} min read on theBizdom</span></div></a>'
def row(x): return f'<article class="row" id="{x["event_id"]}" data-t="{slug(x["theme"])}" data-f="{slug(x["effect_on_india"])}" data-more="{e(x["theme"])}"><p class="when">{e(x["world_date"])}</p><h3>{title(x)}</h3><div class="mid">{line(x["first_link"])}</div><div><p>{e(x["first_effect"])}</p>{proof(x, "first")}{tag(x)}{more(x)}</div></article>'

# ---------- home ----------
hero = by['1861-american-civil-war-cuts-off']
LEAD = [('cotton', 'https://www.thebizdom.in/the-bank-of-bombay-and-the-cotton-bubble/'), ('numbers', 'https://www.thebizdom.in/when-europe-distrusted-zero/'), ('oil', 'https://www.thebizdom.in/the-price-of-a-barrel-indias-history-of-oil-shocks/')]
START = ['350-sugar-juice-turned-solid-crystals', '1834-britain-abolishes-slavery-colonies', '1894-plague-breaks-out-hong-kong', '1973-arab-producers-cut-oil-supplies', '1931-britain-leaves-gold-standard', '1992-united-states-sanctions-isro-russia']
n = lambda k: sum(x['effect_on_india'] == k for x in EV)
COUNT = [('/gained/', 'g', n('Gained'), 'India gained'), ('/lost/', 'l', n('Lost'), 'India lost'), ('/timeline/?india=mixed', 'b', n('Mixed'), 'Some gained, some lost'), ('/gave/', 's', n('India was the source'), 'India gave the world')]
lead_ids = [i for i, _ in LEAD]
add('/', 'Timelines by theBizdom: world events and what they did to India', 'History as a pathway. Follow world events to their first, second and third effects on India.', f"""
<div class="wrap hero"><div class="say"><h1>History as a pathway</h1><div><p class="lead">Something happens in the world. Follow what it did to India first, what that led to, and where it ended up.</p><div class="btns"><a class="btn on" href="/pathways/">Choose a pathway</a><a class="btn" href="/timeline/">See all {len(EV)} events</a></div></div></div>
{chain(hero)}{ORDERS}<div class="under">{KEY}<a href="/how-we-check/">What the lines mean</a></div></div>
<div class="band white"><div class="wrap"><h2>Pathways</h2><p class="sub">Each one joins events that are usually taught apart, and leaves you with a question.</p>
<div class="three">{''.join(f'<a href="/path/{i}/">{cover(u)}<h3>{e(pid[i]["t"])}</h3><p>{e(pid[i]["q"])}</p>{dots(pid[i])}</a>' for i, u in LEAD)}</div>{index([p for p in PATHS if p['id'] not in lead_ids])}</div></div>
<div class="band deep"><div class="wrap"><h2>What India got out of it</h2><p class="sub">Every event is marked by what the record shows for India.</p><div class="ledger" aria-hidden="true">{''.join(f'<a class="{c}" href="{u}" style="flex:{k}" tabindex="-1"></a>' for u, c, k, t in COUNT)}</div><div class="nums">{''.join(f'<a class="{c}" href="{u}"><strong>{k}</strong><span><i></i>{t}</span></a>' for u, c, k, t in COUNT)}</div></div></div>
<div class="band"><div class="wrap"><h2>Six places to start</h2><div class="disp">{''.join(f'<div><a href="/{i}/">{cover(next((u for u in by[i]["posts"] if u not in dict(LEAD).values()), by[i]["posts"][0]))}<div><span class="when">{e(by[i]["world_date"])}</span><h3>{e(by[i]["world_event"])}</h3><p>{e(by[i]["first_effect"])}</p></div></a></div>' for i in START)}</div></div></div>""")

# ---------- pathways ----------
add('/pathways/', 'Pathways: how world events joined up in India', f'{len(PATHS)} pathways through history, each with a question to think about.', f'<div class="wrap head"><h1>Pathways</h1><p class="lead">Events that are usually taught apart, put in the order they happened. Each pathway ends with a question and no answer.</p></div><div class="wrap" style="padding-bottom:70px">{index(PATHS).replace("margin-top", "")}</div>')
for i, p in enumerate(PATHS):
    o = ''; prev = None; reads = []; m = ''
    for k, (x, l) in enumerate(p['st'], 1):
        g = x['y'] - prev if prev is not None else 0; prev = x['y']
        gap = f'<span class="gap">{g} year{"s" if g != 1 else ""} on</span>' if g > 0 else ''
        m += f'<li><a href="#s{k}" title="{e(l)}">{yr(x["y"])}</a></li>'
        o += f'<li id="s{k}"><p class="when">{e(x["world_date"])}{gap}</p><span class="n"></span><div class="t"><h2>{e(l)}</h2><p>{title(x)}</p><p>{e(x["first_effect"])}</p>{proof(x, "first")}{more(x)}</div></li>'
        for u in x['posts'][:1]:
            if u not in reads: reads.append(u)
    nx = [PATHS[(i + k) % len(PATHS)] for k in (1, 2, 3, 4)]
    col_xlink = '<p class="path-col-link"><a href="https://www.thebizdom.in/collections/computing-and-the-digital-turn/" style="color:#0B6F66;font-weight:600;text-decoration:none!important;box-shadow:none!important;border-bottom:0!important;">Explore the Computing &amp; the Digital Turn collection on theBizdom</a></p>' if p['id'] == 'numbers' else ''
    ol_items = ORDER_LINKS.get(p['id'], [])
    order_links_html = ('<p class="path-order-links" style="margin:14px 0 0;line-height:1.9"><span style="font-weight:600;color:#163936">Put it in order on Play:</span> ' + ' &middot; '.join(f'<a href="{e(item["url"])}" style="color:#0B6F66;font-weight:600;text-decoration:none!important;box-shadow:none!important;border-bottom:0!important;">{e(item["title"])}</a>' for item in ol_items) + '</p>') if ol_items else ''
    il_items = []
    for k, (x, l) in enumerate(p['st'], 1):
        u = f'{SITE}/{x["event_id"]}/' if x['own'] else f'{SITE}/path/{p["id"]}/#s{k}'
        il_items.append({'@type': 'ListItem', 'position': k, 'name': x['world_event'], 'url': u})
    il_ld = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': p['t'], 'description': p['q'], 'numberOfItems': len(il_items), 'itemListElement': il_items}
    add(f'/path/{p["id"]}/', f'{p["t"]} | Timelines', f'{p["q"]} {len(p["st"])} events, from {p["st"][0][0]["world_date"]} to {p["st"][-1][0]["world_date"]}.', f"""<div class="wrap head"><h1>{e(p["t"])}</h1><p class="lead">{e(p["q"])}</p>{col_xlink}{order_links_html}<nav aria-label="Steps in this pathway"><ol class="map">{m}</ol></nav></div><div class="wrap" style="padding-bottom:56px"><ol class="walk">{o}</ol></div>
<div class="band deep"><div class="wrap ask"><div><p class="k">Now you decide</p><p class="q">{e(p["q"])}</p></div><button class="btn copy" type="button" data-url="{SITE}/path/{p["id"]}/" hidden>Copy link</button></div></div>
{f'<div class="band white"><div class="wrap"><h2>Read more on theBizdom</h2><div class="reads">{"".join(map(story, reads[:6]))}</div></div></div>' if reads else ''}
<div class="band"><div class="wrap"><h2>Take another pathway</h2>{index(nx)}</div></div>""", '/pathways/', [il_ld])

# ---------- timeline and shared lists ----------
themes = sorted({x['theme'] for x in EV})
def eras(xs): return ''.join(f'<section class="era" id="{slug(r)}"><h2>{r}</h2>{"".join(row(x) for x in xs if x["era"] == r)}</section>' for r in ERAS if any(x['era'] == r for x in xs))
def timeline_eras(xs):
    groups = [(r, [x for x in xs if x['era'] == r]) for r in ERAS]
    groups = [(r, rows) for r, rows in groups if rows]
    out = ''
    for i, (r, rows) in enumerate(groups):
        cnt = f'{len(rows)} event{"s" if len(rows) != 1 else ""}'
        out += f'<details class="era" id="{slug(r)}"{" open" if i == 0 else ""}><summary><span class="era-title" role="heading" aria-level="2">{e(r)}</span> <span class="era-count">{cnt}</span></summary><div class="era-rows">{"".join(row(x) for x in rows)}</div></details>'
    return out
chip = lambda v, t, k, on='': f'<label class="chip"><input type="radio" name="india" value="{v}"{on}><span>{t} <b>{k}</b></span></label>'
chips = chip('', 'All', len(EV), ' checked') + ''.join(chip(slug(k), EFFECT[k][0], n(k)) for k in ('Gained', 'Lost', 'Mixed', 'India was the source', 'Unclear'))
add('/timeline/', f'Timeline: {len(EV)} world events and what they did to India', 'The full list, oldest first, with the first effect on India beside each event.', f"""<div class="wrap head" style="padding-bottom:8px"><h1>Timeline</h1><p class="lead">The world on one side, India on the other. Oldest first.</p>
<form class="filters" hidden><fieldset><legend>For India</legend>{chips}</fieldset><label class="lab">Search<input name="q" type="search" placeholder="Cotton, Bombay, patent"></label><label class="lab">Subject<select name="subject"><option value="">All subjects</option>{"".join(f'<option value="{slug(t)}">{e(t)}</option>' for t in themes)}</select></label></form><div class="under"><div class="count-box"><p class="count" role="status"></p><button class="open-all" type="button" hidden>Open all</button></div>{KEY}</div></div>
<nav class="jump" aria-label="Periods"><div class="wrap">{"".join(f'<a href="#{slug(r)}" data-era="{slug(r)}">{r}</a>' for r in ERAS if any(x['era'] == r for x in EV))}</div></nav><div class="wrap eras-wrap" style="padding-bottom:70px">{timeline_eras(EV)}</div>""")
for path, k, h, d in [('/gained/', 'Gained', 'What India gained', 'Events where the record shows a gain and no matching loss.'), ('/lost/', 'Lost', 'What India lost', 'Events where the record shows a loss and no matching gain.'), ('/gave/', 'India was the source', 'What India gave the world', 'Things that began in India and changed life elsewhere.')]:
    xs = [x for x in EV if x['effect_on_india'] == k]
    add(path, f'{h} | Timelines', d, f'<div class="wrap head" style="padding-bottom:0"><h1>{h}</h1><p class="lead">{d}</p><p class="meta"><a href="/timeline/">See all {len(EV)} events</a></p></div><div class="wrap" style="padding-bottom:70px">{eras(xs)}</div>', '/timeline/')

# ---------- events ----------
OWN = [x for x in EV if x['own']]
for i, x in enumerate(OWN):
    facts = [('In the world', x['world_date']), ('Reached India', x['india_date'])]
    if x['years_between'] not in ('', '0') and x['y'] > 0: facts.append(('Years between', x['years_between']))
    ways = ''
    for p in x['paths']:
        k = [s[0] for s in p['st']].index(x); b = ''
        for lab, j in (('Before', k - 1), ('After', k + 1)):
            if 0 <= j < len(p['st']):
                z, l = p['st'][j]; u = f'/{z["event_id"]}/' if z['own'] else f'/path/{p["id"]}/'
                b += f'<a class="to" href="{u}"><span>{lab}, {e(z["world_date"])}</span>{e(l)}</a>'
            else: b += '<span></span>'
        ways += f'<li><div><h3><a href="/path/{p["id"]}/">{e(p["t"])}</a></h3><p>{e(p["q"])}</p></div>{b}</li>'
    pn = ''.join(f'<a href="/{z["event_id"]}/"><span>{lab}, {e(z["world_date"])}</span>{e(z["world_event"])}</a>' for lab, z in (('Earlier', OWN[i-1] if i else None), ('Later', OWN[i+1] if i + 1 < len(OWN) else None)) if z)
    first = f'<div class="lead-story">{story(x["posts"][0])}</div>' if x['posts'] else ''
    ev_url = f'{SITE}/{x["event_id"]}/'
    art_ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': x['world_event'], 'description': x['first_effect'], 'url': ev_url, 'mainEntityOfPage': {'@type': 'WebPage', '@id': ev_url}, 'author': {'@type': 'Organization', 'name': 'theBizdom', 'url': 'https://www.thebizdom.in/'}, 'publisher': {'@type': 'Organization', 'name': 'theBizdom', 'url': 'https://www.thebizdom.in/'}}
    first_cover = POST[x['posts'][0]].get('cover') if x['posts'] else ''
    if first_cover: art_ld['image'] = f'{SITE}/static/covers/{first_cover}'
    crumb_ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': 'Timelines', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': 'Timeline', 'item': SITE + '/timeline/'},
        {'@type': 'ListItem', 'position': 3, 'name': x['world_event'], 'item': ev_url}]}
    ask_href = 'https://ask.thebizdom.in/?q=' + quote('What does theBizdom say about ' + x['world_event'] + '?', safe='')
    ask_line = f'<div class="wrap ask-end"><p><a href="{e(ask_href)}">Ask about this event</a></p></div>' if x['posts'] else ''
    add(f'/{x["event_id"]}/', f'{x["world_event"]}: what it did to India', x['first_effect'], f"""<div class="wrap head"><h1>{e(x["world_event"])}</h1><p class="meta"><span>{e(x["world_date"])}</span><span>{e(x["theme"])}</span>{tag(x)}</p></div>
<div class="wrap cols"><div>{spine(x)}{ORDERS}{KEY}</div><aside class="side">{first}<dl class="facts">{"".join(f"<div><dt>{a}</dt><dd>{e(b)}</dd></div>" for a, b in facts)}</dl><p><a href="/how-we-check/">What the lines mean</a></p></aside></div>
{f'<div class="band white"><div class="wrap"><h2>More on theBizdom</h2><div class="reads">{"".join(map(story, x["posts"][1:4]))}</div></div></div>' if len(x["posts"]) > 1 else ''}
{f'<div class="band"><div class="wrap"><h2>Where this leads</h2><ol class="ways">{ways}</ol></div></div>' if ways else ''}
<div class="wrap"><nav class="pn" aria-label="Events in time order">{pn}</nav></div>{ask_line}""", '/timeline/', [art_ld, crumb_ld])

# ---------- how we check ----------
add('/how-we-check/', 'How we check | Timelines', 'What gets in, and how to read the lines.', f"""<div class="wrap head" style="padding-bottom:10px"><h1>How we check</h1><p class="lead">"After" is not "because of". The further an effect is from its event, the harder it is to prove, so each one is shown with its own line.</p></div><div class="wrap"><div class="prose">
<h2>Three orders</h2><p><strong>First effect.</strong> Direct and immediate. A ban in Britain closes a market for Indian cloth.</p><p><strong>Second effect.</strong> It comes out of the first. With no Indian rival at home, British makers have a reason to copy the cloth.</p><p><strong>Third effect.</strong> It comes later, and changes a system, a habit or a structure in a way that was not obvious at the start. Copying the cloth leads to machines, and the flow of cloth turns round.</p><p>To find a third effect we ask three things. Does the result act back on its cause? What is scarce now that was not scarce before? What does the answer make people depend on? The idea is set out in <a href="https://thegreyswan.substack.com/p/the-third-order" rel="noopener">The third order</a>, on TheGreySwan.</p>
<h2>The line</h2><p>The line between two steps shows how strong the link is.</p><div class="lines">{"".join(f'<div>{line(k)}<strong>{k}</strong><span>{v}</span></div>' for k, v in MEAN.items())}</div>
<h2>The links</h2><p>The link under an effect is where you can read about it, in a theBizdom story, an outside source or both. An effect with no source is not shown. When the second effect is missing, the third is called "Later effect".</p>
<h2>What gets in</h2><p>An event must have happened outside India, or begun in India and changed the world. It needs a date, and an effect in India that can be named. The effect cannot come before its cause.</p>
<h2>Gained, lost, gave</h2><p>"Gained" means the record shows a gain and no matching loss. "Lost" is the reverse. "Gained and lost" means both are on record, often for different people. "India gave" means it began here.</p>
<h2>No forecasts</h2><p>This site says what happened. It does not say what will happen next, and it does not answer the questions at the end of each pathway.</p></div></div>""")

# ---------- write ----------
def ld_tags(p):
    blocks = p.get('ld') or []
    return ''.join('<script type="application/ld+json">' + json.dumps(b, ensure_ascii=False).replace('</', '<\\/') + '</script>' for b in blocks)
def document(path, p):
    d = e(re.sub(r'(.{150}\S*).*', r'\1', p['desc']))
    analytics = '''<script async src="https://www.googletagmanager.com/gtag/js?id=G-VLDC5J7T75"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag('js',new Date());gtag('config','G-VLDC5J7T75');</script>'''
    return f'<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(p["title"])}</title><meta name="description" content="{d}"><link rel="canonical" href="{SITE}{path}"><meta name="theme-color" content="#163936"><meta property="og:type" content="website"><meta property="og:title" content="{e(p["title"])}"><meta property="og:description" content="{d}"><meta property="og:url" content="{SITE}{path}"><meta property="og:image" content="{SITE}{p["pic"]}"><meta name="twitter:card" content="summary_large_image"><link rel="stylesheet" href="/static/site.css">{ld_tags(p)}{analytics}</head><body>{header(p["cur"])}<main id="main">{p["body"]}</main>{FOOT}<script src="/static/site.js" defer></script></body></html>'
if __name__ == '__main__':
    for p in pages.values():
        for u in re.findall(r'href="(/[^"#?]*)', p['body']): assert u in pages, 'broken link ' + u
    shutil.rmtree(OUT, ignore_errors=True)
    for path, p in pages.items():
        f = OUT / path.strip('/') / 'index.html'; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(document(path, p), encoding='utf-8')
    used = {c for p in pages.values() for c in re.findall(r'/static/covers/([^"]+)', p['body'])}    # only the pictures the pages show
    shutil.copytree(HERE / 'static', OUT / 'static', ignore=lambda d, fs: [f for f in fs if f.endswith('.jpg') and f not in used])
    assert all((OUT / 'static/covers' / c).exists() for c in used)
    (OUT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{SITE}{u}</loc></url>' for u in pages) + '</urlset>')
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    (OUT / 'CNAME').write_text('timelines.thebizdom.in\n')
    (OUT / '.nojekyll').write_text('')
    first = {}
    for k in range(3):    # a post points to the event where it is the lead read
        for x in OWN:
            for u in x['posts'][k:k+1]: first.setdefault(u, x)
    (HERE / 'links-for-thebizdom.csv').write_text('post,timeline_page,line\n' + ''.join(f'{u},{SITE}/{x["event_id"]}/,"The world event behind this story: {x["world_event"]}"\n' for u, x in first.items()), encoding='utf-8')
    print(len(pages), 'pages,', len(OWN), 'events with a page,', len(PATHS), 'pathways')
