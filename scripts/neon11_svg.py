"""Neon 11. Gerçek takvim sabit kalır, iki ışık aynı zaman çizelgesini paylaşır."""
from datetime import date, timedelta

WIDTH, HEIGHT, SECONDS = 880, 160, 10
MID = SECONDS / 2
ARRIVE, CORNER, FINISH = 2.32, 3.62, 4.26
STEMS = (408, 472)
BASE = 124
PALETTE = ("#171d25", "#0e4429", "#006d32", "#26a641", "#39d353")
LIGHT = ("#f1f3f5", "#92e6a2", "#40c463", "#30a14e", "#216e39")
LINEAR = (0, 0, 1, 1)
EASE = (.4, 0, .6, 1)


def n(value):
    return f"{value:.6f}".rstrip("0").rstrip(".")


def timing(keys, curves):
    times = ";".join(n(t / SECONDS) for t, _ in keys)
    splines = ";".join(" ".join(n(k) for k in curve) for curve in curves)
    return (f'dur="{SECONDS}s" repeatCount="indefinite" calcMode="spline" '
            f'keyTimes="{times}" keySplines="{splines}"')


def animation(name, keys, curves=None, *, path=None):
    values = ";".join(n(v) for _, v in keys)
    clock = timing(keys, curves if curves is not None else [EASE] * (len(keys)-1))
    if path is not None:
        return f'<animateMotion path="{path}" {clock} keyPoints="{values}"/>'
    return f'<animate attributeName="{name}" {clock} values="{values}"/>'


def mirrored(keys, curves):
    """Gidişin konumlarını ve Bézier hız eğrilerini ters sırayla geri oynat."""
    assert keys[0][0] == 0 and keys[-1][0] < MID
    back = [(SECONDS-t, value) for t, value in reversed(keys)]
    reverse = [(1-c, 1-d, 1-a, 1-b) for a, b, c, d in reversed(curves)]
    return keys + back, curves + [LINEAR] + reverse


def calendar(days):
    """Yalnızca takvimdeki günler çizilir. Pazar ilk satırdır."""
    start, end = min(days), max(days)
    sunday = start - timedelta(days=(start.weekday()+1) % 7)
    last = (end-sunday).days // 7
    step = min(16, 832 / max(last, 1))
    cells, spans = [], {}
    for day in sorted(days):
        column, row = divmod((day-sunday).days, 7)
        x, y = WIDTH/2 + (column-last/2)*step, 32+row*16
        if row not in spans:
            spans[row] = [(x, y), (x, y)]
        else:
            spans[row][1] = (x, y)
        cells.append(f'<rect x="{n(x-6)}" y="{y-6}" width="12" height="12" '
                     f'rx="2.5" fill="{PALETTE[days[day]]}"/>')
    # En dış iki sütunda ortak bir gün varsa merkeze en yakın olanı seç.
    # İki uç hafta da kısaysa gerekirse bir sütun içeri gir.
    row = min(spans, key=lambda r: (spans[r][0][0] - spans[r][1][0], abs(r-3)))
    return "\n".join(cells), tuple(spans[row])


def approach(origin, stem):
    """İki yandan merkeze yaklaş, tabanda yukarı doğru yumuşakça kıvrıl."""
    x, y = origin
    side = 1 if stem < WIDTH/2 else -1
    return (f"M{n(x)} {y} C{n(x+side*150)} {y} {stem-side*150} 85 {stem-side*78} 111 "
            f"C{stem-side*40} 127 {stem} 144 {stem} {BASE}")


def one(x, y=BASE):
    """Uç ve çizgi, yuvarlatılmış köşede bile aynı uzunlukları kullanır."""
    points = [f"M{x} {y} v-88.8"]
    # Küçük Bézier kıvrımını tek seferde örnekle. Tarayıcıların çizgi ve
    # hareket için farklı eğri uzunlukları hesaplamasını böyle önleriz.
    for i in range(1, 13):
        t = i / 12
        dx = -3.2 * t*t
        dy = -88.8 - 8.2*t*(1-t) - 1.6*t*t
        points.append(f"L{n(x+dx)} {n(y+dy)}")
    points.append(f"L{x-30} {y-68}")
    return " ".join(points)


def travel(delay=0):
    # Girişin son kısmında ışık yavaşlayıp rakamın başlangıcına döner.
    return mirrored([(0, 0), (.08+delay, 0), (ARRIVE+delay, 1)],
                    [LINEAR, (.37, 0, .57, .865)])


def draw():
    return mirrored([(0, 0), (ARRIVE, 0), (CORNER, .705), (FINISH, 1)],
                    [LINEAR, (.27, .215, .63, .938), (.33, .07, .65, 1)])


def light(path, name):
    # Dış hareket yolculuğu, iç hareket yalnızca rakamı kontrol eder.
    outer = animation(None, *travel(), path=path)
    inner = animation(None, *draw(), path=one(0, 0))
    return (f'<g id="{name}">{outer}<g>{inner}'
            '<use xlink:href="#point"/></g></g>')


def reflections(paths):
    """Kısa süreli renk yansıması sadece mevcut karelerin içinde görünür."""
    output = []
    for delay, strength in ((.055, .32), (.12, .15)):
        keys, curves = mirrored([(0, 0), (.17, 0), (.8, strength), (1.65, strength),
                                 (2.33, 0)], [EASE]*4)
        fade = animation("opacity", keys, curves)
        moving = "".join(f'<g>{animation(None, *travel(delay), path=path)}'
                         '<circle r="17" fill="url(#glint)"/></g>' for path in paths)
        output.append(f'<g opacity="0">{fade}{moving}</g>')
    return "\n".join(output)


def neon(shape):
    # Önceki tüp 7.5 birimdi. Üç keskin katmanın tümü %40 inceltildi.
    layers = (("halo", 8.4, .29, "wide"), ("edge", 6, .55, "soft"),
              ("tube", 4.5, 1, ""), ("band", 3.12, 1, ""), ("core", 1.62, 1, ""))
    uses = []
    for color, width, alpha, blur in layers:
        effect = f' filter="url(#{blur})"' if blur else ""
        uses.append(f'<use xlink:href="#{shape}" class="{color}" stroke-width="{width}"'
                    f' opacity="{alpha}"{effect}/>')
    return "\n".join(uses)


def style():
    dark = ("#0d1117", "#00f96e", "#00ff71", "#04ff77", "#60ff9c", "#f2fff7",
            "#26ff8a", "#f7fffb", "#60ffa1")
    light = ("#ffffff", "#00b857", "#13df6e", "#008948", "#00c967", "#8dffaf",
             "#00994f", "#afffbc", "#26f47e")
    names = ("bg","halo","edge","tube","band","core","rim","nib","wave")

    def variables(theme, palette):
        colors = list(zip(names, theme)) + [(f"d{i}", c) for i,c in enumerate(palette)]
        return ";".join(f"--{name}:{col}" for name,col in colors)

    night, day = variables(dark, PALETTE), variables(light, LIGHT)
    tiles = "\n".join(f'rect[fill="{c}"]{{fill:var(--d{i})}}' for i,c in enumerate(PALETTE))
    return f"""<style>
#art{{{night}}}
@media (prefers-color-scheme:light){{#art{{{day}}}}}
#gh-dark-mode-only:target~#art,#still-dark:target~#art{{{night}}}
#gh-light-mode-only:target~#art,#still-light:target~#art{{{day}}}
{tiles}
.bg{{fill:var(--bg)}}.halo{{stroke:var(--halo)}}.edge{{stroke:var(--edge)}}
.tube{{stroke:var(--tube)}}.band{{stroke:var(--band)}}.core{{stroke:var(--core)}}
.rim{{fill:var(--rim)}}.nib{{fill:var(--nib)}}.shine{{stop-color:var(--wave)}}
.static:target~#art .live{{display:none!important}}
.static:target~#art .still{{display:inline!important}}
@media (prefers-reduced-motion:reduce){{
  .live{{display:none!important}}
  .still{{display:inline!important}}
}}
</style>"""


def render(days: dict[date, int]) -> str:
    cells, origins = calendar(days)
    paths = [approach(start, x) for start, x in zip(origins, STEMS)]
    positions, curves = draw()
    dash = animation("stroke-dashoffset", [(t, 100*(1-p)) for t,p in positions], curves)
    ink = "".join(f'<path d="{one(x)}" pathLength="100"/>' for x in STEMS)
    both = " ".join(one(x) for x in STEMS)
    # Tek bir grup iki çizginin aynı anda geri çekilip sönmesini sağlar.
    fade = animation("opacity", [(0, 0), (ARRIVE, 0), (ARRIVE+.065, 1),
                                 (SECONDS-FINISH, 1), (SECONDS-ARRIVE, 0), (SECONDS, 0)])
    brightness = animation("opacity", *mirrored(
        [(0, 0), (.36, 1), (FINISH, 1), (4.66, .12)], [EASE, LINEAR, EASE]))
    pulse = animation("opacity", [(0, 0), (FINISH, 0), (4.72, .88), (5.26, .88),
                                  (SECONDS-FINISH, 0), (SECONDS, 0)])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
 width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img"
 aria-label="EllewenSama · GitHub katkı takviminde iki ışığın çizdiği yeşil 11">
<!-- {min(days)} / {max(days)} -->
{style()}
<g id="gh-dark-mode-only"/><g id="gh-light-mode-only"/>
<g id="still-dark" class="static"/><g id="still-light" class="static"/><g id="still" class="static"/>
<g id="art">
<defs>
<filter id="wide" filterUnits="userSpaceOnUse" x="338" y="0" width="180" height="160" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="7"/></filter>
<filter id="soft" filterUnits="userSpaceOnUse" x="358" y="14" width="134" height="132" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="2.6"/></filter>
<radialGradient id="aura">
<stop stop-color="#baffdb"/><stop offset=".15" stop-color="#24ff79" stop-opacity=".9"/>
<stop offset=".38" stop-color="#00f873" stop-opacity=".41"/>
<stop offset="1" stop-color="#00e463" stop-opacity="0"/>
</radialGradient>
<radialGradient id="glint">
<stop stop-color="#14ef75"/><stop offset="1" stop-color="#00da68" stop-opacity="0"/>
</radialGradient>
<linearGradient id="wave" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="-44" y2="44">
<stop class="shine" stop-opacity="0"/><stop offset=".5" class="shine"/>
<stop offset="1" class="shine" stop-opacity="0"/>
<animateTransform attributeName="gradientTransform" type="translate" dur="{SECONDS}s" repeatCount="indefinite"
 keyTimes="0;{n(FINISH/SECONDS)};{n(1-FINISH/SECONDS)};1" values="0 170;0 170;0 -10;0 -10" calcMode="spline"
 keySplines="0 0 1 1;.27 .05 .73 .95;0 0 1 1"/>
</linearGradient>
<g id="point">
<circle r="18" fill="url(#aura)"/><circle r="3.78" class="rim"/><circle r="2.52" class="nib"/>
</g>
<g id="grid">
{cells}
</g>
<mask id="tiles" mask-type="alpha"><use xlink:href="#grid"/></mask>
<g id="ink" stroke-dasharray="100 102" stroke-dashoffset="100">{dash}{ink}</g>
<path id="complete" d="{both}"/>
</defs>
<rect class="bg" width="{WIDTH}" height="{HEIGHT}" rx="9" fill="#0d1117"/>
<use xlink:href="#grid"/>
<g fill="none" stroke-linecap="round" stroke-linejoin="round">
<g class="live" display="none">
<set attributeName="display" to="inline" begin="0s" dur="indefinite"/>
<g mask="url(#tiles)">{reflections(paths)}</g>
<g id="digits" opacity="0">{fade}
<g id="pulse" opacity="0">{pulse}
<use xlink:href="#complete" stroke="url(#wave)" stroke-width="10.4" filter="url(#soft)"/>
</g>
{neon("ink")}
</g>
<g id="lights" opacity="0">{brightness}
{light(paths[0], "left")}
{light(paths[1], "right")}
</g>
</g>
<g class="still">
<set attributeName="display" to="none" begin="0s" dur="indefinite"/>
{neon("complete")}
</g>
</g>
</g>
</svg>
"""
