#!/usr/bin/env python3
"""Per-folder cover URL: PostersPlus landscape fanart (slokker instance) of the first usable item in the folder's FIRST catalog.
Folders whose first catalog has no movie/series/anime ids (Live TV, Pluto...) fall back to the generated cover (make-folder-covers.py).

  COLLECTIONS=<snapshot.json> python3 folder-cover-urls.py   -> .context/covers/folder-urls.json
"""
import json, os, re, sys, urllib.parse, urllib.request, concurrent.futures as cf

CTX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('COLLECTIONS', f'{CTX}/covers/collections-snapshot.json')
UA = {'User-Agent': 'Mozilla/5.0'}
Q = ("pc=stremio_tv_nuvio&tg=medium&bgr=medium&tvso=1&vpct=1&sm=notch&_bgr=medium&_vpcb=0&_hg=1&_hy=1&_hr=1&_sm=hidden&_pp=random&bp=top_left&_lp=center&_pc=1&_soo10=1&_fr=0&fti=1&irs=fallback&trs=fallback&rdm=2&fr=1&nsfsr=0.090&nsyo=0.91&soo10=1&mw=pc:.3,im:.7&tw=im:.6,mc:.4&amw=mal:.75,im:.25&atw=mal:.7,im:.3&psm=fanart&pst=fanart&psa=fanart&pp=random&fbs=photoreal&lbr=0.21&lba=1&lsh=soft&hur=1&sbsw=1.80&sbsh=1.20&sbfr=0.46&sbpo=auto_hug&bdm=7&bg1=below_logo:4:cert&bof=hide")
ID = re.compile(r'^(tt\d+|tmdb:\d+|tvdb:\d+|kitsu:\d+|mal:\d+|anilist:\d+|anidb:\d+)')


def get(u, t=120):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)


def pp_url(mid, typ):
    imdb = mid if mid.startswith('tt') else ''
    tmdb = mid.split(':')[1] if mid.startswith('tmdb:') else ''
    return (f"https://postersplus.slokker.cc/poster?tmdb_id={tmdb}&imdb_id={imdb}&stremio_id={urllib.parse.quote(mid, safe=':')}"
            f"&type={typ}&shape=landscape&{Q}")


def first_items(s):
    base = s['addonBaseUrl'].rstrip('/')
    cid = urllib.parse.quote(s['catalogId'], safe='.')
    for suffix in ('', '/genre=None'):
        try:
            metas = json.load(get(f"{base}/catalog/{s['type']}/{cid}{suffix}.json")).get('metas') or []
            if metas:
                return [(m['id'], m.get('type') or s['type']) for m in metas[:8] if ID.match(m.get('id', ''))]
        except Exception:
            pass
    return []


def ok(u):
    try:
        r = get(u, 90)
        return r.status == 200 and r.headers.get('content-type', '').startswith('image') and len(r.read()) > 5000
    except Exception:
        return False


def main():
    folders = [(f['id'], f['title'], f['sources'][0]) for c in json.load(open(SRC)) for f in c['folders']]
    cats = {}
    for _, _, s in folders:
        cats[(s['addonBaseUrl'], s['type'], s['catalogId'])] = s
    with cf.ThreadPoolExecutor(6) as ex:
        items = dict(zip(cats, ex.map(first_items, cats.values())))
    out, cand = {}, {}
    for fid, title, s in folders:
        its = items[(s['addonBaseUrl'], s['type'], s['catalogId'])]
        cand[fid] = [pp_url(i, 'movie' if t == 'movie' else 'series') for i, t in its[:3]]
    with cf.ThreadPoolExecutor(6) as ex:
        for fid, urls in cand.items():
            pass
        def pick(fid):
            for u in cand[fid]:
                if ok(u):
                    return u
            return None
        res = list(ex.map(pick, cand))
    for (fid, title, s), u in zip(folders, res):
        out[fid] = {'title': title, 'url': u, 'kind': 'postersplus' if u else 'generated'}
    json.dump(out, open(f'{CTX}/covers/folder-urls.json', 'w'), indent=1)
    n = sum(1 for v in out.values() if v['url'])
    print('postersplus', n, 'fallback to generated', len(out) - n)
    print([v['title'] for v in out.values() if not v['url']][:40])


if __name__ == '__main__':
    main()
