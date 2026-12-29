#!/usr/bin/env python3
"""Compara as telas dos oito módulos antes e depois de uma mudança que não devia aparecer: uma troca de nomes, uma limpeza do CSS, uma biblioteca nova.

    python tools/build.py && python site/demo/build.py <antes>     no commit de antes
    python tools/build.py && python site/demo/build.py <depois>    com a mudança
    python tools/compare_screens.py <antes> <depois> [módulo …] [--out <pasta>]

Abre as mesmas telas nas duas demonstrações, na mesma hora parada, no celular e no computador, no claro e no escuro, e conta os pontos diferentes. Diz as telas que mudaram e guarda, de cada
uma, o antes, o depois e onde mudou. Sai com 1 se alguma mudou. Os oito levam uns 5 minutos: rode em segundo plano. Pede o playwright."""
import base64
import concurrent.futures
import json
import os
import subprocess
import sys

APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
SETTINGS = ("Integrações", "Dados", "Aparência", "Opções", "Casa", "WhatsApp", "MCP")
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


def screens(app, view, folders, out):
    """[[tela, pontos diferentes ou o erro]] de um módulo, num tamanho e num tema."""
    from playwright.sync_api import Error, sync_playwright

    import manual_shots as shots
    found = []
    with sync_playwright() as p:
        b, bases = shots.browser(p), [shots.serve(f) for f in folders]
        judge = b.new_page()

        width, height, scheme = view

        def picture(base, way):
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
                before = picture(bases[0], way)
            except (shots.Missing, Error):
                continue  # não há esta tela
            try:
                after = picture(bases[1], way)
            except (shots.Missing, Error) as e:
                found.append([name, f"não abriu mais: {str(e).splitlines()[0][:80]}"])
                continue
            many, where = judge.evaluate(DIFFERENT, [before, after])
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
    args = [a for a in args if a != "--out"]
    if args[0] == "--one":
        print(json.dumps(screens(args[1], VIEWS[int(args[2])], args[3:5], out), ensure_ascii=False))
        return 0
    if out:
        os.makedirs(out, exist_ok=True)
    folders, apps = args[:2], args[2:] or APPS

    def one(job):
        app, view = job
        r = subprocess.run([sys.executable, __file__, "--one", app, str(view), *folders, *(["--out", out] if out else [])], capture_output=True, text=True, encoding="utf-8", check=False)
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
