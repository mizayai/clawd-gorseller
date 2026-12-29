"""Clawd'in arkasina piksel sahne cizer: sahne/sahne-<durum>-<ay evresi 0..7>.gif

  python arac/sahne_ciz.py                    hepsini uretir (durum basina 8 dosya)
  python arac/sahne_ciz.py working 4 6        yalniz o durumun o evreleri
  python arac/sahne_ciz.py --olc              Clawd'in govde genisligini olcer

Yalniz Pillow ister. Clawd ust klasordeki GIF'lerden kesilir; butun sahnelerde ayni
olcuye getirilir (govde 33 sanat pikseli) ve sahneyle ayni 80x80 izgaraya oturtulur.
Hareketleri kaynaktakiyle aynidir. Yildizlar, ates, kar gibi her sey t'nin (dongudeki yer)
fonksiyonudur; bu yuzden son kare ilk kareye kendiliginden baglanir.
"""
import io, math, os, random, struct, sys
from concurrent.futures import ProcessPoolExecutor
from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
OUT = os.path.join(SRC, 'sahne')
N, P = 80, 8                    # sanat izgarasi ve bir sanat pikselinin boyu (80 x 8 = 640)
LX, G = 15, 70                  # Clawd'in govdesinin sol kenari ve bastigi satir: her sahnede ayni
BAYER = [[(v + .5) / 16 for v in q] for q in ([0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5])]
TAU = 2 * math.pi


# ---------------------------------------------------------------- Clawd'i kaynaktan kesme
SALMON = (222, 136, 109)
KAYNAK = {  # dosya, bir sanat pikseli kac kaynak pikseli, govdenin solu, ayak alti
    'building': ('clawd-working-building.gif', 10.0, 288, 747),
    'typing': ('clawd-working-typing.gif', 465 / 33, 272, 953),
    'notif': ('clawd-notification.gif', 37 / 3, 221, 925),
    'sleep': ('clawd-sleeping.gif', 569 / 39, 255, 935),
}
SINIF = [('.', (12, 12, 12)), ('.', (3, 3, 3)), ('S', SALMON), ('Y', (251, 192, 45)), ('O', (249, 168, 37)),
         ('h', (158, 158, 158)), ('b', (121, 85, 72)), ('.', (120, 144, 156)), ('.', (84, 110, 122)),
         ('.', (47, 137, 177)), ('.', (30, 70, 90)), ('.', (255, 82, 82)), ('.', (254, 60, 0)), ('.', (142, 163, 172))]
CLAWD = {'S': SALMON, 'Y': (253, 198, 52), 'O': (246, 160, 32), 'h': (178, 182, 190), 'H': (128, 134, 148),
         'b': (134, 90, 72), 'k': (20, 12, 22), 'L': (128, 152, 166), 'l': (86, 112, 128), 'M': (168, 194, 206)}
SAPKA = ['......YYYYYY.........YYYYYY......'.center(45, '.')] * 3 \
    + ['OOOYYYYYYOOOYYYOOOYYYYYYOOO'.center(45, '.')] * 3 + ['OOOYYYYYYYYYOOOYYYOOOYYYYYYYYYOOO'.center(45, '.')] * 3 \
    + ['OOOOOOYYYYYYYYYYYYYYYYYYYYYYYYYYYOOOOOO'.center(45, '.')] * 3 + ['O' * 45] * 3
_im = {}


def _kare(k, f):
    if k not in _im:
        _im[k] = Image.open(os.path.join(SRC, KAYNAK[k][0]))
    _im[k].seek(f)
    return _im[k].convert('RGB')


def _maske(r, c, t):
    b = [ch.point(lambda v, q=q: 255 if abs(v - q) <= t else 0) for ch, q in zip(r.split(), c)]
    return ImageChops.darker(ImageChops.darker(b[0], b[1]), b[2])


def _kos(row, en):
    o, s = [], None
    for i, v in enumerate(row + b'\0'):
        if v and s is None:
            s = i
        elif not v and s is not None:
            if i - s >= en:
                o.append((s, i))
            s = None
    return o


def olc(k, r):
    """Govde dikdortgeni ve gozler, sanat pikseli cinsinden (x sola gore, y yerden yukari)."""
    c, x0, yb = KAYNAK[k][1:]
    m = _maske(r, SALMON, 14)
    d, W, bb = m.tobytes(), r.width, m.getbbox()
    if k == 'typing':
        L, R, y = x0, x0 + 465, 0
        top = next(y for y in range(bb[1], bb[3]) if any(b - a > 440 for a, b in _kos(d[y * W:(y + 1) * W], 60)))
        y = max(y for y in range(top, bb[3]) if d[y * W + x0 + 12])
    else:
        y = bb[3] - 1
        while True:
            q = [t for t in _kos(d[y * W:(y + 1) * W], 8) if t[1] - t[0] >= 27 * c]
            if q:
                break
            y -= 1
        L, R = max(q, key=lambda t: t[1] - t[0])
        top = bb[1]
        if k == 'sleep':        # kollar yanda yatiyor: genisligi ust yaridan al
            yy = top + int(3 * c) + 20
            L, R = max(_kos(d[yy * W:(yy + 1) * W], 8), key=lambda t: t[1] - t[0])
            L, R = max(L, x0 - 8), min(R, x0 + 569 + 8)
    e = _maske(r, (0, 0, 0), 3).crop((L + 3, top, R - 3, y - 4 if k != 'typing' else top + int(11 * c)))
    ed, eb = e.tobytes(), e.getbbox()
    goz = []
    if eb:
        for a, b in _kos(bytes(255 if any(ed[x::e.width]) else 0 for x in range(e.width)), 9):
            goz.append(((a + L + 3 - x0) / c, (b + L + 3 - x0) / c, eb[1] / c, eb[3] / c))
    return dict(L=(L - x0) / c, R=(R - x0) / c, top=(yb - top) / c, bot=(yb - y - 1) / c, feet=(yb - bb[3]) / c, goz=goz)


def ornekle(k, r):
    """Kareyi sanat izgarasina indirir: her hucre icinde en cok olan renk."""
    c, x0, yb = KAYNAK[k][1:]
    gw, up, dn = 96, 64, 8
    ox, oy = x0 - 20 * c, yb - up * c
    q = r.transform((gw * 5, (up + dn) * 5), Image.AFFINE, (c / 5, 0, ox, 0, c / 5, oy), Image.NEAREST, fillcolor=(12, 12, 12))
    pal = Image.new('P', (1, 1))
    flat = [v for _, z in SINIF for v in z]
    pal.putpalette(flat + flat[:3] * (256 - len(SINIF)))
    d = q.quantize(palette=pal, dither=Image.Dither.NONE).tobytes()
    out = {}
    for y in range(up + dn):
        for x in range(gw):
            n = {}
            for j in range(5):
                o = (y * 5 + j) * gw * 5 + x * 5
                for v in d[o:o + 5]:
                    ch = SINIF[v][0] if v < len(SINIF) else '.'
                    n[ch] = n.get(ch, 0) + 1
            ch = max(n, key=n.get)
            if ch != '.':
                out[x - 20, y - up] = ch
    return out


def temizle(cel, dolu):
    """Donen uzuvlarin tek piksellik dikenlerini alir, centiklerini doldurur."""
    K = ((1, 0), (-1, 0), (0, 1), (0, -1))
    for _ in range(2):
        for p in [p for p in cel if sum((p[0] + a, p[1] + b) in dolu for a, b in K) <= 1]:
            cel.pop(p)
            dolu.discard(p)
    aday = {(x + a, y + b) for x, y in cel for a, b in K} - dolu
    for p in aday:
        kom = [cel.get((p[0] + a, p[1] + b)) for a, b in K]
        if sum(v is not None for v in kom) >= 3:
            cel[p] = max((v for v in kom if v), key=kom.count)
            dolu.add(p)


def clawd(k, f):
    """Bir kaynak karesi -> {(x, y): harf}; x govdenin soluna, y basilan satira gore (y<0 yukari)."""
    r = _kare(k, f)
    o = olc(k, r)
    w = round(o['R'] - o['L'])
    L = math.floor((o['L'] + o['R'] - w) / 2 + .5)
    s = {}

    def kutu(x0, y0, x1, y1, ch):
        for y in range(y0, y1):
            for x in range(x0, x1):
                s[x, y] = ch
    if k == 'sleep':
        top, om = round(o['top']), round(o['top']) - 3
        kutu(0, -om, 39, 0, 'S')
        for q in (6, 12, 24, 30):
            kutu(q, -top, q + 3, -om, 'S')
        kol = 6 if om < 17 else 7
        kutu(-6, -kol, 0, 0, 'S')
        kutu(39, -kol, 45, 0, 'S')
        ey = -om + round((o['top'] - 3) * .52)
        kutu(8, ey, 14, ey + 2, 'k')
        kutu(25, ey, 31, ey + 2, 'k')
        return s
    # Cokme aninda kaynak ayaklari yerin altina iniyor; burada zemin var, ayaklar yerde kalsin.
    alt = -o['feet'] * .7 if o['feet'] < 0 else 0
    dy = lambda v: -math.floor(v + alt + .5)
    top, bot, feet = dy(o['top']), dy(o['bot']), dy(o['feet'])
    ham = ornekle(k, r)
    kay = -math.floor(alt + .5)
    x = lambda v: L + math.floor(v * w / 33 + .5)
    kol = {}
    for (a, b), ch in ham.items():
        if ch == 'S' and not L <= a < L + w and a < (L + w + 8) and dy(o['top']) - kay <= b < bot - kay + 2:
            kol[a, b + kay] = 'S'
    for a, b in list(kol):      # govdenin yaninda kalan tek sutunluk kirinti kol degildir
        if a in (L - 1, L + w) and (a + (1 if a > 0 else -1), b) not in kol:
            kol.pop((a, b))
    kutu(L, top, L + w, bot, 'S')
    bagli, sira = set(), [p for p in kol if p[0] in (L - 1, L + w)]
    while sira:                 # govdeye bagli olmayan (kizgin demir gibi) parcalari at
        p = sira.pop()
        if p in kol and p not in bagli:
            bagli.add(p)
            sira += [(p[0] + i, p[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for p in set(kol) - bagli:
        kol.pop(p)
    temizle(kol, set(kol) | set(s))
    if k == 'typing':
        s.update(kol)
        kutu(L, bot, L + w, bot + 2, 'S')
        for a, b, c, d in o['goz']:
            m = (a + b) / 2 if b - a > 2.4 else (b - 1.5 if a < 8 else a + 1.5)
            q = min(max(round(m - 1.5), L), L + w - 3)
            kutu(q, top + int(c), q + 3, top + int(c) + 3, 'k')
        kutu(3, -18, 30, -2, 'L')
        kutu(4, -18, 29, -17, 'M')
        s.update({(3, -18): 'S', (29, -18): 'S'})
        kutu(15, -11, 18, -8, 'M')
        kutu(1, -2, 32, 0, 'l')
        return s
    for q in (3, 9, 21, 27):
        kutu(x(q), bot, x(q) + 3, feet, 'S')
    if o['goz']:
        a, b, c, d = o['goz'][0]
        en, boy = (4, max(1, round(d - c))) if k == 'building' else (3, max(5, round(d - c)))
        if d - c < 1.6:
            boy = 1
        sol = math.floor(a + .5)
        sag = L + (L + w) - sol - en if L >= -2 else math.floor(o['goz'][-1][0] + .5)
        for q in (sol, sag):
            kutu(q, top + round(c), q + en, top + round(c) + boy, 'k')
    s.update(kol)
    if k == 'building':
        bw = round(45 * w / 33)
        bx = L + w // 2 - bw // 2
        bh = round(15 * w ** -1 * 33) if w > 33 else 15
        for j in range(bh):
            for i in range(bw):
                ch = SAPKA[min(14, j * 15 // bh)][min(44, int((i + .5) * 45 / bw))]
                if ch != '.':
                    s[bx + i, top - bh + j] = ch
        cek = {(a, b + kay): ch for (a, b), ch in ham.items() if ch in 'hb' and a > 8}
        temizle(cek, set(cek) | set(kol))
        s.update(cek)
        for a, b in cek:        # cekic basinin alt/sag kenari koyu: sekil kucukken de okunsun
            if cek[a, b] == 'h' and ((a, b + 1) not in cek):
                s[a, b] = 'H'
    return s


# ---------------------------------------------------------------- cizim yardimcilari
class Tuval:
    def __init__(t, px=None):
        t.p = list(px) if px else [(0, 0, 0)] * (N * N)

    def kopya(t):
        return Tuval(t.p)

    def __call__(t, x, y, c):
        if 0 <= x < N and 0 <= y < N:
            t.p[y * N + x] = c

    def al(t, x, y):
        return t.p[y * N + x]

    def kutu(t, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(N, y1)):
            for x in range(max(0, x0), min(N, x1)):
                t.p[y * N + x] = c

    def yazi(t, x, y, satir, renk):
        for j, r in enumerate(satir):
            for i, ch in enumerate(r):
                if ch in renk:
                    t(x + i, y + j, renk[ch])


def kar(a, b, q):
    return tuple(round(u + (v - u) * q) for u, v in zip(a, b))


def gok(t, renk, h):
    """Dikey renk gecisi; renk sinirlari 4 satirlik dama dokusuyla yumusatilir."""
    n = len(renk) - 1
    for y in range(N):
        v = min(n - 1e-6, max(0, y / h) * n)
        i, f = int(v), v - int(v)
        for x in range(N):
            q = min(1, math.floor(f * 3 + BAYER[y % 4][x % 4]) / 3)
            t.p[y * N + x] = kar(renk[i], renk[i + 1], q)


def isik_haritasi(cx, cy, r, ez=1.0, us=1.0):
    return [max(0, 1 - math.hypot(x - cx, (y - cy) * ez) / r) ** us for y in range(N) for x in range(N)]


def isik(t, har, c, g, k=4):
    """Isigi basamakli ekler: g degistikce her piksel yalniz bir yone gider, titremez."""
    g = round(g * 16) / 16
    c = tuple(v * (.4 + .6 * min(1, g)) for v in c)      # kisik isik seyrek nokta degil, soluk ton olsun
    for i, l in enumerate(har):
        if l > 0:
            q = int(l * g * k + .16 + BAYER[i // N % 4][i % N % 4] * .68)
            if q:
                q = min(q, k) / k
                a = t.p[i]
                t.p[i] = (min(255, int(a[0] + c[0] * q)), min(255, int(a[1] + c[1] * q)), min(255, int(a[2] + c[2] * q)))


def yildizlar(t, n, seed, ymax, kac=None):
    r, tit = random.Random(seed), []
    for i in range(n):
        x, y, k = r.randrange(N), int(r.random() ** 1.3 * ymax), r.random()
        if kac and math.hypot(x - kac[0], y - kac[1]) < kac[2]:
            continue
        c = (255, 246, 220) if k > .8 else (176, 188, 232) if k > .4 else (104, 112, 168)
        t(x, y, c)
        if k > .8:
            tit.append((x, y, i))
    return tit


def goz_kirp(t, tit, s, tur, renk=(120, 130, 190)):
    """Parlak yildizlar sirayla, yavasca kisa bir arti olur."""
    for j, (x, y, i) in enumerate(tit):
        q = (s * tur + j / max(1, len(tit))) % 1
        if q < .16:
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if 0 <= x + a < N and 0 <= y + b < N and sum(t.al(x + a, y + b)) < 330:
                    t(x + a, y + b, renk)


def ay(t, cx, cy, r, e, gol=(46, 50, 92)):
    """e: 0 yeni ay, 4 dolunay; buyurken sag yani aydinlik (kuzey yarimkure)."""
    k, dolu = math.cos(TAU * e / 8), (1 - math.cos(TAU * e / 8)) / 2
    if e in (3, 5):             # sisen ay: gercek oran kucuk boyda dolunay gibi duruyor, golge biraz genis cizilir
        k = -.45
    for y in range(cy - r - 5, cy + r + 6):
        for x in range(cx - r - 5, cx + r + 6):
            if not (0 <= x < N and 0 <= y < N):
                continue
            d = math.hypot(x - cx, y - cy)
            if d > r + .35:
                if d < r + 1 + 3 * dolu and BAYER[y % 4][x % 4] < .2 + .35 * dolu:
                    t(x, y, kar(t.al(x, y), (150, 160, 215), .3))
                continue
            w = math.sqrt(max(0, (r + .35) ** 2 - (y - cy) ** 2))
            dx = x - cx
            lit = False if e == 0 else True if e == 4 else dx > k * w if e < 4 else dx < -k * w
            c = (250, 240, 208) if lit else kar(t.al(x, y), gol if e == 0 else tuple(v + 32 for v in gol), .3 if e == 0 else .9)
            if lit and (dx, y - cy) in {(-3, -2), (-2, -2), (-3, -1), (2, 1), (3, 1), (2, 2), (3, 2), (-2, 3), (-1, 3), (1, -4)}:
                c = (216, 204, 176)
            if e == 0 and d > r - .75:      # yeni ay: ince solgun halka
                c = kar(t.al(x, y), (120, 128, 184), .45)
            t(x, y, c)


def dag(t, tepe, acik, koyu, kar_a=None, kar_k=None, kars=0, yon=1, seed=1, alt=N):
    """tepe: (x, y, sol egim, sag egim). Her dagin aya bakan yuzu acik, obur yuzu koyu."""
    r = random.Random(seed)
    zg = [r.choice((-1, 0, 0, 1)) for _ in range(N + 40)]
    cizgi = []
    for x in range(N):
        y, ti = min((ty + (tx - x) * a if x < tx else ty + (x - tx) * b, i) for i, (tx, ty, a, b) in enumerate(tepe))
        tx, ty = tepe[ti][:2]
        h = max(0, int(y + (zg[x // 2] if abs(x - tx) > 1 else 0)))
        cizgi.append(h)
        for yy in range(h, alt):
            sirt = tx + zg[yy // 2] * 1.5 + (yy - ty) * .12 * yon
            on = (x - sirt) * yon > 0
            c = acik if on else koyu
            if kars and yy < ty + kars + zg[x % 40 + 3] * 1.5 + abs(x - tx) * .35:
                c = kar_a if on else kar_k
            t(x, yy, c)
    return cizgi


def cam(t, x, alt, h, koyu, acik=None, yon=1, kar_=None):
    """Kat kat cam agaci."""
    t.kutu(x, alt - 2, x + 1, alt, koyu)
    for j in range(h):
        y, w = alt - 2 - j, int((h - j) * .34 + ((h - j) % 4) * .5)
        for i in range(-w, w + 1):
            c = koyu
            if acik and i * yon >= w - 1 and w:
                c = acik
            if kar_ and (h - j) % 4 == 0 and abs(i) <= w - 1 or kar_ and j >= h - 2:
                c = kar_
            t(x + i, y, c)


def kule(t, x, y, c, k):
    """Isaret kulesi: sonuk ates cukuru. Bes sahnenin daglarinda da ayni kule durur."""
    t.kutu(x - 1, y - 3, x + 2, y + 1, c)
    t(x - 2, y - 3, k)
    t(x + 2, y - 3, k)
    t(x - 2, y - 4, k)
    t(x + 2, y - 4, k)


def bas(t, s, x0=LX, y0=G, isik_=None):
    """Clawd'i bas; isik_(x, y, sagi bos mu, solu bos mu, ustu bos mu) -> ek renk ya da None."""
    for (x, y), ch in s.items():
        c = CLAWD[ch]
        if isik_ and ch in 'SYO':
            e = isik_(x, y, (x + 1, y) not in s, (x - 1, y) not in s, (x, y - 1) not in s)
            if e:
                c = tuple(max(0, min(255, a + b)) for a, b in zip(c, e))
        t(x + x0, y + y0, c)


def golge(t, x0, x1, y=G, g=.55):
    for x in range(x0, x1):
        if 0 <= x < N:
            t(x, y, kar(t.al(x, y), (6, 4, 16), g))
            if x0 + 1 < x < x1 - 2:
                t(x, y + 1, kar(t.al(x, y + 1), (6, 4, 16), g * .55))


def kayan(t, s, bas_, sure, x, y, dx, dy, boy=9):
    q = (s - bas_) / sure
    if 0 <= q <= 1:
        for i in range(boy):
            a, b = x + dx * q * 1.0 - i * (1 if dx > 0 else -1), y + dy * q - i * abs(dy / dx)
            if 0 <= int(a) < N and 0 <= int(b) < N and sum(t.al(int(a), int(b))) < 420:
                t(int(a), int(b), ((255, 255, 240), (214, 224, 255), (150, 164, 220), (90, 102, 160))[min(3, i * 4 // boy)])


class Gurultu:
    """Yukari kayan, dongusu kapanan deger gurultusu (ates icin)."""
    def __init__(g, seed, per):
        r = random.Random(seed)
        g.per, g.v = per, [[r.random() for _ in range(32)] for _ in range(per)]

    def __call__(g, x, y):
        xi, yi = math.floor(x), math.floor(y)
        fx, fy = x - xi, y - yi
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        a, b = g.v[yi % g.per], g.v[(yi + 1) % g.per]
        u = a[xi % 32] + (a[(xi + 1) % 32] - a[xi % 32]) * fx
        v = b[xi % 32] + (b[(xi + 1) % 32] - b[xi % 32]) * fx
        return u + (v - u) * fy


ATES = ((178, 40, 40), (236, 92, 30), (255, 176, 48), (255, 244, 188))


def alev(t, cx, alt, h, w, s, gur, tur):
    """h yuksekliginde alev; s dongu icindeki yer, gurultu dongude tam 'tur' x per kayar."""
    if h < 1.5:
        t(cx, alt, ATES[1])
        return
    H = int(h * 1.25)
    for j in range(H + 1):
        v = j / h
        en = w * (min(1, .72 + v * 1.6) if v < .18 else max(0, 1 - ((v - .18) / 1.02)) ** .8)
        for i in range(-int(w * 1.4) - 1, int(w * 1.4) + 2):
            n = gur(i / 2.6 + 7, j / 4.2 - s * tur * gur.per)
            n2 = gur(i / 5 + 19, j / 8 - s * (tur // 2 or 1) * gur.per)
            d = abs(i + (n2 - .5) * 5 * v) / max(.4, en)
            q = 1 - d + (n - .5) * (.55 + .5 * v)
            if en > .3 and q > 0:
                lv = q * (1.15 - .75 * v)
                t(cx + i, alt - j, ATES[3 if lv > .74 else 2 if lv > .46 else 1 if lv > .2 else 0])


# ---------------------------------------------------------------- GIF yazimi
def renk_azalt(kareler):
    koru = set(CLAWD.values())
    say = {}
    for k in kareler:
        for c in set(k):
            say[c] = 1
    for adim in (1, 3, 4, 5, 6, 8, 10, 12, 16, 20):
        es = {c: c if c in koru or adim == 1 else tuple(min(255, round(v / adim) * adim) for v in c) for c in say}
        if len(set(es.values())) <= 254:
            break
    pal = sorted(set(es.values()))
    no = {c: i for i, c in enumerate(pal)}
    return pal, [bytes(no[es[c]] for c in k) for k in kareler], adim


def gif_yaz(yol, kareler, ms):
    """Her karede yalniz degisen pikseller yazilir, gerisi saydam: dosya kucuk kalir."""
    pal, idx, adim = renk_azalt(kareler)
    say = 255
    ham = b''.join(bytes(c) for c in pal).ljust(768, b'\0')
    out = [b'GIF89a', struct.pack('<HHBBB', N * P, N * P, 0xF7, 0, 0), ham, b'\x21\xFF\x0BNETSCAPE2.0\x03\x01\0\0\0']
    once, yazi = None, []
    for k in idx:
        if once is None:
            yazi.append([(0, 0, N, N), k, ms])
        else:
            deg = [i for i in range(N * N) if k[i] != once[i]]
            if not deg:
                yazi[-1][2] += ms
                continue
            xs, ys = [i % N for i in deg], [i // N for i in deg]
            x0, y0, x1, y1 = min(xs), min(ys), max(xs) + 1, max(ys) + 1
            yazi.append([(x0, y0, x1, y1), bytes(k[y * N + x] if k[y * N + x] != once[y * N + x] else say
                                                 for y in range(y0, y1) for x in range(x0, x1)), ms])
        once = k
    for (x0, y0, x1, y1), d, sure in yazi:
        im = Image.frombytes('P', (x1 - x0, y1 - y0), d).resize(((x1 - x0) * P, (y1 - y0) * P), Image.NEAREST)
        im.putpalette(bytes(v for i in range(256) for v in (i, i, i)))
        b = io.BytesIO()
        im.save(b, 'GIF', optimize=False)
        g = b.getvalue()
        i = 13 + (3 << (g[10] & 7) + 1 if g[10] & 0x80 else 0)
        while g[i] == 0x21:
            i += 2
            while g[i]:
                i += g[i] + 1
            i += 1
        assert g[i] == 0x2C and not g[i + 9] & 0x80
        out.append(b'\x21\xF9\x04' + struct.pack('<BHB', 0x05, sure // 10, say) + b'\0')
        out.append(b'\x2C' + struct.pack('<HHHHB', x0 * P, y0 * P, (x1 - x0) * P, (y1 - y0) * P, g[i + 9] & 0x40) + g[i + 10:-1])
    out.append(b'\x3B')
    with open(yol, 'wb') as fh:
        fh.write(b''.join(out))
    return len(pal), adim


# ---------------------------------------------------------------- sahneler
# Her sahne: hazirla(evre) -> (kare sayisi, ms, ciz(i) -> Tuval). Hepsi ayni vadide gecer.

def hz_working(e):
    """Gece atolyesi: cati altinda ors; cekic indikce demir parlar, isik tasa ve Clawd'a vurur."""
    n, ms = 150, 40
    t = Tuval()
    gok(t, [(9, 11, 36), (18, 20, 64), (40, 32, 92), (84, 52, 112)], 56)
    tit = yildizlar(t, 60 + (30 if e in (0, 1, 7) else 0), 4, 40, (64, 14, 13))
    ay(t, 64, 14, 7, e)
    dag(t, [(4, 44, .8, .7), (30, 39, .7, .8), (57, 34, .95, .8), (82, 42, .7, .7)], (74, 64, 122), (52, 46, 98),
        (142, 140, 192), (92, 90, 150), 5, 1, 3)
    kule(t, 57, 33, (44, 38, 82), (44, 38, 82))
    dag(t, [(-4, 50, .5, .35), (46, 54, .3, .3), (84, 46, .4, .4)], (36, 32, 72), (28, 25, 60), seed=8)
    # tas zemin
    t.kutu(0, 60, N, N, (62, 54, 78))
    t.kutu(0, 60, N, 61, (112, 98, 124))
    for j, (y0, y1) in enumerate(((61, 65), (65, 70), (70, 76), (76, 82))):
        t.kutu(0, y1 - 1, N, y1, (44, 38, 60))
        for x in range(-4 + (j * 7) % 13, N, 15):
            t.kutu(x, y0, x + 1, y1, (44, 38, 60))
            if (x + j) % 2:
                t.kutu(x + 1, y0, x + 15, y1 - 1, (70, 61, 86))
    # cati ve direk (on cerceve)
    dk, da = (38, 26, 44), (74, 50, 62)
    t.kutu(2, 8, 6, 62, dk)
    t.kutu(5, 8, 6, 62, da)
    for x in range(0, 37):
        y = 3 + x * 9 // 30
        t.kutu(x, 0, x + 1, y, (30, 22, 40))
        t(x, y, (92, 78, 128) if x % 6 else (58, 46, 84))
        t(x, y + 1, dk)
        if x % 6 == 5:
            t.kutu(x, max(0, y - 6), x + 1, y, (44, 34, 58))
    for i in range(6):
        t(6 + i, 17 - i, dk)
    # fici
    t.kutu(-1, 53, 8, 67, (74, 48, 52))
    t.kutu(5, 53, 7, 67, (104, 68, 64))
    for y in (55, 63):
        t.kutu(-1, y, 8, y + 1, (52, 52, 72))
    t.kutu(-1, 52, 7, 53, (112, 78, 72))
    lamba = isik_haritasi(12, 17, 15)
    ates = [l * (.42 if 36 <= i // N < 60 else 1) for i, l in enumerate(isik_haritasi(68, 64, 36, 1.1, 1.1))]     # daglar koyu kalsin, sap secilsin
    r = random.Random(5)
    kiv = [(c, r.uniform(-1.3, 1.6), r.uniform(-2.5, -1.2), r.randrange(3)) for c in range(4) for _ in range(9)]

    def ciz(i):
        a, s = t.kopya(), i / n
        f = (i * 2) % 75
        tur = i * 2 // 75
        goz_kirp(a, tit, s, 1)
        kayan(a, s, .62, .07, 38, 4, 20, 9)
        # hot: vurusta 1, sonra yavasca .3'e iner
        hot = 1 if 36 <= f <= 42 else max(.3, 1 - (f - 42) / 34) if f > 42 else .3 + .35 * max(0, (f - 33) / 3)
        isik(a, lamba, (120, 74, 30), .8)
        isik(a, ates, (150, 74, 24), .25 + .75 * hot, 5)
        # fener
        sal = round(math.sin(TAU * s * 2) * .8)
        a(12, 10, dk), a(12, 11, dk)
        a.yazi(10 + sal, 12, ['.kkk.', 'kkkkk', 'kywyk', 'kyyyk', 'kkkkk'], {'k': (34, 24, 40), 'y': (255, 190, 84), 'w': (255, 240, 190)})
        # ors
        x0, y0 = LX + 45, G
        golge(a, x0 + 1, x0 + 17, y0 + 2)
        m, p, d, h = (120, 138, 156), (168, 186, 200), (76, 90, 110), (92, 108, 128)
        parla = kar(m, (255, 178, 96), .55 * hot)
        a.yazi(x0, y0 - 5, ['pppppppppppppppp', '.mmmmmmmmmmmmmm.', '...hmmmmmmmmh...', '.....hmmmmh.....', '.....hmmmmh.....',
                            '...hhmmmmmmhh...', '..dddddddddddd..'], {'p': kar(p, (255, 214, 140), .6 * hot), 'm': parla, 'h': h, 'd': d})
        c1 = kar((222, 58, 48), (255, 236, 150), min(1, max(0, hot * 1.35 - .4)))
        a.kutu(LX + 49, G - 7, LX + 56, G - 5, c1)
        a.kutu(LX + 50, G - 7, LX + 54, G - 6, kar(c1, (255, 255, 224), .5))
        # Clawd
        c = clawd('building', f)
        fy = max(y for (x, y), ch in c.items() if ch == 'S')
        golge(a, LX + 1 - min(0, fy) // 2, LX + 33 + min(0, fy) // 2)
        kenar = int(8 * hot) * 5
        bas(a, c, isik_=lambda x, y, sag, sol, ust: (kenar, kenar * 2 // 3, kenar // 6) if sag and y > -44 else None)
        # ter damlasi (kaynaktaki gibi, vurus oncesi arkaya sicrar)
        if 22 <= f <= 46:
            q = (f - 22) / 24
            x, y = round(LX - 4 - 9 * q), round(G - 25 - 12 * q + 5 * q * q)
            a.yazi(x, y, ['.d', 'dw', 'dd'] if f < 40 else ['..', '.d', '..'], {'d': (112, 196, 246), 'w': (214, 242, 255)})
        # kivilcim
        for c0, vx, vy, g in kiv:
            z = (f - 36) / 2 - g
            if c0 == tur and 0 <= z < 12:
                x, y = LX + 53 + vx * (z + 1), G - 8 + vy * z + .17 * z * z
                if y < G + 3:
                    a(round(x), round(y), ((255, 250, 210), (255, 206, 96), (246, 130, 44))[min(2, int(z // 4))])
        return a
    return n, ms, ciz


def hz_thinking(e):
    """Kuzey isigi tepesi: Clawd kutukte yaziyor, yazdiklari pirilti olup goge karisiyor."""
    n, ms = 150, 40
    t = Tuval()
    gok(t, [(6, 10, 34), (8, 20, 52), (12, 38, 72), (22, 66, 92)], 56)
    tit = yildizlar(t, 44 + (22 if e in (0, 1, 7) else 0), 12, 40, (65, 11, 11))
    ust = t.kopya()
    on = Tuval([None] * (N * N))
    dag(on, [(-4, 40, .8, .8), (10, 37, .9, .85), (34, 45, .5, .5), (59, 39, .9, .85), (78, 46, .6, .6)], (38, 78, 112), (24, 54, 88),
        (168, 212, 222), (88, 134, 170), 6, 1, 6)
    kule(on, 59, 38, (14, 34, 60), (14, 34, 60))
    dag(on, [(8, 55, .15, .2), (58, 54, .15, .12)], (16, 50, 62), (14, 44, 56), seed=3)
    for x, h in ((0, 14), (6, 10), (52, 7), (58, 11), (66, 9)):
        cam(on, x, 61, h, (10, 34, 46), (22, 62, 70))
    r = random.Random(2)
    for x in range(N):
        y = 61 - round(1.6 * math.sin(x / 80 * math.pi))
        on.kutu(x, y, x + 1, N, (18, 58, 58))
        on(x, y, (62, 132, 112))
        on(x, y + 1, (34, 88, 82))
        if x % 5 == 2:
            on(x, y - 1, (62, 132, 112))
    for _ in range(26):
        x, y = r.randrange(N), r.randrange(65, 79)
        on(x, y, (34, 88, 82)), on(x + 1, y - 1, (34, 88, 82))
    # on cam (cerceve), baykusun evi
    on.kutu(66, 74, N, N, (10, 32, 46))
    for j in range(44):
        y = 74 - j
        w = 1 + (44 - j) // 5 + (3 - j % 8 // 2 if j % 8 < 7 else 0)
        for x in range(77 - w, N):
            on(x, y, (30, 84, 88) if x < 78 - w else (17, 50, 62) if j % 8 == 6 else (10, 32, 46))
    # kutuk
    for x in range(LX - 9, LX + 43):
        c = (76, 52, 56) if (x * 7 % 11) > 2 else (62, 42, 50)
        on.kutu(x, G - 8, x + 1, G, c)
        on(x, G - 8, (124, 92, 82))
        on(x, G - 1, (44, 30, 42))
    on.yazi(LX + 40, G - 8, ['.ooo.', 'oiiio', 'oiqio', 'oiqio', 'oiqio', 'oiqio', 'oiiio', '.ooo.'],
            {'o': (92, 64, 62), 'i': (188, 146, 112), 'q': (132, 94, 80)})
    ekran = isik_haritasi(LX + 16, G - 16, 27, 1.2)
    onle = [c is not None for c in on.p]
    r = random.Random(11)
    # pirilti: (dogus ani, x0, x sapma, tepe y, faz)
    toz = [(j / 8, (LX - 5 if j % 2 else LX + 37) + r.uniform(-1, 1), (-1 if j % 2 else 1) * r.uniform(-12, 4), r.uniform(5, 16), r.random()) for j in range(8)]
    bocek = [(r.randrange(3, 72), r.randrange(52, 66), r.random()) for _ in range(6)]

    def ciz(i):
        s = i / n
        a = ust.kopya()
        goz_kirp(a, tit, s, 1)
        # kuzey isigi: alt kenari parlak, yukari dogru sonen isinlar; 160 ms'de bir adim
        sq = (i // 4 * 4) / n
        for x in range(N):
            v = x / N
            for alt, boy, guc in (
                (20 + 4 * math.sin(TAU * (v * .8 - sq) + 2.4), 13, .38),
                (35 + 5 * math.sin(TAU * (v * .9 + sq)) + 2 * math.sin(TAU * (v * 2.1 - sq) + 1), 25, 1)):
                isin = .5 + .3 * math.sin(TAU * (v * 5 + sq) + 3 * math.sin(TAU * (v + sq))) + .2 * math.sin(TAU * (v * 11 - sq * 2))
                h = boy * (.55 + .45 * isin)
                for y in range(max(0, int(alt - h)), int(alt) + 1):
                    u = (alt - y) / h
                    if u > 1:
                        continue
                    c = (64, 204, 150) if u < .1 and guc < 1 else (156, 240, 176) if u < .1 else (64, 204, 150) if u < .38 else (44, 140, 160) if u < .68 else (74, 88, 176)
                    q = guc * (1 - u) ** .7 * (.55 + .45 * isin)
                    lv = int(q * 4 + .1 + BAYER[y % 4][x % 4] * .5)
                    if lv:
                        a(x, y, kar(a.al(x, y), c, min(.8, lv * .22)))
        ay(a, 65, 11, 6, e, (36, 62, 96))
        a.p = [q if v else c for c, q, v in zip(a.p, on.p, onle)]
        isik(a, ekran, (26, 66, 84), .9)
        # baykus: yalniz gozleri gorunur, arada kirpar
        if not .46 < s < .485 and not .9 < s < .92:
            for x in (74, 77):
                a.kutu(x, 50, x + 2, 52, (250, 214, 96))
        for x, y, z in bocek:
            q = (s * 2 + z) % 1
            if q < .4:
                b = round(2 * math.sin(TAU * (s + z)))
                a(x + b, y, (214, 240, 130) if .1 < q < .3 else (120, 160, 96))
        for d, x0, dx, ty, z in toz:
            q = (s * 2 + d) % 1
            y = G - 20 - (G - 20 - ty) * (q ** .85)
            x = x0 + dx * q + 1.4 * math.sin(TAU * (q * 1.5 + z))
            renk = ((132, 226, 255), (96, 196, 244), (150, 216, 250), (120, 170, 214))[min(3, int(q * 4))]
            b = 2 if q > .75 else 3
            if q < .93:
                a.kutu(round(x), round(y), round(x) + b, round(y) + b, renk)
            else:
                a(round(x), round(y), renk)
        c = clawd('typing', (i * 2 + 40) % 150)
        golge(a, LX - 8, LX + 44)
        bas(a, c, isik_=lambda x, y, sag, sol, ust_: (16, 26, 24) if y in (-20, -19) and 2 < x < 30 else None)
        return a
    return n, ms, ciz


def hz_notification(e):
    """Iskele: fener yanik, uzakta bir kayik. Clawd '!' ile zipliyor, biri bekleniyor."""
    n, ms = 150, 40
    t = Tuval()
    gok(t, [(16, 16, 56), (30, 28, 88), (62, 48, 118), (132, 78, 124)], 47)
    tit = yildizlar(t, 46 + (24 if e in (0, 1, 7) else 0), 21, 32, (71, 11, 10))
    ay(t, 71, 11, 6, e, (56, 52, 106))
    dag(t, [(-3, 38, .7, .75), (16, 36, .6, .5), (44, 43, .3, .25)], (70, 58, 122), (54, 46, 104), (150, 140, 192), (98, 88, 150), 4, 1, 4, 47)
    dag(t, [(90, 38, .4, .4)], (60, 50, 110), (50, 42, 98), seed=9, alt=47)
    kule(t, 16, 35, (38, 32, 80), (38, 32, 80))
    # su
    for y in range(47, N):
        t.kutu(0, y, N, y + 1, kar((44, 58, 118), (16, 26, 70), min(1, math.floor((y - 47) / 3) / 5)))
    t.kutu(0, 47, N, 48, (124, 96, 150))
    # iskele
    on = [(y, x) for y in range(62, N) for x in range(N)]
    for y, x in on:
        u = (x - 40) / (1 + (y - 62) * .028)
        d = math.floor(u / 7.5)
        c = ((92, 66, 84), (82, 58, 78), (98, 72, 88))[d % 3]
        if u / 7.5 - d < .13:
            c = (48, 34, 58)
        t(x, y, c)
    t.kutu(0, 62, N, 63, (146, 112, 122))
    t.kutu(0, 63, N, 64, (112, 82, 98))
    # baba ve halat (sagda, onde)
    t.kutu(70, 56, 77, 69, (64, 44, 62))
    t.kutu(70, 56, 72, 69, (100, 72, 84))
    t.kutu(69, 55, 78, 57, (124, 94, 104))
    t.kutu(69, 60, 78, 62, (200, 174, 144))
    t.kutu(69, 62, 78, 63, (138, 112, 104))
    # fener diregi (solda)
    dk = (40, 28, 52)
    t.kutu(0, 23, 3, 70, dk)
    t.kutu(2, 24, 3, 70, (96, 68, 78))
    t.kutu(0, 24, 9, 26, dk)
    t.kutu(3, 26, 5, 28, dk)
    fener = isik_haritasi(6, 32, 24)
    yer = isik_haritasi(6, 66, 34, 2.2)
    kayik = isik_haritasi(58, 48, 9)
    r = random.Random(8)
    par = [(r.randrange(N), r.randrange(49, 62), r.randrange(2, 6), r.random()) for _ in range(30)]
    dolu = (1 - math.cos(TAU * e / 8)) / 2

    def ciz(i):
        s = i / n
        f = (i * 2 + 60) % 300
        a = t.kopya()
        goz_kirp(a, tit, s, 1)
        sq = (i // 5 * 5) / n
        su = lambda x, y, c: a(x, y, c) if 48 <= y < 62 and x > 2 and not 69 <= x < 78 or 48 <= y < 55 and x > 2 else None
        for x, y, b, z in par:
            q = (sq * 2 + z) % 1
            if q < .55:
                for k in range(b):
                    su(x + k + int(q * 5), y, (76, 92, 158) if q < .4 else (58, 72, 138))
        for y in range(49, 62):         # ayin ya da fenerin sudaki yolu
            w = .6 + (y - 48) * .2 + 1.2 * math.sin(TAU * (sq * 2 + y * .37))
            for x in range(int(71 - w), int(71 + w) + 1):
                if y % 2 and dolu > .1:
                    su(x, y, kar((104, 100, 170), (226, 220, 214), dolu))
        # kayik: gelen kisi. Clawd zipladiktan sonra fenerini iki kez yakar
        kx, ky = 62 + round(1.4 * math.sin(TAU * sq)), 53 + round(.6 * math.sin(TAU * sq * 2))
        yan = .62 < s < .68 or .72 < s < .8
        isik(a, kayik, (150, 84, 30), 1 if yan else .55)
        for y in range(ky, 62):         # fenerinin sudaki izi
            w = 2 if (y + int(sq * 30)) % 3 else 1
            if (y - ky) % 2:
                for x in range(kx - 4 - w, kx - 3 + w):
                    su(x, y, (255, 196, 104) if yan else (196, 124, 88))
        a.yazi(kx - 5, ky - 13, ['.....k.....', '.....kv....', '.....kvv...', '.....kvvv..', '.....kvvvv.', '.....kvvvv.', '.....kvvvvv', '.....k.....', '.....k.....',
                                 '.....k.....', 'kk...k...kk', 'kkkkkkkkkkk', '.hhhhhhhhh.', '..hhhhhhh..'],
               {'k': (38, 26, 58), 'v': (214, 204, 220), 'h': (88, 52, 70)})
        a.kutu(kx - 4, ky - 6, kx - 2, ky - 4, (255, 236, 160) if yan else (246, 170, 84))
        a(kx - 4, ky - 3, (38, 26, 58))
        g = .82 + .1 * math.sin(TAU * s * 3) + .08 * math.sin(TAU * s * 7)
        isik(a, fener, (128, 72, 16), g * .85, 5)
        isik(a, yer, (96, 52, 16), g)
        sal = round(.7 * math.sin(TAU * s * 2))
        a(7, 26, dk)
        a.yazi(4 + sal, 27, ['..kkk..', '.kkkkk.', '.yywyy.', '.ywwwy.', '.yywyy.', '.kkkkk.', '..kkk..'],
               {'k': dk, 'y': (255, 186, 78), 'w': (255, 242, 196)})
        c = clawd('notif', f)
        fy = max(y for x, y in c)
        xs = [x for x, y in c if y == fy]
        dar = max(0, -fy) // 4
        golge(a, LX + min(xs) - 2 + dar, LX + max(xs) + 3 - dar, g=.55 if fy > -8 else .35)
        bas(a, c, isik_=lambda x, y, sag, sol, ust: (30, 24, 4) if sol else None)
        # '!' kaynaktaki yerinde belirir (42), ziplama bitene kadar kalir
        if 42 <= f < 252:
            q = min(1, (f - 42) / 20)
            x = LX + round(31 + 9 * q * (2 - q))
            boy = 6 if f < 246 else 4
            x += (6 - boy) // 2
            a.kutu(x, G - 57, x + boy, G - 45, (255, 66, 10))
            a.kutu(x, G - 42, x + boy, G - 42 + boy, (255, 66, 10))
            a.kutu(x, G - 57, x + 2, G - 45, (255, 122, 58))
            a.kutu(x, G - 42, x + 2, G - 42 + boy, (255, 122, 58))
        return a
    return n, ms, ciz


ZZ = {4: ['zzzz', '..z.', '.z..', 'zzzz'], 5: ['zzzzz', '...z.', '..z..', '.z...', 'zzzzz'],
      7: ['zzzzzzz', 'zzzzzzz', '....zz.', '..zzz..', '.zz....', 'zzzzzzz', 'zzzzzzz']}


def hz_idle(e):
    """Karli gece: Clawd uyuyor, uzakta tek isikli kulube, bacasi tutuyor."""
    n, ms = 130, 100
    t = Tuval()
    gok(t, [(7, 10, 34), (11, 20, 60), (22, 42, 92), (48, 80, 130)], 56)
    tit = yildizlar(t, 38 + (26 if e in (0, 1, 7) else 0), 9, 36, (15, 14, 13))
    ay(t, 15, 14, 7, e, (38, 54, 98))
    dag(t, [(-4, 42, .7, .7), (22, 37, .75, .8), (47, 32, .9, .8), (76, 40, .8, .7)], (60, 88, 146), (38, 60, 114),
        (214, 228, 248), (128, 156, 206), 9, -1, 5)
    kule(t, 47, 31, (30, 46, 92), (30, 46, 92))
    dag(t, [(4, 52, .2, .2), (40, 55, .15, .1), (80, 48, .25, .2)], (28, 48, 92), (24, 42, 84), seed=2)
    for x, h in ((2, 17), (9, 12), (33, 8), (38, 10), (54, 11), (79, 20)):
        cam(t, x, 61, h, (16, 34, 70), kar_=(150, 176, 216))
    # kar ortusu
    for x in range(N):
        y = 60 - round(2.2 * math.exp(-((x - 68) / 13) ** 2) - .8 * math.sin(x / 9))
        t.kutu(x, y, x + 1, N, (168, 190, 226))
        t.kutu(x, y, x + 1, y + 1, (228, 238, 252))
        t.kutu(x, 74 + round(1.3 * math.sin(x / 11 + 1)), x + 1, N, (136, 160, 206))
    # kulube
    t.kutu(60, 47, 76, 59, (70, 46, 62))
    for y in (49, 52, 55):
        t.kutu(60, y, 76, y + 1, (54, 34, 54))
    for j in range(7):
        t.kutu(58 + j, 47 - j, 78 - j, 48 - j, (222, 234, 250) if j < 6 else (244, 248, 255))
    t.kutu(58, 47, 78, 48, (142, 166, 210))
    t.kutu(70, 38, 73, 45, (76, 52, 68))
    t.kutu(70, 37, 73, 38, (228, 238, 252))
    t.kutu(71, 52, 75, 59, (44, 28, 48))
    cam_isik = isik_haritasi(65, 58, 17, 1.5)
    r = random.Random(3)
    kar_t = [(r.randrange(N), r.randrange(N), r.choice((1, 1, 2)), r.random(), r.random()) for _ in range(58)]

    def ciz(i):
        s = i / n
        a = t.kopya()
        goz_kirp(a, tit, s, 2, (120, 140, 200))
        kayan(a, s, .3, .06, 44, 5, 26, 9)
        # pencere: gecenin bir aninda soner, sonra yine yanar
        yan = 0 if .66 < s < .8 else 1
        if yan:
            isik(a, cam_isik, (96, 52, 6), .85 + .1 * math.sin(TAU * s * 5))
        a.kutu(63, 50, 69, 56, (255, 200, 92) if yan else (34, 34, 66))
        a.kutu(64, 51, 68, 54, (255, 234, 158) if yan else (40, 42, 78))
        a.kutu(66, 50, 67, 56, (110, 62, 50) if yan else (26, 22, 46))
        # baca dumani
        for j in range(5):
            q = (s * 4 + j / 5) % 1
            x, y = 71 + 3 * math.sin(q * 3 + j) * q + 3 * q, 36 - 17 * q
            b = 1 + int(q * 2.6)
            a.kutu(round(x), round(y), round(x) + b, round(y) + b, kar((150, 166, 206), a.al(min(79, round(x)), round(y)), .25 + .65 * q))
        uz = [(round((x + 3 * math.sin(TAU * (s * 2 + z)) + 6 * s * 0) % N), int((y + s * N * (2 + v * 2)) % N), v) for x, y, v, z, _ in kar_t]
        for x, y, v in uz:
            if v == 1:
                a(x, y, (176, 194, 232))
        c = clawd('sleep', (i * 5) % 325)
        x0 = LX - 3
        golge(a, x0 - 7, x0 + 47, G, .3)
        bas(a, c, x0, isik_=lambda x, y, sag, sol, ust: (16, 20, 26) if ust else None)
        for x, b, h in ((-8, 5, 2), (1, 7, 1), (13, 4, 1), (22, 9, 1), (36, 5, 1), (42, 6, 2)):   # karin icine hafif gomulu
            a.kutu(x0 + x, G - 1, x0 + x + b, G, (206, 221, 245))
            if h > 1:
                a.kutu(x0 + x + 1, G - 2, x0 + x + b - 1, G - 1, (228, 238, 252))
        # Z'ler: biri buyuyup giderken oburu dogar
        for j in range(4):
            q = (s * 2 + j / 2) % 1 if j < 2 else 9
            if q < .92:
                b = 4 if q < .22 else 5 if q < .5 else 7
                x, y = x0 + 22 + 15 * q + 1.5 * math.sin(TAU * q * 1.5), G - 25 - 32 * q
                a.yazi(round(x) + 1, round(y) - b + 5, ZZ[b], {'z': (22, 34, 76)})     # karli dagin onunde de okunsun
                a.yazi(round(x), round(y) - b + 4, ZZ[b], {'z': (236, 242, 255) if q < .7 else (176, 192, 230)})
        for x, y, v in uz:
            if v == 2:
                a(x, y, (240, 246, 255))
        return a
    return n, ms, ciz


def hz_shipped(e):
    """Isaret atesleri: ruzgar atesleri kisar, sonra uzaktan yakina sirayla yanarlar; Clawd ziplar."""
    n, ms = 200, 40
    t = Tuval()
    gok(t, [(10, 9, 32), (24, 15, 56), (52, 24, 74), (96, 40, 78)], 58)
    tit = yildizlar(t, 54, 6, 34)
    dag(t, [(0, 46, .5, .6), (7, 38, 1.1, .7), (34, 47, .5, .45), (52, 46, .5, .5)], (72, 42, 88), (50, 30, 74), (128, 84, 120), (84, 56, 104), 3, 1, 3)
    t.kutu(0, 42, 2, 47, (34, 20, 54))
    kule(t, 7, 37, (34, 20, 54), (34, 20, 54))
    onceki = t.kopya()
    dag(t, [(62, 40, .95, 1.05)], (50, 26, 58), (38, 20, 52), (98, 44, 62), (70, 32, 60), 6, -1, 7)
    dag(t, [(-6, 54, .3, .22), (30, 60, .1, .1)], (30, 17, 46), (26, 15, 42), seed=5)
    # tas seki
    t.kutu(0, 62, N, N, (40, 26, 50))
    t.kutu(0, 62, N, 63, (112, 66, 82))
    for j, (y0, y1) in enumerate(((63, 67), (67, 73), (73, 82))):
        t.kutu(0, y1 - 1, N, y1, (28, 18, 40))
        for x in range(2 + j * 6 % 11, N, 17):
            t.kutu(x, y0, x + 1, y1, (28, 18, 40))
    buyuk = isik_haritasi(62, 26, 46, 1, 1.25)
    buyuk = [l if o == c else l * .5 for l, o, c in zip(buyuk, onceki.p, t.p)]      # dag gokten koyu kalsin
    yer = isik_haritasi(62, 64, 44, 2)
    k1, k2 = isik_haritasi(1, 39, 6), isik_haritasi(7, 29, 16)
    gur = [Gurultu(1, 4), Gurultu(2, 4), Gurultu(3, 4)]
    r = random.Random(4)
    kor = [(r.random(), r.uniform(-6, 6), r.uniform(-16, 14), r.uniform(20, 36), r.random()) for _ in range(34)]
    yum = lambda q: 0 if q <= 0 else 1 if q >= 1 else q * q * (3 - 2 * q)

    def seviye(s, yan, son):
        """yan anina kadar kor, sonra harlanir; .33'te ruzgar kisar."""
        if s < .33 + son:
            return 1
        if s < yan:
            return 1 - .88 * yum((s - .33 - son) / .06)
        return .12 + .88 * yum((s - yan) / .045)

    def ziplama(i):
        """Kaynak kare: 10 ziplama (24'er kare), arada durup ateslere bakar."""
        z = (i * 2 - 292) % 400
        if z < 240:
            return 78 + z % 24 + 24 * (z // 24 % 3)
        z -= 240
        if z < 18:
            return 222 + z
        if z < 60:
            return 0
        if z < 146:
            return 36 + min(30, z - 60)
        return min(78, 66 + (z - 146))

    def ciz(i):
        i = (i + 4) % n         # ilk kare: Clawd havada, uc atesin ucu de acikta
        s = i / n
        a = t.kopya()
        goz_kirp(a, tit, s, 1, (120, 104, 170))
        l1, l2, l3 = seviye(s, .52, 0), seviye(s, .59, .015), seviye(s, .665, .03)
        par = 1.12 if .7 < s < .8 else 1
        isik(a, k1, (110, 50, 26), l1)
        isik(a, k2, (120, 54, 26), l2)
        isik(a, buyuk, (150, 56, 20), l3 * .95, 5)
        isik(a, yer, (120, 56, 26), l3 * .9)
        sq = (i // 2 * 2) / n
        alev(a, 1, 41, 4 * l1, 1.2, sq, gur[0], 4)      # uzaktaki; Clawd'in ustunde hicbir ates durmaz
        alev(a, 7, 33, 11 * l2, 2.6, sq, gur[1], 4)
        for d, x0, dx, h, z in kor:     # tutustugu an kivilcim fiskiyesi
            q = (s - .675 - d * .03) / .11
            if 0 < q < 1:
                x, y = 62 + x0 * .4 + dx * 1.7 * q, 28 - h * 1.5 * q + 26 * q * q
                a(round(x), round(y), ((255, 246, 200), (255, 196, 84), (236, 104, 44))[min(2, int(q * 3))])
        for d, x0, dx, h, z in kor:     # korlar goge ucar
            q = (s * 4 + d) % 1
            if q < .9 and l3 > .5:
                x, y = 62 + x0 * (1 - q) + dx * q + 2 * math.sin(TAU * (q * 2 + z)), 30 - h * q
                a(round(x), round(y), ((255, 232, 150), (255, 170, 62), (222, 84, 44))[min(2, int(q * 3.2))])
        tas = kar((58, 38, 62), (150, 78, 62), l3)
        a.kutu(57, 38, 68, 43, kar((44, 28, 52), (96, 48, 54), l3))
        a.kutu(55, 36, 70, 38, tas)
        for x in (55, 59, 65, 69):
            a.kutu(x, 33, x + 1, 36, tas)
        alev(a, 62, 36, 26 * l3 * par, 7, sq, gur[2], 6)
        c = clawd('notif', ziplama(i))
        fy = max(y for x, y in c)
        xs = [x for x, y in c if y == fy]
        dar = max(0, -fy) // 4
        golge(a, LX + min(xs) - 2 + dar, LX + max(xs) + 3 - dar, g=.6 if fy > -8 else .4)
        k = int(l3 * 6) * 6
        bas(a, c, isik_=lambda x, y, sag, sol, ust: (k, k, k // 3) if sag else None)
        return a
    return n, ms, ciz


SAHNE = {'working': hz_working, 'thinking': hz_thinking, 'notification': hz_notification, 'idle': hz_idle, 'shipped': hz_shipped}
AYSIZ = {'shipped'}         # ay gorunmez: 8 dosya ayni


def uret(is_):
    d, e, yer = is_
    n, ms, ciz = SAHNE[d](e)
    yol = os.path.join(yer, f'sahne-{d}-{e}.gif')
    renk, adim = gif_yaz(yol, [ciz(i).p for i in range(n)], ms)
    if d in AYSIZ:
        with open(yol, 'rb') as fh:
            veri = fh.read()
        for k in range(8):
            with open(os.path.join(yer, f'sahne-{d}-{k}.gif'), 'wb') as fh:
                fh.write(veri)
    return f'{os.path.basename(yol)} {os.path.getsize(yol) // 1024} KB, {n} kare, {renk} renk (adim {adim})'


def olcum():
    for d, k, f in (('working', 'building', 0), ('thinking', 'typing', 0), ('notification', 'notif', 0), ('shipped', 'notif', 0), ('idle', 'sleep', 0)):
        c = clawd(k, f)
        en = {}
        for (x, y), ch in c.items():
            if ch in 'Skh':
                en.setdefault(y, set()).add(x)
        if k == 'sleep':
            ust = max(len(v) for y, v in en.items() if y < -8)
        else:                   # govde: kollarin ustundeki satir
            ust = len(en[max(-26, min(en) + 1)])
        print(f'{d}: govde {ust} sanat pikseli = {ust * P} px; alan {sum(ch in "Sk" for ch in c.values())} hucre; en alt satir {max(y for _, y in c) + G}')


def main():
    arg = sys.argv[1:]
    if '--olc' in arg:
        return olcum()
    durum = [a for a in arg if a in SAHNE] or list(SAHNE)
    evre = [int(a) for a in arg if a.isdigit()] or range(8)
    os.makedirs(OUT, exist_ok=True)
    isler = [(d, e, OUT) for d in durum for e in (evre if d not in AYSIZ else [0])]
    with ProcessPoolExecutor(min(14, len(isler))) as h:
        for satir in h.map(uret, isler):
            print(satir)


if __name__ == '__main__':
    main()
