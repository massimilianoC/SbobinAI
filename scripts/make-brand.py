"""Draw Sbobina, the cassette-tape snake: every brand SVG comes from here.

    python scripts/make-brand.py            write docs/brand and the desktop assets
Style rules: docs/brand/README.md
"""

import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "brand"
ASSETS = ROOT / "src" / "audio_transcript" / "desktop" / "assets"
MOTION = """<style>.eye{animation:blink 5s infinite}.tongue{animation:lick 3.4s infinite}@keyframes blink{0%,95%,100%{transform:scaleY(1)}97%{transform:scaleY(.08)}}@keyframes lick{0%,78%,100%{transform:scaleX(1)}86%{transform:scaleX(.88)}}@media(prefers-reduced-motion:reduce){.eye,.tongue{animation:none}}</style>"""
FACE, BACK, EDGE = "#4a2a1c", "#a5673f", "#24130c"
CREAM, GREEN, DARK, ORANGE, RED = "#fff4dc", "#246c55", "#17372e", "#f08a24", "#e23d3d"
SUN = "#f6b83c"


def bez(p, t):
    a, b, c, d = p
    u = 1 - t
    return tuple(
        u**3 * a[i] + 3 * u * u * t * b[i] + 3 * u * t * t * c[i] + t**3 * d[i] for i in (0, 1)
    )


def sample(curves, n=60):
    pts = [bez(c, i / n) for c in curves for i in range(n)] + [curves[-1][3]]
    return pts


def ribbon(pts, w, folds):
    """Flat tape of constant width; each fold is a diagonal edge where the other face appears."""
    L = [0]
    for a, b in zip(pts, pts[1:], strict=False):
        L.append(L[-1] + math.dist(a, b))
    T = L[-1]
    left = []
    right = []
    gloss = []
    for i, (x, y) in enumerate(pts):
        a = pts[max(0, i - 1)]
        b = pts[min(len(pts) - 1, i + 1)]
        d = math.dist(a, b) or 1
        nx, ny = -(b[1] - a[1]) / d, (b[0] - a[0]) / d
        left.append((x + nx * w / 2, y + ny * w / 2))
        right.append((x - nx * w / 2, y - ny * w / 2))
        gloss.append((x + nx * w * 0.24, y + ny * w * 0.24))

    def at(s):
        return min(range(len(L)), key=lambda k: abs(L[k] - s))

    def f(q):
        return " ".join(f"{x:.1f},{y:.1f}" for x, y in q)

    cuts = (
        [(0, 0)]
        + [(at(c * T - w * 0.62 * k), at(c * T + w * 0.62 * k)) for c, k in folds]
        + [(len(pts) - 1,) * 2]
    )
    out = []
    for n, ((l0, r0), (l1, r1)) in enumerate(zip(cuts, cuts[1:], strict=False)):
        front = n % 2 == 0
        out.append(
            f'<polygon points="{f(left[l0 : l1 + 1] + right[r0 : r1 + 1][::-1])}" fill="{FACE if front else BACK}" stroke="{EDGE}" stroke-width="3" stroke-linejoin="round"/>'
        )
        g = gloss[max(l0, r0) + 3 : min(l1, r1) - 2]
        if len(g) > 4:
            out.append(
                f'<polyline points="{f(g)}" fill="none" stroke="{"#b98463" if front else "#d79a6c"}" stroke-width="{w * 0.09:.1f}" stroke-linecap="round" opacity=".85"/>'
            )
    return "\n".join(out)


def hub(x, y, r, cls="", teeth=6):
    t = "".join(
        f'<rect x="{-r * 0.11:.1f}" y="{-r * 0.64:.1f}" width="{r * 0.22:.1f}" height="{r * 0.27:.1f}" rx="{r * 0.05:.1f}" fill="{CREAM}" transform="rotate({360 / teeth * i})"/>'
        for i in range(teeth)
    )
    return f'<g transform="translate({x} {y})"><g class="{cls}"><circle r="{r}" fill="{CREAM}" stroke="{EDGE}" stroke-width="3"/><circle r="{r * 0.62:.1f}" fill="{DARK}"/>{t}</g></g>'


def eye(x, y, r, look=(0.18, 0.08)):
    ticks = "".join(
        f'<rect x="-1.4" y="{-r * 0.93:.1f}" width="2.8" height="{r * 0.24:.1f}" rx="1" fill="{ORANGE}" transform="rotate({60 * i})"/>'
        for i in range(6)
    )
    px, py = look[0] * r, look[1] * r
    return (
        f'<g transform="translate({x} {y})"><g class="eye"><circle r="{r}" fill="{CREAM}" stroke="{EDGE}" stroke-width="3"/>{ticks}'
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r * 0.52:.1f}" fill="#160c08"/><circle cx="{px + r * 0.17:.1f}" cy="{py - r * 0.2:.1f}" r="{r * 0.17:.1f}" fill="#fff"/></g></g>'
    )


def head(x, y, s=1, rot=0, flip=False):
    return f'''<g transform="translate({x} {y}) rotate({rot}) scale({-s if flip else s} {s})"><g class="head">
<g class="tongue"><path d="M82 9 C98 12 104 10 112 4 M103 10 C108 13 112 16 118 16" fill="none" stroke="{RED}" stroke-width="5.5" stroke-linecap="round"/></g>
<path d="M-14 -19 C6 -46 66 -44 86 -13 C97 5 84 27 58 30 C30 33 8 28 -14 19 Z" fill="{FACE}"/><path d="M-14 -19 C6 -46 66 -44 86 -13 C97 5 84 27 58 30 C30 33 8 28 -14 19" fill="none" stroke="{EDGE}" stroke-width="3.5"/>
<path d="M-8 13 C14 22 34 25 58 23 C72 21 82 14 87 5 C88 20 76 28 58 30 C30 33 8 28 -10 19 Z" fill="{BACK}"/>
<path d="M44 14 C60 18 76 13 86 2" fill="none" stroke="{EDGE}" stroke-width="3.5" stroke-linecap="round"/>
<circle cx="79" cy="-7" r="2.3" fill="{EDGE}"/>
{eye(28, -27, 20)}{eye(61, -24, 17)}</g></g>'''


def cassette(x, y, w=340, h=222):
    c = f'<g transform="translate({x} {y})">'
    c += f'<rect width="{w}" height="{h}" rx="16" fill="{GREEN}" stroke="{DARK}" stroke-width="5"/><rect x="10" y="10" width="{w - 20}" height="{h - 20}" rx="10" fill="none" stroke="#3f8f74" stroke-width="2"/>'
    for a, b in ((16, 16), (w - 16, 16), (16, h - 16), (w - 16, h - 16)):
        c += f'<circle cx="{a}" cy="{b}" r="5" fill="{DARK}"/>'
    c += f'<rect x="30" y="24" width="{w - 60}" height="50" rx="6" fill="{CREAM}"/><rect x="30" y="60" width="{w - 60}" height="14" fill="{ORANGE}"/>'
    c += f'<text x="46" y="52" font-family="Marker Felt, Comic Sans MS, cursive" font-size="25" fill="{EDGE}">Sbobina</text><text x="{w - 44}" y="50" text-anchor="end" font-family="Arial, sans-serif" font-weight="700" font-size="17" fill="{GREEN}">MC-60</text>'
    c += f'<clipPath id="win"><rect x="44" y="88" width="{w - 88}" height="104" rx="22"/></clipPath><rect x="44" y="88" width="{w - 88}" height="104" rx="22" fill="#cfe3d6"/><g clip-path="url(#win)">'
    for cx, r in ((108, 62), (w - 108, 44)):
        c += (
            f'<circle cx="{cx}" cy="140" r="{r}" fill="{FACE}" stroke="{EDGE}" stroke-width="2"/>'
            + "".join(
                f'<circle cx="{cx}" cy="140" r="{q}" fill="none" stroke="#7a4a30" stroke-width="1.5" opacity=".7"/>'
                for q in range(34, r, 8)
            )
        )
    c += f'<path d="M60 84 L104 84 L64 196 L20 196 Z" fill="#fff" opacity=".16"/></g><rect x="44" y="88" width="{w - 88}" height="104" rx="22" fill="none" stroke="{DARK}" stroke-width="4"/>'
    c += hub(108, 140, 27, "reel") + hub(w - 108, 140, 27, "reel")
    c += f'<path d="M{w * 0.24} {h} L{w * 0.29} {h - 17} L{w * 0.71} {h - 17} L{w * 0.76} {h}" fill="{DARK}"/></g>'
    return c


def svg(name, vb, body, title, copy=None, motion=False):
    t = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="{title}"><title>{title}</title>\n{MOTION if motion else ""}{body}\n</svg>\n'
    (OUT / name).write_text(t, encoding="utf-8", newline="\n")
    if copy:
        (ASSETS / copy).write_text(t, encoding="utf-8", newline="\n")


# mascot: the tape leaves the cassette and becomes the snake
c1 = [
    ((372, 462), (470, 500), (625, 490), (612, 385)),
    ((612, 385), (600, 290), (455, 320), (450, 215)),
    ((450, 215), (446, 150), (480, 118), (520, 118)),
]
body = ribbon(sample(c1), 38, [(0.31, 1), (0.60, -1)])
svg(
    "sbobina.svg",
    "30 40 640 465",
    f"{body}\n{cassette(50, 262)}\n{head(516, 118, 1.12)}",
    "Sbobina, the cassette-tape snake",
    copy="sbobina.svg",
    motion=True,
)


# icon: the coil is a reel
def coil(turns, r0, r1, w, cx=256, cy=318, end=188, hx=214, hy=108):
    pts = []
    for i in range(300):
        t = i / 299
        a = math.radians(end - turns * 360 * (1 - t))
        r = r0 + (r1 - r0) * t
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    (ex, ey), (px, py) = pts[-1], pts[-4]
    d = math.dist((ex, ey), (px, py))
    ux, uy = (ex - px) / d, (ey - py) / d
    neck = [((ex, ey), (ex + ux * 95, ey + uy * 95), (hx - 85, hy), (hx, hy))]
    return ribbon(pts + sample(neck, 40)[1:], w, [])


def icon(bg, size="large"):
    b = f'<rect width="512" height="512" rx="112" fill="{bg}"/>' if bg else ""
    if size == "tiny":  # 16 px: only the face, large enough to keep the eyes
        return b + head(98, 318, 3.55)
    if size == "small":
        return (
            b
            + coil(1.3, 96, 150, 62, cy=316, hx=205, hy=112)
            + hub(256, 316, 46, "reel")
            + head(212, 112, 2.1)
        )
    return b + coil(2.45, 72, 160, 34) + hub(256, 318, 50, "reel") + head(222, 108, 1.75)


svg("icon.svg", "0 0 512 512", icon(SUN), "SbobinAI", copy="sbobina-icon.svg")
svg("icon-small.svg", "0 0 512 512", icon(SUN, "small"), "SbobinAI")
svg("icon-tiny.svg", "0 0 512 512", icon(SUN, "tiny"), "SbobinAI")
svg("sbobina-coil.svg", "50 20 400 480", icon(""), "Sbobina", copy="sbobina-coil.svg", motion=True)
