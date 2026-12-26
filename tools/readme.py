"""The profile README, kept short: a cover (the name of the series on its horizon, over the dive), seven small live
pictures, each a button to its piece, and a last line with two keys, to the site and to the Atlas.

    node tools/record.mjs dive <pieces> ; node tools/record.mjs strip <pieces>      (the frames, from the pieces themselves)
    python tools/dive.py                                                           (the one shot)
    python tools/readme.py [cover | Espacio … | keys]       ->  media/<name>-<dark|light>.avif / .webp / .svg

Drawn at about twice the README's column, text included. AVIF at 30 a second; a lighter WebP (15 a second) for browsers
without it. For a phone there is a second drawing, narrower and with larger words. Each theme is flattened onto GitHub's
own background.
"""
import base64, io, math, os, subprocess, sys, textwrap
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
os.environ.setdefault('SVT_LOG', '1')
SRC, OUT, F = os.path.join(HERE, 'src'), os.path.join(ROOT, 'media'), os.path.join(HERE, 'fonts')
SERIF, ITALIC, MONO = (os.path.join(F, x) for x in ('serif.woff2', 'serif-italic.woff2', 'mono.woff2'))
W, FPS = 1840, 30
THEMES = {
    'dark': dict(page=(13, 17, 23), ink=(236, 231, 219), key=(13, 11, 10)),
    'light': dict(page=(255, 255, 255), ink=(31, 29, 26), key=(255, 255, 255)),
}
# piece, its question, its line (the site's own), its colour on dark and on light
PIECES = [
    ('Espacio', 'WHERE?', 'From a quark to the edge of everything.', (255, 91, 46), (200, 62, 22)),
    ('Tiempo', 'WHEN?', 'From before the Big Bang to the last light.', (143, 180, 255), (58, 100, 200)),
    ('Destino', 'HOW FAR?', 'From the first thought to the last thing we could ever build.', (111, 227, 193), (31, 143, 115)),
    ('Infinito', "WHAT'S BEYOND?", 'Beyond the last thing we could know.', (201, 180, 255), (110, 79, 201)),
    ('Mente', "WHO'S WATCHING?", 'From one neuron to the minds we are making.', (255, 209, 128), (150, 104, 16)),
    ('Abismo', 'WHY GO ON?', 'Down to the bottom of the sea, and back up to the light.', (255, 111, 145), (196, 48, 88)),
    ('Vida', 'WHAT DO WE DO WITH IT?', 'From a fire that has never gone out to those who may come.', (255, 196, 163), (178, 84, 40)),
]
# On white, the night behind each one is not black but a deep colour, its scene's own. (On dark, there is no box: it melts into the page.)
NIGHT = [np.array(c, np.float32) / 255 for c in ((78, 34, 20), (20, 36, 84), (6, 62, 50), (46, 32, 98), (68, 28, 76), (6, 34, 98), (86, 24, 32))]
DEEP = [np.array(c, np.float32) / 255 for c in ((24, 24, 70), (58, 26, 14), (6, 46, 42), (36, 26, 82), (6, 46, 50), (6, 28, 78), (54, 22, 26))]    # (and behind the shot)
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
font = lambda path, size, weight=None: _font(path, size, weight)


def _font(path, size, weight):
    f = ImageFont.truetype(path, size)
    if weight:
        try: f.set_variation_by_axes([weight])
        except OSError: pass
    return f


def spaced(d, x, y, text, f, fill, sp, anchor='l'):
    w = sum(f.getlength(c) + sp for c in text) - sp; x -= w / 2 if anchor == 'm' else w if anchor == 'r' else 0
    for c in text: d.text((x, y), c, font=f, fill=fill, anchor='ls'); x += f.getlength(c) + sp
    return w


def over(page, layer):
    a = layer[..., 3:4]; return layer[..., :3] * a + page * (1 - a)


arr = lambda im: np.asarray(im, dtype=np.float32) / 255


def feather(w, h, p, inner):
    d = (np.abs(np.linspace(-1, 1, w))[None] ** p + np.abs(np.linspace(-1, 1, h))[:, None] ** p) ** (1 / p); return (1 - ss(inner, 1, d)).astype(np.float32)


def card(w, h, r):
    im = Image.new('L', (w * 4, h * 4), 0); ImageDraw.Draw(im).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), r * 4, fill=255)
    return arr(im.resize((w, h), Image.LANCZOS))


def write(dst, frames, w, h, crf, q, webp=True, half=True):
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p10le', '-color_primaries', 'bt709', '-color_trc', 'iec61966-2-1',
                            '-colorspace', 'bt709', '-color_range', 'tv', '-c:v', 'libsvtav1', '-preset', '5', '-crf', str(crf), '-g', '900', '-loop', '0', dst + '.avif'], stdin=subprocess.PIPE)
    small = []
    for n, x in enumerate(frames):
        im = Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)); enc.stdin.write(im.tobytes())
        if webp and n % 2 == 0: small.append(im.resize((w // 2, h // 2), Image.LANCZOS) if half else im)
        if os.environ.get('LOOK') and n % int(os.environ['LOOK']) == 0: im.save(os.path.join(SRC, 'look', f'{os.path.basename(dst)}-{n:04d}.png'))
    enc.stdin.close(); enc.wait()
    if webp: small[0].save(dst + '.webp', save_all=True, append_images=small[1:], duration=2000 // FPS, loop=0, quality=q, method=4)
    print(f'  {os.path.basename(dst)}  {w}x{h}  avif {os.path.getsize(dst + ".avif") / 1e6:.2f} MB' + (f'  webp {os.path.getsize(dst + ".webp") / 1e6:.2f} MB' if webp else ''), flush=True)


# ------------------------------------------------------------------ the cover
# Its three bands, and where the horizon is in the first; and the same for a phone, where it is drawn larger and narrower.
WIDE = dict(w=1840, top=370, film=916, foot=0, sea=234, crop=(1840, 916), name=214, sp=40, kick=(36, 23, 7), motto=(32, 46), depth=80, step=236, end='')
PHONE = dict(w=920, top=286, film=690, foot=212, sea=168, crop=(1227, 920), name=133, sp=25, kick=(28, 22, 4), motto=(18, 44), depth=60, step=118, ask=(36, 28), title=(130, 106), line=(188, 42), end='-phone')


def name_band(th, L):
    """HORIZONTES, rising from its horizon, with its reflection under it."""
    W, TOP, SEA = L['w'], L['top'], L['sea']; ink = th['ink']; im = Image.new('RGBA', (W, TOP), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    up = Image.new('RGBA', (W, TOP), ink + (0,)); f = font(SERIF, L['name']); spaced(ImageDraw.Draw(up), W / 2, SEA + round(L['name'] * .12), 'HORIZONTES', f, ink + (255,), L['sp'], 'm')
    a = np.array(up); row = np.arange(TOP); a[SEA:, :, 3] = 0
    down = np.array(up)[::-1]; y = np.arange(SEA, TOP)   # (a mirror at the horizon)
    ref = np.array(up)[np.clip(SEA - ((y - SEA) * 1.55).astype(int), 0, TOP - 1)]; ref[..., 3] = (ref[..., 3] * (.34 * np.clip(1 - (y - SEA) / L['depth'], 0, 1) ** 1.5)[:, None]).astype(np.uint8)
    for j, yy in enumerate(y): ref[j] = np.roll(ref[j], int(round(2.2 * math.sin(j * .55) * min(1, j / 14))), axis=0)
    a[SEA:] = ref; im = Image.alpha_composite(im, Image.fromarray(a)); d = ImageDraw.Draw(im)
    ky, ks, kp = L['kick']; spaced(d, W / 2, ky, 'DRAYZU · A SERIES IN SEVEN PIECES', font(MONO, ks), ink + (135,), kp, 'm')
    d.text((W / 2, TOP - L['motto'][0]), 'Everything, from here.', font=font(ITALIC, L['motto'][1]), fill=ink + (190,), anchor='ms')
    return arr(im)


def even(text, f, width):
    """Wrapped as evenly as it can be, in no more lines."""
    fit = lambda n: textwrap.wrap(text, n); ok = [n for n in range(8, 60) if max(f.getlength(l) for l in fit(n)) <= width]; best = min(len(fit(n)) for n in ok); return fit(min(n for n in ok if len(fit(n)) == best))


def foot(th, k, dark, L):
    """The piece's name and its line: under the shot on a phone, and in its lower left corner otherwise (light on dark, always)."""
    name, ask, line, cd, cl = PIECES[k][:5]; W = L['w']
    if L['foot']:
        im = Image.new('RGBA', (W, L['foot']), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = cd if dark else cl; ink = th['ink']
        spaced(d, W / 2, L['ask'][0], f'0{k + 1} · {ask}', font(MONO, L['ask'][1]), c + (255,), 4, 'm')
        d.text((W / 2, L['title'][0]), name, font=font(SERIF, L['title'][1]), fill=ink + (255,), anchor='ms'); f = font(ITALIC, L['line'][1])
        if f.getlength(line) > W - 20: f = font(ITALIC, int(L['line'][1] * (W - 20) / f.getlength(line)))
        d.text((W / 2, L['line'][0]), line, font=f, fill=ink + (175,), anchor='ms'); return arr(im)
    im = Image.new('RGBA', (W, L['film']), (0, 0, 0, 0)); d = ImageDraw.Draw(im); ink = THEMES['dark']['ink']; f = font(ITALIC, 40); lines = even(line, f, 400); x, y = 52, L['film'] - 48 - 46 * (len(lines) - 1)
    for j, l in enumerate(lines): d.text((x, y + 46 * j), l, font=f, fill=ink + (200,), anchor='ls')
    d.text((x - 3, y - 62), name, font=font(SERIF, 104), fill=ink + (255,), anchor='ls'); q = textwrap.wrap(f'0{k + 1} · {ask}', 20)
    for j, l in enumerate(q): spaced(d, x, y - 164 - 34 * (len(q) - 1 - j), l, font(MONO, 25), cd + (255,), 3)
    shade = Image.new('RGBA', im.size, (0, 0, 0, 0)); shade.putalpha(im.getchannel('A').filter(ImageFilter.GaussianBlur(16)).point(lambda v: min(255, int(v * 1.5)))); return arr(Image.alpha_composite(shade, im))


def cover(theme, L=WIDE):
    W, TOP, FILM, FOOT, SEA, STEP = (L[x] for x in ('w', 'top', 'film', 'foot', 'sea', 'step'))
    th = THEMES[theme]; dark = theme == 'dark'; page = np.array(th['page'], np.float32) / 255; files = sorted(os.listdir(os.path.join(SRC, 'film'))); N = len(files); each = N / 7
    top = over(page, name_band(th, L)); feet = [foot(th, k, dark, L) for k in range(7)]; cols = [np.array(p[3 if dark else 4], np.float32) / 255 for p in PIECES]
    mask, X = (feather(W, FILM, 3, .74) if dark else card(W, FILM, 40))[..., None], np.arange(W, dtype=np.float32)
    ink = np.array(th['ink'], np.float32) / 255; stops = [W / 2 + (k - 3) * STEP for k in range(7)]
    yy = np.arange(TOP, dtype=np.float32)[:, None]; H = TOP + FILM + FOOT; cw, ch = L['crop']; cut = ((1840 - cw) // 2, (1035 - ch) // 2, (1840 + cw) // 2, (1035 - ch) // 2 + ch)
    far = ss(.25, 1.25, np.hypot(X[None] / W * 2 - 1, np.linspace(-1, 1, FILM, dtype=np.float32)[:, None]))[..., None]     # (black in the middle: a shadow has to be one)
    line = np.exp(-((yy - SEA) / 1.1) ** 2) * (np.clip(1 - np.abs(X - W / 2) / (W * .49), 0, 1) ** .6)[None]
    def paint(f):
            u = f / each; k = int(round(u)); t = u - k; out = np.empty((H, W, 3), np.float32); out[:] = page
            z = u - .84 * math.sin(2 * math.pi * u) / (2 * math.pi); q = float(ss(0, 1, z % 1)); night = DEEP[int(z) % 7] * (1 - q) + DEEP[(int(z) + 1) % 7] * q
            # The horizon, and the light that goes along it: it waits at each piece, as the dive does.
            z = u - .84 * math.sin(2 * math.pi * u) / (2 * math.pi); x = W / 2 + (z - 3) * STEP; gone = 1.
            if z > 6: gone = 1 - ss(6.12, 6.42, z)
            q = z - math.floor(z); col = cols[int(z) % 7] * (1 - q) + cols[(int(z) + 1) % 7] * q
            band = top * (1 - .42 * line[..., None]) + ink * .42 * line[..., None]
            for x0, g, first in ((x, gone, False), (stops[0], ss(6.58, 6.9, z) if z > 6 else 0, True)):
                if g <= 0: continue
                dx = X - x0; r2 = dx[None] ** 2 + ((yy - SEA) * 1.0) ** 2; c = cols[0] if first else col
                glow = (np.exp(-r2 / (2 * 5.2 ** 2)) + (.42 if dark else .30) * np.exp(-np.sqrt(r2) / 26) + .55 * np.exp(-((yy - SEA) / 1.6) ** 2) * np.exp(-np.abs(dx) / 150)[None]) * g
                a = np.clip(glow, 0, 1)[..., None]; hot = np.clip(c + (.55 if dark else 0) * np.exp(-r2 / (2 * 3.4 ** 2))[..., None], 0, 1); band = band * (1 - a) + hot * a
            out[:TOP] = band
            im = Image.open(os.path.join(SRC, 'film', files[f])).convert('RGB'); im = im.crop(cut); rgb = arr(im if im.size == (W, FILM) else im.resize((W, FILM), Image.LANCZOS)); out[TOP:TOP + FILM] = (page + rgb * (1 - page) if dark else 1 - (1 - night * far) * (1 - rgb)) * mask + page * (1 - mask)
            ft = feet[k % 7].copy(); ft[..., 3] *= 1 - ss(.30, .46, abs(t)); 
            if FOOT: out[TOP + FILM:] = over(page, ft)
            else: out[TOP:] = over(out[TOP:], ft)
            return out
    if os.environ.get('STILL'):
        for f in map(int, os.environ['STILL'].split()): Image.fromarray((np.clip(paint(f), 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(SRC, 'look', f'horizontes{L["end"]}-{theme}-{f:04d}.png'))
        return
    ex = ThreadPoolExecutor(6); ahead = lambda: (x for a in range(0, N, 12) for x in ex.map(paint, range(a, min(N, a + 12))))   # (numpy lets go of the lock)
    write(os.path.join(OUT, f'horizontes{L["end"]}-{theme}'), ahead(), W, H, int(os.environ.get('CRF', 37)), int(os.environ.get('Q', 40)), L is WIDE)


# ------------------------------------------------------------------ the small pictures
FADE = 18
# From the recorded shot: the middle of what is kept (across), and its frames. CRF: how much each is compressed.
KEEP = dict(Espacio=(.43, 0, 300), Tiempo=(.46, 0, 214), Destino=(.47, 0, 300), Infinito=(.47, 0, 300), Mente=(.47, 0, 300), Abismo=(.50, 0, 300), Vida=(.50, 0, 300))
CRF = dict(Espacio=36, Tiempo=40, Destino=40, Infinito=38, Mente=34, Abismo=42, Vida=36)
# Four in the first row and three in the second, the same height, both as wide as the cover: a quarter and a third of it.
# The gaps are drawn inside, so that the pictures can touch and never wrap. (Whole width, height, gap, corner, sizes of the words.)
TILE = {'wide': dict(w=1848, h=340, gap=20, r=26, name=62, pad=26, sky=.88), 'phone': dict(w=1104, h=408, gap=22, r=30, name=60, pad=22, sky=.86)}


def tile(k, theme, size):
    name, ask, line, cd, cl = PIECES[k][:5]; T = TILE[size]; dark = theme == 'dark'; page = np.array(THEMES[theme]['page'], np.float32) / 255; ink = THEMES['dark']['ink']
    n, i = (4, k) if k < 4 else (3, k - 4); w, h, g = T['w'] // n, T['h'], T['gap']; full = (T['w'] - g * (n - 1)) / n; x0 = round(i * (full + g)) - i * w; cw = round(full); H = h + (g - 8 if k < 4 else 0); H += H % 2
    # its words
    im = Image.new('RGBA', (cw * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); p = T['pad'] * 2; base = h * 2 - p - 4
    d.text((p - 3, base), name, font=font(SERIF, T['name'] * 2), fill=ink + (255,), anchor='ls')
    s = 17 if size == 'wide' else 15; ax, ay = cw * 2 - p - s * 2, base - T['name'] * .62       # an arrow, in its colour
    if size == 'wide':
        d.ellipse((ax - s * 2, ay - s * 2 + s, ax + s * 2, ay + s * 3), fill=cd + (255,)); ay += s; q = s * .8
        d.line([(ax - q, ay), (ax + q, ay)], fill=(13, 11, 10, 255), width=6); d.line([(ax + q * .15, ay - q * .8), (ax + q, ay), (ax + q * .15, ay + q * .8)], fill=(13, 11, 10, 255), width=6, joint='curve')
    else: d.rounded_rectangle((p, base + 20, p + 56, base + 26), 3, fill=cd + (255,))
    txt = arr(im.resize((cw, h), Image.LANCZOS)); y = np.linspace(0, 1, h)[:, None]; night = (NIGHT[k] * (1.12 - .42 * y)[..., None]).astype(np.float32)
    edge = card(cw, h, T['r'])
    cx, f0, f1 = KEEP[name]; ph = round(h * T['sky']); z = 1035 / ph; sw = min(1840, cw * z); sh = min(1035, sw * ph / cw); left = min(1840 - sw, max(0, (cx - (.05 if name == 'Espacio' and size == 'phone' else 0)) * 1840 - sw / 2)); up = max(0, (1035 - sh) / 2); soft = feather(cw, ph, 3.2, .60)[..., None] if dark else (1 - ss(.74, 1, np.linspace(0, 1, ph)))[:, None, None].astype(np.float32); d_ = os.path.join(SRC, 'strip', name)
    def pic(j):
        a = np.zeros((h, cw, 3), np.float32); a[:ph] = arr(Image.open(os.path.join(d_, f'{j:04d}.jpg')).convert('RGB').resize((cw, ph), Image.LANCZOS, box=(left, up, left + sw, up + sh)))
        a[:ph] *= soft
        return a
    def frames():
        for f in range(f0 + FADE, f1) if not os.environ.get("ONE") else [f0 + 110]:
            rgb = pic(f); j = f - (f1 - FADE)
            if j >= 0: v = (j + 1) / (FADE + 1); rgb = rgb * (1 - v) + pic(f0 + j) * v
            rgb = over(page + rgb * (1 - page) if dark else 1 - (1 - night) * (1 - rgb), txt)
            out = np.empty((H, w, 3), np.float32); out[:] = page; out[:h, x0:x0 + cw] = rgb if dark else rgb * edge[..., None] + page * (1 - edge[..., None]); yield out
    write(os.path.join(OUT, f'{name.lower()}{"-phone" if size == "phone" else ""}-{theme}'), frames(), w, H, CRF[name], 50, size == 'wide', False)


# ------------------------------------------------------------------ the keys
def keys():
    from fontTools import subset
    from fontTools.ttLib import TTFont
    def b64(path, chars):
        o = subset.Options(); o.flavor = 'woff2'; o.layout_features = ['kern', 'liga']; o.name_IDs = []; f = TTFont(path); s = subset.Subsetter(o); s.populate(text=chars); s.subset(f); b = io.BytesIO(); f.flavor = 'woff2'; f.save(b); return base64.b64encode(b.getvalue()).decode()
    hexa = lambda c: '#%02x%02x%02x' % c
    for theme, th in THEMES.items():
        dark = theme == 'dark'; ink, page = hexa(th['ink']), hexa(th['page'])
        for name, text, label, acc in (('site', 'drayzu.github.io', 'Enter Horizontes, at drayzu.github.io', ink), ('atlas', 'To read further, the Atlas', 'To read further, the Atlas, the library of the series', '#e3c48a' if dark else '#9a7430')):
            site = name == 'site'; fam = MONO if site else ITALIC
            css = "@font-face{font-family:F;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:100 900}" % b64(fam, text) + ("@font-face{font-family:K;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:100 900}" % b64(MONO, 'ENTER') if site else '')
            if site:
                w, h = 348, 56; b = (f'<g transform="translate(0 -14)"><rect x="4" y="16" width="340" height="52" rx="26" fill="{page}" stroke="{ink}" stroke-opacity=".3"/><circle cx="28" cy="42" r="4" fill="#6fe3c1" class="l"/>'
                    f'<text x="44" y="47.5" font-family="F,monospace" font-size="16" letter-spacing=".5" fill="{ink}">{text}</text><rect x="236" y="24" width="100" height="36" rx="18" fill="{acc}"/>'
                    f'<text x="278" y="47" text-anchor="middle" font-family="K,monospace" font-weight="600" font-size="13" letter-spacing="1.5" fill="{page}">ENTER</text><path d="M319,35 v7 h-8 m3,-3 l-3,3 l3,3" fill="none" stroke="{page}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></g>')
                css += '.l{animation:l 3s ease-in-out infinite alternate}@keyframes l{from{opacity:.35}to{opacity:1}}@media(prefers-reduced-motion:reduce){.l{animation:none}}'
            else:
                w, h = 340, 56; tw = font(ITALIC, 23).getlength(text); x = (w - tw - 44) / 2; b = (f'<circle cx="{x + 4:.1f}" cy="28" r="3.6" fill="{acc}"/><text x="{x + 18:.1f}" y="35" font-family="F,serif" font-style="italic" font-size="23" fill="{ink}" fill-opacity=".85">{text}</text>'
                    f'<path d="M{x + tw + 28:.1f},28.5 h16 m-6,-5.5 l6,5.5 l-6,5.5" fill="none" stroke="{acc}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
            with open(os.path.join(OUT, f'{name}-{theme}.svg'), 'w', encoding='utf-8', newline='\n') as f:
                f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}"><title>{label}</title><style>{css}</style>{b}</svg>')


if __name__ == '__main__':
    os.makedirs(os.path.join(SRC, 'look'), exist_ok=True); which = sys.argv[1:] or ['cover', 'keys'] + [p[0] for p in PIECES]; themes = os.environ.get('THEME', 'dark light').split()
    for w in which:
        if w == 'keys': keys(); continue
        for t in themes:
            k = 0 if w == 'cover' else [p[0] for p in PIECES].index(w)
            for s in os.environ.get('SIZE', 'wide phone').split():
                if w == 'cover': cover(t, WIDE if s == 'wide' else PHONE)
                else: tile(k, t, s)
