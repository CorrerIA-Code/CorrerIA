#!/usr/bin/env python3
"""Desenha o ícone (icon.png) e o logo (logo.png) do MCP Brasil a partir de SVG, com o Chromium: a peça inclinada dos módulos, com uma lupa sobre uma folha.

Uso: python3 tools/make_logo.py [pasta de saída]

Sem bandeira, sem verde e amarelo e sem brasão: ele não é do governo, e o mcp-brasil pede que nada pareça oficial (ACCEPTABLE_USE.md, 2.6)."""
import base64
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT.parents[1] / "shared" / "fonts" / "barlow-condensed-700.woff2"
TILE, PAPER, INK, NAME, ACCENT = "#8fa3b8", "#f7f4ee", "#1d2125", "#5f7489", "#8fa3b8"


def tile(size):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 128 128">
  <g transform="rotate(-8 64 64)">
    <rect x="16" y="16" width="96" height="96" rx="26" fill="{TILE}"/>
    <rect x="36" y="31" width="43" height="58" rx="7" fill="{PAPER}"/>
    <path d="M46 45h23M46 56h16" stroke="{INK}" stroke-opacity=".55" stroke-width="5" stroke-linecap="round"/>
    <circle cx="73" cy="71" r="15" fill="{PAPER}" stroke="{INK}" stroke-width="7"/>
    <path d="M85 83l11 11" stroke="{INK}" stroke-width="9" stroke-linecap="round"/>
  </g>
</svg>"""


PAGE = """<!doctype html><meta charset="utf-8"><style>
@font-face {{ font-family: BC; src: url("data:font/woff2;base64,{font}") format("woff2"); font-weight: 700; }}
html, body {{ margin: 0; background: transparent; }}
#icon {{ width: 128px; height: 128px; }}
#icon svg, #logo svg {{ display: block; }}
#logo {{ display: flex; align-items: center; justify-content: center; gap: 14px; width: 679px; height: 250px; }}
.name {{ font: 700 104px/1 BC; letter-spacing: -1px; white-space: nowrap; color: {accent}; }}
.name b {{ color: {name}; }}
</style><div id="icon">{icon}</div><div id="logo">{logo}<span class="name"><b>MCP</b> Brasil</span></div>"""


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT
    font = base64.b64encode(FONT.read_bytes()).decode()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 800, "height": 500})
        page.set_content(PAGE.format(font=font, name=NAME, accent=ACCENT, icon=tile(128), logo=tile(236)))
        page.evaluate("document.fonts.ready")
        for name in ("icon", "logo"):
            page.locator(f"#{name}").screenshot(path=out / f"{name}.png", omit_background=True)
        browser.close()


if __name__ == "__main__":
    main()
