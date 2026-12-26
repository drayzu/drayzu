"""The dive: one shot that never stops going in, and never ends. Each piece opens inside the light of the one before,
and inside the seventh is the first again.

    python tools/dive.py            ->  tools/src/film/0000.jpg …  (then tools/readme.py cover)
    python tools/dive.py 40 90 …    only those frames, to look at

The pieces are nested: piece k+1 lies inside piece k at its FOCUS, R times smaller. The camera goes down that nest at a
speed that slows in front of each one; every frame is several moments blended, as a shutter does.
"""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC, OUT = os.path.join(HERE, 'src', 'dive'), os.path.join(HERE, 'src', 'film')
W, H = 1840, 1035
EACH = 102                 # frames for each piece, 30 a second
R = 9.0                    # how much smaller each one is inside the one before
SLOW = .84                 # 0: steady; 1: it stops in front of each
# piece, and where in its picture the next one opens (from the centre, in widths and heights)
PIECES = [('Espacio', (.0, .0)), ('Tiempo', (.0, -.13)), ('Destino', (.0, .02)), ('Infinito', (.10, -.10)),
          ('Mente', (-.085, .065)), ('Abismo', (.0, -.10)), ('Vida', (.0, .0))]
N = EACH * len(PIECES)
CLIP = json.load(open(os.path.join(HERE, 'clips.json')))['dive']['n']

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1., max(0., (x - a) / (b - a))))
depth = lambda u: u - SLOW * math.sin(2 * math.pi * u) / (2 * math.pi)


def mask():
    x = np.abs(np.linspace(-1, 1, 736, dtype=np.float32))[None]; y = np.abs(np.linspace(-1, 1, 414, dtype=np.float32))[:, None]
    d = (x ** 2.5 + y ** 2.5) ** (1 / 2.5); t = np.clip((d - .52) / .48, 0, 1)
    return 1 - t * t * (3 - 2 * t)


MASK = mask()
_y, _x = np.mgrid[-1:1:414j, -1:1:736j].astype(np.float32); _r = np.clip((np.hypot(_x * W / H, _y) - .72) / .28, 0, 1)
ROUND = 1 - _r * _r * (3 - 2 * _r)      # for the sphere, which is larger than its picture: from afar it has to be round
XX, YY = np.meshgrid(np.arange(W, dtype=np.float32) - W / 2, np.arange(H, dtype=np.float32) - H / 2)
cv2.setNumThreads(1)
_c = {}


def picture(k, i):
    """A frame of a piece, whole and at half and quarter size."""
    if (k, i) not in _c:
        if len(_c) > 14: _c.pop(next(iter(_c)))
        a = cv2.imread(os.path.join(SRC, PIECES[k][0], f'{i:04d}.jpg')); b = cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        _c[k, i] = [a, b, cv2.resize(b, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.resize(b, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA)]
    return _c[k, i]


def lay(img, s, ox, oy, border=cv2.BORDER_CONSTANT):
    h, w = img.shape[:2]; z = s * W / w
    m = np.float32([[z, 0, W / 2 + ox - z * w / 2], [0, z, H / 2 + oy - z * h / 2]])
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR if z < 1.3 else cv2.INTER_CUBIC, borderMode=border)


def moment(f):
    """The picture at a frame (it may fall between two)."""
    u = f / EACH; z = depth(u); out = np.zeros((H, W, 3), np.float32); k0 = math.floor(u)
    for k in range(k0 - 1, k0 + 3):
        d = z - k; s = R ** d
        if s < .10 or s > 9.2 or abs(u - k) > .95: continue
        # where its centre is: it opens at the focus of the one before, and comes to the middle as it grows
        fx, fy = PIECES[(k - 1) % 7][1]; far = 1 - ss(-1, 0, d)
        ox, oy = fx * W * far, fy * H * far
        if d > 0:   # and then it is its own focus that comes to the middle: the next one's place, seen from here
            gx, gy = PIECES[k % 7][1]; g = 1 - ss(-1, 0, d - 1)
            ox, oy = gx * W * (g - s), gy * H * (g - s)
        i = min(CLIP - 1, max(0, round(CLIP / 2 + (u - k) * EACH)))
        P = picture(k % 7, i); q = s * W / P[0].shape[1]; img = P[0] if q > .5 else P[1] if q > .25 else P[2] if q > .12 else P[3]
        # The one before goes dark towards where this one opens, as a well does, and as a whole while it goes by;
        # this one is light, and is added to it: no edge says where one ends and the other begins.
        on = ss(.10, .40, s); r = np.sqrt((XX - ox) ** 2 + (YY - oy) ** 2) / (W * s)
        t = np.clip((r - .16) / .86, 0, 1); k_ = (1 - on * (1 - t * t * (3 - 2 * t)))[..., None] * (1 - {4: .85, 2: .12}.get(k % 7, .55) * ss(.12, .5, s)) * (1 - ss(.5, .95, s))
        out = np.power(np.clip(out, 0, 1), 1 + 3.0 * (1 - k_)) * k_ ** .92   # (as film does: the colour stays while the light goes)
        lit = 1 + 1.5 * (1 - ss(-.75, .12, d)) if k % 7 == 2 else 1      # (closed, the sphere is nearly dark: more exposure from afar)
        out = 1 - (1 - out) * (1 - np.minimum(1, lay(img, s, ox, oy).astype(np.float32) / 255 * lit) * (lay(MASK if k % 7 != 2 else MASK * ROUND + MASK * (1 - ROUND) * ss(.0, .22, d), s, ox, oy) * on)[..., None])
    return out * 255


def frame(f):
    v = depth((f + .5) / EACH) - depth((f - .5) / EACH); n = 1 if v < .004 else 3 if v < .009 else 6
    im = sum(moment(f + .62 * ((j + .5) / n - .5)) for j in range(n)) / n
    cv2.imwrite(os.path.join(OUT, f'{f:04d}.jpg'), np.clip(im + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, 97])


def some(r):
    for f in r: frame(f)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    fs = [int(x) for x in sys.argv[1:]] or list(range(N)); m = 8
    with ProcessPoolExecutor(m) as p: list(p.map(some, [fs[len(fs) * j // (m * 3):len(fs) * (j + 1) // (m * 3)] for j in range(m * 3)]))
    print(len(fs), 'frames of', N)
