"""관리자 페이지에서 바꾼 시공 사례를 검색용 정적 페이지에 맞춘다.

- 관리자에서 새로 추가한 현장: works/<id>/index.html 을 새로 만든다(검색로봇이 읽을 수 있게).
- 관리자에서 숨긴 현장: 그 페이지에 noindex 를 넣어 검색에서 빠지게 한다(다시 보이게 하면 자동으로 뺀다).
- 시공 사례 목록(ItemList), feed.xml, llms.txt 의 시공 사례 목록을 보이는 현장 기준으로 다시 쓴다.
- 사이트맵은 이어서 도는 blog_sync.py 가 noindex 페이지를 빼고 만든다.

사용: python scripts/works_sync.py            (관리자 내용 서버에서 가져옴)
      python scripts/works_sync.py content.json (파일로 시험)
"""
import html, json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://sikgoons.kr'
API = 'https://script.google.com/macros/s/AKfycbxi1bea57RokpSpamjC2OXRJJLgRlvF_7qSaTa19vJKIk7zy4RVwkNPA_TeewuG8s5zUw/exec?action=content'
GEN = '<meta name="generator" content="works_sync">'
NOINDEX = '<meta name="robots" content="noindex,follow" data-ws="hidden">'
TEMPLATE = 'works/sc/index.html'


def rd(p):
    return open(os.path.join(ROOT, p), encoding='utf-8').read()


def wr(p, s):
    full = os.path.join(ROOT, p)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    old = open(full, encoding='utf-8').read() if os.path.exists(full) else None
    if old != s:
        open(full, 'w', encoding='utf-8').write(s)
        print('바뀜:', p)


def esc(s):
    return html.escape(str(s or ''), quote=True)


def load_content(argv):
    if len(argv) > 1:
        return json.load(open(argv[1], encoding='utf-8'))
    req = urllib.request.Request(API, headers={'User-Agent': 'sikgoons-works-sync'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode('utf-8'))


def default_works():
    s = rd('index.html')
    m = re.search(r'\bvar P=(\{.*?\});\s*var ORDER=(\[.*?\]);', s, re.S)
    return json.loads(m.group(1)), json.loads(m.group(2))


def merged(c):
    """index.html 의 applyContent 와 같은 방식으로 기본값 + 관리자 내용을 합친다."""
    P, order = default_works()
    works = c.get('works') if isinstance(c.get('works'), list) else None
    if not works:
        return [dict(P[k], id=k) for k in order], []
    out = []
    for w in works:
        o = dict(P.get(w.get('id'), {}))
        o.update(w)
        out.append(o)
    return [w for w in out if not w.get('hidden')], [w for w in out if w.get('hidden')]


def img(c, k):
    if not k:
        return ''
    u = (c.get('up') or {}).get(k)
    if u:
        return u if u.startswith('http') else SITE + u
    return f'{SITE}/img/{k}.jpg'


def pyeong(w):
    m = re.search(r'\d+', str(w.get('py') or ''))
    return m.group(0) if m else ''


def iso_date(d):
    p = re.findall(r'\d+', str(d or ''))
    if not p:
        return ''
    return '-'.join([p[0]] + [x.zfill(2) for x in p[1:3]])


def label(w):
    n = pyeong(w)
    return f'{w.get("name","")} {n}평' if n else w.get('name', '')


def blurb(w):
    return (w.get('line') or w.get('title') or w.get('desc') or '').strip()


def build_page(c, w, tpl):
    wid, name = w['id'], w.get('name', '')
    url = f'{SITE}/works/{wid}/'
    n = pyeong(w)
    title = f'{label(w)} 인테리어 | 식군스인테리어'
    lead = ' '.join(x for x in [w.get('area'), name, (n + '평') if n else '', '인테리어'] if x)
    desc = lead + (' — ' + blurb(w) if blurb(w) else '')
    best = w.get('best') or w.get('cover') or (w.get('gallery') or [''])[0]
    cover = w.get('cover') or best
    gallery = [k for k in (w.get('gallery') or []) if k]
    images = [img(c, k) for k in [best, cover] + gallery[:2] if k]
    images = list(dict.fromkeys(images))
    cw = {'@context': 'https://schema.org', '@type': 'CreativeWork', 'name': f'{label(w)} 인테리어',
          'description': (w.get('desc') or blurb(w) or lead), 'url': url, 'image': images,
          'genre': '아파트 인테리어 시공 사례',
          'contentLocation': {'@type': 'Place', 'name': ' '.join(x for x in [w.get('area'), name] if x)},
          'creator': {'@type': 'HomeAndConstructionBusiness', 'name': '식군스인테리어', 'url': SITE + '/'},
          'inLanguage': 'ko'}
    if iso_date(w.get('date')):
        cw['dateCreated'] = iso_date(w.get('date'))
    bc = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': '홈', 'item': SITE + '/'},
        {'@type': 'ListItem', 'position': 2, 'name': '시공 사례', 'item': SITE + '/works/'},
        {'@type': 'ListItem', 'position': 3, 'name': name, 'item': url}]}

    s = tpl
    s = re.sub(r'<title>.*?</title>', f'<title>{esc(title)}</title>', s, count=1)
    s = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(desc)}">', s, count=1)
    s = re.sub(r'<meta property="og:image" content="[^"]*">', f'<meta property="og:image" content="{esc(img(c, cover))}">', s, count=1)
    s = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{url}">', s, count=1)
    s = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', s, count=1)
    s = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "CreativeWork".*?</script>',
               lambda _: '<script type="application/ld+json">' + json.dumps(cw, ensure_ascii=False) + '</script>', s, count=1, flags=re.S)
    s = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "BreadcrumbList".*?</script>',
               lambda _: '<script type="application/ld+json">' + json.dumps(bc, ensure_ascii=False) + '</script>', s, count=1, flags=re.S)
    s = s.replace('<title>', GEN + '\n<title>', 1)

    main = re.search(r'<main id="app">(.*?)</main>', tpl, re.S).group(1)
    header = re.search(r'<header.*?</header>', main, re.S).group(0)
    footer = main[main.find('<footer'):]
    info = ''.join(f'<div><dt>{a}</dt><dd>{esc(b)}</dd></div>' for a, b in
                   [('Project', name), ('Type', w.get('type')), ('Location', w.get('area')),
                    ('Space area', (n + '평') if n else ''), ('Date', w.get('date'))] if b)
    meta = ' · '.join(x for x in [w.get('area'), w.get('py'), w.get('type')] if x)
    body = (f'<div class="pjv"><section class="wrap pj-intro"><dl class="pj-info">{info}</dl>'
            f'<figure class="pj-best"><img src="{esc(img(c, best))}" alt="{esc(name)} 대표 사진" loading="lazy" decoding="async"></figure>'
            f'<div class="pj-desc"><h1>{esc(name)}</h1><p class="meta muted">{esc(meta)}</p>'
            + (f'<p class="line">{esc(w.get("desc") or blurb(w))}</p>' if (w.get('desc') or blurb(w)) else '') + '</div></section>'
            + ('<section class="wrap sec"><h2 class="h2">Gallery</h2><div class="befores">'
               + ''.join(f'<img src="{esc(img(c, k))}" alt="{esc(name)} 시공 사진" loading="lazy" decoding="async">' for k in gallery)
               + '</div></section>' if gallery else '')
            + '</div>')
    return re.sub(r'<main id="app">.*?</main>', lambda _: f'<main id="app">{header}{body}{footer}</main>', s, count=1, flags=re.S)


def set_noindex(path, on):
    s = rd(path)
    has = NOINDEX in s
    if on and not has:
        s = s.replace('<title>', NOINDEX + '\n<title>', 1)
    elif not on and has:
        s = s.replace(NOINDEX + '\n', '').replace(NOINDEX, '')
    wr(path, s)


def rfc822(d):
    import datetime
    p = [int(x) for x in re.findall(r'\d+', str(d or ''))[:3]] + [1, 1]
    try:
        dt = datetime.datetime(p[0], p[1], p[2], 9, 0)
    except Exception:
        return ''
    return dt.strftime('%a, %d %b %Y %H:%M:%S +0900')


def main(argv):
    c = load_content(argv)
    visible, hidden = merged(c)
    if not visible:
        print('보이는 현장이 없어 아무것도 바꾸지 않습니다.')
        return
    tpl = rd(TEMPLATE)
    known = {w['id'] for w in visible + hidden}

    for w in visible:
        p = f'works/{w["id"]}/index.html'
        full = os.path.join(ROOT, p)
        if not os.path.exists(full) or GEN in rd(p):
            wr(p, build_page(c, w, tpl))
        set_noindex(p, False)
    for w in hidden:
        p = f'works/{w["id"]}/index.html'
        if os.path.exists(os.path.join(ROOT, p)):
            set_noindex(p, True)
    # 관리자에서 아예 지운 현장 중 이 스크립트가 만든 페이지는 지운다
    for d in os.listdir(os.path.join(ROOT, 'works')):
        p = f'works/{d}/index.html'
        if d not in known and os.path.exists(os.path.join(ROOT, p)) and GEN in rd(p):
            os.remove(os.path.join(ROOT, p))
            os.rmdir(os.path.join(ROOT, 'works', d))
            print('지움:', p)

    # 시공 사례 목록 페이지의 ItemList
    il = {'@context': 'https://schema.org', '@type': 'ItemList', 'name': '식군스인테리어 시공 사례',
          'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'url': f'{SITE}/works/{w["id"]}/', 'name': w.get('name', '')}
                              for i, w in enumerate(visible)]}
    s = rd('works/index.html')
    s = re.sub(r'<script type="application/ld\+json">\{"@context": "https://schema.org", "@type": "ItemList".*?</script>',
               lambda _: '<script type="application/ld+json">' + json.dumps(il, ensure_ascii=False) + '</script>', s, count=1, flags=re.S)
    wr('works/index.html', s)

    # feed.xml (최신순)
    by_date = sorted(visible, key=lambda w: iso_date(w.get('date')), reverse=True)
    items = []
    for w in by_date:
        u = f'{SITE}/works/{w["id"]}/'
        items.append(f'<item><title>{esc(label(w))} 인테리어</title><link>{u}</link><guid>{u}</guid>'
                     f'<pubDate>{rfc822(w.get("date"))}</pubDate><description>{esc(w.get("desc") or blurb(w))}</description></item>')
    f = rd('feed.xml')
    head = f[:f.find('<item>')] if '<item>' in f else f[:f.find('</channel>')]
    head = re.sub(r'<lastBuildDate>.*?</lastBuildDate>', f'<lastBuildDate>{rfc822(by_date[0].get("date"))}</lastBuildDate>', head)
    wr('feed.xml', head + '\n'.join(items) + '\n</channel></rss>\n')

    # llms.txt 의 시공 사례 목록
    t = rd('llms.txt')
    lines = '\n'.join(f'- [{label(w)}]({SITE}/works/{w["id"]}/)' + (f': {blurb(w)}' if blurb(w) else '') for w in visible)
    t = re.sub(r'(## 시공 사례\n).*?(\n\n## )', lambda m: m.group(1) + lines + m.group(2), t, count=1, flags=re.S)
    wr('llms.txt', t)


if __name__ == '__main__':
    main(sys.argv)
