#!/usr/bin/env python3
"""Mede os vãos dentro dos cartões, nos oito módulos ao mesmo tempo, na demonstração aberta no navegador (a skill ui-standards, «As medidas»).

    python tools/build.py && python site/demo/build.py <pasta>    a demonstração
    python tools/spacing.py <pasta> [módulo …]                     o que está fora do padrão, por par de elementos
    python tools/spacing.py <pasta> --all                          todos os pares, com quantos há de cada medida em cada módulo

Abre as Configurações, aba por aba, com os cartões abertos, e mede a distância de cada elemento até o de baixo. Pede o playwright."""
import collections
import concurrent.futures
import json
import subprocess
import sys

TABS = ("Integrações", "Dados", "Aparência", "Opções", "Casa", "WhatsApp", "MCP")
APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
# (o de cima, o de baixo): de quanto a quanto, em px. O que não está aqui só aparece no --all
STANDARD = {
    ("título", "campo"): (6, 9), ("título", "botões"): (6, 9),
    ("campo", "título"): (17, 19), ("botões", "título"): (17, 19), ("campo", "campo"): (17, 19), ("campo", "botões"): (17, 19), ("botões", "campo"): (17, 19),
}
MEASURE = r"""() => {
  const all = (root) => { let out = []; for (const n of root.querySelectorAll('*')) { out.push(n); if (n.shadowRoot) out = out.concat(all(n.shadowRoot)); } return out; };
  const shown = (n) => { const r = n.getBoundingClientRect(), s = getComputedStyle(n); return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.opacity !== '0'; };
  const up = (n) => n.parentElement || (n.getRootNode() && n.getRootNode().host) || null;
  const own = (n) => [...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data).join(' ').replace(/\s+/g, ' ').trim();
  const nodes = all(document).filter(shown);
  const role = (n) => {
    const t = n.tagName, r = n.getBoundingClientRect(), s = getComputedStyle(n);
    if (n.getAttribute('role') === 'switch' || (t === 'INPUT' && /checkbox|radio|file|range|color|hidden/.test(n.type))) return 'chave';
    if ((t === 'INPUT' || t === 'SELECT' || t === 'TEXTAREA' || n.getAttribute('role') === 'combobox') && r.height >= 40) return 'campo';
    if ((t === 'BUTTON' || (t === 'A' && /btn|button/.test(n.className))) && r.height >= 40 && parseFloat(s.borderTopLeftRadius) > 4 && (parseFloat(s.borderTopWidth) > 0 || !/, 0\)$|transparent/.test(s.backgroundColor))) return r.width > 60 ? 'botões' : 'ícone';
    if (own(n).length > 1) return parseFloat(s.fontSize) === 14 && s.fontWeight === '500' ? 'título' : 'texto';
    return '';
  };
  const card = (n) => { for (let p = up(n); p; p = up(p)) { const s = getComputedStyle(p); if (parseFloat(s.borderTopLeftRadius) >= 14 && p.getBoundingClientRect().width > 240 && parseFloat(s.borderTopWidth) > 0) return p; } return null; };
  const cards = new Map();
  for (const n of nodes) {
    const kind = role(n); if (!kind) continue;
    if (kind === 'texto' || kind === 'título') { let inside = false; for (let p = up(n); p; p = up(p)) if (/^(BUTTON|SELECT|TEXTAREA)$/.test(p.tagName) || (p.tagName === 'A' && /btn/.test(p.className))) { inside = true; break; } if (inside) continue; }
    const c = card(n); if (!c) continue;
    const r = n.getBoundingClientRect();
    (cards.get(c) || cards.set(c, []).get(c)).push({ kind, top: r.top, bottom: r.bottom, left: r.left, right: r.right, text: (own(n) || n.placeholder || n.getAttribute('aria-label') || n.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 34) });
  }
  const out = [];
  for (const [c, items] of cards) {
    const head = [...all(c)].find((n) => shown(n) && parseFloat(getComputedStyle(n).fontSize) >= 20 && (own(n) || n.textContent.trim()));
    const name = head ? head.textContent.replace(/\s+/g, ' ').trim().slice(0, 30) : '';
    items.sort((a, b) => a.top - b.top);
    for (const a of items) {
      const below = items.filter((b) => b.top >= a.bottom - 1 && b.left < a.right - 2 && b.right > a.left + 2).sort((x, y) => x.top - y.top)[0];
      if (!below || below.top - a.bottom > 40) continue; // no meio há outra coisa, como os passos numa caixa
      if (items.some((x) => x !== a && x !== below && x.bottom > a.bottom + 1 && x.top < below.top - 1 && x.kind !== 'ícone')) continue; // outro mais alto na mesma fileira, ou no meio
      out.push([name, a.kind, below.kind, Math.round((below.top - a.bottom) * 10) / 10, a.text, below.text]);
    }
  }
  return out;
}"""


def measure(folder, app):
    """[(aba, cartão, de cima, de baixo, px, texto, texto)] de um módulo."""
    from playwright.sync_api import Error, sync_playwright

    import manual_shots as shots
    found, seen = [], set()
    base = shots.serve(folder)
    with sync_playwright() as p:
        b = shots.browser(p)
        for tab in TABS:
            page = shots.open_app(b, base, app)
            try:
                for s in ("Mais", "Configurações", tab):
                    shots.clean(page)
                    shots.step(page, s)
                page.evaluate("() => { for (const b of document.querySelectorAll('button')) if (b.textContent.trim() === 'Abrir tudo') b.click(); }")
                shots.settle(page, 500)
                for row in page.evaluate(MEASURE):
                    key = tuple(row)
                    if key not in seen:
                        seen.add(key)
                        found.append([tab, *row])
            except (shots.Missing, Error):
                pass  # o módulo não tem esta aba
            page.context.close()
        b.close()
    return found


def main(args):
    if args[:1] == ["--one"]:
        print(json.dumps(measure(args[1], args[2]), ensure_ascii=False))
        return 0
    everything = "--all" in args
    folder, *apps = [a for a in args if a != "--all"]
    apps = apps or APPS

    def one(app):
        r = subprocess.run([sys.executable, __file__, "--one", folder, app], capture_output=True, text=True, encoding="utf-8", check=False)
        return app, json.loads(r.stdout.strip().split("\n")[-1]) if r.returncode == 0 else print(app, r.stderr[-400:], file=sys.stderr) or []
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = dict(pool.map(one, apps))
    pairs, wrong = collections.defaultdict(lambda: collections.defaultdict(collections.Counter)), 0
    for app, rows in results.items():
        for _, _, above, below, px, _, _ in rows:
            pairs[above, below][app][round(px)] += 1
    for (above, below), by_app in sorted(pairs.items()):
        low, high = STANDARD.get((above, below), (None, None))
        if low is None and not everything:
            continue
        print(f"\n{above} → {below}" + (f"  (padrão: {low} a {high})" if low is not None else ""))
        for app in apps:
            if by_app[app]:
                off = sum(n for px, n in by_app[app].items() if low is not None and not low <= px <= high)
                wrong += off
                print(f"  {app:<11}{off:>3} fora  " + " ".join(f"{px}px×{n}" for px, n in sorted(by_app[app].items())))
    if not everything:
        for app, rows in results.items():
            print(f"\n{app}")
            for tab, card, above, below, px, first, second in rows:
                low, high = STANDARD.get((above, below), (None, None))
                if low is not None and not low <= round(px) <= high:
                    print(f"  {tab} › {card}: «{first}» → «{second}»: {px:g} px, e não {low} a {high}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
