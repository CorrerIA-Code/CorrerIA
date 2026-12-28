"""Os amados e os odiados da casa."""
import copy
import json
import re
import threading
import time
import urllib.request

from data import config
from helpers import text
from integrations import inventory, purchases, web
from services import restock
import settings
from stores import site_age


def gostos_ligados(cfg):
    """O amar e o odiar do Escolher a marca: só com os Consumíveis do InventarIA ligados e o InventarIA na casa."""
    return restock.repor_ligado(cfg, "inventario") and inventory._integracao_de("inventario") is not None


def _amado_em(texto_, amados, item=""):
    """O amado cujas palavras (sem tamanho nem plural) estão todas no nome: o produto ou a marca; o que é só o nome do
    item ("Leite", amado no InventarIA) não marca todas as linhas."""
    t = set(purchases._chave_parecida(texto_))
    return next((a for a in amados or [] if purchases._chave_parecida(a["nome"]) and set(purchases._chave_parecida(a["nome"])) <= t
                 and not _no_item(purchases._chave_parecida(a["nome"]), item)), None)


def _aplica_gosto(nome, tipo, gosto):
    """O que o InventarIA acabou de gravar, já nos gostos guardados aqui (a dica do Novo item e a janela usam na hora);
    sem nada lido ainda, lidos agora."""
    if GOSTOS["dados"] is None:
        return _ler_gostos()
    with _GOSTOS_TRAVA:
        g = copy.deepcopy(GOSTOS["dados"])
        mesmo = lambda o: text.norm(o["nome"]) == text.norm(nome) and (o.get("tipo") or "produto") == tipo  # noqa: E731
        g["amados"] = [o for o in g["amados"] if not mesmo(o)]
        g["odiados"] = [o for o in g["odiados"] if not mesmo(o)]
        if gosto:
            g["amados" if gosto == "amei" else "odiados"].append({"nome": nome, "tipo": tipo})
        GOSTOS.update(dados=g, em=time.time())
        return g


def marcar_gosto(body, cfg=None):
    """O Amar e o Odiar do Escolher a marca: manda ao InventarIA (POST /api/integracao/gostos, 1.179.3) só o nome, o tipo e a
    marcação (o Desfazer manda de volta o porquê, o quando e o quem de antes). Devolve (status, {ok, antes, gostos} ou {erro})."""
    cfg = config.ler_config() if cfg is None else cfg
    if not gostos_ligados(cfg):
        return 409, {"erro": "Ligue os Consumíveis do InventarIA em Mais › Configurações › Opções › Reposição."}
    nome = " ".join(str(body.get("nome") or "").split())[:80] if isinstance(body, dict) else ""
    tipo, gosto = (body.get("tipo") or "produto", body.get("gosto")) if isinstance(body, dict) else ("", None)
    if not nome or tipo not in ("produto", "marca") or gosto not in ("amei", "odiei", ""):
        return 400, {"erro": 'Mande o nome, o tipo (produto ou marca) e o gosto ("amei", "odiei" ou "").'}
    corpo = {"nome": nome, "tipo": tipo, "gosto": gosto, **{k: str(body[k])[:300] for k in ("porque", "at", "by") if isinstance(body.get(k), str)}}
    j = inventory._integracao_de("inventario") or {}
    for base in (j.get("url"), j.get("ip_url")):
        if not j.get("chave") or not re.match(r"https?://[^\s/]+", str(base or "")):
            continue
        req = urllib.request.Request(str(base).rstrip("/") + "/api/integracao/gostos", data=json.dumps(corpo).encode("utf-8"), method="POST",
                                     headers={"Authorization": "Bearer " + str(j["chave"]), "X-App": "EconomIA", "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with inventory._SEM_PROXY.open(req, timeout=6) as r:
                d = json.loads(web._le(r, 100_000).decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(web._le(e, 10_000).decode("utf-8") or "null")
            except (OSError, ValueError):
                d = None
            e.close()
            if e.code == 404:
                return 409, {"erro": "Atualize o InventarIA (1.179.3 ou mais novo) para marcar daqui."}
            if e.code in (400, 409):
                return e.code, {"erro": str((d or {}).get("error") or (d or {}).get("erro") or "O InventarIA recusou.")[:200]}
            continue
        except (OSError, ValueError):
            continue
        antes = d.get("antes") if isinstance(d, dict) and isinstance(d.get("antes"), dict) else {"gosto": ""}
        settings.log(f"gosto no InventarIA: {tipo} {nome} → {gosto or 'tirado'}")
        return 200, {"ok": True, "antes": antes, "gostos": _aplica_gosto(nome, tipo, gosto)}
    return 502, {"erro": "O InventarIA não respondeu. Tente de novo."}


# ---------- O que a casa ama e o que odeia, do /api/integracao/consumiveis do InventarIA (`gostos` e `odiados`). Os amados ganham o coração e a
# conta do preço na lista; os odiados (os consumíveis com o Odiei, as marcas e os produtos) nunca são sugeridos: saem dos preços, dos similares e das
# sugestões, e vão no «Não traga» da busca. Com o InventarIA fechado, valem os da última leitura (INV_LIDO). ----------
SEM_GOSTOS = {"amados": [], "odiados": []}
GOSTOS = {"em": 0.0, "dados": None, "lendo": False}
GOSTOS_SEG = 60
_GOSTOS_TRAVA = threading.Lock()


def _gostos_limpos(d):
    """{amados: [{nome, porque?, categoria?, tipo?}], odiados: [{tipo: marca | produto, nome, porque?}]} do que o InventarIA
    mandou: os consumíveis com o Amei e o Odiei (os arquivados juntos: continuam amados ou odiados) e as marcas e os produtos
    (os amados, com o tipo, desde o InventarIA 1.179.3)."""
    curto = lambda v, n: " ".join(str(v or "").split())[:n]
    amados, odiados, vistos = [], [], set()
    for g in (d.get("gostos") if isinstance(d.get("gostos"), list) else [])[:500]:
        nome = curto(g.get("nome"), 120) if isinstance(g, dict) else ""
        if not nome or g.get("gosto") not in ("amei", "odiei") or (g["gosto"], text.norm(nome)) in vistos:
            continue
        vistos.add((g["gosto"], text.norm(nome)))
        x = {"nome": nome, **({"porque": curto(g.get("porque"), 300)} if curto(g.get("porque"), 300) else {})}
        if g["gosto"] == "amei":
            amados.append({**x, **({"categoria": curto(g.get("categoria"), 60)} if curto(g.get("categoria"), 60) else {})})
        else:
            odiados.append({"tipo": "produto", **x})
    # As marcas e os produtos amados fora do inventário (do Escolher a marca; InventarIA 1.179.3), como os odiados
    for gosto, lista, fonte in (("odiei", odiados, "odiados"), ("amei", amados, "amados")):
        for o in (d.get(fonte) if isinstance(d.get(fonte), list) else [])[:200]:
            nome = curto(o.get("nome"), 80) if isinstance(o, dict) else ""
            if not nome or o.get("tipo") not in ("marca", "produto") or (gosto, text.norm(nome)) in vistos:
                continue
            vistos.add((gosto, text.norm(nome)))
            lista.append({"tipo": o["tipo"], "nome": nome, **({"porque": curto(o.get("porque"), 300)} if curto(o.get("porque"), 300) else {})})
    return {"amados": amados, "odiados": odiados}


def _ler_gostos():
    f = {}
    try:
        f = inventory.consumiveis_inventario()
    finally:
        with _GOSTOS_TRAVA:
            GOSTOS.update(em=time.time(), dados=f.get("gostos") or SEM_GOSTOS, lendo=False)
    return GOSTOS["dados"]


def gostos_casa(cfg=None, esperar=False, ja=False):
    """Os amados e os odiados da casa, só com os Consumíveis do InventarIA ligados (Opções › Reposição) e o InventarIA na
    casa. Lidos de novo depois de GOSTOS_SEG: com `esperar` (a rota da página) ou na primeira vez, na hora; senão, o que já
    veio, e a leitura nova em segundo plano (as buscas, os sensores e as ferramentas não esperam o InventarIA).
    Com `ja` (o api/estado), nem na primeira vez: devolve None, e a leitura fica em segundo plano. A página abria
    só depois de o InventarIA responder, até 12 segundos, e desistia antes."""
    cfg = config.ler_config() if cfg is None else cfg
    if not restock.repor_ligado(cfg, "inventario") or inventory._integracao_de("inventario") is None:
        return SEM_GOSTOS
    with _GOSTOS_TRAVA:
        dados, velho, lendo = GOSTOS["dados"], time.time() - GOSTOS["em"] >= GOSTOS_SEG, GOSTOS["lendo"]
        atras = not lendo and (velho and not esperar if dados is not None else ja)
        if atras:
            GOSTOS["lendo"] = True
    if (dados is None and not ja) or (velho and esperar):
        return _ler_gostos()
    if atras:
        threading.Thread(target=_ler_gostos, daemon=True).start()
    return dados


def _no_item(chave, item):
    """A marca ou o produto que a pessoa escreveu no próprio item da lista ("Sabão Rex") vale: ela pediu."""
    return bool(chave) and set(chave) <= set(purchases._chave_parecida(item or ""))


def odiado_em(texto, odiados, item=""):
    """O odiado (a marca ou o produto) que está no nome de uma oferta: todas as palavras dele, inteiras, sem o plural;
    None se nenhum, ou se ele está no nome do item."""
    t = set(purchases._chave_parecida(texto or ""))
    for o in odiados or []:
        k = purchases._chave_parecida(o["nome"])
        if k and set(k) <= t and not _no_item(k, item):
            return o
    return None


def odiados_da_busca(cfg, gostos=None):
    """O «Não traga» das buscas: as marcas e os produtos odiados, menos os que estão no nome de um item da lista."""
    g = gostos_casa(cfg) if gostos is None else gostos
    itens = [config.nome_item(i) for i in cfg.get("lista") or [] if config.nome_item(i)]
    return [("a marca " if o["tipo"] == "marca" else "o produto ") + o["nome"] for o in g["odiados"]
            if not any(_no_item(purchases._chave_parecida(o["nome"]), n) for n in itens)]


def amado_de(produto, amados):
    """O amado que é deste item da lista: o igual ou o parecido (o nome_parecido: "Sabonete" acha "Sabonete Rex Aveia")."""
    n = purchases.nome_parecido(produto, [a["nome"] for a in amados or []])
    return next((a for a in amados if a["nome"] == n), None) if n else None


def oferta_amada(amado, obs, produto):
    """Esta oferta é o que vocês amam? As palavras do amado que não estão no item (a marca, a variante) no nome dela."""
    resto = set(purchases._chave_parecida(amado["nome"])) - set(purchases._chave_parecida(produto))
    return bool(resto) and resto <= set(purchases._chave_parecida(obs or ""))


def sem_odiados(of, cfg=None, gostos=None):
    """As ofertas sem o que a casa odeia: os preços, os outros tamanhos, os similares e as promoções com uma marca ou um produto odiado no nome; fica
    o que a pessoa escreveu no próprio item. Uma cópia: o ofertas.json não muda (tirado o Odiei lá, tudo volta). Já com as de um site novo
    marcadas (a tela, a Conversa e as ferramentas leem as ofertas por aqui)."""
    of = site_age.marca_sites_novos(of)
    g = gostos_casa(cfg) if gostos is None else gostos
    od = g.get("odiados") or []
    if not od or not isinstance(of, dict):
        return of
    of = copy.deepcopy(of)
    for i in of.get("lista") or []:
        if not isinstance(i, dict):
            continue
        prod = str(i.get("produto") or "")
        if isinstance(i.get("precos"), dict):
            i["precos"] = {r: v for r, v in i["precos"].items() if not (isinstance(v, dict) and odiado_em(v.get("obs"), od, prod))}
        for k, campo in (("tamanhos", "embalagem"), ("similares", "nome")):
            if isinstance(i.get(k), list):
                i[k] = [x for x in i[k] if not (isinstance(x, dict) and odiado_em(x.get(campo), od, prod))]
    for c in of.get("categorias") or []:
        if isinstance(c, dict) and isinstance(c.get("ofertas"), list):
            c["ofertas"] = [o for o in c["ofertas"] if not (isinstance(o, dict) and odiado_em(o.get("produto"), od))]
    return of


def amados_da_lista(cfg, of, gostos=None):
    """{produto: {nome, porque?, redes}} dos itens da lista que têm um amado (o coração e o porquê na tela); `redes`, as
    lojas cujo preço é o amado (a marca ou a variante dele no nome da oferta), para a conta contra o mais barato."""
    g = gostos_casa(cfg) if gostos is None else gostos
    am = g.get("amados") or []
    if not am:
        return {}
    precos = {i.get("produto"): i.get("precos") for i in (of or {}).get("lista") or [] if isinstance(i, dict)}
    out = {}
    for i in cfg.get("lista") or []:
        p = config.nome_item(i)
        a = amado_de(p, am) if p else None
        if not a:
            continue
        pr = precos.get(p) if isinstance(precos.get(p), dict) else {}
        out[p] = {"nome": a["nome"], **({"porque": a["porque"]} if a.get("porque") else {}),
                  "redes": [r for r, v in pr.items() if isinstance(v, dict) and oferta_amada(a, v.get("obs"), p)]}
    return out
