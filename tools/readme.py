"""The profile README: a cover (the name of the series on its horizon, over the dive) and seven strips, one for each
piece, live and each a button; then two quiet keys, to the site and to the Atlas.

    node tools/record.mjs dive <pieces> ; node tools/record.mjs strip <pieces>      (the frames, from the pieces themselves)
    python tools/dive.py                                                           (the one shot)
    python tools/readme.py [cover | Espacio … | keys]       ->  media/<name>-<dark|light>.avif / .webp / .svg

Drawn at 1840 px wide, about twice the README's column, text included. AVIF at 30 a second; a lighter WebP (920 px,
15 a second) for browsers without it. For a phone there is a second drawing, narrower and with larger words. Each theme is flattened onto GitHub's own background.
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
# piece, its question, its line (the site's own), its colour on dark and on light, crop of the strip (centre, from the top)
PIECES = [
    ('Espacio', 'WHERE?', 'From a quark to the edge of everything.', (255, 91, 46), (200, 62, 22), .50),
    ('Tiempo', 'WHEN?', 'From before the Big Bang to the last light.', (143, 180, 255), (58, 100, 200), .52),
    ('Destino', 'HOW FAR?', 'From the first thought to the last thing we could ever build.', (111, 227, 193), (31, 143, 115), .50),
    ('Infinito', "WHAT'S BEYOND?", 'Beyond the last thing we could know.', (201, 180, 255), (110, 79, 201), .50),
    ('Mente', "WHO'S WATCHING?", 'From one neuron to the minds we are making.', (255, 209, 128), (150, 104, 16), .44),
    ('Abismo', 'WHY GO ON?', 'Down to the bottom of the sea, and back up to the light.', (255, 111, 145), (196, 48, 88), .50),
    ('Vida', 'WHAT DO WE DO WITH IT?', 'From a fire that has never gone out to those who may come.', (255, 196, 163), (178, 84, 40), .52),
]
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


def write(dst, frames, w, h, crf, q, webp=True):
    enc = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p10le', '-color_primaries', 'bt709', '-color_trc', 'iec61966-2-1',
                            '-colorspace', 'bt709', '-color_range', 'tv', '-c:v', 'libsvtav1', '-preset', '5', '-crf', str(crf), '-g', '900', '-loop', '0', dst + '.avif'], stdin=subprocess.PIPE)
    small = []
    for n, x in enumerate(frames):
        im = Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)); enc.stdin.write(im.tobytes())
        if webp and n % 2 == 0: small.append(im.resize((W // 2, round(h * (W // 2) / w)), Image.LANCZOS))
        if os.environ.get('LOOK') and n % int(os.environ['LOOK']) == 0: im.save(os.path.join(SRC, 'look', f'{os.path.basename(dst)}-{n:04d}.png'))
    enc.stdin.close(); enc.wait()
    if webp: small[0].save(dst + '.webp', save_all=True, append_images=small[1:], duration=2000 // FPS, loop=0, quality=q, method=4)
    print(f'  {os.path.basename(dst)}  {w}x{h}  avif {os.path.getsize(dst + ".avif") / 1e6:.2f} MB' + (f'  webp {os.path.getsize(dst + ".webp") / 1e6:.2f} MB' if webp else ''), flush=True)


# ------------------------------------------------------------------ the cover
# Its three bands, and where the horizon is in the first; and the same for a phone, where it is drawn larger and narrower.
WIDE = dict(w=1840, top=456, film=1035, foot=251, sea=268, crop=1840, name=214, sp=40, kick=(62, 23, 7), motto=(40, 46), depth=92, step=236, ask=(44, 25), title=(142, 108), line=(204, 42), end='')
PHONE = dict(w=920, top=316, film=776, foot=232, sea=184, crop=1227, name=133, sp=25, kick=(38, 21, 4), motto=(28, 42), depth=62, step=118, ask=(40, 26), title=(134, 104), line=(194, 39), end='-phone')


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


def foot(th, k, dark, L):
    W, FOOT = L['w'], L['foot']; name, ask, line, cd, cl, _ = PIECES[k]; im = Image.new('RGBA', (W, FOOT), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = cd if dark else cl
    spaced(d, W / 2, L['ask'][0], f'0{k + 1} · {ask}', font(MONO, L['ask'][1]), c + (255,), 4, 'm')
    d.text((W / 2, L['title'][0]), name, font=font(SERIF, L['title'][1]), fill=th['ink'] + (255,), anchor='ms')
    d.text((W / 2, L['line'][0]), line, font=font(ITALIC, L['line'][1]), fill=th['ink'] + (175,), anchor='ms'); return arr(im)


def cover(theme, L=WIDE):
    W, TOP, FILM, FOOT, SEA, STEP = (L[x] for x in ('w', 'top', 'film', 'foot', 'sea', 'step'))
    th = THEMES[theme]; dark = theme == 'dark'; page = np.array(th['page'], np.float32) / 255; files = sorted(os.listdir(os.path.join(SRC, 'film'))); N = len(files); each = N / 7
    top = over(page, name_band(th, L)); feet = [foot(th, k, dark, L) for k in range(7)]; cols = [np.array(p[3 if dark else 4], np.float32) / 255 for p in PIECES]
    mask, X = (feather(W, FILM, 3, .74) if dark else card(W, FILM, 40))[..., None], np.arange(W, dtype=np.float32)
    ink = np.array(th['ink'], np.float32) / 255; stops = [W / 2 + (k - 3) * STEP for k in range(7)]
    yy = np.arange(TOP, dtype=np.float32)[:, None]; H = TOP + FILM + FOOT
    line = np.exp(-((yy - SEA) / 1.1) ** 2) * (np.clip(1 - np.abs(X - W / 2) / (W * .49), 0, 1) ** .6)[None]
    def paint(f):
            u = f / each; k = int(round(u)); t = u - k; out = np.empty((H, W, 3), np.float32); out[:] = page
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
            im = Image.open(os.path.join(SRC, 'film', files[f])).convert('RGB'); rgb = arr(im if L is WIDE else im.crop(((1840 - L['crop']) // 2, 0, (1840 + L['crop']) // 2, 1035)).resize((W, FILM), Image.LANCZOS)); out[TOP:TOP + FILM] = (page + rgb * (1 - page) if dark else rgb) * mask + page * (1 - mask)
            ft = feet[k % 7].copy(); ft[..., 3] *= 1 - ss(.30, .46, abs(t)); out[TOP + FILM:] = over(page, ft); return out
    if os.environ.get('STILL'):
        for f in map(int, os.environ['STILL'].split()): Image.fromarray((np.clip(paint(f), 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(SRC, 'look', f'horizontes{L["end"]}-{theme}-{f:04d}.png'))
        return
    ex = ThreadPoolExecutor(6); ahead = lambda: (x for a in range(0, N, 12) for x in ex.map(paint, range(a, min(N, a + 12))))   # (numpy lets go of the lock)
    write(os.path.join(OUT, f'horizontes{L["end"]}-{theme}'), ahead(), W, H, int(os.environ.get('CRF', 37)), int(os.environ.get('Q', 40)), L is WIDE)


# ------------------------------------------------------------------ the strips
SH, CW, CH, FADE = 540, 1120, 540, 18


def even(text, f, width):
    """Wrapped as evenly as it can be, in no more lines."""
    fit = lambda n: textwrap.wrap(text, n); ok = [n for n in range(8, 60) if max(f.getlength(l) for l in fit(n)) <= width]; best = min(len(fit(n)) for n in ok); return fit(min(n for n in ok if len(fit(n)) == best))


def words(k, th, dark, x):
    name, ask, line, cd, cl, _ = PIECES[k]; c = cd if dark else cl; im = Image.new('RGBA', (W, SH), (0, 0, 0, 0)); d = ImageDraw.Draw(im); ink = th['ink']
    fl = font(ITALIC, 46); L = even(line, fl, 600); y = (SH - (26 + 116 + 26 + 54 * len(L) + 34 + 74)) // 2 + 24
    spaced(d, x, y, f'0{k + 1} · {ask}', font(MONO, 25), c + (255,), 3); y += 112
    d.text((x - 4, y), name, font=font(SERIF, 128), fill=ink + (255,), anchor='ls'); y += 32
    for l in L: y += 52; d.text((x, y - 6), l, font=fl, fill=ink + (185,), anchor='ls')
    y += 36; big = Image.new('RGBA', (W * 2, SH * 2), (0, 0, 0, 0)); b = ImageDraw.Draw(big); b.rounded_rectangle((x * 2, y * 2, (x + 214) * 2, (y + 70) * 2), 70, fill=c + (255,))
    kx, ky = x + 170, y + 35; b.line([(kx * 2, (ky - 13) * 2), (kx * 2, (ky + 5) * 2), ((kx - 18) * 2, (ky + 5) * 2)], fill=th['key'] + (255,), width=6, joint='curve')
    b.line([((kx - 11) * 2, (ky - 2) * 2), ((kx - 18) * 2, (ky + 5) * 2), ((kx - 11) * 2, (ky + 12) * 2)], fill=th['key'] + (255,), width=6, joint='curve')
    im = Image.alpha_composite(im, big.resize((W, SH), Image.LANCZOS)); spaced(ImageDraw.Draw(im), x + 32, y + 44, 'ENTER', font(MONO, 26, 600), th['key'] + (255,), 3); return arr(im)


CRF = dict(Espacio=34, Tiempo=42, Destino=42, Infinito=39, Mente=34, Abismo=43, Vida=36)


def strip(k, theme):
    name, cy = PIECES[k][0], PIECES[k][5]; th = THEMES[theme]; dark = theme == 'dark'; page = np.array(th['page'], np.float32) / 255; left = k % 2 == 0
    d = os.path.join(SRC, 'strip', name); n = len(os.listdir(d)); x0 = 0 if left else W - CW; txt = words(k, th, dark, CW + 70 if left else 60); mask = (feather(CW, CH, 3, .62) if dark else card(CW, CH, 40))[..., None]
    ch = round(1840 * CH / CW); y0 = round((1035 - ch) * cy) if ch <= 1035 else 0
    pic = lambda i: arr(Image.open(os.path.join(d, f'{i:04d}.jpg')).convert('RGB').crop((0, y0, 1840, y0 + ch)).resize((CW, CH), Image.LANCZOS))
    def frames():
        for i in range(FADE, n):
            rgb = pic(i); j = i - (n - FADE)
            if j >= 0: w = (j + 1) / (FADE + 1); rgb = rgb * (1 - w) + pic(j) * w
            out = np.empty((SH, W, 3), np.float32); out[:] = page; out[:, x0:x0 + CW] = (page + rgb * (1 - page) if dark else rgb) * mask + page * (1 - mask); yield over(out, txt)
    write(os.path.join(OUT, f'{name.lower()}-{theme}'), frames(), W, SH, CRF[name], 46)


PW, PIC, PTXT = 920, 560, 330          # on a phone: the picture, and the words under it


def strip_phone(k, theme):
    name, ask, line, cd, cl, cy = PIECES[k]; th = THEMES[theme]; dark = theme == 'dark'; page = np.array(th['page'], np.float32) / 255; c = cd if dark else cl; ink = th['ink']
    d_ = os.path.join(SRC, 'strip', name); n = len(os.listdir(d_)); cw = round(1035 * PW / PIC); x0 = (1840 - cw) // 2; mask = (feather(PW, PIC, 3, .66) if dark else card(PW, PIC, 34))[..., None]
    im = Image.new('RGBA', (PW, PTXT), (0, 0, 0, 0)); d = ImageDraw.Draw(im); L = even(line, font(ITALIC, 44), 860); x = 24
    spaced(d, x, 52, f'0{k + 1} · {ask}', font(MONO, 26), c + (255,), 3); d.text((x - 3, 156), name, font=font(SERIF, 118), fill=ink + (255,), anchor='ls')
    f = font(ITALIC, 44); L = [line] if f.getlength(line) <= 870 else L
    for j, l in enumerate(L): d.text((x, 222 + 48 * j), l, font=f, fill=ink + (190,), anchor='ls')
    big = Image.new('RGBA', (PW * 2, PTXT * 2), (0, 0, 0, 0)); b = ImageDraw.Draw(big); bx, by = PW - 24 - 216, 84; b.rounded_rectangle((bx * 2, by * 2, (bx + 216) * 2, (by + 74) * 2), 74, fill=c + (255,)); kx, ky = bx + 174, by + 37
    b.line([(kx * 2, (ky - 13) * 2), (kx * 2, (ky + 5) * 2), ((kx - 18) * 2, (ky + 5) * 2)], fill=th['key'] + (255,), width=6, joint='curve')
    b.line([((kx - 11) * 2, (ky - 2) * 2), ((kx - 18) * 2, (ky + 5) * 2), ((kx - 11) * 2, (ky + 12) * 2)], fill=th['key'] + (255,), width=6, joint='curve')
    im = Image.alpha_composite(im, big.resize((PW, PTXT), Image.LANCZOS)); spaced(ImageDraw.Draw(im), bx + 32, by + 46, 'ENTER', font(MONO, 27, 600), th['key'] + (255,), 3); txt = over(np.broadcast_to(page, (PTXT, PW, 3)), arr(im))
    pic = lambda i: arr(Image.open(os.path.join(d_, f'{i:04d}.jpg')).convert('RGB').crop((x0, 0, x0 + cw, 1035)).resize((PW, PIC), Image.LANCZOS))
    def frames():
        for i in range(FADE, n):
            rgb = pic(i); j = i - (n - FADE)
            if j >= 0: w = (j + 1) / (FADE + 1); rgb = rgb * (1 - w) + pic(j) * w
            yield np.concatenate([(page + rgb * (1 - page) if dark else rgb) * mask + page * (1 - mask), txt])
    write(os.path.join(OUT, f'{name.lower()}-phone-{theme}'), frames(), PW, PIC + PTXT, CRF[name] + 2, 0, False)


# ------------------------------------------------------------------ the keys
def keys():
    from fontTools import subset
    from fontTools.ttLib import TTFont
    def b64(path, chars):
        o = subset.Options(); o.flavor = 'woff2'; o.layout_features = ['kern', 'liga']; o.name_IDs = []; f = TTFont(path); s = subset.Subsetter(o); s.populate(text=chars); s.subset(f); b = io.BytesIO(); f.flavor = 'woff2'; f.save(b); return base64.b64encode(b.getvalue()).decode()
    hexa = lambda c: '#%02x%02x%02x' % c
    for theme, th in THEMES.items():
        dark = theme == 'dark'; ink, page = hexa(th['ink']), hexa(th['page'])
        for name, text, label, acc in (('site', 'drayzu.github.io', 'Enter Horizontes, at drayzu.github.io', ink), ('atlas', 'And to read further, the Atlas', 'And to read further, the Atlas, the library of the series', '#e3c48a' if dark else '#9a7430')):
            site = name == 'site'; fam = MONO if site else ITALIC
            css = "@font-face{font-family:F;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:100 900}" % b64(fam, text) + ("@font-face{font-family:K;src:url(data:font/woff2;base64,%s) format('woff2');font-weight:100 900}" % b64(MONO, 'ENTER') if site else '')
            if site:
                w, h = 440, 84; b = (f'<rect x="8" y="12" width="424" height="60" rx="30" fill="{page}" stroke="{ink}" stroke-opacity=".3"/><circle cx="40" cy="42" r="4" fill="#6fe3c1" class="l"/>'
                    f'<text x="60" y="47.5" font-family="F,monospace" font-size="16" letter-spacing=".5" fill="{ink}">{text}</text><rect x="314" y="24" width="100" height="36" rx="18" fill="{acc}"/>'
                    f'<text x="356" y="47" text-anchor="middle" font-family="K,monospace" font-weight="600" font-size="13" letter-spacing="1.5" fill="{page}">ENTER</text><path d="M397,35 v7 h-8 m3,-3 l-3,3 l3,3" fill="none" stroke="{page}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>')
                css += '.l{animation:l 3s ease-in-out infinite alternate}@keyframes l{from{opacity:.35}to{opacity:1}}@media(prefers-reduced-motion:reduce){.l{animation:none}}'
            else:
                w, h = 440, 56; tw = font(ITALIC, 23).getlength(text); x = (w - tw - 44) / 2; b = (f'<circle cx="{x + 4:.1f}" cy="28" r="3.6" fill="{acc}"/><text x="{x + 18:.1f}" y="35" font-family="F,serif" font-style="italic" font-size="23" fill="{ink}" fill-opacity=".85">{text}</text>'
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
                else: (strip if s == 'wide' else strip_phone)(k, t)
