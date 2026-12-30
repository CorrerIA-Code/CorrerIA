"""A cobertura da tela (o JavaScript) pelos testes que a desenham no Chromium (Playwright). Igual em todos os apps em Python da família; quem junta e
imprime é o tools/screen_coverage.py de cada app.

Com COBERTURA_TELA=<pasta> no ambiente, ligar faz cada página que os testes abrem (Browser.new_page e BrowserContext.new_page, na API síncrona e na
assíncrona do Playwright) ligar a cobertura precisa do V8 pelo CDP (Profiler.startPreciseCoverage com callCount e detailed). Ao fechar a página (ou o
contexto, o navegador, o Playwright) e antes de ela trocar de documento (goto, reload, go_back, go_forward, set_content: o V8 não guarda a conta do
script de antes), a cobertura de cada script dela vai para <pasta>/<pid>-<n>.json, e o código de cada script, uma vez só, para
<pasta>/fontes/<hash>.js. Sem a variável, nada muda.

juntar junta as páginas de todos os testes e conta, em cada arquivo da tela, como o c8 e o node --test contam:
- funções: as do V8 (menos o próprio script); coberta se alguma página a chamou;
- caminhos: os blocos do V8 (cada função, cada lado de um if, de um ?: de um ||, um laço, o resto depois de um return);
  coberto se alguma página passou por ele;
- linhas: as linhas com código (sem as vazias e as só de comentário); coberta se alguma página passou por ela.
"""
import argparse
import bisect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest

_FOLDER = None
_OPEN_ONES = {}  # id(página) -> [página, sessão CDP, {scriptId: script}] (a API síncrona)
_OPEN_ONES_A = {}  # o mesmo, na API assíncrona
_LOCK = threading.Lock()
_N = [0]
_SOURCES = set()  # os hashes já gravados em fontes/
_ENABLE = ("Debugger.enable", None), ("Debugger.setSkipAllPauses", {"skip": True}), ("Profiler.enable", None), \
    ("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
# ir para outro endereço (e recarregar) troca o documento: o V8 não guarda a conta do script de antes, que é colhida já
_SWAPPING = ("goto", "reload", "go_back", "go_forward", "set_content")


def enable(folder=None):
    """Liga a cobertura nas páginas que forem abertas daqui em diante (uma vez só por processo)."""
    global _FOLDER
    folder = folder or os.environ.get("COBERTURA_TELA")
    if not folder or _FOLDER:
        return
    _FOLDER = os.path.abspath(folder)
    os.makedirs(os.path.join(_FOLDER, "fontes"), exist_ok=True)
    _SOURCES.update(f[:-3] for f in os.listdir(os.path.join(_FOLDER, "fontes")))
    _enable_sync()
    _enable_async()


def _enable_sync():
    from playwright.sync_api import Browser, BrowserContext, Page, Playwright

    def new_one(orig):
        def add_new_page(self, *a, **kw):
            pg = orig(self, *a, **kw)
            _start(pg)
            return pg
        return add_new_page

    def before(orig, pages, close=True):
        def harvest_before(self, *a, **kw):
            for pg in pages(self):
                _store(pg, close)
            return orig(self, *a, **kw)
        return harvest_before

    Browser.new_page = new_one(Browser.new_page)
    BrowserContext.new_page = new_one(BrowserContext.new_page)
    Page.close = before(Page.close, lambda pg: [pg])
    BrowserContext.close = before(BrowserContext.close, lambda ctx: list(ctx.pages))
    Browser.close = before(Browser.close, lambda nav: [pg for ctx in nav.contexts for pg in ctx.pages])
    Playwright.stop = before(Playwright.stop, lambda _pw: [pair[0] for pair in list(_OPEN_ONES.values())])
    for m in _SWAPPING:
        setattr(Page, m, before(getattr(Page, m), lambda pg: [pg], close=False))


def _enable_async():
    """O mesmo na API assíncrona do Playwright (os testes de tela do InventarIA e do EconomIA)."""
    from playwright.async_api import Browser, BrowserContext, Page, Playwright

    def new_one(orig):
        async def add_new_page(self, *a, **kw):
            pg = await orig(self, *a, **kw)
            await _start_to(pg)
            return pg
        return add_new_page

    def before(orig, pages, close=True):
        async def harvest_before(self, *a, **kw):
            for pg in pages(self):
                await _store_the(pg, close)
            return await orig(self, *a, **kw)
        return harvest_before

    Browser.new_page = new_one(Browser.new_page)
    BrowserContext.new_page = new_one(BrowserContext.new_page)
    Page.close = before(Page.close, lambda pg: [pg])
    BrowserContext.close = before(BrowserContext.close, lambda ctx: list(ctx.pages))
    Browser.close = before(Browser.close, lambda nav: [pg for ctx in nav.contexts for pg in ctx.pages])
    Playwright.stop = before(Playwright.stop, lambda _pw: [pair[0] for pair in list(_OPEN_ONES_A.values())])
    for m in _SWAPPING:
        setattr(Page, m, before(getattr(Page, m), lambda pg: [pg], close=False))


def _start(pg):
    try:
        cdp = pg.context.new_cdp_session(pg)
        scripts = {}
        cdp.on("Debugger.scriptParsed", lambda e: scripts.__setitem__(e["scriptId"], e))
        for method, params in _ENABLE:
            cdp.send(method, params)
        _OPEN_ONES[id(pg)] = [pg, cdp, scripts]
    except Exception:  # noqa: BLE001 (um navegador sem o CDP, como o Firefox: fica sem a medida)
        pass


async def _start_to(pg):
    try:
        cdp = await pg.context.new_cdp_session(pg)
        scripts = {}
        cdp.on("Debugger.scriptParsed", lambda e: scripts.__setitem__(e["scriptId"], e))
        for method, params in _ENABLE:
            await cdp.send(method, params)
        _OPEN_ONES_A[id(pg)] = [pg, cdp, scripts]
    except Exception:  # noqa: BLE001
        pass


def _store(pg, close=True):
    """Colhe a cobertura da página até agora (e, fechando, esquece a página). A conta do V8 recomeça a cada colheita."""
    pair = _OPEN_ONES.pop(id(pg), None) if close else _OPEN_ONES.get(id(pg))
    if not pair or pg.is_closed():
        return
    _, cdp, scripts = pair
    try:
        coverage = cdp.send("Profiler.takePreciseCoverage")["result"]
    except Exception:  # noqa: BLE001
        return
    sources = {}
    for sid in _still_missing(coverage, scripts):
        try:
            sources[sid] = cdp.send("Debugger.getScriptSource", {"scriptId": sid})["scriptSource"]
        except Exception:  # noqa: BLE001
            pass
    _write(coverage, scripts, sources)


async def _store_the(pg, close=True):
    pair = _OPEN_ONES_A.pop(id(pg), None) if close else _OPEN_ONES_A.get(id(pg))
    if not pair or pg.is_closed():
        return
    _, cdp, scripts = pair
    try:
        coverage = (await cdp.send("Profiler.takePreciseCoverage"))["result"]
    except Exception:  # noqa: BLE001
        return
    sources = {}
    for sid in _still_missing(coverage, scripts):
        try:
            sources[sid] = (await cdp.send("Debugger.getScriptSource", {"scriptId": sid}))["scriptSource"]
        except Exception:  # noqa: BLE001
            pass
    _write(coverage, scripts, sources)


def _from_screen(s, scripts):
    """(endereço, hash) de um script da página que conta (os de um endereço http); senão None."""
    info = scripts.get(s["scriptId"]) or {}
    url = s.get("url") or info.get("url") or ""
    return (url, info["hash"]) if url.startswith("http") and info.get("hash") else None


def _still_missing(coverage, scripts):
    """Os scripts cujo código ainda não está em fontes/."""
    return [s["scriptId"] for s in coverage if (x := _from_screen(s, scripts)) and x[1] not in _SOURCES]


def _write(coverage, scripts, sources):
    exit_ = []
    for s in coverage:
        x = _from_screen(s, scripts)
        if not x:
            continue
        url, h = x
        if h not in _SOURCES:
            if s["scriptId"] not in sources:
                continue
            full_path = os.path.join(_FOLDER, "fontes", h + ".js")
            with open(full_path + ".tmp", "w", encoding="utf-8", newline="", errors="surrogatepass") as f:
                f.write(sources[s["scriptId"]])
            os.replace(full_path + ".tmp", full_path)
            _SOURCES.add(h)
        info = scripts.get(s["scriptId"]) or {}
        exit_.append({"url": url, "fonte": h, "linha0": info.get("startLine", 0), "coluna0": info.get("startColumn", 0),
                      **_summarize(s["functions"])})
    if not exit_:
        return
    with _LOCK:
        _N[0] += 1
        n = _N[0]
    with open(os.path.join(_FOLDER, f"{os.getpid()}-{n}.json"), "w", encoding="utf-8") as f:
        json.dump(exit_, f)


def _summarize(functions):
    """De uma página: os trechos cobertos (o bloco mais de dentro com contagem > 0), os blocos e as funções."""
    bands, blocks, fn = [], set(), []
    for i, f in enumerate(functions):
        for r in f["ranges"]:
            bands.append((r["startOffset"], r["endOffset"], r["count"]))
            blocks.add((r["startOffset"], r["endOffset"]))
        r0 = f["ranges"][0]
        if i or r0["startOffset"]:  # a primeira é o script todo
            fn.append([r0["startOffset"], r0["endOffset"], f["functionName"], 1 if r0["count"] else 0])
    return {"cobertos": _render(bands), "blocos": sorted(blocks), "funcoes": fn}


def _render(bands):
    """Os trechos onde o bloco mais de dentro tem contagem > 0 (os blocos de uma página se aninham)."""
    bands.sort(key=lambda r: (r[0], -r[1]))
    out, battery, pos = [], [], 0

    def until(end):
        nonlocal pos
        if end > pos and battery and battery[-1][1] > 0:
            if out and out[-1][1] == pos:
                out[-1][1] = end
            else:
                out.append([pos, end])
        pos = max(pos, end)

    for ini, end, n in bands:
        while battery and battery[-1][0] <= ini:
            until(battery[-1][0])
            battery.pop()
        until(ini)
        battery.append((end, n))
    while battery:
        until(battery[-1][0])
        battery.pop()
    return out


# ---------------------------------------------------------------------------------------------------------------------
# juntar e imprimir (o tools/screen_coverage.py de cada app)

def _unite(excerpts):
    excerpts.sort()
    out = []
    for a, b in excerpts:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _code_lines(source):
    """[(número da linha no script, começo, fim)] das linhas com código, em unidades UTF-16 (as posições do V8)."""
    out, pos, comment = [], 0, False
    for i, row in enumerate(source.split("\n")):
        size = len(row) + sum(1 for c in row if ord(c) > 0xFFFF)
        t = row.strip()
        comment_only = comment or t.startswith("//") or t.startswith("/*")
        if t.startswith("/*") and "*/" not in t:
            comment = True
        if comment and "*/" in t:
            comment = False
            comment_only = t.endswith("*/")
        if t and not comment_only:
            left = len(row) - len(row.lstrip())
            dir_ = len(row.rstrip())
            u = lambda k: k + sum(1 for c in row[:k] if ord(c) > 0xFFFF)  # noqa: E731
            out.append((i, pos + u(left), pos + u(dir_)))
        pos += size + 1
    return out


def _da_biblioteca(source):
    """[(começo, fim)] do que o esbuild trouxe de uma biblioteca (o Lit, na web/vendor): não é código do app, e não conta. Ele escreve o nome de cada
    arquivo numa linha de comentário."""
    out, pos, ini = [], 0, None
    for row in source.split("\n"):
        if re.match(r"\s*// \S+\.js$", row):
            if ini is not None:
                out.append((ini, pos))
            ini = pos if "/vendor/" in row else None
        pos += len(row.encode("utf-16-le", "surrogatepass")) // 2 + 1
    return out + ([(ini, pos)] if ini is not None else [])


def do_merge(folder, targets):
    """alvos: [(nome, padrão do endereço do script (re), caminho do arquivo no disco ou None)].
    Devolve {nome: {linhas: [total, cobertas], caminhos: [...], funcoes: [...], faltam_linhas: [n...],
    faltam_funcoes: [(linha, nome)], faltam_caminhos: [linha...], versoes: quantas versões do arquivo}}."""
    chunks = {}  # (nome, fonte, linha0, coluna0) -> {cobertos, blocos, funcoes}
    for file in sorted(os.listdir(folder) if os.path.isdir(folder) else []):
        if not file.endswith(".json"):
            continue
        with open(os.path.join(folder, file), encoding="utf-8") as f:
            for s in json.load(f):
                full_path = re.sub(r"[?#].*", "", s["url"])
                full_path = re.sub(r"^https?://[^/]+", "", full_path)
                for name, default_value, _ in targets:
                    if re.search(default_value, full_path):
                        p = chunks.setdefault((name, s["fonte"], s["linha0"], s["coluna0"]),
                                               {"cobertos": [], "blocos": set(), "funcoes": {}})
                        p["cobertos"].extend(s["cobertos"])
                        p["blocos"].update(map(tuple, s["blocos"]))
                        for a, b, fn, call in s["funcoes"]:
                            p["funcoes"][(a, b)] = (fn, call or p["funcoes"].get((a, b), ("", 0))[1])
                        break
    # o arquivo mudou no meio (alguém mexendo na tela enquanto os testes rodavam): vale só a versão que está no disco
    for name, _, full_path in targets:
        try:
            with open(full_path, encoding="utf-8", newline="") as f:
                disco = f.read()
        except (OSError, TypeError):
            continue
        mine_list = [k for k in chunks if k[0] == name]
        equal = []
        for k in mine_list:
            with open(os.path.join(folder, "fontes", k[1] + ".js"), encoding="utf-8", newline="", errors="surrogatepass") as f:
                if f.read() in disco:
                    equal.append(k)
        if equal and len(equal) < len(mine_list):
            for k in mine_list:
                if k not in equal:
                    del chunks[k]
    res = {}
    for name, _, _ in targets:
        r = res[name] = {"linhas": [0, 0], "caminhos": [0, 0], "funcoes": [0, 0], "faltam_linhas": set(),
                         "faltam_funcoes": [], "faltam_caminhos": [], "versoes": 0}
        for (n, h, row0, _column0), p in chunks.items():
            if n != name:
                continue
            r["versoes"] += 1
            with open(os.path.join(folder, "fontes", h + ".js"), encoding="utf-8", newline="", errors="surrogatepass") as f:
                source = f.read()
            outside = _da_biblioteca(source)
            nosso = lambda a, outside=outside: not any(x <= a < y for x, y in outside)  # noqa: E731
            rows = [x for x in _code_lines(source) if nosso(x[1])]
            starts = [a for _, a, _ in rows]
            cob = _unite(p["cobertos"])
            start_coverage = [a for a, _ in cob]

            def covered(a, b):  # algum pedaço de [a, b) coberto
                k = bisect.bisect_right(start_coverage, a) - 1
                if k >= 0 and cob[k][1] > a:
                    return True
                k += 1
                return k < len(cob) and cob[k][0] < b

            def line_of(pos):
                return row0 + rows[max(0, bisect.bisect_right(starts, pos) - 1)][0] + 1 if rows else row0 + 1

            for i, a, b in rows:
                r["linhas"][0] += 1
                if covered(a, b):
                    r["linhas"][1] += 1
                else:
                    r["faltam_linhas"].add(row0 + i + 1)
            size = len(source.encode("utf-16-le", "surrogatepass")) // 2
            for a, b in p["blocos"]:
                if (a == 0 and b >= size - 1) or not nosso(a):
                    continue  # o script todo, ou a biblioteca
                r["caminhos"][0] += 1
                if covered(a, a + 1):
                    r["caminhos"][1] += 1
                else:
                    r["faltam_caminhos"].append(line_of(a))
            for (a, b), (fn, call) in sorted(p["funcoes"].items()):
                if not nosso(a):
                    continue
                r["funcoes"][0] += 1
                r["funcoes"][1] += call
                if not call:
                    r["faltam_funcoes"].append((line_of(a), fn or "(sem nome)"))
    return res


def _pct(pair):
    return 100 * pair[1] / pair[0] if pair[0] else 100.0


def _ranges(ns):
    ns, out = sorted(ns), []
    for n in ns:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(f"{a}" if a == b else f"{a}-{b}" for a, b in out)


def print_page(res, rows=False, functions=False, summary=""):
    """A tabela (e, com linhas ou funcoes, o que falta); devolve o menor % entre linhas, caminhos e funções."""
    print(f"{'arquivo':<14} {'linhas':>18} {'caminhos':>18} {'funções':>18}")
    smaller = 100.0
    for name, r in res.items():
        cols = []
        for k in ("linhas", "caminhos", "funcoes"):
            cols.append(f"{r[k][1]:>6}/{r[k][0]:<6} {_pct(r[k]):5.1f}%")
            smaller = min(smaller, _pct(r[k]))
        print(f"{name:<14} " + " ".join(f"{c:>18}" for c in cols) + (f"  ({r['versoes']} versões)" if r["versoes"] > 1 else ""))
        if not r["versoes"]:
            print(f"  {name}: nenhuma página carregou este arquivo")
            smaller = 0.0
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("### Cobertura da tela (JavaScript)\n\n| arquivo | linhas | caminhos | funções |\n|---|---:|---:|---:|\n")
            for name, r in res.items():
                f.write(f"| {name} | " + " | ".join(f"{r[k][1]}/{r[k][0]} ({_pct(r[k]):.1f}%)" for k in ("linhas", "caminhos", "funcoes")) + " |\n")
            f.write("\n")
    for name, r in res.items():
        if rows and r["faltam_linhas"]:
            print(f"\n{name}, linhas sem teste: {_ranges(r['faltam_linhas'])}")
        if rows and r["faltam_caminhos"]:
            print(f"\n{name}, caminhos sem teste (a linha onde começam): {_ranges(set(r['faltam_caminhos']))}")
        if functions and r["faltam_funcoes"]:
            print(f"\n{name}, funções sem teste: " + ", ".join(f"{fn}:{n}" for n, fn in sorted(r["faltam_funcoes"])))
    return smaller


# ---------------------------------------------------------------------------------------------------------------------
# o comando (o tools/screen_coverage.py de cada app)

def run_unittest(root):
    """Para quem tem os testes da tela no unittest: roda os que casam com o padrão, neste processo."""
    def run(folder, asked):
        os.environ["COBERTURA_TELA"] = folder
        enable(folder)
        suite = unittest.defaultTestLoader.discover(os.path.join(root, "tests"), pattern=asked.pattern, top_level_dir=root)
        r = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
        print(f"{r.testsRun} testes, {len(r.failures) + len(r.errors)} com falha")
        return bool(r.failures or r.errors)
    return run


def run_visuals(root):
    """Para quem tem a tela nos visuais: roda o tests/e2e/run.sh, com todos ou só os nomes pedidos."""
    def run(folder, asked):
        env = dict(os.environ, COBERTURA_TELA=folder, E2E_TMP=os.path.join(folder, "e2e"))
        return subprocess.call(["bash", "tests/e2e/run.sh", *asked.names], cwd=root, env=env) != 0
    return run


def report(targets, run, arrange=None):
    """Mede (ou, com o --juntar, só junta o que os testes já mediram), mostra a tabela e sai com 1 quando um teste falha ou fica abaixo do mínimo. targets: os do
    do_merge; run(pasta, o que se pediu): roda os testes e diz se algum falhou; arrange(pasta): uma cópia do que foi medido, arrumada para os targets."""
    ap = argparse.ArgumentParser()
    ap.add_argument("names", metavar="nomes", nargs="*", help="só esses visuais, onde a tela é medida por eles")
    ap.add_argument("--padrao", dest="pattern", default="test_screen*.py")
    ap.add_argument("--linhas", dest="rows", action="store_true")
    ap.add_argument("--funcoes", dest="functions", action="store_true")
    ap.add_argument("--minimo", dest="minimum", type=float, default=0)
    ap.add_argument("--juntar", dest="measured", default="")
    ap.add_argument("--resumo", dest="summary", default="")
    asked = ap.parse_args()
    folder = asked.measured or tempfile.mkdtemp(prefix="cobertura-tela-")
    arranged = folder
    try:
        failed = not asked.measured and run(folder, asked)
        arranged = arrange(folder) if arrange else folder
        smaller = print_page(do_merge(arranged, targets), asked.rows, asked.functions, asked.summary)
    finally:  # também quando algo quebra no meio: nada fica na pasta temporária
        for used in {folder, arranged} - {asked.measured}:
            shutil.rmtree(used, ignore_errors=True)
    if failed:
        sys.exit("Algum teste da tela falhou (acima).")
    if smaller < asked.minimum:
        sys.exit(f"Cobertura da tela {smaller:.1f}% abaixo do mínimo de {asked.minimum:g}%.")


enable()
