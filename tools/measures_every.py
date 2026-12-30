#!/usr/bin/env python3
"""A régua em todas as telas e janelas de um módulo, no computador, a 390 e a 320 px: anda como o tools/options_off.py (tudo ligado, um toque em cada coisa) e mede cada parada.

    python tools/build.py && python site/demo/build.py <pasta>    a demonstração
    python tools/measures_every.py <pasta> [módulo …]              cada medida fora do papel, onde apareceu primeiro, quantas vezes e em que larguras

De 1 a 3 minutos por módulo, dois por vez. Acha a letra fora da escala, o ícone com medida quebrada, os cantos de um botão, o nome cortado com «…» e os botões diferentes na mesma fileira.
O tools/measures.py mede mais coisas, mas só nas Configurações e no Sobre. Pede o playwright."""
import concurrent.futures
import json
import subprocess
import sys

from options_off_walk import ROOT, Source, Walk, house, turn_all_on
from style import SCALE

WIDTHS = (1280, 390, 320)
APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
SCRIPT = (ROOT / "tools" / "measures_every.js").read_text(encoding="utf-8")


class Ruler(Walk):
    """A volta de sempre; em cada parada, as medidas nas três larguras."""

    def __init__(self, page, source):
        super().__init__(page, source)
        self.found = {}

    def keep(self, way, where=""):
        super().keep(way, where)
        if self.page.evaluate("() => !!document.fullscreenElement"):
            return  # a Tela cheia, que tem as medidas dela, não muda de tamanho
        size, place = self.page.viewport_size, " › ".join(way) + where
        for width in (320,) if where else WIDTHS:
            self.page.set_viewport_size({"width": width, "height": 844})
            self.page.wait_for_timeout(130)
            for rule, value, text, more in self.page.evaluate(SCRIPT, sorted(map(float, SCALE))):
                self.found.setdefault(f"{rule}: {value} · «{text}» · {more}", []).append((place, width))
        self.page.set_viewport_size(size)
        self.page.wait_for_timeout(120)


def measure(folder, app):
    with house(folder, app) as page:
        walk = Ruler(page, Source(app))
        turn_all_on(walk)
        walk.around()
    return [f"{what} · {seen[0][0]} ({len(seen)}×, {', '.join(map(str, sorted({w for _, w in seen})))})" for what, seen in walk.found.items()]


def main(args):
    if args[:1] == ["--one"]:
        print(json.dumps(measure(*args[1:3]), ensure_ascii=False))
        return 0
    folder, *apps = args

    def one(app):
        r = subprocess.run([sys.executable, __file__, "--one", folder, app], capture_output=True, text=True, encoding="utf-8", check=False)
        return app, json.loads(r.stdout.strip().split("\n")[-1]) if r.returncode == 0 else ["a volta parou: " + r.stderr.strip()[-300:]]
    wrong = 0
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for app, lines in pool.map(one, apps or APPS):
            wrong += len(lines)
            print(f"\n{app}: {len(lines)}", *lines, sep="\n  ", flush=True)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
