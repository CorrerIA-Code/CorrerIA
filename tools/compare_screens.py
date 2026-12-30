#!/usr/bin/env python3
"""Compara as telas dos oito módulos antes e depois de uma mudança que não devia aparecer: uma troca de nomes, uma limpeza do CSS, uma biblioteca nova.

    python tools/build.py && python site/demo/build.py <antes>     no commit de antes
    python tools/build.py && python site/demo/build.py <depois>    com a mudança
    python tools/compare_screens.py <antes> <depois> [módulo …] [--out <pasta>] [--after-tools <pasta tools/ da mudança>]

Abre as mesmas telas nas duas demonstrações, na mesma hora parada, no celular e no computador, no claro e no escuro, e conta os pontos diferentes. Diz as telas que mudaram e guarda, de cada
uma, o antes, o depois e onde mudou. Sai com 1 se alguma mudou. Uma troca de nomes muda também os do programa que prepara a casa de exemplo
(manual_shots_house.js): o --after-tools diz onde está o de depois. Os oito levam uns 5 minutos: rode em segundo plano. Pede o playwright."""
import base64
import concurrent.futures
import importlib.util
import json
import os
import subprocess
import sys

APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
SETTINGS = ("Integrações", "Dados", "Aparência", "Opções", "Casa", "WhatsApp", "MCP")
HERE = os.path.dirname(os.path.abspath(__file__))
NOW = "2026-12-29T10:00:00-03:00"
VIEWS = ((390, 3000, "dark"), (390, 3000, "light"), (1280, 2000, "dark"))
WAYS = """() => {
  const all = (root) => { let out = []; for (const n of root.querySelectorAll('*')) { out.push(n); if (n.shadowRoot) out = out.concat(all(n.shadowRoot)); } return out; };
  return all(document).filter((n) => /^(BUTTON|A)$/.test(n.tagName) && n.closest('nav, .tabs, .tabbar, [role=tablist]') && n.getClientRects().length).map((n) => (n.textContent || n.getAttribute('aria-label') || '').replace(/[0-9]/g, '').trim()).filter((t) => t && t.length < 20);
}"""
DIFFERENT = """async ([a, b]) => {
  const load = async (d) => { const i = new Image(); i.src = 'data:image/png;base64,' + d; await i.decode(); return i; };
  const [x, y] = [await load(a), await load(b)], w = Math.max(x.width, y.width), h = Math.max(x.height, y.height);
  const read = (i) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(i, 0, 0); return g.getImageData(0, 0, w, h); };
  const p = read(x), q = read(y), c = document.createElement('canvas'), g = c.getContext('2d'), out = g.createImageData(w, h); c.width = w; c.height = h;
  let n = 0;
  for (let i = 0; i < p.data.length; i += 4) {
    const far = Math.abs(p.data[i] - q.data[i]) + Math.abs(p.data[i + 1] - q.data[i + 1]) + Math.abs(p.data[i + 2] - q.data[i + 2]) > 24; // menos que isso é o alisamento da letra
    n += far; out.data.set(far ? [255, 0, 80, 255] : [p.data[i] / 4, p.data[i + 1] / 4, p.data[i + 2] / 4, 255], i);
  }
  if (!n) return [0, ''];
  g.putImageData(out, 0, 0); return [n, c.toDataURL('image/png').split(',')[1]];
}"""


def load_shots(folder):
    """O manual_shots.py de uma pasta tools/, com os arquivos dele."""
    spec = importlib.util.spec_from_file_location("shots_" + str(abs(hash(folder))), os.path.join(folder, "manual_shots.py"))
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, folder)
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(folder)
    return module


def screens(app, view, folders, out, after_tools=HERE):
    """[[tela, pontos diferentes ou o erro]] de um módulo, num tamanho e num tema."""
    from playwright.sync_api import Error, sync_playwright

    both = [load_shots(HERE), load_shots(after_tools)]
    shots, lost = both[0], (both[0].Missing, both[1].Missing, Error)
    found = []
    with sync_playwright() as p:
        b, bases = shots.browser(p), [shots.serve(f) for f in folders]
        judge = b.new_page()

        width, height, scheme = view

        def picture(n, way):
            shots, base = both[n], bases[n]
            page = shots.open_app(b, base, app, now=NOW, scheme=scheme)
            try:
                page.set_viewport_size({"width": width, "height": height})
                for s in way:
                    shots.clean(page)
                    shots.step(page, s)
                page.evaluate("() => { for (const x of document.querySelectorAll('button')) if (x.textContent.trim() === 'Abrir tudo') x.click(); }")
                return base64.b64encode(shots.photo(page)).decode()
            finally:
                page.context.close()
        page = shots.open_app(b, bases[0], app, now=NOW)
        ways = [[]] + [[w] for w in dict.fromkeys(page.evaluate(WAYS)) if w != "Mais"] + [["Mais"]] + [["Mais", "Configurações", t] for t in SETTINGS]
        page.context.close()
        for way in ways:
            name = f"{app} {' › '.join(way) or 'ao abrir'} ({width} px, {'escuro' if scheme == 'dark' else 'claro'})"
            try:
                before = picture(0, way)
            except lost:
                continue  # não há esta tela
            try:
                after = picture(1, way)
                many, where = judge.evaluate(DIFFERENT, [before, after])
                for _ in range(2):  # um relógio que virou o minuto entre as duas fotos não é uma mudança: na segunda vez, elas saem iguais
                    if many:
                        before, after = picture(0, way), picture(1, way)
                        many, where = judge.evaluate(DIFFERENT, [before, after])
            except lost as e:
                found.append([name, f"não abriu mais: {str(e).splitlines()[0][:80]}"])
                continue
            found.append([name, many])
            if many and out:
                place = os.path.join(out, "".join(c if c.isalnum() else "-" for c in name))
                for end, data in (("1-antes", before), ("2-depois", after), ("3-onde", where)):
                    with open(f"{place}-{end}.png", "wb") as f:
                        f.write(base64.b64decode(data))
        b.close()
    return found


def main(args):
    out = os.path.abspath(args.pop(args.index("--out") + 1)) if "--out" in args else ""
    tools = os.path.abspath(args.pop(args.index("--after-tools") + 1)) if "--after-tools" in args else HERE
    args = [a for a in args if a not in ("--out", "--after-tools")]
    if args[0] == "--one":
        print(json.dumps(screens(args[1], VIEWS[int(args[2])], args[3:5], out, tools), ensure_ascii=False))
        return 0
    if out:
        os.makedirs(out, exist_ok=True)
    folders, apps = args[:2], args[2:] or APPS

    def one(job):
        app, view = job
        r = subprocess.run([sys.executable, __file__, "--one", app, str(view), *folders, "--after-tools", tools, *(["--out", out] if out else [])], capture_output=True, text=True, encoding="utf-8", check=False)
        return json.loads(r.stdout.strip().split("\n")[-1]) if r.returncode == 0 else [[app, "o programa parou: " + r.stderr.strip()[-300:]]]
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        rows = [row for part in pool.map(one, [(app, view) for app in apps for view in range(len(VIEWS))]) for row in part]
    changed = [row for row in rows if row[1]]
    for name, many in changed:
        print(f"{name}: {many}" + (" pontos diferentes" if isinstance(many, int) else ""))
    print(f"{len(rows)} telas comparadas, {len(changed)} diferentes" + (f"; o antes e o depois em {out}" if changed and out else ""))
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
