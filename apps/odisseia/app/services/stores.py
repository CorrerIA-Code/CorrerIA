"""As lojas de jogos: conectar, ler a biblioteca, os grátis e o Kindle."""
import json
import os
import threading
import time
from datetime import datetime, timedelta

from services import game_library as LIBRARY
from integrations import kindle_accounts
from integrations import game_stores as LJ
from services import game_news as NV
from integrations import game_prices as PR
from services import title_rules as R
from data import store
from integrations import catalogs
from integrations import home_assistant
from services import free_games
from services import news
from services import pending_notices
from services import prices
from services import search
from services import titles
import settings
from shared import safe_files
from shared.dates import moment_or_none

# As bibliotecas das lojas, o menor preço e o Grátis na Epic. Cada loja tem a sua chave em Integrações, desligada de início: desligada, nada
# dela sai daqui. A senha nunca fica: só a sessão (ou a chave), em /data/lojas.json (600), e a tela só vê o fim (••••1234). Os jogos ficam
# na Biblioteca (no banco): nada entra sozinho na lista da casa.
STORES_FILE = os.path.join(settings.DATA_DIR, "lojas.json")
PRICES_FILE = os.path.join(settings.DATA_DIR, "precos.json")
STORES_LOCK = threading.RLock()
STORES_JOB = {}  # loja → True enquanto atualiza; "de novo" quando a pessoa a conectou outra vez nesse meio tempo
PRICES_JOB = {"ativo": False}
STORES_TICK = max(1, int(os.environ.get("ODISSEIA_LOJAS_TICK") or 600))  # de quanto em quanto tempo o laço olha (s)
STORE_EVERY = timedelta(hours=20)    # a biblioteca de cada loja, uma vez por dia
FREE_EVERY = timedelta(hours=6)   # o Grátis na Epic, de 6 em 6 horas
PRICES_MAX = 200                   # jogos por pedido de preços: o que o IsThereAnyDeal aceita de uma vez, e um tanto que a CheapShark aguenta. Os outros vão no laço seguinte


def _write_json(file, d):
    safe_files.write(file, json.dumps(d, ensure_ascii=False, separators=(",", ":")), 0o600)


def store_sessions():
    """{loja: sessão} e {"itad": {"chave"}}: só aqui, nunca na tela nem no Registro."""
    return safe_files.read_dict(STORES_FILE)


def library_read():
    try:
        b = store.DATABASE.read("biblioteca")
    except (OSError, ValueError):
        b = {}
    if not isinstance(b.get("lojas"), dict):
        b["lojas"] = {}
    return b


def prices_read():
    p = safe_files.read_dict(PRICES_FILE)
    for k in ("jogos", "itad", "cs", "avisados", "gratis", "ultima", "vistos"):
        if not isinstance(p.get(k), dict):
            p[k] = {}
    return p


def itad_key():
    return str((store_sessions().get("itad") or {}).get("chave") or "")


def stores_state(d=None):
    """O que a tela vê das lojas (sem chave nem sessão: o fim, a conta, quantos jogos, quando e o erro de cada uma)."""
    d = d or store.read()
    busy = {k for k, v in list(STORES_JOB.items()) if v}  # antes da biblioteca, como no prices_state
    ss, b = store_sessions(), library_read()
    out = []
    for shop in R.STORES:
        s, x = ss.get(shop) or {}, b["lojas"].get(shop) or {}
        out.append({"id": shop, "nome": LJ.NAMES[shop], "ligada": R.is_store_enabled(d, shop), "conectada": s.get("ok") is True,
                    "conta": str(s.get("conta") or ""), "fim": str(s.get("fim") or ""), "jogos": len(x.get("jogos") or []),
                    "desejos": len(x.get("desejos") or []), "em": str(x.get("em") or ""), "erro": str(x.get("erro") or ""),
                    "tipo": str(x.get("tipo") or ""), "faltam": x.get("faltam") or 0, "so": x.get("so") or 0, "atualizando": shop in busy})
    k = itad_key()
    return {"lojas": out, "itad": {"chave": bool(k), "fim": LJ.end(k)}}


def store_check(shop, d=None):
    if shop not in R.STORES:
        raise ValueError("Loja desconhecida.")
    if not R.is_store_enabled(d or store.read(), shop):
        raise ValueError(f"{LJ.NAMES[shop]}: ligue em Configurações › Integrações.")


def store_connect(body):
    """Conecta uma loja com o que a pessoa colou (a chave, o código ou o endereço final; na Ubisoft, a senha só neste
    pedido). O que foi colado nunca vai para o Registro nem volta para a tela."""
    shop = str(body.get("loja") or "")
    store_check(shop)
    fields = body.get("campos") if isinstance(body.get("campos"), dict) else {}
    with STORES_LOCK:
        pend = (store_sessions().get(shop) or {}).get("pendente")
    try:
        s = LJ.STORES[shop]["conectar"](dict(fields, _pendente=pend if isinstance(pend, dict) else {}))
    except LJ.StoreError as e:
        if isinstance(getattr(e, "pending", None), dict):  # A Ubisoft pede o código de 2 etapas (o bilhete fica até lá)
            with STORES_LOCK:
                ss = store_sessions()
                ss[shop] = dict(ss.get(shop) or {}, pendente=e.pending)
                _write_json(STORES_FILE, ss)
        raise ValueError(str(e)) from None
    with STORES_LOCK:
        ss = store_sessions()
        ss[shop] = dict(s, ok=True, **({"em": settings.now_iso()} if LJ.STORES[shop].get("colada") else {}))  # O dia da lista é o de quando a pessoa colou
        _write_json(STORES_FILE, ss)
        b = library_read()
        b["lojas"][shop] = dict(b["lojas"].get(shop) or {}, erro="", tipo="")
        store.DATABASE.write("biblioteca", b)
        if STORES_JOB.get(shop):  # ela estava sendo lida com a entrada anterior: o que vier não vale, e lê de novo
            STORES_JOB[shop] = "de novo"
    settings.log(f"{LJ.NAMES[shop]}: conectada.")
    store_refresh(shop)
    return stores_state()


def store_login(shop):
    """O endereço da página da loja onde a pessoa entra (na Amazon, com a chave nova deste aparelho, que fica guardada)."""
    store_check(shop)
    try:
        url, pend = LJ.login_url(shop)
    except LJ.StoreError as e:
        raise ValueError(str(e)) from None
    if pend:
        with STORES_LOCK:
            ss = store_sessions()
            ss[shop] = dict(ss.get(shop) or {}, pendente=pend)
            _write_json(STORES_FILE, ss)
    return {"url": url}


def store_disconnect(shop):
    """Esquece a sessão e os jogos dessa loja (os títulos da lista ficam)."""
    if shop not in R.STORES:
        raise ValueError("Loja desconhecida.")
    with STORES_LOCK:
        ss = store_sessions()
        ss.pop(shop, None)
        _write_json(STORES_FILE, ss)
        b = library_read()
        b["lojas"].pop(shop, None)
        store.DATABASE.write("biblioteca", b)
    return stores_state()


def store_refresh(shop):
    """Lê a biblioteca da loja numa thread (a tela pergunta de 2 em 2 s); False se já está lendo."""
    with STORES_LOCK:
        if STORES_JOB.get(shop):
            return False
        STORES_JOB[shop] = True
    threading.Thread(target=store_sync_safe, args=(shop,), daemon=True).start()
    return True


def store_sync_safe(shop):
    while True:
        try:
            store_sync(shop)
        except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer)
            settings.log(f"{LJ.NAMES.get(shop, shop)}:", e)
        with STORES_LOCK:
            if STORES_JOB.get(shop) != "de novo":
                STORES_JOB.pop(shop, None)
                return
            STORES_JOB[shop] = True


def store_sync(shop):
    """Uma volta na loja: os jogos e a lista de desejos. A sessão que acabou é esquecida (a tela pede para entrar de novo);
    a loja que mudou o acesso fica com o aviso, e as outras continuam."""
    d = store.read()
    s = store_sessions().get(shop) or {}
    if not R.is_store_enabled(d, shop) or s.get("ok") is not True:
        return
    before = library_read()["lojas"].get(shop) or {}
    try:
        games, wishes, s2, cache = LJ.STORES[shop]["sinc"](dict(s), dict(before.get("cache") or {}))
    except LJ.StoreError as e:
        with STORES_LOCK:
            if STORES_JOB.get(shop) == "de novo":
                return
            b = library_read()
            b["lojas"][shop] = dict(b["lojas"].get(shop) or {}, erro=str(e), tipo=e.kind, tentativa=settings.now_iso())
            store.DATABASE.write("biblioteca", b)
            ss = store_sessions()
            if e.kind == "sessao":
                ss[shop] = {"conta": str((ss.get(shop) or {}).get("conta") or ""), "ok": False}
                _write_json(STORES_FILE, ss)
            elif isinstance(getattr(e, "new_session", None), dict) and (ss.get(shop) or {}).get("ok") is True:
                ss[shop] = dict(e.new_session, ok=True)  # A sessão renovada antes do erro fica (o refresh velho não vale mais)
                _write_json(STORES_FILE, ss)
        settings.log(f"{LJ.NAMES[shop]}: {e}")
        return
    with STORES_LOCK:
        ss = store_sessions()
        if (ss.get(shop) or {}).get("ok") is not True or STORES_JOB.get(shop) == "de novo":  # desconectou ou entrou de novo enquanto lia: nada fica
            return
        ss[shop] = dict(s2, ok=True)
        _write_json(STORES_FILE, ss)
        b = library_read()
        waiting, only = cache.pop("faltam", 0), cache.pop("so", 0)
        b["lojas"][shop] = {"jogos": games, **({"faltam": waiting} if waiting else {}), **({"so": only} if only else {}), "desejos": wishes, "cache": cache, "em": s2.get("em") or settings.now_iso(), "erro": "", "tipo": ""}
        store.DATABASE.write("biblioteca", b)
    settings.log(f"{LJ.NAMES[shop]}: {len(games)} jogos.")


def library_state(d=None):
    """A Biblioteca: os jogos das lojas ligadas, um por jogo, e a lista de desejos da Steam (cada um com o que já está na
    lista da casa)."""
    d = d or store.read()
    b, lig = library_read(), R.enabled_stores(d)
    vis = R.visible(d)
    games = LIBRARY.do_merge({k: (b["lojas"].get(k) or {}).get("jogos") or [] for k in lig}, vis)
    item_list = LIBRARY.in_list(vis)
    wishes = []
    if "steam" in lig:
        for w in (b["lojas"].get("steam") or {}).get("desejos") or []:
            t = item_list.get(PR.norm(w["nome"]))
            wishes.append({"k": "d:" + PR.norm(w["nome"]), "nome": w["nome"], "appid": w.get("appid"), "preco": w.get("preco"),
                            "gratis": w.get("gratis") is True, "tid": t["id"] if t else "", "sit": LIBRARY.situation(t)})
    return {"jogos": games, "desejos": wishes, **stores_state(d)}


_PLAYED = {"chave": None, "min": {}}


def library_played(d):
    """{id do título: minutos jogados nas lojas ligadas}, para a ficha dizer quanto falta. Refeito só quando a lista ou a biblioteca
    mudam."""
    lig = R.enabled_stores(d)
    if not lig:
        return {}
    at = store.DATABASE.occasion("biblioteca")
    if not at:
        return {}
    key = (d["rev"], at, tuple(lig))
    if _PLAYED["chave"] != key:
        b = library_read()
        js = LIBRARY.do_merge({k: (b["lojas"].get(k) or {}).get("jogos") or [] for k in lig}, R.visible(d))
        _PLAYED.update(chave=key, min={j["tid"]: j["min"] for j in js if j["tid"] and j["min"]})
    return _PLAYED["min"]


def library_move(body, user_id=""):
    """Põe um jogo da Biblioteca na lista: em Quero jogar, Jogando ou Jogado. Já na lista: só muda. Fora dela: o jogo do
    IGDB com o mesmo nome (sem ele, a pessoa procura pelo Adicionar)."""
    k, to = str(body.get("k") or ""), body.get("para")
    if to not in ("quero", "jogando", "visto"):
        raise ValueError("para: quero, jogando ou visto.")
    d = store.read()
    if to == "visto" and not R.store_completed(d):
        raise ValueError(search.NO_HISTORY)
    library = library_state(d)
    e = next((x for x in library["jogos"] + library["desejos"] if x["k"] == k), None)
    if not e:
        raise ValueError("Esse jogo não está mais na Biblioteca.")
    fields = {"situacao": "visto"} if to == "visto" else {"situacao": "quero", "jogando": to == "jogando"}
    if not e["tid"]:
        if not catalogs.igdb_account()[0]:
            raise ValueError("Para pôr jogos na lista, ponha a conta do IGDB em Configurações › Integrações.")
        target = PR.norm(e["nome"])
        rs = [r for r in search.fetch(e["nome"], "jogo") if r.get("tipo") == "jogo"]
        r = next((r for r in rs if target in (PR.norm(r.get("nome")), PR.norm(r.get("original")))), None) or (rs[0] if len(rs) == 1 else None)
        if not r:
            raise ValueError(f"Não achei «{e['nome']}» no IGDB. Procure pelo Adicionar.")
        e["tid"] = titles.add({"tipo": "jogo", "igdb": r["igdb"], "situacao": "visto" if to == "visto" else "quero"}, home_assistant.me(user_id))["titulo"]["id"]
    return titles.change_title({"acao": "mudar", "id": e["tid"], "campos": fields})


def stores_round(now=None):
    """O laço: cada loja ligada e conectada, uma vez por dia; o Grátis na Epic de 6 em 6 horas; os preços no Conferir a
    cada (a partir do Horário), como as Novidades. O que está desligado não sai daqui."""
    d = store.read()
    now = now or news.news_now()
    b, ss = library_read(), store_sessions()
    for shop in R.enabled_stores(d):
        x = b["lojas"].get(shop) or {}
        if x.get("em") and LJ.STORES[shop].get("colada"):  # A Battle.net só muda quando a pessoa cola a lista de novo
            continue
        last = max(str(x.get("em") or ""), str(x.get("tentativa") or ""))
        going_on = x.get("faltam") and not x.get("erro")  # uma biblioteca comprida: o resto, na volta seguinte do laço
        if (ss.get(shop) or {}).get("ok") is True and (going_on or not last or now - (moment_or_none(last) or datetime.min) >= STORE_EVERY):
            store_refresh(shop)
    if R.free_enabled(d):
        g = prices_read()["gratis"]
        last = max(str(g.get("em") or ""), str(g.get("tentativa") or ""))
        if not last or now - (moment_or_none(last) or datetime.min) >= FREE_EVERY:
            prices.free_refresh()
    if free_games.is_due(now, d):
        free_games.refresh()
    if R.prices_enabled(d) and not PRICES_JOB["ativo"]:
        p = prices_read()
        if NV.is_due({"nov_cada": d["ajustes"]["pre_cada"], "nov_hora": d["ajustes"]["pre_hora"]}, {"ultima": p["ultima"], "tentativa": p.get("tentativa")}, now):
            with STORES_LOCK:
                p = prices_read()
                p["tentativa"] = now.isoformat(timespec="seconds")
                _write_json(PRICES_FILE, p)
                PRICES_JOB["ativo"] = True
            prices.safe_prices(auto=True)
        elif p.get("faltam") and (not p.get("erro") or now - (moment_or_none(p.get("tentativa")) or datetime.min) >= NV.ERROR_WAIT):  # uma lista comprida: o resto da volta, um tanto por laço
            PRICES_JOB["ativo"] = True
            prices.safe_prices(auto=True, again=True)


# A página do livro em Lendo segue o Kindle de quem está lendo
def kindle_books(pid):
    """Os livros em Quero ler e em Lendo que são dessa pessoa (ou de ninguém marcado)."""
    d = store.read()
    return [{k: t.get(k) for k in ("id", "nome", "autores", "paginas", "pagina")} for t in d["titulos"]
            if t["tipo"] == "livro" and t["situacao"] == "quero" and (not t["quem"] or pid in t["quem"])] if "livro" in R.enabled_kinds(d) else []


def kindle_move(tid, page, _pid):
    titles.change_title({"acao": "mudar", "id": tid, "campos": {"pagina": page}})


KINDLE = kindle_accounts.HomeKindle(os.path.join(settings.DATA_DIR, "kindle.json"), kindle_books, kindle_move, settings.log)


def kindle_round():
    """Sem os livros, o Kindle não é lido: a conta continua conectada, e a leitura volta com eles."""
    if "livro" in R.enabled_kinds(store.read()):
        KINDLE.back()


def stores_loop():
    while True:
        time.sleep(STORES_TICK)
        for name, back in (("Lojas:", stores_round), ("Kindle:", kindle_round), ("Avisos:", pending_notices.retry)):
            try:
                back()
            except Exception as e:  # noqa: BLE001 (o laço nunca para)
                settings.log(name, e)


TEXT_GAMES = 40


def prices_text(a):
    """A ferramenta precos: o menor preço dos jogos que a casa quer (os em promoção primeiro) e o Grátis na Epic."""
    d = store.read()
    st = prices.prices_state(d)
    names = {k: v["nome"] for k, v in st["jogos"].items()}
    target = PR.norm(a.get("jogo"))
    rows = []
    if st["precos"]:
        items = sorted(((names[k], v) for k, v in st["jogos"].items() if k in names and (not target or target in PR.norm(names[k]))),
                       key=lambda x: (not x[1]["promo"], x[0].lower()))
        source = "IsThereAnyDeal, no Brasil" if st["fonte"] == "itad" else "CheapShark, em dólar"
        rows.append(f"Menor preço ({source}" + (f"; conferido em {st['ultima']['at'][:10]}" if st["ultima"].get("at") else "; ainda não conferido") + "):")
        rows += [f"- {n}: {PR.price_txt(v)}" + (" — EM PROMOÇÃO" if v["promo"] else "") for n, v in items[:TEXT_GAMES]] or ["- nenhum jogo" + (f" com «{a['jogo']}»" if target else "") + " com preço ainda."]
        if len(items) > TEXT_GAMES:
            rows.append(f"Estes são {TEXT_GAMES} de {len(items)} jogos com preço: para outro, peça pelo nome (jogo).")
        if st["faltam"]:
            rows.append(f"A conferência continua: faltam {st['faltam']} jogos.")
        if st["erro"]:
            rows.append(f"Erro na última conferência: {st['erro']}")
    if st["gratis_ligado"]:
        g = st["gratis"]["itens"]
        rows.append("Grátis na Epic agora: " + ("; ".join(f"{x['nome']} ({PR.until_txt(x['ate'])})" for x in g) if g else "nenhum no momento."))
    return "\n".join(rows + free_games.text(d))


def library_text(a):
    d = store.read()
    b = library_state(d)
    return LIBRARY.text(b["jogos"], b["lojas"], a.get("busca") or "", a.get("loja") or "")
