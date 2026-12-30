#!/usr/bin/env python3
"""A conferência automática dos padrões de tela (a skill ui-standards, «Proibido»).

Lê o CSS e a marcação das telas dos 8 apps e conta, em cada arquivo:

  letra        um tamanho de letra fora da escala (34 23 22 21 20 19 17 16 15 14 13.5 13 12 px), meio pixel, em, rem, pt, clamp;
               o número de destaque (a regra com font-variant-numeric: tabular-nums) fica de fora
  maiúsculas   text-transform: uppercase (título de grupo é em frase normal)
  número       <input type="number"> (as setas do navegador): o campo de texto do app com inputmode="numeric"
  caixinha     <input type="checkbox"> sem role="switch" (a caixinha quadrada do navegador): a chave do app ou o círculo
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

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(RAIZ, "tools", "baselines", "style.json")

# as pastas das telas: a de cada app e a parte comum
TELAS = ("apps/correria/web", "apps/odisseia/web", "apps/gerencia/web", "apps/inventaria/web", "apps/economia/web",
         "apps/correria/app/www", "apps/odisseia/app/www", "apps/gerencia/app/www", "apps/inventaria/app/web",
         "apps/cronologia/frontend/src", "apps/memoria/frontend/src", "apps/resolvia/frontend/src", "shared/web", "shared/lit")
EXT = (".js", ".mjs", ".css", ".html")
# o que desenha ícone e não importa o conjunto: os relatórios e os gráficos dos servidores e os arquivos soltos da shared/web. O desenho fica escrito, igual ao de lá
SOLTOS = re.compile(r"^(shared/web/[\w-]+\.js|apps/\w+/(rootfs/)?app/(reports|services)/.+\.(py|js))$")
ESCALA = {"34", "23", "22", "21", "20", "19", "17", "16", "15", "14", "13.5", "13", "12"}  # a skill ui-standards, «A escala das letras»
NOMES = {"letra": "letra fora da escala", "maiúsculas": "maiúsculas num título", "número": "campo de número com as setas",
         "caixinha": "a caixinha do navegador", "espaço": "espaço escrito na marcação (style=…px)", "ícone": "ícone fora do conjunto dos oito"}
CONSERTO = {
    "letra": "use um tamanho da escala, o do papel (a tabela da skill ui-standards)",
    "maiúsculas": "título em frase normal: ícone de 18 px + 500 14px na cor secundária",
    "número": 'campo de texto do app com inputmode="numeric"; o que não é número sai ao digitar',
    "caixinha": 'sim ou não é a chave do app (role="switch"); marcar itens é o círculo à esquerda',
    "espaço": "o vão e a letra vêm da classe do papel, nunca do style na marcação",
    "ícone": "use o do shared/icons/icon-set.js (icons.TRASH, ou {{icon trash}} no HTML); num relatório, o mesmo desenho de lá",
}

# (o tipo, onde, a partir de quantos px, o porquê). Onde: na folha de estilo, o seletor inteiro, com o @media em volta; na marcação, o elemento
DE_PROPOSITO = (
    ("maiúsculas", r"\.eyebrow$", 0, "o «OLÁ, NOME» do alto da tela"),
    ("maiúsculas", r"\.(sb-oque|ab-what|(rel-|rep-)?marca small)$", 0, "a marca CorrerIA Code, no fim do Sobre e do Relatório"),
    ("maiúsculas", r"\.(placar-cab|placar-cols span|rc-top|rc-k|fl-topo|bill-due small)$", 0,
     "a figura de cada módulo no Agora: o placar do GerencIA, o cupom do EconomIA e a folhinha do CronologIA, também no dia de cada conta"),
    ("maiúsculas", r"#(f-ticker|rn-code|re-code)$", 0, "o código que se digita (a ação na bolsa, o cômodo) aparece como fica guardado"),
    ("maiúsculas", r"::first-letter$", 0, "só a primeira letra da frase"),
    ("letra", r"(^|\s)(body\.cheia|\.painel|\.full-memo|\.pn-)", 24, "a Tela cheia, na TV ou no tablet da parede: lida de longe"),
    ("letra", r"\.longo( b)?$", 0, "o número de três algarismos dentro de um anel"),
    ("letra", r"\.(ink|sticker b|folha-t)$", 24, "a letra à mão do papel (Caveat), miúda para o tamanho dela"),
    ("letra", r"\.tag-value$", 0, "o valor na etiqueta do Agora do InventarIA: do tamanho que cabe nela, com os algarismos juntos"),
    ("letra", r"\.fmt\.big$", 0, "o texto grande de uma folha: acompanha a letra do papel, seja qual for"),
    ("letra", r"@media print", 0, "a folha impressa, em pontos"),
    ("letra", r'^<svg class="app-ic"', 0, "a letra desenhada dentro do ícone do app, na medida do desenho"),
    ("caixinha", r'class="([^"]* )?circle"|><span class="(pk|mk)"', 0, "o círculo de marcar itens, que é uma caixa desenhada"),
)

R_COMENTARIO = re.compile(r"(?<![\w\"'/*])/\*.*?\*/", re.S)  # não o «image/*» de um accept
R_FONTSIZE = re.compile(r"font-size\s*:\s*([^;}\"'`\n]+)")
R_FONTSIZE_ATTR = re.compile(r"font-size\s*=\s*[\"']([^\"']+)[\"']")
R_FONT = re.compile(r"(?<![-\w.])font\s*:\s*([^;}\"'`\n{]+)")
R_TAMANHO = re.compile(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em|pt|%)?(?![\w%])")
R_TAMANHO_FONT = re.compile(r"(?<![\w.#-])(\d*\.?\d+)(px|rem|em|pt|%)(?=\s|/|$|,)")
R_UPPER = re.compile(r"text-transform\s*:\s*uppercase")
R_INPUT = re.compile(r"<input\b")
R_TIPO = re.compile(r"type\s*=\s*[\"']?(number|checkbox)\b")
R_NUMERO = re.compile(r"\d+(\.\d+)?")
R_STYLEPX = re.compile(r"\bstyle\s*=\s*([\"'])((?:(?!\1).){0,400}?)\1", re.S)
R_TABULAR = re.compile(r"font-variant-numeric\s*:\s*tabular-nums")
FORMA = r"<(?:path|circle|rect|line|ellipse|polyline|polygon)\b(?:[^<>$'\n]|\$(?!\{))*?/>"
# o miolo de um ícone: o que vem logo depois de um <svg> de 24 × 24 ou das aspas de uma tabela de desenhos
R_ICONE = re.compile(rf"(?:viewBox=\\?\"0 0 24 24\\?\"[^<>]*>|[\w\"']\s*[:=]\s*(?:svg)?[\"'`])((?:{FORMA}\s*)+)(?=</svg>|[\"'`])")
R_CHAVES = re.compile(r"[{}]")
R_PX = re.compile(r"(?<![\w}$.-])\d*\.?\d+px")


def copias():
    """As cópias de shared/ nos apps, que contam uma vez só, em shared/, e o que é montado com as partes da tela."""
    sys.path.insert(0, os.path.join(RAIZ, "tools"))
    import join_web
    import sync_shared
    return {destino for _, destino, _ in sync_shared.targets(sync_shared.load())} | join_web.outputs()


def arquivos():
    fora = copias()
    for pasta in (*TELAS, *(f"apps/{a}/{p}" for a in sorted(os.listdir(os.path.join(RAIZ, "apps"))) for p in ("app/reports", "app/services", "rootfs/app/reports", "rootfs/app/services"))):
        for raiz, dirs, nomes in os.walk(os.path.join(RAIZ, pasta)):
            dirs[:] = sorted(d for d in dirs if d not in ("node_modules", "vendor", "dist"))
            for n in sorted(nomes):
                p = os.path.join(raiz, n)
                rel = os.path.relpath(p, RAIZ).replace(os.sep, "/")
                if (n.endswith(EXT) and pasta in TELAS or SOLTOS.match(rel)) and ".min." not in n and rel not in fora:
                    yield rel, p


def conjunto():
    """Os desenhos do shared/icons/icon-set.js."""
    sys.path.insert(0, os.path.join(RAIZ, "tools"))
    import join_web
    return set(join_web.icons().values())


def icones(rel, texto, desenhos):
    """Os ícones de um arquivo que não vêm do conjunto, como os de casos()."""
    out = []
    for m in R_ICONE.finditer(texto):
        if not (SOLTOS.match(rel) and m.group(1).replace('\\"', '"').strip() in desenhos):
            out.append(("ícone", m.group(1)[:40], m.start(1), m.group(0)))
    return out


def _tamanho_ok(v):
    v = v.strip().lower()
    if not v or v.startswith(("var(", "inherit", "initial", "unset", "revert", "0", "100%", "${")):
        return None
    m = R_TAMANHO.match(v)
    if not m:
        return v.split()[0][:30]  # clamp, calc, small…
    num, uni = m.group(1).lstrip("0") or "0", (m.group(2) or "px")
    if num.startswith("."):
        num = "0" + num
    if uni == "px" and num in ESCALA:
        return None
    return f"{num}{uni}"


def _cabeca(limpo, chave):
    """O que vem antes de um «{»: o seletor ou o @media."""
    return " ".join(limpo[max(limpo.rfind(c, 0, chave) for c in "{};`") + 1:chave].split())


def _onde(limpo, pos):
    """O seletor da regra em volta, com o @media de fora na frente: «@media print body»."""
    partes, fundo = [], 0
    for m in reversed(list(R_CHAVES.finditer(limpo, limpo.rfind("`", 0, pos) + 1, pos))):
        fundo += 1 if m.group() == "}" else -1
        if fundo < 0:
            fundo = 0
            partes.insert(0, _cabeca(limpo, m.start()))
    return " ".join(partes)


def _destaques(limpo):
    """As classes do número de destaque (o custo do mês, o placar, o tempo): as que têm font-variant-numeric: tabular-nums em alguma regra."""
    cabecas = [_cabeca(limpo, limpo.rfind("{", 0, m.start())) for m in R_TABULAR.finditer(limpo)]
    return {s.split()[-1] for c in cabecas for s in c.split(",") if s.split() and "." in s.split()[-1]}


def _destaque(limpo, pos, destaques):
    a, b = limpo.rfind("{", 0, pos), limpo.find("}", pos)
    if 0 <= a and pos - a < 600 and 0 < b - pos < 600 and "tabular-nums" in limpo[a:b]:
        return True
    onde = _onde(limpo, pos).split()
    return bool(onde) and onde[-1] in destaques


def de_proposito(tipo, oque, onde):
    """O número da regra de DE_PROPOSITO que explica o caso, ou None."""
    n = R_NUMERO.search(oque)
    for i, (t, r, minimo, _) in enumerate(DE_PROPOSITO):
        if t == tipo and re.search(r, onde) and (not minimo or n and float(n.group()) >= minimo):
            return i
    return None


def casos(texto):
    """[(tipo, o que, posição, onde)] de um arquivo."""
    limpo = R_COMENTARIO.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), texto)
    out, destaques = [], _destaques(limpo)
    for m in R_FONTSIZE.finditer(limpo):
        r = _tamanho_ok(m.group(1))
        if r and not _destaque(limpo, m.start(), destaques):
            out.append(("letra", r, m.start(), _onde(limpo, m.start())))
    for m in R_FONTSIZE_ATTR.finditer(limpo):
        r = _tamanho_ok(m.group(1))
        if r:
            out.append(("letra", r, m.start(), limpo[max(0, limpo.rfind("<svg", 0, m.start())):m.start()]))
    for m in R_FONT.finditer(limpo):
        t = R_TAMANHO_FONT.search(m.group(1))
        if t:
            r = _tamanho_ok(t.group(0))
            if r and not _destaque(limpo, m.start(), destaques):
                out.append(("letra", r, m.start(), _onde(limpo, m.start())))
    for m in R_UPPER.finditer(limpo):
        out.append(("maiúsculas", "uppercase", m.start(), _onde(limpo, m.start())))
    for m in R_INPUT.finditer(limpo):
        fim = limpo.find("<", m.end())
        tag = limpo[m.start():(fim if 0 < fim < m.start() + 400 else m.start() + 400)]
        t = R_TIPO.search(tag)
        if not t:
            continue
        if t.group(1) == "number":
            out.append(("número", 'type="number"', m.start(), tag))
        elif "switch" not in tag:
            out.append(("caixinha", 'type="checkbox"', m.start(), limpo[m.start():m.start() + 400].split("\n")[0]))
    for m in R_STYLEPX.finditer(limpo):
        if R_PX.search(m.group(2)):
            out.append(("espaço", "style=…px", m.start(), m.group(0)))
    return out


def medir():
    """({arquivo: {"tipo|o que": [linhas]}}, quantos casos cada regra de DE_PROPOSITO explica)"""
    tudo, explicados = {}, [0] * len(DE_PROPOSITO)
    desenhos = conjunto()
    for rel, p in arquivos():
        with open(p, encoding="utf-8", errors="replace") as f:
            texto = f.read()
        achados = {}
        for tipo, oque, pos, onde in (casos(texto) if rel.startswith(TELAS) else []) + icones(rel, texto, desenhos):
            regra = de_proposito(tipo, oque, onde)
            if regra is not None:
                explicados[regra] += 1
                continue
            achados.setdefault(f"{tipo}|{oque}", []).append(texto.count("\n", 0, pos) + 1)
        if achados:
            tudo[rel] = achados
    return tudo, explicados


def ler_base():
    if not os.path.isfile(BASE):
        return {}
    with open(BASE, encoding="utf-8") as f:
        return json.load(f).get("arquivos", {})


def gravar_base(contagem):
    dados = {"sobre": "Os casos fora do padrão de antes da conferência (tools/style.py). Só desce: corrigiu, rode "
                      "python3 tools/style.py --base. Subir só com aprovação (--aceitar).",
             "arquivos": {a: {k: n for k, n in sorted(c.items()) if n} for a, c in sorted(contagem.items()) if any(c.values())}}
    with open(BASE, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
        f.write("\n")


def rotulo(chave):
    tipo, oque = chave.split("|", 1)
    return f"{NOMES[tipo]} ({oque})" if tipo == "letra" else NOMES[tipo]


def main(args):
    hoje, explicados = medir()
    base = ler_base()
    contagem = {a: {k: len(v) for k, v in c.items()} for a, c in hoje.items()}
    if "--lista" in args:
        for a, c in hoje.items():
            for k, linhas in sorted(c.items()):
                print(f"{a}: {rotulo(k)} ×{len(linhas)} · linhas {', '.join(map(str, linhas[:20]))}{' …' if len(linhas) > 20 else ''}")
        for (tipo, _, _, porque), n in zip(DE_PROPOSITO, explicados, strict=True):
            print(f"de propósito ×{n} · {NOMES[tipo]}: {porque}")
        return 0
    if "--aceitar" in args:
        gravar_base(contagem)
        print(f"tools/baselines/style.json gravado com {sum(sum(c.values()) for c in contagem.values())} casos.")
        return 0
    if "--base" in args:
        novo = {a: {k: min(n, base.get(a, {}).get(k, 0)) for k, n in c.items()} for a, c in contagem.items()}
        subiu = sum(n - novo[a][k] for a, c in contagem.items() for k, n in c.items())
        gravar_base(novo)
        print(f"tools/baselines/style.json só desceu ({sum(sum(c.values()) for c in novo.values())} casos)."
              + (f" {subiu} casos novos ficaram fora: corrija-os." if subiu else ""))
        return 0
    sobram = [f"{tipo}, {onde}" for (tipo, onde, _, _), n in zip(DE_PROPOSITO, explicados, strict=True) if not n]
    if sobram:
        print("Padrões de tela: regra de DE_PROPOSITO (tools/style.py) que não acha mais nada; apague-a:")
        print("\n".join(f"  {s}" for s in sobram))
        return 1
    novos, desceu = [], 0
    for a, c in hoje.items():
        for k, linhas in sorted(c.items()):
            tem = base.get(a, {}).get(k, 0)
            if len(linhas) > tem:
                novos.append((a, k, linhas, tem))
    for a, c in base.items():
        for k, n in c.items():
            desceu += max(0, n - contagem.get(a, {}).get(k, 0))
    if novos:
        print(f"Padrões de tela: {sum(len(l) - t for _, _, l, t in novos)} caso(s) novo(s) fora do padrão (a skill ui-standards, «Proibido»):")
        for a, k, linhas, tem in novos:
            tipo = k.split("|", 1)[0]
            print(f"  {a}: {rotulo(k)}: {len(linhas)}, a base tem {tem} · linhas {', '.join(map(str, linhas[:30]))}")
            print(f"    → {CONSERTO[tipo]}")
        print("Corrija o que é novo. A base (tools/baselines/style.json) só sobe com aprovação (--aceitar).")
        return 1
    print(f"Padrões de tela: nenhum caso novo ({sum(sum(c.values()) for c in contagem.values())} antigos na base)."
          + (f" {desceu} já corrigido(s): rode python3 tools/style.py --base para a base descer." if desceu else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
