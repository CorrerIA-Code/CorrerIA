"""O menor preço dos jogos que a casa quer."""
import threading
from datetime import datetime, timezone

from ai import ai_odisseia as IA
from integrations import game_stores as LJ
from integrations import game_prices as PR
from services import title_rules as R
from data import store
from services import covers
from services import news
from services import pending_notices
from services import releases
from services import stores
import settings

# ---------------------------------------------------------------- o menor preço (IsThereAnyDeal; sem a chave, CheapShark)

def save_itad(body):
    key = "".join(str(body.get("chave") or "").split())
    with stores.STORES_LOCK:
        ss = stores.store_sessions()
        if not key:
            ss.pop("itad", None)
        else:
            if not PR.ITAD_KEY_RE.match(key):
                raise ValueError("A chave do IsThereAnyDeal tem só letras e números. Copie de novo.")
            ss["itad"] = {"chave": key}
        stores._write_json(stores.STORES_FILE, ss)
        p = stores.prices_read()
        p.update(erro="", tipo="")
        stores._write_json(stores.PRICES_FILE, p)
    return stores.stores_state()["itad"]


def target_prices(d, b=None):
    """Os jogos dos preços: os de Quero jogar (sem os que a casa já tem numa loja nem os Jogando) e a lista de desejos da
    Steam. O número da Steam, quando a biblioteca ou a lista de desejos dizem."""
    b = b or stores.library_read()
    lig = R.enabled_stores(d)
    has, appid = set(), {}
    for shop in lig:
        x = b["lojas"].get(shop) or {}
        for j in x.get("jogos") or []:
            has.add(PR.norm(j["nome"]))
            if j.get("appid"):
                appid[PR.norm(j["nome"])] = j["appid"]
        for w in x.get("desejos") or []:
            if w.get("appid"):
                appid[PR.norm(w["nome"])] = w["appid"]
    out, seen_items = [], set()
    for t in R.visible(d):
        n = PR.norm(t["nome"])
        if t["tipo"] == "jogo" and t["situacao"] == "quero" and not t.get("jogando") and n not in has and n not in seen_items:
            seen_items.add(n)
            out.append({"k": t["id"], "nome": t["nome"], "appid": appid.get(n) or appid.get(PR.norm(t.get("original")))})
    if "steam" in lig:
        for w in (b["lojas"].get("steam") or {}).get("desejos") or []:
            n = PR.norm(w["nome"])
            if n not in seen_items and n not in has and not w.get("gratis"):  # O desejo que a casa já tem em outra loja fica de fora
                seen_items.add(n)
                out.append({"k": "d:" + n, "nome": w["nome"], "appid": w.get("appid")})
    return out


def prices_state(d=None):
    d = d or store.read()
    busy = stores.PRICES_JOB["ativo"]  # antes dos preços: a conferência que acabasse no meio saía como parada, com os de antes, e a tela não perguntava mais
    p = stores.prices_read()
    pre, gra = R.prices_enabled(d), R.free_enabled(d)
    targets = target_prices(d) if pre else []
    names = {a["k"]: a["nome"] for a in targets}
    games = {k: dict(v, promo=PR.on_promotion(v), nome=names[k]) for k, v in p["jogos"].items() if k in names}
    g = p["gratis"]
    return {"precos": pre, "gratis_ligado": gra, "jogos": games, "alvos": list(names), "ultima": p["ultima"] if pre else {}, "faltam": _left(targets, p), "erro": str(p.get("erro") or "") if pre else "",
            "ativo": busy, "fonte": "itad" if stores.itad_key() else "cheapshark",
            "gratis": {"itens": g.get("itens") or [], "em": g.get("em", ""), "erro": g.get("erro", "")} if gra else {"itens": []}}


def _left(targets, p):
    """Quantos jogos ainda faltam na volta de agora (p["volta"]: quando ela começou)."""
    return sum(1 for a in targets if p["vistos"].get(a["k"], "") < p.get("volta", "")) if p.get("faltam") else 0


def prices_check(auto=False, again=False):
    """Os preços de agora e o menor de todos dos jogos que a casa quer; os que entraram em promoção (com desconto e até 10%
    acima do menor de todos) vão no aviso da conferência sozinha, uma vez por queda: a da pessoa não avisa, e o que ela achou espera a próxima. São
    até PRICES_MAX por vez, os que esperam há mais tempo primeiro: again continua a volta que começou antes, e o aviso sai quando ela acaba, com
    todos juntos."""
    d = store.read()
    if not R.prices_enabled(d):
        return []
    with stores.STORES_LOCK:
        p = stores.prices_read()
    every_game = target_prices(d)
    again = again and bool(p.get("volta"))
    waiting = [a for a in every_game if not again or p["vistos"].get(a["k"], "") < p["volta"]]
    targets = sorted(waiting, key=lambda a: p["vistos"].get(a["k"], ""))[:stores.PRICES_MAX]
    now, key = settings.now_iso(), stores.itad_key()
    try:
        if key:
            new_ones = PR.itad_prices(key, PR.itad_ids(key, targets, p["itad"]), now)
        else:
            if not p.get("cs_lojas") or not str(p.get("cs_lojas_em") or "").startswith(now[:7]):
                p["cs_lojas"], p["cs_lojas_em"] = PR.cs_stores(), now
            new_ones = PR.cs_prices(PR.cs_ids(targets, p["cs"]), p["cs_lojas"], now)
    except LJ.StoreError as e:
        msg = "A chave do IsThereAnyDeal não vale mais. Ponha de novo." if e.kind == "sessao" else str(e)
        with stores.STORES_LOCK:
            p2 = stores.prices_read()
            p2.update(erro=msg, tipo=e.kind, tentativa=now, itad=p["itad"], cs=p["cs"])
            stores._write_json(stores.PRICES_FILE, p2)
        settings.log("Preços:", msg)
        return []
    valid_items = {a["k"]: a["nome"] for a in every_game}
    wanted = {n for a in every_game for n in (f"a:{a.get('appid')}", f"n:{PR.norm(a['nome'])}")}  # os números guardados dos jogos que ninguém quer mais saem
    ids = p["itad"] if key else p["cs"]
    seen_now = [a["k"] for a in targets if key or PR.cs_key(a) in ids]  # o que a CheapShark ainda não procurou continua na frente
    entered = []
    with stores.STORES_LOCK:
        p2 = stores.prices_read()
        games = {k: v for k, v in {**p2["jogos"], **new_ones}.items() if k in valid_items}
        for k, pr in games.items():
            if PR.on_promotion(pr):
                v = pr["atual"]["valor"]
                if k not in p2["avisados"] or v < p2["avisados"][k] - 0.005:
                    entered.append(k)
                    p2["avisados"][k] = v
            else:
                p2["avisados"].pop(k, None)
        p2.update(jogos=games, itad={k: v for k, v in p["itad"].items() if k in wanted}, cs={k: v for k, v in p["cs"].items() if k in wanted}, erro="", tipo="",
                  cs_lojas=p.get("cs_lojas") or {}, cs_lojas_em=p.get("cs_lojas_em", ""),
                  vistos={k: v for k, v in {**p2["vistos"], **dict.fromkeys(seen_now, now)}.items() if k in valid_items})
        if not again:
            p2["volta"] = now
        p2["faltam"] = True
        left = p2["faltam"] = _left(every_game, p2)
        p2["ultima"] = {"at": p2["volta"], "jogos": len(every_game) - left, "promo": sum(1 for v in games.values() if PR.on_promotion(v))}
        keys = {name: k for k, name in valid_items.items()}  # a versão antiga guardava [nome, preço]
        p2["entraram"] = [k for k in dict.fromkeys([*(x if isinstance(x, str) else keys.get(x[0]) for x in p2.get("entraram") or []), *entered]) if k in games and k in p2["avisados"]]
        ready = p2.pop("entraram") if auto and not left else []
        stores._write_json(stores.PRICES_FILE, p2)
    if ready:
        pending_notices.send("precos", [[k, valid_items[k]] for k in ready])
    return [(valid_items[k], games[k]) for k in entered]


def promotion_text(items):
    """O aviso dos jogos ([chave, nome]) que continuam em promoção, com o preço de agora."""
    games = stores.prices_read()["jogos"] if R.prices_enabled(store.read()) else {}
    names = {k: name for k, name in items if PR.on_promotion(games.get(k))}
    return PR.promotion_notice([(name, games[k]) for k, name in names.items()])


def prices_start():
    with stores.STORES_LOCK:
        if stores.PRICES_JOB["ativo"]:
            return prices_state()
        stores.PRICES_JOB["ativo"] = True
    threading.Thread(target=safe_prices, daemon=True).start()
    return prices_state()


def safe_prices(auto=False, again=False):
    try:
        prices_check(auto, again)
    except Exception as e:  # noqa: BLE001
        settings.log("Preços:", e)
    finally:
        stores.PRICES_JOB["ativo"] = False


def free_refresh():
    """Os grátis de agora na Epic; os que apareceram depois da primeira olhada vão no aviso (com o Avisar ligado)."""
    if not R.free_enabled(store.read()):
        return []
    try:
        items = PR.epic_free(datetime.fromisoformat(settings.now_iso()).astimezone())
    except LJ.StoreError as e:
        with stores.STORES_LOCK:
            p = stores.prices_read()
            p["gratis"].update(erro=str(e), tipo=e.kind, tentativa=settings.now_iso())
            stores._write_json(stores.PRICES_FILE, p)
        settings.log("Grátis na Epic:", e)
        return []
    with stores.STORES_LOCK:
        p = stores.prices_read()
        g = p["gratis"]
        first = not isinstance(g.get("vistos"), list)
        seen_items = set(g.get("vistos") or [])
        new_ones = [x for x in items if x["id"] not in seen_items]
        g.update(itens=items, em=settings.now_iso(), erro="", tipo="", vistos=list(dict.fromkeys([*(g.get("vistos") or []), *(x["id"] for x in items)]))[-200:])
        stores._write_json(stores.PRICES_FILE, p)
    if new_ones and not first:
        pending_notices.send("gratis", new_ones)
    return new_ones


def free_text(items):
    """O aviso dos grátis na Epic que ainda valem."""
    now = datetime.fromisoformat(settings.now_iso()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")  # como o ate, do epic_free
    return PR.free_notice([g for g in items if not g["ate"] or g["ate"] >= now]) if R.free_enabled(store.read()) else None


def notify_to(key_for, notice_key, text, tag, full_path, channel, to=None, teste=False):
    """O aviso no celular de quem recebe (Quem recebe do Menor preço ou do Grátis na Epic); devolve quantos celulares."""
    a = store.read()["ajustes"]
    if not teste and not a.get(notice_key):
        return 0
    to = to if to is not None else a.get(key_for) or []
    if not text or not to:
        return 0
    try:
        ps = {p["id"]: p for p in news.NOTICES.people_list()}
    except (*covers.ERRORS, IA.AiError, ValueError, TypeError) as e:
        settings.log("Avisos: sem as pessoas do Home Assistant:", e)
        return 0
    targets = list(dict.fromkeys(c for pid in to for c in (ps.get(pid) or {}).get("celulares", [])))
    return news.NOTICES.submit(targets, text, tag, full_path=full_path, channel=channel) if targets else 0


def notices_needed(d):
    """Quem recebe: com as Novidades dos jogos, o Menor preço, o Grátis na Epic, o aviso do que sai ou o dos streamings ligados."""
    if R.prices_enabled(d) or R.free_enabled(d) or d["ajustes"]["sai_aviso"] or d["ajustes"]["ser_aviso"] or d["ajustes"]["ser_saida"]:
        return
    news.news_needs(d)


def prices_test(which, user_id):
    """Testar no meu celular: o aviso de exemplo do Menor preço (pre) ou do Grátis na Epic (gra)."""
    d = store.read()
    if not (R.prices_enabled(d) if which == "pre" else R.free_enabled(d)):
        raise ValueError("Ligue primeiro em Configurações › Integrações.")
    me_ = releases.me_with_phone(user_id)
    text = (PR.promotion_notice([("Jogo de exemplo", {"atual": {"valor": 9.9, "moeda": "BRL", "loja": "Loja de exemplo", "corte": 80}, "menor": {"valor": 9.9, "moeda": "BRL"}})])
             if which == "pre" else PR.free_notice([{"nome": "Jogo de exemplo", "ate": settings.now_iso()[:16]}]))
    n = notify_to(which + "_para", which + "_aviso", text, "odisseia-teste", "/", "Promoções dos jogos" if which == "pre" else "Grátis na Epic", [me_["id"]], teste=True)
    if not n:
        raise ValueError("O Home Assistant não aceitou o aviso.")
    return {"celulares": n}
