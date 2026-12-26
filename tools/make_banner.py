"""Draws the README banners from recorded order flow: python tools/make_banner.py OUT.svg TITLE SUBTITLE"""
import math
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "state" / "orderflow.db"
W, H, X0, N = 1200, 320, 560, 80
COINS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT", "BNBUSDT")
END = 1797883920000      # last minutes of the 21 Dec 2026 recording


def mix(v):
    e = (57, 135, 229) if v > 0 else (230, 103, 103)
    k = math.sqrt(min(abs(v), 1))
    return "#" + "".join(f"{round(56 + (c - 56) * k):02x}" for c in e)


def main(out, title, sub):
    db = sqlite3.connect(DB)
    rows = {c: db.execute("SELECT close, delta_usd / (buy_usd + sell_usd) FROM bars WHERE symbol = ? AND minute <= ? "
                          "ORDER BY minute DESC LIMIT ?", (c, END, N)).fetchall()[::-1] for c in COINS}
    step = (W - X0 - 40) / N
    px = [r[0] for r in rows["BTCUSDT"]]
    lo, hi = min(px), max(px)
    line = " ".join(f"{X0 + (i + .5) * step:.1f},{150 - (p - lo) / (hi - lo) * 100:.1f}" for i, p in enumerate(px))
    cells = "".join(f'<rect x="{X0 + i * step:.1f}" y="{182 + j * 17}" width="{step - 1.5:.1f}" height="14" rx="1.5" fill="{mix(r[1])}"/>'
                    for j, c in enumerate(COINS) for i, r in enumerate(rows[c]))
    subs = "".join(f'<text x="48" y="{238 + i * 27}" font-size="19" fill="#a3a29d">{s}</text>' for i, s in enumerate(sub.split("|")))
    Path(out).write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="{title}">
<style>
text{{font-family:"Segoe UI",system-ui,-apple-system,Helvetica,Arial,sans-serif}}
.eye{{animation:b 5s infinite;transform-box:fill-box;transform-origin:center}}
@keyframes b{{0%,94%,100%{{transform:scaleY(1)}}97%{{transform:scaleY(.08)}}}}
.line{{stroke-dasharray:1;animation:d 4s ease-out both}}
@keyframes d{{from{{stroke-dashoffset:1}}to{{stroke-dashoffset:0}}}}
@media (prefers-reduced-motion:reduce){{.eye,.line{{animation:none}}}}
</style>
<rect width="{W}" height="{H}" rx="14" fill="#101112"/>
{cells}
<polyline class="line" pathLength="1" points="{line}" fill="none" stroke="#f2f2f0" stroke-width="2.5" stroke-linejoin="round"/>
<circle cx="92" cy="92" r="44" fill="#3987e5"/>
<g fill="#fff"><ellipse class="eye" cx="78" cy="85" rx="6.5" ry="8.5"/><ellipse class="eye" cx="106" cy="85" rx="6.5" ry="8.5"/></g>
<path d="M75 108Q92 122 109 108" stroke="#fff" stroke-width="5" fill="none" stroke-linecap="round"/>
<text x="48" y="198" font-size="46" font-weight="700" fill="#f2f2f0">{title}</text>
{subs}
</svg>
''', encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:4])
