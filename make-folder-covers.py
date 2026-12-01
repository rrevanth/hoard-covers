#!/usr/bin/env python3
"""Generate one cover per Nuvio collection folder from the folder's FIRST catalog.

Look: folder title on a tinted gradient, diagonal collage of the catalog's own posters (same idea as
covers.betterer.cc, which renders in the browser and rate-limits its poster proxy, so it can't be scripted).

  make-folder-covers.py fetch   # catalog items + posters -> .context/covers/cache
  make-folder-covers.py render  # cache -> .context/covers/out/<folderId>.webp (+ index.json)
  make-folder-covers.py preview # contact sheet of a few covers

Run with .context/covers-venv/bin/python (Pillow). Input: a pull of Nuvio collections (json list).
"""
import hashlib, json, os, sys, urllib.request, urllib.parse, concurrent.futures as cf, io, math, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat, ImageChops

CTX = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.environ.get('COLLECTIONS', f'{CTX}/backups/nuvio-p1-collections-before-betterer.json')
CACHE, OUT = f'{CTX}/covers/cache', f'{CTX}/covers/out'
UA = {'User-Agent': 'Mozilla/5.0'}
TILES = 14


def get(url, timeout=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def folders():
    for c in json.load(open(SRC)):
        for f in c['folders']:
            s = f['sources'][0]
            yield c['title'], f, s


def cat_key(s):
    return hashlib.sha1(f"{s['addonBaseUrl']}|{s['type']}|{s['catalogId']}".encode()).hexdigest()[:16]


def fetch_catalog(s):
    p = f"{CACHE}/cat-{cat_key(s)}.json"
    if os.path.exists(p):
        return json.load(open(p))
    base = s['addonBaseUrl'].rstrip('/')
    cid = urllib.parse.quote(s['catalogId'], safe='.')
    metas = []
    for suffix in ('', '/genre=None'):
        try:
            d = json.loads(get(f"{base}/catalog/{s['type']}/{cid}{suffix}.json", 150))
            metas = d.get('metas') or []
            if metas:
                break
        except Exception as e:  # noqa
            err = str(e)
    items = [{'name': m.get('name'), 'poster': m.get('poster') or m.get('logo') or m.get('background'),
              'type': m.get('type')} for m in metas if (m.get('poster') or m.get('logo') or m.get('background'))]
    json.dump(items, open(p, 'w'))
    return items


def poster_path(url):
    return f"{CACHE}/img-{hashlib.sha1(url.encode()).hexdigest()[:20]}.bin"


def fetch_poster(url):
    p = poster_path(url)
    if os.path.exists(p):
        return True
    try:
        b = get(url, 60)
        Image.open(io.BytesIO(b)).verify()
        open(p, 'wb').write(b)
        return True
    except Exception:
        return False


def cmd_fetch():
    os.makedirs(CACHE, exist_ok=True)
    cats = {cat_key(s): s for _, _, s in folders()}
    print('unique first catalogs', len(cats))
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(fetch_catalog, cats.values()))
    empty = sum(1 for r in res if not r)
    print('catalogs with items', len(res) - empty, 'empty', empty)
    urls = [it['poster'] for r in res for it in r[:TILES]]
    with cf.ThreadPoolExecutor(8) as ex:
        ok = list(ex.map(fetch_poster, urls))
    print('posters', sum(ok), '/', len(ok))


# ---------- rendering ----------
def font(path, size, var=None, idx=0):
    f = ImageFont.truetype(path, size, index=idx)
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


SF = '/System/Library/Fonts/SFNS.ttf'
MONO = '/System/Library/Fonts/SFNSMono.ttf'


import colorsys

# muted flat palette like betterer's blue / gold / crimson (+ a few more so a whole library isn't 3 colours)
PALETTE = {
    'blue': (62, 108, 168), 'gold': (172, 148, 62), 'crimson': (176, 64, 92), 'teal': (36, 128, 130),
    'purple': (112, 84, 172), 'orange': (198, 108, 52), 'green': (66, 140, 88), 'slate': (84, 94, 114),
    'pink': (186, 84, 140),
}
HUES = {'crimson': 350, 'orange': 25, 'gold': 48, 'green': 125, 'teal': 180, 'blue': 215, 'purple': 265, 'pink': 318}


def dominant(imgs):
    """Pick a palette colour from the posters' mean hue (falls back to slate when they are grey)."""
    cols = [im.convert('RGB').resize((1, 1), Image.LANCZOS).getpixel((0, 0)) for im in imgs[:8]]
    if not cols:
        return PALETTE['slate']
    r, g, b = [sum(c[i] for c in cols) / len(cols) / 255 for i in range(3)]
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if s < .12:
        return PALETTE['slate']
    deg = h * 360
    name = min(HUES, key=lambda k: min(abs(HUES[k] - deg), 360 - abs(HUES[k] - deg)))
    return PALETTE[name]


def tile(im, w, h, radius):
    ar = im.width / im.height
    if ar > 0.8:  # logo / landscape art: contain on a dark card
        card = Image.new('RGB', (w, h), (22, 22, 28))
        im = im.convert('RGBA')
        sc = min((w * .84) / im.width, (h * .84) / im.height)
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
        card.paste(im, ((w - im.width) // 2, (h - im.height) // 2), im)
        t = card
    else:
        sc = max(w / im.width, h / im.height)
        im = im.convert('RGB').resize((math.ceil(im.width * sc), math.ceil(im.height * sc)), Image.LANCZOS)
        t = im.crop(((im.width - w) // 2, (im.height - h) // 2, (im.width - w) // 2 + w, (im.height - h) // 2 + h))
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    t = t.convert('RGBA')
    t.putalpha(m)
    return t


def gradient(w, h, c):
    """Flat colour with a very soft light-to-dark diagonal (betterer's 'Alternate' background)."""
    hi = tuple(min(255, int(v * 1.10 + 6)) for v in c)
    lo = tuple(int(v * .86) for v in c)
    base = Image.new('RGB', (w, h))
    px = base.load()
    for y in range(h):
        for x in range(w):
            t = (x / w * .5 + y / h * .5)
            px[x, y] = tuple(int(hi[i] + (lo[i] - hi[i]) * t) for i in range(3))
    return base


def wrap(draw, text, fnt, maxw):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if draw.textlength(t, font=fnt) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def collage(pool, shape, w, h, seed):
    """Diagonal poster grid, rotated clockwise ~20 degrees, bleeding off the edges (betterer 'Diagonal')."""
    landscape = shape != 'POSTER'
    tw = int((h * .34) if landscape else (w * .34))
    th = int(tw * 1.5)
    gap = int(tw * .075)
    L = int(max(w, h) * 2.3)
    layer = Image.new('RGBA', (L, L), (0, 0, 0, 0))
    cx = cy = L // 2
    rnd = random.Random(seed)
    order = list(range(len(pool)))
    k = rnd.randrange(len(pool)) if pool else 0
    cols = range(-1, 3) if landscape else range(-2, 2)
    for c in cols:
        yoff = (c % 2) * int((th + gap) * .5) + rnd.randrange(0, int(th * .2))
        for r in range(-4, 4):
            if not pool:
                break
            x = cx + c * (tw + gap) - tw // 2
            y = cy + r * (th + gap) - th // 2 + yoff
            t = tile(pool[order[k % len(order)]], tw, th, int(tw * .075)); k += 1
            sh = Image.new('RGBA', (tw + 60, th + 60), (0, 0, 0, 0))
            sh.paste((0, 0, 0, 70), (30, 36, tw + 30, th + 36))
            sh = sh.filter(ImageFilter.GaussianBlur(10))
            layer.alpha_composite(sh, (x - 30, y - 30))
            layer.alpha_composite(t, (x, y))
    layer = layer.rotate(-20, resample=Image.BICUBIC)
    # place so that the grid centre lands at the target point of the canvas
    tx, ty = (int(w * .77), int(h * .50)) if landscape else (int(w * .52), int(h * .30))
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    out.alpha_composite(layer, (tx - cx, ty - cy)) if False else out.paste(layer.crop((cx - tx, cy - ty, cx - tx + w, cy - ty + h)), (0, 0))
    return out


def render(title, sub, imgs, shape, seed):
    S = 2  # supersample
    W, H = (1280, 720) if shape != 'POSTER' else (720, 1080)
    w, h = W * S, H * S
    col = dominant(imgs)
    img = gradient(160, 90, col).resize((w, h), Image.BICUBIC).convert('RGBA')
    if imgs:
        img.alpha_composite(collage(imgs, shape, w, h, seed))
    if shape == 'POSTER':  # soft fade of the flat colour under the title
        m = Image.linear_gradient('L').resize((w, int(h * .5)), Image.BICUBIC)
        m = m.point(lambda v: int(250 * ((v / 255) ** 1.1)))
        mask = Image.new('L', (w, h), 0); mask.paste(m, (0, int(h * .5)))
        fade = Image.new('RGBA', (w, h), tuple(int(v * .9) for v in col) + (0,))
        fade.putalpha(mask)
        img.alpha_composite(fade)
    d = ImageDraw.Draw(img)
    text = title.upper()
    pad = int(W * .045) * S if shape != 'POSTER' else int(W * .08) * S
    maxw = int(w * .44) if shape != 'POSTER' else w - 2 * pad
    size = int(H * .19) * S if shape != 'POSTER' else int(H * .085) * S
    f, lines, lh = None, [], 0
    while size > 36 * S:
        f = font(SF, size, 'Bold')
        lines = wrap(d, text, f, maxw)
        lh = int(size * .96)
        if len(lines) <= 3 and all(d.textlength(l, font=f) <= maxw for l in lines):
            break
        size -= 4 * S
    block = lh * len(lines)
    subh = 44 * S if sub else 0
    if shape != 'POSTER':
        y0 = (h - block - subh) // 2
    else:
        y0 = h - pad - block - subh
    for i, l in enumerate(lines):
        d.text((pad, y0 + i * lh), l, font=f, fill=(255, 255, 255, 255))
    if sub:
        fm = font(MONO, 24 * S)
        d.text((pad + 4 * S, y0 + block + 14 * S), sub.upper(), font=fm, fill=(255, 255, 255, 215))
    return img.convert('RGB').resize((W, H), Image.LANCZOS)


def sub_label(f):
    ts = []
    for s in f['sources']:
        t = {'movie': 'Movies', 'series': 'Series', 'anime': 'Anime', 'tv': 'Live TV', 'all': 'Movies & Series'}.get(s['type'], s['type'].title())
        if t not in ts:
            ts.append(t)
    return ' · '.join(ts[:3])


def cmd_render(only=None):
    os.makedirs(OUT, exist_ok=True)
    index, skipped = {}, []
    for ctitle, f, s in folders():
        if only and f['id'] not in only:
            continue
        items = json.load(open(f"{CACHE}/cat-{cat_key(s)}.json")) if os.path.exists(f"{CACHE}/cat-{cat_key(s)}.json") else []
        imgs = []
        for it in items[:TILES]:
            p = poster_path(it['poster'])
            if os.path.exists(p):
                try:
                    imgs.append(Image.open(p).convert('RGBA'))
                except Exception:
                    pass
        if len(imgs) < 4:
            skipped.append((ctitle, f['title'], len(imgs)))
        im = render(f['title'], sub_label(f), imgs, f.get('tileShape'), int(hashlib.sha1(f['id'].encode()).hexdigest()[:6], 16))
        fn = f"{f['id']}.webp"
        im.save(f"{OUT}/{fn}", 'WEBP', quality=84, method=5)
        index[f['id']] = {'file': fn, 'title': f['title'], 'collection': ctitle, 'shape': f.get('tileShape'), 'posters': len(imgs)}
    json.dump(index, open(f'{CTX}/covers/index.json', 'w'), indent=1)
    print('rendered', len(index), 'weak (<4 posters):', len(skipped))
    for x in skipped[:40]:
        print('  weak', x)


if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'fetch':
        cmd_fetch()
    elif c == 'render':
        cmd_render(set(sys.argv[2:]) or None)
    else:
        print(__doc__)
