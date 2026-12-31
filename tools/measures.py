#!/usr/bin/env python3
"""A régua das telas: abre os oito módulos na demonstração, mede o que está à vista e diz o que foge da tabela da skill ui-standards («As medidas»).

    python tools/build.py && python site/demo/build.py <pasta>    a demonstração
    python tools/measures.py <pasta> [módulo …]                    o resumo: cada regra, quantos casos por módulo e as medidas que aparecem
    python tools/measures.py <pasta> <módulo> --where [palavra]    cada caso, com a aba, o cartão e o texto (só as regras com a palavra)
    python tools/measures.py <pasta> --same                        o mesmo cartão nos oito: a letra, a cor, o ícone (o desenho, o traço e a cor), os cantos, o fundo e a seta da caixa que mudam de um para o outro

Olha as Configurações, aba por aba, com os cartões abertos, e o Sobre. Mede a altura, os cantos e a borda dos botões e dos campos, a letra, os ícones, a chave, os cartões, os vãos, a fileira de
botões, o alinhamento, o texto cortado e o link sem cor. O tools/style.py lê o CSS; aqui é o que o navegador desenhou, que é onde duas regras certas dão uma tela errada. Pede o playwright."""
import collections
import concurrent.futures
import json
import subprocess
import sys

TABS = ("Integrações", "Dados", "Aparência", "Opções", "Casa", "WhatsApp", "MCP", "Sobre")
APPS = ("correria", "resolvia", "cronologia", "memoria", "gerencia", "inventaria", "economia", "odisseia")
# a regra: de quanto a quanto, em px. As da tabela da skill ui-standards: mudou lá, muda aqui
STANDARD = {
    "vão: título → campo": (6, 9), "vão: título → botões": (6, 9),
    "vão: campo → título": (17, 19), "vão: botões → título": (17, 19), "vão: campo → campo": (17, 19), "vão: campo → botões": (17, 19), "vão: botões → campo": (17, 19),
    "vão: botões → botões": (7, 10), "vão: ao lado, na fileira": (7, 9), "vão: cartão → cartão": (17, 19),
    "altura do botão": (50, 50), "altura do campo": (50, 50), "cantos do botão": (12, 12), "cantos do campo": (12, 12), "borda do botão": (1, 1.5), "borda do campo": (1, 1.5),  # 1,5 no CSS; numa tela comum o navegador arredonda para 1
   
    "letra do botão": (14, 15), "letra do campo": (16, 16), "letra do título": (14, 14), "ícone do título": (18, 18), "ícone do botão": (17, 18),
    "chave: largura": (50, 50), "chave: altura": (30, 30), "cantos do cartão": (20, 20), "margem do cartão": (18, 18),
    "fileira: diferença de altura": (0, 1), "fora do alinhamento à esquerda": (0, 1), "texto cortado": (0, 1), "link na cor do navegador": (0, 0),
}
# o outro caso certo: uma escolha e, embaixo, o botão que é outra coisa; um campo e o botão que só mexe nele (Copiar, Adicionar)
ALSO = {"vão: botões → botões": (17, 19), "vão: campo → botões": (7, 9), "ícone do título": (17, 17)}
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
  const apart = (n) => { for (let p = n; p; p = up(p)) if (p.getAttribute('role') === 'tablist' || /^Cor do módulo/.test((p.textContent || '').trim()) && p.getBoundingClientRect().width > 240 && parseFloat(getComputedStyle(p).borderTopLeftRadius) >= 14) return true; return false; }; // as abas e a paleta de cores têm medida própria
  const card = (n) => { for (let p = up(n); p; p = up(p)) { const s = getComputedStyle(p); if (parseFloat(s.borderTopLeftRadius) >= 14 && p.getBoundingClientRect().width > 240 && parseFloat(s.borderTopWidth) > 0) return p; } return null; };
  const cards = new Map();
  for (const n of nodes) {
    const kind = apart(n) ? '' : role(n); if (!kind) continue;
    if (kind === 'texto' || kind === 'título') { let inside = false; for (let p = up(n); p; p = up(p)) if (/^(BUTTON|SELECT|TEXTAREA)$/.test(p.tagName) || (p.tagName === 'A' && /btn/.test(p.className))) { inside = true; break; } if (inside) continue; }
    const c = card(n); if (!c) continue;
    const r = n.getBoundingClientRect();
    (cards.get(c) || cards.set(c, []).get(c)).push({ kind, top: r.top, bottom: r.bottom, left: r.left, right: r.right, text: (own(n) || n.placeholder || n.getAttribute('aria-label') || n.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 34) });
  }
  const out = [], add = (name, rule, px, first, second = '') => out.push([name, rule, Math.round(px * 10) / 10, first, second]);
  const px = (v) => Math.round(parseFloat(v) * 10) / 10 || 0;
  const title = (c) => { const h = all(c).find((n) => shown(n) && parseFloat(getComputedStyle(n).fontSize) >= 20 && (own(n) || n.textContent.trim())); return h ? h.textContent.replace(/\s+/g, ' ').trim().slice(0, 30) : ''; };
  for (const n of nodes) {
    const kind = apart(n) ? '' : role(n), r = n.getBoundingClientRect(), s = getComputedStyle(n), says = (own(n) || n.placeholder || n.getAttribute('aria-label') || n.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 34);
    const c = kind || n.tagName === 'A' ? card(n) : null, name = c ? title(c) : '';
    if (n.tagName === 'A' && /^rgb\((0, 0, 238|158, 158, 255)\)$/.test(s.color)) add(name, 'link na cor do navegador', 1, says);
    if (!c) continue;
    if (kind === 'campo' || kind === 'botões') {
      const what = kind === 'campo' ? 'campo' : 'botão', icon = n.querySelector('svg');
      if (n.tagName !== 'TEXTAREA' && r.height < 60) add(name, `altura do ${what}`, r.height, says);
      add(name, `cantos do ${what}`, px(s.borderTopLeftRadius), says);
      if (px(s.borderTopWidth)) add(name, `borda do ${what}`, px(s.borderTopWidth), says);
      if (says) add(name, `letra do ${what}`, px(s.fontSize), says);
      const wide = icon ? icon.getBoundingClientRect().width : 0;
      if (kind === 'botões' && says && wide > 0 && wide < 30) add(name, 'ícone do botão', wide, says); // maior que isso é um desenho
      if (n.scrollWidth > n.clientWidth + 1 && kind === 'botões') add(name, 'texto cortado', n.scrollWidth - n.clientWidth, says);
    }
    if (kind === 'título') { const icon = n.querySelector('svg') || (n.previousElementSibling && n.previousElementSibling.tagName === 'svg' && n.previousElementSibling); add(name, 'letra do título', px(s.fontSize), says); if (icon) add(name, 'ícone do título', icon.getBoundingClientRect().width, says); }
    if (kind === 'chave' && n.getAttribute('role') === 'switch') { add(name, 'chave: largura', r.width, says); add(name, 'chave: altura', r.height, says); }
  }
  const outer = [...cards.keys()].filter((c) => ![...cards.keys()].some((o) => o !== c && o.contains(c))).map((c) => ({ c, r: c.getBoundingClientRect() })).sort((a, b) => a.r.top - b.r.top);
  outer.forEach(({ c, r }, i) => {
    const s = getComputedStyle(c), next = outer.find((o) => o.r.top >= r.bottom - 1 && o.r.left < r.right && o.r.right > r.left);
    add(title(c), 'cantos do cartão', px(s.borderTopLeftRadius), title(c));
    if (next && next.r.top - r.bottom < 60) add(title(c), 'vão: cartão → cartão', next.r.top - r.bottom, title(c), title(next.c));
    const lefts = cards.get(c).map((x) => x.left - r.left - px(s.borderLeftWidth)); if (lefts.length && Math.min(...lefts) < 40) add(title(c), 'margem do cartão', Math.min(...lefts), title(c));
  });
  for (const [c, items] of cards) {
    const name = title(c), controls = items.filter((x) => x.kind === 'campo' || x.kind === 'botões');
    items.sort((a, b) => a.top - b.top);
    const edge = Math.min(...controls.map((x) => x.left));
    for (const a of controls) {
      const side = controls.filter((b) => b !== a && Math.abs(b.top - a.top) < 12 && b.left >= a.right - 1).sort((x, y) => x.left - y.left)[0];
      if (side) { if (side.left - a.right < 40) add(name, 'vão: ao lado, na fileira', side.left - a.right, a.text, side.text); if (side.kind === a.kind) add(name, 'fileira: diferença de altura', Math.abs((side.bottom - side.top) - (a.bottom - a.top)), a.text, side.text); }
      if (a.left - edge < 12) add(name, 'fora do alinhamento à esquerda', a.left - edge, a.text);
    }
    for (const a of items) {
      const below = items.filter((b) => b.top >= a.bottom - 1 && b.left < a.right - 2 && b.right > a.left + 2).sort((x, y) => x.top - y.top)[0];
      if (!below || below.top - a.bottom > 40) continue; // no meio há outra coisa, como os passos numa caixa
      if (items.some((x) => x !== a && x !== below && x.bottom > a.bottom + 1 && x.top < below.top - 1 && x.kind !== 'ícone')) continue; // outro mais alto na mesma fileira, ou no meio
      add(name, `vão: ${a.kind} → ${below.kind}`, below.top - a.bottom, a.text, below.text);
    }
  }
  return out;
}"""


SAME = r"""() => {
  const all = (root) => { let out = []; for (const n of root.querySelectorAll('*')) { out.push(n); if (n.shadowRoot) out = out.concat(all(n.shadowRoot)); } return out; };
  const up = (n) => n.parentElement || (n.getRootNode() && n.getRootNode().host) || null;
  const own = (n) => [...n.childNodes].filter((c) => c.nodeType === 3).map((c) => c.data).join(' ').replace(/\s+/g, ' ').trim();
  // a cor como [r, g, b, transparência]: o navegador devolve rgb(…) ou, numa mistura (color-mix), color(srgb …), de 0 a 1
  const paint = (c) => { const m = (c.match(/[\d.]+/g) || [0, 0, 0, 0]).map(Number); return (/^color\(/.test(c) ? [m[0] * 255, m[1] * 255, m[2] * 255] : m.slice(0, 3)).concat(m.length > 3 ? m[3] : 1); };
  const light = ([r, g, b]) => Math.round((r * 0.3 + g * 0.59 + b * 0.11) / 12) * 12;
  const back = (n) => { const layers = []; for (let p = n; p; p = up(p)) { const l = paint(getComputedStyle(p).backgroundColor); if (l[3] > 0) layers.push(l); if (l[3] === 1) break; } return light(layers.reverse().reduce((under, over) => under.map((v, i) => over[i] * over[3] + v * (1 - over[3])), [0, 0, 0])); };
  const nodes = all(document).filter((n) => n.getClientRects().length && getComputedStyle(n).visibility !== 'hidden'), out = [];
  for (const c of nodes) {
    const s = getComputedStyle(c); if (parseFloat(s.borderTopLeftRadius) < 18 || c.getBoundingClientRect().width < 240) continue;
    const inside = all(c).filter((n) => n.getClientRects().length), head = inside.find((n) => parseFloat(getComputedStyle(n).fontSize) >= 22 && (own(n) || n.textContent.trim()));
    if (!head) continue;
    const name = head.textContent.replace(/\s+/g, ' ').trim();
    for (const n of inside) {
      const g = getComputedStyle(n), r = n.getBoundingClientRect(), field = /^(INPUT|TEXTAREA|SELECT)$/.test(n.tagName) && r.height >= 40, title = parseFloat(g.fontSize) >= 22;
      const button = n.tagName === 'BUTTON' && r.height >= 30 && r.width >= 30 && !title && n.getAttribute('role') !== 'switch';
      const says = field ? 'campo' : (button && !n.textContent.trim() ? `botão ${n.getAttribute('aria-label') || ''}` : own(n) || (button ? n.textContent : '')).replace(/\s+/g, ' ').trim();
      if (says.length < 3 || says.length > 60 || (!own(n) && !field && !button)) continue;
      const icon = n.querySelector('svg') || (n.previousElementSibling && n.previousElementSibling.tagName === 'svg' ? n.previousElementSibling : null), at = {};
      at.letra = field || own(n) ? `${parseFloat(g.fontSize)}/${g.fontWeight}` : ''; at.cor = own(n) && !field ? light(paint(g.color)) : ''; at.fundo = field || button ? back(n) - back(up(n)) : '';
      at.cantos = field || button ? (parseFloat(g.borderTopLeftRadius) * 2 >= r.height ? 'redondo' : parseFloat(g.borderTopLeftRadius)) : ''; at.altura = button || (field && n.tagName !== 'TEXTAREA') ? Math.round(r.height) : '';
      if (n.tagName === 'SELECT') at.seta = `${/gradient/.test(g.backgroundImage) ? 'cheia' : /url/.test(g.backgroundImage) ? 'risco' : 'do navegador'} ${g.backgroundSize}`;
      if (button && !n.textContent.trim()) at.largura = Math.round(r.width);
      const drawn = icon && (icon.querySelector('use') ? document.querySelector(icon.querySelector('use').getAttribute('href')) || icon : icon);
      if (icon) at.traço = parseFloat(getComputedStyle(icon).strokeWidth) || '';
      if (icon && getComputedStyle(icon).stroke !== 'none') at['cor do ícone'] = getComputedStyle(icon).stroke === g.color ? 'a do texto' : 'a do módulo';
      if (icon) at['ícone'] = [...drawn.children].map((x) => (x.getAttribute('d') || x.tagName + (x.getAttribute('r') || '')).replace(/[^\da-zA-Z.-]/g, '')).join('').slice(0, 24);
      out.push([name, says, at]);
    }
  }
  return out;
}"""


def measure(folder, app, script=MEASURE):
    """[[aba, cartão, regra, medida, texto, o de baixo ou do lado]] de um módulo; com o SAME, [[aba, cartão, texto, {o que se vê: quanto}]]."""
    from playwright.sync_api import Error, sync_playwright

    import manual_shots as shots
    found, seen = [], set()
    base = shots.serve(folder)
    with sync_playwright() as p:
        b = shots.browser(p)
        for tab in TABS:
            page = None
            try:
                page = shots.open_app(b, base, app)
                for s in ("Mais", "Sobre") if tab == "Sobre" else ("Mais", "Configurações", tab):
                    shots.clean(page)
                    shots.step(page, s)
                page.evaluate("() => { for (const b of document.querySelectorAll('button')) if (b.textContent.trim() === 'Abrir tudo') b.click(); }")
                shots.settle(page, 400)
                for row in page.evaluate(script):
                    if repr(row) not in seen:
                        seen.add(repr(row))
                        found.append([tab, *row])
            except (shots.Missing, Error):
                pass  # o módulo não tem esta aba
            if page:
                page.context.close()
        b.close()
    return found


def compare_same(results):
    """O mesmo texto no mesmo cartão, em três módulos ou mais: o que se vê tem de ser igual."""
    seen = collections.defaultdict(dict)
    for app, rows in results.items():
        for _, card, says, looks in rows:
            for what, value in looks.items():  # um botão e o texto dele dizem a mesma coisa: juntos, a altura de um e a letra do outro
                if value != "":
                    seen[card, says].setdefault(app, {}).setdefault(what, value)
    wrong = 0
    for (card, says), by_app in sorted(seen.items()):
        if len(by_app) < 3:
            continue
        for what in dict.fromkeys(k for looks in by_app.values() for k in looks):
            groups = collections.defaultdict(list)
            for app, looks in by_app.items():
                if looks.get(what, "") != "":  # num módulo é um botão, noutro um título: aí só se compara o que os dois têm
                    groups[looks[what]].append(app)
            if len(groups) > 1:
                wrong += 1
                print(f"{card} › «{says}», {what}: " + "; ".join(f"{value or 'sem'} em {', '.join(apps)}" for value, apps in sorted(groups.items(), key=lambda g: -len(g[1]))))
    print(f"\n{wrong} diferenças em {sum(len(v) > 2 for v in seen.values())} textos que se repetem")
    return 1 if wrong else 0


def off(rule, px):
    low, high = STANDARD.get(rule, (px, px))
    also = ALSO.get(rule, (px + 1, px + 1))
    return not low <= round(px, 1) <= high and not also[0] <= round(px, 1) <= also[1]


def main(args):
    if args[:1] == ["--one"]:
        print(json.dumps(measure(args[1], args[2], SAME if "--same" in args else MEASURE), ensure_ascii=False))
        return 0
    same = "--same" in args
    args = [a for a in args if a != "--same"]
    where = args.index("--where") if "--where" in args else len(args)
    (folder, *apps), word = args[:where], " ".join(args[where + 1:])
    apps = apps or APPS

    def one(app):
        r = subprocess.run([sys.executable, __file__, "--one", folder, app, *(["--same"] if same else [])], capture_output=True, text=True, encoding="utf-8", check=False)
        return app, json.loads(r.stdout.strip().split("\n")[-1]) if r.returncode == 0 else print(app, r.stderr[-400:], file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = dict(pool.map(one, apps))
    stopped = [app for app, rows in results.items() if rows is None]
    results = {app: rows for app, rows in results.items() if rows is not None}
    if stopped:
        print(f"não medi: {', '.join(stopped)}")
    if same:
        return compare_same(results) or bool(stopped)
    wrong = len(stopped)
    for rule, (low, high) in STANDARD.items():
        lines = []
        for app, rows in results.items():
            sizes = collections.Counter(r[3] for r in rows if r[2] == rule and off(rule, r[3]))
            wrong += sum(sizes.values())
            if sizes and where == len(args):
                lines.append(f"  {app:<11}{sum(sizes.values()):>4} de {sum(r[2] == rule for r in rows):<4} " + " ".join(f"{px:g}×{n}" for px, n in sizes.most_common(6)))
            elif sizes and word in rule:
                lines += [f"  {app} › {tab} › {card}: «{first}»" + (f" → «{second}»" if second else "") + f": {px:g}" for tab, card, name, px, first, second in rows if name == rule and off(rule, px)]
        if lines:
            print(f"\n{rule} (certo: {low:g}{f' a {high:g}' if high != low else ''})", *lines, sep="\n")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
