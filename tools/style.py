#!/usr/bin/env python3
"""A conferência automática dos padrões de tela (a skill ui-standards, «Proibido»).

Lê o CSS e a marcação das telas dos 8 apps e conta, em cada arquivo:

  letra        um tamanho de letra fora da escala (34 23 22 21 20 19 17 16 15 14 13.5 13 12 px), meio pixel, em, rem, pt, clamp;
               o número de destaque (a regra com font-variant-numeric: tabular-nums) fica de fora
  maiúsculas   text-transform: uppercase (título de grupo é em frase normal)
  número       <input type="number"> (as setas do navegador): o campo de texto do app com inputmode="numeric"
  caixinha     <input type="checkbox"> sem role="switch" (a caixinha quadrada do navegador): a chave do app ou o círculo
  cantos       um controle (a regra com 44 a 52 px de altura) com cantos que não são os de 12 px do app
  espaço       style="…12px…" na marcação: o vão e a letra vêm da classe do papel
  ícone        um desenho escrito à mão numa tela, ou um que não é do conjunto (shared/icons/icon-set.js) num relatório ou num arquivo solto

O que sai do padrão de propósito é uma regra de DE_PROPOSITO, com o porquê: vale para o papel, em qualquer arquivo. A que não acha
mais nada também reprova: apague-a. A base (tools/baselines/style.json) guarda os casos antigos por arquivo, e está vazia.

  python3 tools/style.py            confere (sai com 1 se há caso novo)
  python3 tools/style.py --lista    mostra todos os casos de hoje, com a linha, e quantos cada regra de propósito acha
  python3 tools/style.py --base     grava a base com o que há hoje, só para baixo (o que foi corrigido sai)
  python3 tools/style.py --aceitar  grava a base mesmo subindo: só com o sim de quem cuida do projeto, nunca para passar no teste

Só biblioteca padrão do Python."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "tools", "baselines", "style.json")

# as pastas das telas: a de cada app e a parte comum
SCREEN_LIST = ("apps/correria/web", "apps/odisseia/web", "apps/gerencia/web", "apps/inventaria/web", "apps/economia/web",
         "apps/correria/app/www", "apps/odisseia/app/www", "apps/gerencia/app/www", "apps/inventaria/app/web",
         "apps/cronologia/frontend/src", "apps/memoria/frontend/src", "apps/resolvia/frontend/src", "shared/web", "shared/lit", "shared/browser",
         "apps/cronologia/rootfs/app/reports", "apps/memoria/rootfs/app/reports", "apps/resolvia/rootfs/app/reports")  # a página do Relatório sai do servidor
EXT = (".js", ".mjs", ".css", ".html")
# o que desenha ícone e não importa o conjunto: os relatórios e os gráficos dos servidores e os arquivos soltos da shared/web. O desenho fica escrito, igual ao de lá
LOOSE_ONES = re.compile(r"^(shared/web/[\w-]+\.js|apps/\w+/(rootfs/)?app/(reports|services)/.+\.(py|js))$")
SCALE = {"34", "23", "22", "21", "20", "19", "17", "16", "15", "14", "13.5", "13", "12"}  # a skill ui-standards, «A escala das letras»
NAMES = {"letra": "letra fora da escala", "maiúsculas": "maiúsculas num título", "número": "campo de número com as setas",
         "caixinha": "a caixinha do navegador", "cantos": "cantos fora da medida num controle", "espaço": "espaço escrito na marcação (style=…px)", "ícone": "ícone fora do conjunto dos oito"}
REPAIR = {
    "letra": "use um tamanho da escala, o do papel (a tabela da skill ui-standards)",
    "maiúsculas": "título em frase normal: ícone de 18 px + 500 14px na cor secundária",
    "número": 'campo de texto do app com inputmode="numeric"; o que não é número sai ao digitar',
    "cantos": "use o token dos controles do app: var(--r-ctl), var(--r) no InventarIA ou var(--rv-r-ctl) nos três em Lit",
    "caixinha": 'sim ou não é a chave do app (role="switch"); marcar itens é o círculo à esquerda',
    "espaço": "o vão e a letra vêm da classe do papel, nunca do style na marcação",
    "ícone": "use o do shared/icons/icon-set.js (icons.TRASH, ou {{icon trash}} no HTML); num relatório, o mesmo desenho de lá",
}

# (o tipo, onde, a partir de quantos px, o porquê). Onde: na folha de estilo, o seletor inteiro, com o @media em volta; na marcação, o elemento
DE_PROPOSITO = (
    ("maiúsculas", r"\.eyebrow$", 0, "o «OLÁ, NOME» do alto da tela"),
    ("maiúsculas", r"\.(sb-what|ab-what|(report-brand|rep-brand|brand-mark) small)$", 0, "a marca CorrerIA Code, no fim do Sobre e do Relatório"),
    ("maiúsculas", r"\.(scoreboard-header|scoreboard-cols span|receipt-top|receipt-k|fl-top|bill-due small)$", 0,
     "a figura de cada módulo no Agora: o placar do GerencIA, o cupom do EconomIA e a folhinha do CronologIA, também no dia de cada conta"),
    ("maiúsculas", r"#(f-ticker|rn-code|re-code)$", 0, "o código que se digita (a ação na bolsa, o cômodo) aparece como fica guardado"),
    ("maiúsculas", r"::first-letter$", 0, "só a primeira letra da frase"),
    ("letra", r"(^|\s)(body\.full-screen|\.wall-panel|\.full-memo|\.wall-)", 24, "a Tela cheia, na TV ou no tablet da parede: lida de longe"),
    ("letra", r"\.long( b)?$", 0, "o número de três algarismos dentro de um anel"),
    ("letra", r"\.(ink|sticker b|dialog-t)$", 24, "a letra à mão do papel (Caveat), miúda para o tamanho dela"),
    ("letra", r"\.tag-value$", 0, "o valor na etiqueta do Agora do InventarIA: do tamanho que cabe nela, com os algarismos juntos"),
    ("letra", r"\.fmt\.big$|\.page-sheet \.fg$", 0, "o texto grande de uma folha: acompanha a letra do papel, seja qual for"),
    ("letra", r"@media print", 0, "a folha impressa, em pontos"),
    ("letra", r'^<svg class="app-ic"', 0, "a letra desenhada dentro do ícone do app, na medida do desenho"),
    ("cantos", r"\.(more-tab-row|tab-row|more-tabs|bank-account-tabs|cal-mode)$", 0, "a barra das abas: 14 px por fora, 10 em cada aba"),
    ("cantos", r"(\.ch-bar \.inp|\.conv-line textarea|\.chat-in \.input|\.chat-form textarea|\.wall-ask)$", 0, "a caixa em que se escreve na Conversa, redonda"),
    ("cantos", r"\.pill$", 0, "o + da barra de baixo"),
    ("cantos", r"\.(aw-doc|tk-row)$", 0, "uma linha que é um quadro recuado, com os 14 px dele"),
    ("cantos", r"\.(rph img|gal-thumbs button)$", 0, "a miniatura de uma foto"),
    ("cantos", r"\.(ss-opt|add-menu-op|chat-op)$", 0, "a linha de um menu aberto, que só ganha fundo quando marcada"),
    ("caixinha", r'class="([^"]* )?circle"|><span class="(pk|mk)"', 0, "o círculo de marcar itens, que é uma caixa desenhada"),
)

R_COMMENT = re.compile(r"(?<![\w\"'/*])/\*.*?\*/", re.S)  # não o «image/*» de um accept
R_FONTSIZE = re.compile(r"font-size\s*:\s*([^;}\"'`\n]+)")
R_FONTSIZE_ATTR = re.compile(r"font-size\s*=\s*[\"']([^\"']+)[\"']")
R_FONT = re.compile(r"(?<![-\w.])font\s*:\s*([^;}\"'`\n{]+)")
R_SIZE = re.compile(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em|pt|%)?(?![\w%])")
R_SIZE_FONT = re.compile(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em|pt|%)(?=\s|/|$|,)")
R_UPPER = re.compile(r"text-transform\s*:\s*uppercase")
R_INPUT = re.compile(r"<input\b")
R_KIND = re.compile(r"type\s*=\s*[\"']?(number|checkbox)\b")
R_NUMERO = re.compile(r"\d+(\.\d+)?")
R_RULE = re.compile(r"[^{};`]+\{([^{}]*)\}")
R_CORNER = re.compile(r"border-radius\s*:\s*([^;}]+)")
R_CONTROL = re.compile(r"(?<![\w-])(?:min-)?height\s*:\s*(var\(--height[^)]*\)|(?:4[4-9]|5[0-2])px)")
R_CORNER_OK = re.compile(r"(12px|50%|0|inherit|var\(--(r|r-ctl|rv-r-ctl)(,\s*12px)?\))$")
R_STYLEPX = re.compile(r"\bstyle\s*=\s*([\"'])((?:(?!\1).){0,400}?)\1", re.S)
R_TABULAR = re.compile(r"font-variant-numeric\s*:\s*tabular-nums")
FORMA = r"<(?:path|circle|rect|line|ellipse|polyline|polygon)\b(?:[^<>$'\n]|\$(?!\{))*?/>"
# o miolo de um ícone: o que vem logo depois de um <svg> de 24 × 24 ou das aspas de uma tabela de desenhos
R_ICONE = re.compile(rf"(?:viewBox=\\?\"0 0 24 24\\?\"[^<>]*>|[\w\"']\s*[:=]\s*(?:svg)?[\"'`])((?:{FORMA}\s*)+)(?=</svg>|[\"'`])")
R_CHAVES = re.compile(r"[{}]")
R_PX = re.compile(r"(?<![\w}$.-])\d*\.?\d+px")


def backups():
    """As cópias de shared/ nos apps, que contam uma vez só, em shared/, e o que é montado com as partes da tela."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import join_web
    import sync_shared
    return {destination for _, destination, _ in sync_shared.targets(sync_shared.load())} | join_web.outputs()


def files():
    outside = backups()
    for folder in (*SCREEN_LIST, *(f"apps/{a}/{p}" for a in sorted(os.listdir(os.path.join(ROOT, "apps"))) for p in ("app/reports", "app/services", "rootfs/app/reports", "rootfs/app/services"))):
        for root, dirs, names in os.walk(os.path.join(ROOT, folder)):
            dirs[:] = sorted(d for d in dirs if d not in ("node_modules", "vendor", "dist"))
            for n in sorted(names):
                p = os.path.join(root, n)
                rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
                if (n.endswith(EXT) and folder in SCREEN_LIST or LOOSE_ONES.match(rel)) and ".min." not in n and rel not in outside:
                    yield rel, p


def conjunto():
    """Os desenhos do shared/icons/icon-set.js."""
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import join_web
    return set(join_web.icons().values())


def icon_list(rel, text, drawings):
    """Os ícones de um arquivo que não vêm do conjunto, como os de cases()."""
    out = []
    for m in R_ICONE.finditer(text):
        if not (LOOSE_ONES.match(rel) and m.group(1).replace('\\"', '"').strip() in drawings):
            out.append(("ícone", m.group(1)[:40], m.start(1), m.group(0)))
    return out


def _is_size_ok(v):
    v = v.strip().lower()
    if not v or v.startswith(("var(", "inherit", "initial", "unset", "revert", "0", "100%", "${")):
        return None
    m = R_SIZE.match(v)
    if not m:
        return v.split()[0][:30]  # clamp, calc, small…
    num, uni = m.group(1).lstrip("0") or "0", (m.group(2) or "px")
    if num.startswith("."):
        num = "0" + num
    if uni == "px" and num in SCALE:
        return None
    return f"{num}{uni}"


def _head(cleaned, key):
    """O que vem antes de um «{»: o seletor ou o @media."""
    return " ".join(cleaned[max(cleaned.rfind(c, 0, key) for c in "{};`") + 1:key].split())


def _where(cleaned, pos):
    """O seletor da regra em volta, com o @media de fora na frente: «@media print body»."""
    parts, background = [], 0
    for m in reversed(list(R_CHAVES.finditer(cleaned, cleaned.rfind("`", 0, pos) + 1, pos))):
        background += 1 if m.group() == "}" else -1
        if background < 0:
            background = 0
            parts.insert(0, _head(cleaned, m.start()))
    return " ".join(parts)


def _destaques(cleaned):
    """As classes do número de destaque (o custo do mês, o placar, o tempo): as que têm font-variant-numeric: tabular-nums em alguma regra."""
    heads = [_head(cleaned, cleaned.rfind("{", 0, m.start())) for m in R_TABULAR.finditer(cleaned)]
    return {s.split()[-1] for c in heads for s in c.split(",") if s.split() and "." in s.split()[-1]}


def _highlight(cleaned, pos, destaques):
    a, b = cleaned.rfind("{", 0, pos), cleaned.find("}", pos)
    if 0 <= a and pos - a < 600 and 0 < b - pos < 600 and "tabular-nums" in cleaned[a:b]:
        return True
    where = _where(cleaned, pos).split()
    return bool(where) and where[-1] in destaques


def de_proposito(kind, what, where):
    """O número da regra de DE_PROPOSITO que explica o caso, ou None."""
    n = R_NUMERO.search(what)
    for i, (t, r, minimum, _) in enumerate(DE_PROPOSITO):
        if t == kind and re.search(r, where) and (not minimum or n and float(n.group()) >= minimum):
            return i
    return None


def cases(text):
    """[(tipo, o que, posição, onde)] de um arquivo."""
    cleaned = R_COMMENT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    out, destaques = [], _destaques(cleaned)
    for m in R_FONTSIZE.finditer(cleaned):
        r = _is_size_ok(m.group(1))
        if r and not _highlight(cleaned, m.start(), destaques):
            out.append(("letra", r, m.start(), _where(cleaned, m.start())))
    for m in R_FONTSIZE_ATTR.finditer(cleaned):
        r = _is_size_ok(m.group(1))
        if r:
            out.append(("letra", r, m.start(), cleaned[max(0, cleaned.rfind("<svg", 0, m.start())):m.start()]))
    for m in R_FONT.finditer(cleaned):
        t = R_SIZE_FONT.search(m.group(1))
        if t:
            r = _is_size_ok(t.group(0))
            if r and not _highlight(cleaned, m.start(), destaques):
                out.append(("letra", r, m.start(), _where(cleaned, m.start())))
    for m in R_UPPER.finditer(cleaned):
        out.append(("maiúsculas", "uppercase", m.start(), _where(cleaned, m.start())))
    for m in R_INPUT.finditer(cleaned):
        end = cleaned.find("<", m.end())
        tag = cleaned[m.start():(end if 0 < end < m.start() + 400 else m.start() + 400)]
        t = R_KIND.search(tag)
        if not t:
            continue
        if t.group(1) == "number":
            out.append(("número", 'type="number"', m.start(), tag))
        elif "switch" not in tag:
            out.append(("caixinha", 'type="checkbox"', m.start(), cleaned[m.start():m.start() + 400].split("\n")[0]))
    for m in R_RULE.finditer(cleaned):  # um quadrado (a mesma largura) é um ícone ou uma foto, não um botão com texto
        corner, height = R_CORNER.search(m.group(1)), R_CONTROL.search(m.group(1))
        if corner and height and not R_CORNER_OK.match(corner.group(1).strip()) and not re.search(rf"(?<![\w-])width\s*:\s*{re.escape(height.group(1))}", m.group(1)):
            out.append(("cantos", corner.group(1).strip(), m.start(1) + corner.start(), _where(cleaned, m.start(1) + corner.start())))
    for m in R_STYLEPX.finditer(cleaned):
        if R_PX.search(m.group(2)):
            out.append(("espaço", "style=…px", m.start(), m.group(0)))
    return out


def measure():
    """({arquivo: {"tipo|o que": [linhas]}}, quantos casos cada regra de DE_PROPOSITO explica)"""
    everything, explicados = {}, [0] * len(DE_PROPOSITO)
    drawings = conjunto()
    for rel, p in files():
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
        findings = {}
        for kind, what, pos, where in (cases(text) if rel.startswith(SCREEN_LIST) else []) + icon_list(rel, text, drawings):
            rule_def = de_proposito(kind, what, where)
            if rule_def is not None:
                explicados[rule_def] += 1
                continue
            findings.setdefault(f"{kind}|{what}", []).append(text.count("\n", 0, pos) + 1)
        if findings:
            everything[rel] = findings
    return everything, explicados


def read_base():
    if not os.path.isfile(BASE):
        return {}
    with open(BASE, encoding="utf-8") as f:
        return json.load(f).get("arquivos", {})


def write_base(countdown):
    data = {"sobre": "Os casos fora do padrão de antes da conferência (tools/style.py). Só desce: corrigiu, rode "
                      "python3 tools/style.py --base. Subir só com aprovação (--aceitar).",
             "arquivos": {a: {k: n for k, n in sorted(c.items()) if n} for a, c in sorted(countdown.items()) if any(c.values())}}
    with open(BASE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def label(key):
    kind, what = key.split("|", 1)
    return f"{NAMES[kind]} ({what})" if kind == "letra" else NAMES[kind]


def main(args):
    today, explicados = measure()
    base = read_base()
    countdown = {a: {k: len(v) for k, v in c.items()} for a, c in today.items()}
    if "--lista" in args:
        for a, c in today.items():
            for k, rows in sorted(c.items()):
                print(f"{a}: {label(k)} ×{len(rows)} · linhas {', '.join(map(str, rows[:20]))}{' …' if len(rows) > 20 else ''}")
        for (kind, _, _, why), n in zip(DE_PROPOSITO, explicados, strict=True):
            print(f"de propósito ×{n} · {NAMES[kind]}: {why}")
        return 0
    if "--aceitar" in args:
        write_base(countdown)
        print(f"tools/baselines/style.json gravado com {sum(sum(c.values()) for c in countdown.values())} casos.")
        return 0
    if "--base" in args:
        new_item = {a: {k: min(n, base.get(a, {}).get(k, 0)) for k, n in c.items()} for a, c in countdown.items()}
        rose = sum(n - new_item[a][k] for a, c in countdown.items() for k, n in c.items())
        write_base(new_item)
        print(f"tools/baselines/style.json só desceu ({sum(sum(c.values()) for c in new_item.values())} casos)."
              + (f" {rose} casos novos ficaram fora: corrija-os." if rose else ""))
        return 0
    remain = [f"{kind}, {where}" for (kind, where, _, _), n in zip(DE_PROPOSITO, explicados, strict=True) if not n]
    if remain:
        print("Padrões de tela: regra de DE_PROPOSITO (tools/style.py) que não acha mais nada; apague-a:")
        print("\n".join(f"  {s}" for s in remain))
        return 1
    new_ones, went_down = [], 0
    for a, c in today.items():
        for k, rows in sorted(c.items()):
            has = base.get(a, {}).get(k, 0)
            if len(rows) > has:
                new_ones.append((a, k, rows, has))
    for a, c in base.items():
        for k, n in c.items():
            went_down += max(0, n - countdown.get(a, {}).get(k, 0))
    if new_ones:
        print(f"Padrões de tela: {sum(len(l) - t for _, _, l, t in new_ones)} caso(s) novo(s) fora do padrão (a skill ui-standards, «Proibido»):")
        for a, k, rows, has in new_ones:
            kind = k.split("|", 1)[0]
            print(f"  {a}: {label(k)}: {len(rows)}, a base tem {has} · linhas {', '.join(map(str, rows[:30]))}")
            print(f"    → {REPAIR[kind]}")
        print("Corrija o que é novo. A base (tools/baselines/style.json) só sobe com aprovação (--aceitar).")
        return 1
    print(f"Padrões de tela: nenhum caso novo ({sum(sum(c.values()) for c in countdown.values())} antigos na base)."
          + (f" {went_down} já corrigido(s): rode python3 tools/style.py --base para a base descer." if went_down else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
