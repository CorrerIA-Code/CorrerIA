"""Rodada ao vivo da busca de itens do EconomIA: roda à mão, nunca no CI (pede às lojas de verdade).

    python tests/simulation/live_run.py --cep 01001-000 [--saida PASTA] [--itens 40] [--setor limpeza] [--vtex nome=https://site]

Só as lojas com busca no site (sem IA): as redes conhecidas da tabela das lojas (store_list.CHAINS) que passam no
mesmo teste do app (testa_site: o robots.txt deixa e o site é VTEX) e atendem o CEP, e as que vierem em --vtex. A Shopee e
o AliExpress pedem as chaves de quem usa, que só ficam no servidor: aqui não são consultados (o relatório diz isso).

Cada item do items.json passa pelo caminho de verdade (direct_search com a busca solta, merge_categories, item_offers), e
um juiz à parte (gerador.mesmo_tipo) diz se o que o app escolheu é do tipo do item. O CEP vem só pela linha de comando:
não fica em arquivo do repositório. As respostas das lojas ficam guardadas em <saida>/cache (a segunda rodada não pede de
novo), e o relatório sai em <saida>/relatorio_<data>.json e .md.

Educado com as lojas: no máximo --conc pedidos ao mesmo tempo (4), uma pausa entre eles e o robots.txt de cada site.
"""
import argparse
import concurrent.futures
import contextlib
import hashlib
import json
import os
import re
import statistics
import sys
import tempfile
import threading
import time
import urllib.parse
from collections import Counter
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.dirname(HERE)
APP = os.path.join(os.path.dirname(TESTS), "app")
if TESTS not in sys.path:
    sys.path.insert(0, TESTS)

from support import SERVER_MODULES  # noqa: E402
import facade  # noqa: E402
from simulation import generator as G  # noqa: E402

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402

PHARMACIES = {"raia", "drogasil", "pague menos", "nissei", "panvel", "catarinense", "sao joao", "farmasesi", "sesi"}
PET = {"cobasi", "petz"}
CATS = ("mercados", "farmacias", "petshops")
NO_KEY = ("Shopee", "AliExpress", "Mercado Livre")  # pedem as chaves de quem usa: só no servidor
KIT = 3  # o preço por medida acima de 3 vezes a mediana do tipo: kit ou caixa
FLAGS = {
    "sem_resultado": "nenhuma loja trouxe nada que o app aceitasse",
    "sem_mesmo_tipo": "o app aceitou produtos, mas nenhum do tipo do item",
    "so_parecido": "só parecidos (a busca solta), em todas as lojas",
    "tipo_errado": "o preço escolhido numa loja (que conta no mais barato e na economia) é de outro tipo de produto",
    "outro_tipo_a_parte": "um produto de outro tipo aparece à parte (sem tamanho ou fora do comum) numa loja",
    "armadilha_aceita": "o preço escolhido é uma armadilha do catálogo (outro produto com uma palavra do item)",
    "preco_de_kit": "o preço por medida escolhido passa de 3 vezes a mediana do tipo (kit ou caixa no lugar do avulso)",
    "tamanho_desconhecido": "o preço escolhido (que conta) é de um produto sem tamanho no nome",
    "uma_fonte": "o tipo do item em uma só loja",
    "perdeu": "a loja mostrou o tipo do item e o app não aceitou nenhum",
    "sem_atacado": "a loja mostrou a embalagem grande do tipo e ela não está no Comparar tamanhos",
    "erro_interno": "a busca do app quebrou numa loja (exceção no busca_direta: a loja fica sem preço para o item)",
    "economia_inflada": "a economia compara preços do mesmo tamanho com o mais caro passando de 2,5 vezes o mais barato",
}


def load_server(data):
    """O server.py do repositório, com a pasta de dados da rodada (sem tocar na do app) e sem o Home Assistant."""
    os.makedirs(data, exist_ok=True)
    os.environ.update({"OFERTAS_DATA": data, "OFERTAS_MEDIA": os.path.join(data, "media"), "OFERTAS_SHARE": os.path.join(data, "share"),
                       "OFERTAS_HA_API": "http://127.0.0.1:9/api", "OFERTAS_HA_WS": "ws://127.0.0.1:9/websocket"})
    for k in ("OFERTAS_VTEX_TESTE", "OFERTAS_SHOPEE_API", "OFERTAS_ML_API", "SUPERVISOR_TOKEN", "HASSIO_TOKEN"):
        os.environ.pop(k, None)
    if APP not in sys.path:
        sys.path.insert(0, APP)
    import server
    S = facade.install(server, SERVER_MODULES)
    S.log = LOG.append
    return S


LOG = []


class Network:
    """O http_json do app com o robots.txt, o limite de pedidos, a pausa e as respostas guardadas em disco."""

    def __init__(self, S, folder, conc, pause):
        self.S, self.folder, self.pause = S, folder, pause
        self.orig = S.http_json
        self.without = threading.BoundedSemaphore(conc)
        self.robots, self.lock = {}, threading.Lock()
        self.account = Counter()
        os.makedirs(folder, exist_ok=True)
        S.http_json = self.http_json

    def _file(self, url):
        k = hashlib.sha1(url.encode("utf-8")).hexdigest()
        return os.path.join(self.folder, k[:2], k + ".json")

    def rule_list(self, origin):
        with self.lock:
            if origin in self.robots:
                return self.robots[origin]
        try:
            txt = self.S.page_txt(origin + "/robots.txt")
        except Exception as e:  # noqa: BLE001
            txt = "" if getattr(e, "code", None) == 404 else None
        r = robots.parse_rules(txt) if txt is not None else None
        with self.lock:
            self.robots[origin] = r
        return r

    def allows(self, url):
        sp = urllib.parse.urlsplit(url)
        r = self.rule_list(f"{sp.scheme}://{sp.netloc}")
        return r is not None and robots.is_allowed(r, sp.path + (("?" + sp.query) if sp.query else ""))

    def http_json(self, url, timeout=15):
        file = self._file(url)
        try:
            with open(file, encoding="utf-8") as f:
                d = json.load(f)
            self.account["cache"] += 1
            if "erro" in d:
                raise OSError(d["erro"])
            return d["dado"]
        except (OSError, ValueError) as e:
            if os.path.exists(file) and isinstance(e, OSError) and not isinstance(e, FileNotFoundError):
                raise
        if not self.allows(url):
            self.account["robots"] += 1
            raise OSError("o site não deixa o EconomIA ler os preços")
        with self.without:
            time.sleep(self.pause)
            try:
                datum = self.orig(url, timeout)
                self.account["rede"] += 1
            except Exception as e:  # noqa: BLE001
                self.account["erro"] += 1
                code = getattr(e, "code", None)
                if code in (400, 404):  # a resposta é essa mesma: guarda
                    self._writes(file, {"url": url, "erro": f"HTTP {code}"})
                raise
        self._writes(file, {"url": url, "dado": datum})
        return datum

    def _writes(self, file, d):
        os.makedirs(os.path.dirname(file), exist_ok=True)
        tmp = file + f".{threading.get_ident()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, file)


class Capture:
    """O que a busca de um item viu: os resultados crus de cada loja e os candidatos que o app aceitou."""

    def __init__(self, S):
        self.S, self.raws, self.accepted, self.errors = S, {}, {}, Counter()
        vtex, build = S.search_vtex, S.build_item

        def search_vtex(key, search_term, region, count=12, facets=None):
            try:
                res = vtex(key, search_term, region, count, facets)
            except Exception:
                self.errors[key] += 1
                raise
            self.raws.setdefault(key, []).append((search_term, res))
            return res

        def build_item(name, by_network, *a, **kw):
            for store, cands in by_network.items():
                self.accepted.setdefault(store, []).extend(cands)
            return build(name, by_network, *a, **kw)
        S.search_vtex, S.build_item = search_vtex, build_item

    def clear(self):
        self.raws, self.accepted, self.errors = {}, {}, Counter()


def by_measure(price, size):
    return round(price / size[0], 4) if size and size[0] else None


def run_stores(S, network, cep, extras):
    """{chave: loja} das lojas com busca no site que atendem o CEP e deixam consulta, e o que aconteceu com cada uma."""
    for k, url in extras:
        S.VTEX_FOUND[k] = {"nome": k.title(), "site": url.rstrip("/"), "categoria": "mercados", "da_casa": True}
    for name, (site, _) in S.CHAINS.items():
        if any(v.get("site") == site for v in S.VTEX_FOUND.values()):
            continue
        k = name.replace(" ", "-")
        S.VTEX_FOUND[k] = {"nome": name.title(), "site": site, "da_casa": True,
                             "categoria": "farmacias" if name in PHARMACIES else "petshops" if name in PET else "mercados"}
    state = {}
    for k, store in list(S.all_direct().items()):
        e = {"nome": store["nome"], "site": store["site"], "categoria": store.get("categoria") or "mercados"}
        if network.rule_list(store["site"]) is None:
            e["estado"] = "robots.txt não respondeu"
        elif not all(robots.is_allowed(network.rule_list(store["site"]), c) for c in S.VTEX_PATHS):
            e["estado"] = "o robots.txt não deixa a busca"
        else:
            try:
                reg, measure_unit = S.direct_region(k, cep)
                e["estado"] = "atende" if reg else "não atende o CEP"
                e["unidade"] = measure_unit or None
            except Exception as ex:  # noqa: BLE001
                e["estado"] = f"não respondeu ({type(ex).__name__})"
        if e["estado"] != "atende":
            S.VTEX_FOUND.pop(k, None)
        state[k] = e
    return state


def warm_up(S, items, stores, cep, conc):
    """A primeira busca de cada item em cada loja, até --conc ao mesmo tempo: guarda as respostas e ensina o vocabulário."""
    regs = {k: S.direct_region(k, cep)[0] for k in stores}
    tasks = [(k, it["nome"]) for it in items for k in stores]
    done = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=conc) as ex:
        for f in concurrent.futures.as_completed([ex.submit(_one, S, k, n, regs[k]) for k, n in tasks]):
            done += 1
            if done % 100 == 0:
                print(f"  aquecendo: {done}/{len(tasks)}", flush=True)
            f.result()
    if hasattr(S, "stats_vocab"):
        S.stats_vocab()


def _one(S, k, name, reg):
    try:
        S.search_vtex(k, name, reg)
    except Exception:  # noqa: BLE001
        pass


def judge(S, it, cap, io, stores, names_per_store, log=()):
    """O relatório de um item: cada loja (respondeu, vazia, erro), o melhor do tipo em cada uma e as bandeiras."""
    links = (io or {}).get("links") or {}
    network_name = {}
    separate_part = (io or {}).get("a_parte") or {}
    pair = set((S.read_json(S.SIMILAR, {}) or {}).get(S.norm(it["nome"])) or [])
    chosen = {}
    for rid, v in ((io or {}).get("precos") or {}).items():
        link = links.get(rid)
        store = next((n for n, cs in cap.accepted.items() if any(c.get("link") == link for c in cs)), None)
        c = next((c for c in cap.accepted.get(store) or [] if c.get("link") == link), None)
        if store and c:
            network_name[rid] = store
            chosen[store] = {"nome": c["nome"], "preco": S.total_value(v), "tam": c.get("tam"), "secao": c.get("secao"),
                               "a_parte": separate_part.get(rid), "parecido": store in pair, "link": link}
    sources, flags, measurements = {}, [], []
    kind_at = []
    for k in stores:
        name = names_per_store[k]
        raws = [c for _, res in cap.raws.get(k) or [] for c in res]
        uniq = {c["link"]: c for c in raws}.values()
        of_kind = [c for c in uniq if G.same_kind(it, c["nome"])]
        measurements += [by_measure(c["preco"], c["tam"]) for c in of_kind if c.get("tam") and c["tam"][1] == (G.size(it["base"])["unidade"])]
        accepted = cap.accepted.get(name) or []
        state = "erro" if cap.errors.get(k) and not raws else "achou" if accepted else "vazia" if not raws else "nada aceito"
        f = {"estado": state, "crus": len(list(uniq)), "crus_do_tipo": len(of_kind), "aceitos": len(accepted)}
        accepted_of_kind = [c for c in accepted if G.same_kind(it, c["nome"])]
        if accepted_of_kind:
            b = min(accepted_of_kind, key=lambda c: by_measure(c["preco"], c.get("tam")) or 1e9)
            f["melhor_do_tipo"] = {"nome": b["nome"], "preco": b["preco"], "tam": b.get("tam"), "por_medida": by_measure(b["preco"], b.get("tam"))}
        if name in chosen:
            e = chosen[name]
            f["escolhido"] = {x: e[x] for x in ("nome", "preco", "tam", "a_parte", "parecido")}
            e["do_tipo"] = f["escolhido"]["do_tipo"] = G.same_kind(it, e["nome"])
            if e["do_tipo"] and not e["a_parte"] and not e["parecido"]:
                kind_at.append(name)
        if of_kind and not accepted_of_kind:
            try:
                rec = S.home_list(it["nome"], [c["busca_em"] for c in of_kind])
            except Exception as e:  # noqa: BLE001
                rec, f["casa_lista_quebrou"] = [False] * len(of_kind), f"{type(e).__name__}: {e}"
            f["perdeu"] = {"exemplos": [c["nome"] for c in of_kind[:3]],
                           "por": "aceitou outro tipo e não este" if accepted else
                           "casa_lista recusou" if not any(rec) else "filtra_secao tirou (seção ou código de barras)",
                           "casa_lista_aceita": [c["nome"] for c, ok in zip(of_kind, rec) if ok][:3]}
            flags.append("perdeu")
        if of_kind and it.get("atacado"):
            raw_largest = max((c for c in of_kind if c.get("tam")), key=lambda c: c["tam"][0], default=None)
            base = G.size(it["base"])
            if raw_largest and raw_largest["tam"][1] == base["unidade"] and raw_largest["tam"][0] >= 2 * base["total"]:
                ts = [t for t in (io or {}).get("tamanhos") or [] if network_name.get(t.get("rede")) == name or t.get("fonte") == raw_largest["link"]]
                if not any(abs(t["quantidade"] - raw_largest["tam"][0]) < 1e-6 for t in (io or {}).get("tamanhos") or []):
                    f["sem_atacado"] = {"nome": raw_largest["nome"], "tam": raw_largest["tam"], "comparar": [(t["quantidade"], t.get("preco")) for t in ts][:4]}
                    flags.append("sem_atacado")
        f["categoria"] = stores[k]["categoria"]
        error = next((m.split("': ", 1)[1] for m in log if m.startswith(f"busca direta {name} '{it['nome']}': ")), None)
        if error:  # a busca do app quebrou nesta loja (o direct_search segue com as outras)
            f["erro_interno"] = error[:160]
            flags.append("erro_interno")
        sources[name] = f
    measurements = [m for m in measurements if m]
    median = statistics.median(measurements) if measurements else None
    for store, e in chosen.items():
        if not e["do_tipo"] and e["a_parte"]:
            flags.append("outro_tipo_a_parte")
        elif not e["do_tipo"]:
            flags.append("tipo_errado")
            arm = G.trap_at(it, e["nome"])
            if arm:
                flags.append("armadilha_aceita")
                sources[store]["armadilha"] = arm
        if not e["tam"] and not e["a_parte"]:
            flags.append("tamanho_desconhecido")
        pm = by_measure(e["preco"], e["tam"])
        if pm and median and pm > KIT * median and not e["a_parte"]:
            flags.append("preco_de_kit")
            sources[store]["kit"] = {"por_medida": pm, "mediana": round(median, 4)}
    if not chosen:
        flags.append("sem_resultado")
    elif not any(e["do_tipo"] and not e["a_parte"] for e in chosen.values()):
        flags.append("sem_mesmo_tipo")
    ps = [e["preco"] for e in chosen.values() if not e["a_parte"]]
    if len(ps) > 1 and max(ps) > 2.5 * min(ps):
        flags.append("economia_inflada")
    if chosen and all(e["parecido"] for e in chosen.values()):
        flags.append("so_parecido")
    if len(kind_at) == 1:
        flags.append("uma_fonte")
    return {"nome": it["nome"], "setor": it["setor"], "base_app": (io or {}).get("base"), "fontes": sources,
            "tipo_em": kind_at, "flags": sorted(set(flags)),
            "economia": _economia(chosen), "tamanhos": [(t["quantidade"], t.get("preco")) for t in (io or {}).get("tamanhos") or []][:6]}


def _economia(chosen):
    ps = [e["preco"] for e in chosen.values() if not e["a_parte"]]
    return round(max(ps) - min(ps), 2) if len(ps) > 1 else None


def defaults(rel):
    """Os padrões de falha mais comuns: a bandeira e, quando dá, o porquê (o mesmo porquê junta itens diferentes)."""
    pad = Counter()
    ex = {}
    for r in rel:
        for fl in r["flags"]:
            subs = []
            for store, f in r["fontes"].items():
                cat = {"farmacias": "farmácia", "petshops": "pet shop"}.get(f.get("categoria"), "mercado")
                if fl == "perdeu" and f.get("perdeu"):
                    subs.append(f["perdeu"]["por"])
                if fl == "armadilha_aceita" and f.get("armadilha"):
                    subs.append("armadilha")
                e = f.get("escolhido")
                if fl in ("tipo_errado", "outro_tipo_a_parte") and e and not e["do_tipo"] and bool(e["a_parte"]) == (fl != "tipo_errado"):
                    subs.append(("parecido" if e["parecido"] else "casamento firme") + " em " + cat)
                if fl == "erro_interno" and f.get("erro_interno"):
                    subs.append(f["erro_interno"].split(":")[0][:40])
                if fl == "tamanho_desconhecido" and e and not e["tam"] and not e["a_parte"]:
                    subs.append(cat)
            for s in set(subs) or {""}:
                k = fl + (f" ({s})" if s else "")
                pad[k] += 1
                ex.setdefault(k, []).append(r["nome"])
    return [{"padrao": k, "itens": n, "exemplos": ex[k][:8]} for k, n in pad.most_common()]


def markdown(datum):
    t = datum["totais"]
    out = [f"# Busca de itens ao vivo — {datum['gerado_em'][:16]}", "",
           f"Itens: {t['itens']} · com o tipo do item em 2 ou mais lojas: {t['dois_ou_mais_pct']}% · em 1: {t['uma_pct']}% · "
           f"em nenhuma: {t['nenhuma_pct']}%", "", "## Lojas", ""]
    for k, e in datum["lojas"].items():
        out.append(f"- {e['nome']} ({e['categoria']}): {e['estado']}")
    out.append(f"- {', '.join(NO_KEY)}: não consultados (as chaves ficam só no servidor)")
    out += ["", f"Pedidos: {dict(datum['pedidos'])}", "", "## Bandeiras", ""]
    for k, n in t["por_flag"].items():
        out.append(f"- **{k}** ({n}): {FLAGS.get(k, '')}")
    out += ["", "## Padrões de falha", ""]
    for p in datum["padroes"][:25]:
        out.append(f"- {p['padrao']}: {p['itens']} itens — {', '.join(p['exemplos'])}")
    out += ["", "## Exemplos", ""]
    for r in datum["itens"]:
        if not r["flags"]:
            continue
        rows = []
        for store, f in r["fontes"].items():
            e = f.get("escolhido")
            s = f"{store}: {f['estado']}"
            if e:
                s += f", escolheu «{e['nome']}» R$ {e['preco']:.2f}" + (" (parecido)" if e["parecido"] else "") + (f" (à parte: {e['a_parte']})" if e["a_parte"] else "")
            if f.get("perdeu"):
                s += f"; perdeu «{f['perdeu']['exemplos'][0]}» ({f['perdeu']['por']})"
            if f.get("sem_atacado"):
                s += f"; sem o grande «{f['sem_atacado']['nome']}»"
            rows.append(s)
        out.append(f"- **{r['nome']}** [{', '.join(r['flags'])}]: " + " | ".join(rows))
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cep", required=True, help="o CEP da rodada (só aqui: não vai para arquivo nenhum do repositório)")
    ap.add_argument("--saida", default=os.path.join(tempfile.gettempdir(), "economia_simulacao"))
    ap.add_argument("--itens", type=int, default=0, help="só os N primeiros itens (0: todos)")
    ap.add_argument("--setor", action="append", default=[], help="só os itens deste setor (pode repetir)")
    ap.add_argument("--vtex", action="append", default=[], help="nome=https://site: outra loja VTEX para a rodada")
    ap.add_argument("--conc", type=int, default=4)
    ap.add_argument("--pausa", type=float, default=0.25)
    ap.add_argument("--sem-redes", action="store_true", help="só as lojas fixas do app e as de --vtex")
    a = ap.parse_args(argv)
    cep = re.sub(r"\D", "", a.cep)
    if len(cep) != 8:
        ap.error("CEP com 8 números")
    a.conc = max(1, min(a.conc, 4))
    os.makedirs(a.exit_, exist_ok=True)
    S = load_server(os.path.join(a.exit_, "dados"))
    network = Network(S, os.path.join(a.exit_, "cache"), a.conc, a.pause)
    if a.sem_redes:
        S.CHAINS.clear()
    extras = [tuple(x.split("=", 1)) for x in a.vtex if "=" in x]
    t0 = time.time()
    state = run_stores(S, network, cep, extras)
    stores = {k: e for k, e in state.items() if e["estado"] == "atende"}
    print("lojas:", {e["nome"]: e["estado"] for e in state.values()}, flush=True)
    items = [it for it in G.catalog() if not a.department or it["setor"] in a.department]
    items = items[:a.items] if a.items else items
    if not stores:
        print("nenhuma loja com busca no site atende o CEP")
        return 1
    print(f"{len(items)} itens em {len(stores)} lojas; aquecendo (até {a.conc} pedidos ao mesmo tempo)", flush=True)
    warm_up(S, items, stores, cep, a.conc)
    cap = Capture(S)
    names_per_store = {k: S.all_direct()[k]["nome"] for k in stores}
    rel = []
    for i, it in enumerate(items, 1):
        cap.clear()
        n_log = len(LOG)
        for file in (S.SIMILAR, S.MATCHED):
            with contextlib.suppress(OSError):
                os.remove(file)
        cfg = {"cep": cep, "categorias": list(CATS), "lista": [{"produto": it["nome"]}]}
        try:
            res = S.direct_search(cfg, [it["nome"]], CATS, relax=True)
            ent = S.merge_categories([p for _, p in res]).get(it["nome"])
            io = S.item_offers(it["nome"], ent) if ent else None
        except Exception as e:  # noqa: BLE001
            rel.append({"nome": it["nome"], "setor": it["setor"], "erro": f"{type(e).__name__}: {e}", "flags": ["erro"], "fontes": {}})
            continue
        rel.append(judge(S, it, cap, io, stores, names_per_store, LOG[n_log:]))
        if i % 25 == 0:
            print(f"  {i}/{len(items)} itens ({round(time.time() - t0)} s; pedidos {dict(network.account)})", flush=True)
    n = len(rel) or 1
    type_count = Counter(min(len(r.get("tipo_em") or []), 2) for r in rel)
    by_flag = Counter(f for r in rel for f in r["flags"])
    datum = {"gerado_em": datetime.now().isoformat(timespec="seconds"), "segundos": round(time.time() - t0),
            "lojas": state, "sem_chave": list(NO_KEY), "pedidos": dict(network.account),
            "totais": {"itens": len(rel), "dois_ou_mais_pct": round(100 * type_count[2] / n, 1), "uma_pct": round(100 * type_count[1] / n, 1),
                       "nenhuma_pct": round(100 * type_count[0] / n, 1), "por_flag": dict(by_flag.most_common()),
                       "por_setor": {s: round(100 * sum(1 for r in rel if r["setor"] == s and len(r.get("tipo_em") or []) >= 2)
                                                 / max(1, sum(1 for r in rel if r["setor"] == s)), 1)
                                     for s in sorted({r["setor"] for r in rel})}},
            "padroes": defaults(rel), "itens": rel}
    data = datetime.now().strftime("%Y-%m-%d_%H%M")
    file = os.path.join(a.exit_, f"relatorio_{data}.json")
    with open(file, "w", encoding="utf-8") as f:
        json.dump(datum, f, ensure_ascii=False, indent=1)
    with open(file[:-5] + ".md", "w", encoding="utf-8") as f:
        f.write(markdown(datum))
    print(f"pronto em {datum['segundos']} s: {file} (e .md)")
    print(json.dumps(datum["totais"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
