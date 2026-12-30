"""Os consumíveis: o que foi comprado, trocado, amado ou odiado, as pilhas e a luz."""

from ai import photo_items
from ai import requests_inventaria as requests
from data import clean
from data import store
from helpers import dates
from helpers import text_inventaria as text
from services import devices
from services import enabled
import settings
from integrations import ha_devices as aparelhos_m
from services import item_energy as luz_m
from assistant import values_inventaria as values
from assistant import files


def _i_bought(a, who) -> str:
    it = values._find_item(a.get("id"))
    if not values._is_cons(it):
        raise values.ToolError(f"{it.get('name')} não é um consumível: o Comprei é dos consumíveis.")
    mud = {"_comprado": True}
    if a.get("duracao_dias") is not None:
        days = values._duration(a["duracao_dias"])
        if not days:
            raise values.ToolError("duracao_dias: de 1 a 3650 dias.")
        mud["dur"] = days
    elif not clean.clean_dur(it.get("dur")) and not dates.validity_of(it):
        raise values.ToolError(f"{it.get('name')} não tem duração estimada: mande duracao_dias (quanto costuma durar).")
    mud.update(values._packaging(a))
    new_item = store.STORE.update_item(it["id"], mud, who)
    return (f"Comprei anotado: {new_item.get('name')} dura {dates.dur_text(new_item.get('dur'))}, até {dates.br_day(dates.dur_until(new_item))}"
            if dates.dur_until(new_item) else f"Comprei anotado: {new_item.get('name')}") \
        + (f"; validade {dates.br_day(dates.validity_of(new_item))}" if dates.validity_of(new_item) else "") + "."


# -- Substituir e Arquivar (os consumíveis)
def _cons_by(v):
    """Um consumível pelo id, pelo código ou pelo nome exato (sem acento nem maiúscula), também nos arquivados; o que está
    em uso primeiro. None se não há."""
    s = " ".join(str(v or "").split())
    if not s:
        return None
    _, items = enabled.visible_data(archived=True)
    cons = [i for i in items if values._is_cons(i)]
    low, name = s.lower(), text.fold(s)
    findings = [i for i in cons if i.get("id") == s or str(i.get("id") or "").lower() == low or store.STORE.tag(i).lower() == low]
    findings = findings or clean.by_name(cons, name)
    return next((i for i in findings if not i.get("archived")), findings[0] if findings else None)


def _old(v) -> dict:
    it = values._find_item(v, archived=True)
    if not values._is_cons(it):
        raise values.ToolError(f"{it.get('name')} não é um consumível: só os consumíveis são substituídos.")
    return it


def _replaced(out) -> str:
    v, n = out["antigo"], out["novo"]
    until = dates.br_day(dates.dur_until(n))
    lasts = f", dura {dates.dur_text(n.get('dur'))}" + (f", até {until}" if until else "") if clean.clean_dur(n.get("dur")) else ""
    how = "voltou dos arquivados" if out["reativado"] else "cadastrado agora" if out["criado"] else "já estava cadastrado"
    return (f"Substituído: {v.get('name')} foi para os arquivados (o parecer dele fica guardado). No lugar, {n.get('name')} "
            f"({store.STORE.tag(n)}, {how}{lasts}).")


def _substitute(a, who) -> str:
    old = _old(a.get("antigo"))
    body = {}
    if a.get("duracao_dias") not in (None, 0):
        body["dur"] = values._duration(a["duracao_dias"])
    found = _cons_by(a.get("novo"))
    if found:
        body["id"] = found["id"]
    else:
        body["name"] = " ".join(str(a.get("novo") or "").split())
    return _replaced(store.STORE.substitute(old["id"], body, who))


def _replace_with_photo(a, who, attachment, attachments=None) -> str:
    """A foto da conversa no consumível que entra; sem o nome, a IA daqui lê a foto (fora da trava do Store). Todas as fotos da mensagem são do que
    entra (a IA lê a primeira)."""
    with store.STORE.lock:
        old = _old(a.get("antigo"))
        if old.get("archived"):
            raise values.ToolError(f"{old.get('name')} já está nos arquivados.")
    dur = values._duration(a["duracao_dias"]) if a.get("duracao_dias") not in (None, 0) else 0
    file_list = files._attachment_photos(attachment, attachments, 6)
    name, details, cat = " ".join(str(a.get("nome") or "").split()), "", ""
    if not name:
        def error(msg):
            files._without_files(file_list)
            return values.ToolError(msg)
        if not requests.ai_enabled():
            raise error("A foto chegou, mas a IA do InventarIA está desligada e não dá para ler o que é. Pergunte o nome do produto e chame de novo com nome.")
        try:
            read_set = photo_items.ai_identify({"file": file_list[0], "mode": "single", "consumivel": True}).get("items") or []
        except settings.ApiError as e:
            raise error(f"Não consegui ler a foto ({e.msg}) Pergunte o nome do produto e chame de novo com nome.") from None
        if not read_set:
            raise error("Não reconheci o produto na foto. Pergunte o nome e chame de novo com nome.")
        name, details, cat = read_set[0]["name"], read_set[0].get("details") or "", read_set[0].get("cat") or ""
    with store.STORE.lock:
        found = _cons_by(name)
        body = {"dur": dur} if dur else {}
        if found:
            body["id"] = found["id"]
            if not found.get("photos"):  # o que já existia fica com as fotos só se não tinha nenhuma
                store.STORE.update_item(found["id"], {"photos": file_list}, who)
            else:
                files._without_files(file_list)
        else:
            body.update({"name": name, "details": details, "photos": file_list, "source": "ia"})
            if cat:
                body["cat"] = cat
        return _replaced(store.STORE.substitute(old["id"], body, who))


def _archive(a, who) -> str:
    go_back = a.get("voltar_a_usar") is True
    if a.get("ids") is not None:  # Vários de uma vez, como o Arquivar do Selecionar dos Consumíveis
        if not isinstance(a["ids"], list) or not a["ids"]:
            raise values.ToolError("ids: uma lista com os ids ou os códigos dos consumíveis.")
        its = list({i["id"]: i for i in (_old(x) for x in a["ids"])}.values())
        they_change = [i for i in its if bool(i.get("archived")) == go_back]
        if they_change:
            store.STORE.update_items([{"id": i["id"], "archived": not go_back} for i in they_change], who)
        names = lambda xs: ", ".join(str(i.get("name") or "") for i in xs)
        already = [i for i in its if i not in they_change]
        txt = (f"Voltaram a ser usados: {names(they_change)}." if go_back else f"Foram para os arquivados: {names(they_change)} (o parecer de cada um fica guardado).") if they_change else ""
        return " ".join(x for x in (txt, f"{'Já estavam em uso' if go_back else 'Já estavam nos arquivados'}: {names(already)}." if already else "") if x)
    it = _old(a.get("id"))
    if go_back and not it.get("archived"):
        return f"{it.get('name')} já está em uso (não está nos arquivados)."
    if not go_back and it.get("archived"):
        return f"{it.get('name')} já está nos arquivados."
    new_item = store.STORE.archive_item(it["id"], not go_back, who)
    return (f"{new_item.get('name')} voltou a ser usado." if go_back
            else f"{new_item.get('name')} foi para os arquivados (o parecer dele fica guardado; volta com voltar_a_usar).")


# -- o Amei e o Odiei (o que o coração da linha e o Vocês gostaram? da ficha fazem)
def _taste(a, who) -> str:
    g = {"amei": "amei", "odiei": "odiei", "tirar": ""}.get(a.get("gosto"))
    if g is None:
        raise values.ToolError("gosto: amei, odiei ou tirar.")
    if a.get("ids") is not None:
        if not isinstance(a["ids"], list) or not a["ids"]:
            raise values.ToolError("ids: uma lista com os ids ou os códigos dos consumíveis.")
        its = list({i["id"]: i for i in (_old(x) for x in a["ids"])}.values())
    else:
        its = [_old(a.get("id"))]
    body = {"gosto": g}
    if a.get("por_que") is not None and g:
        body["porque"] = " ".join(str(a["por_que"]).split())
    done = [store.STORE.set_taste(i["id"], body, who) for i in its]
    names = ", ".join(str(i.get("name") or "") for i in done)
    if not g:
        return f"Sem o Amei e sem o Odiei: {names}."
    by = (done[0].get("gosto") or {}).get("por") if len(done) == 1 else body.get("porque")
    return (f"{'Amados' if g == 'amei' else 'Odiados (o EconomIA não sugere mais)'}: {names}" + (f" (por quê: {by})" if by else "") + "."
            + ("" if by or len(done) > 1 else " Se a pessoa disser por quê, guarde em por_que."))


# -- as marcas e os produtos odiados (Mais › Amados e odiados)
def _enabled_cons():
    if not enabled.consumables_enabled():
        raise values.ToolError("Os consumíveis estão desligados (Mais › Configurações › Opções › Usar consumíveis). Diga isso à pessoa.")


def _loved_and_disliked() -> str:
    _enabled_cons()
    cats = {}
    for it in store.STORE.sorted_items():
        g = clean.clean_taste(it.get("gosto"))
        if not g or not values._is_cons(it):
            continue
        row = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "categoria": store.STORE.cat_of(it)}
        if g.get("por"):
            row["por_que"] = g["por"]
        if it.get("archived"):
            row["arquivado"] = True
        cats.setdefault("amados" if g["v"] == "amei" else "odiados", []).append(row)
    brands = lambda item_list: [{"id": o["id"], "tipo": o["tipo"], "nome": o["nome"], **({"por_que": o["por"]} if o.get("por") else {})}  # noqa: E731
                            for o in item_list]
    # E as marcas e os produtos amados de fora do inventário (marcados no Escolher a marca do EconomIA)
    return values._json({"amados": cats.get("amados", []), "odiados": cats.get("odiados", []), "marcas_e_produtos_amados": brands(store.STORE.loved()),
                  "marcas_e_produtos_odiados": brands(store.STORE.disliked())})


def _light_of() -> dict:
    """O read_electricity do devices.py; sem o Home Assistant, vazio com o erro."""
    try:
        return devices.read_electricity()
    except settings.ApiError as e:
        return {"gastos": [], "preco": None, "medidores": [], "erro": e.msg}


def _electricity_expense(a) -> str:
    """{itens: [{id, codigo, nome, comodo, por_mes, kwh_por_mes, dias_medidos}], total_por_mes, preco_do_kwh}, do que mais gasta para o que menos."""
    r = _light_of()
    if r.get("erro"):
        raise values.ToolError(r["erro"])
    items = []
    for g in r["gastos"]:
        it = store.STORE.item(g["id"])
        items.append({"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "comodo": (store.STORE.room(it["room"]) or {}).get("name") or "",
                      "por_mes": luz_m.txt(g).replace("\u00a0", " "), "kwh_por_mes": g["kwh"], "dias_medidos": g["dias"]})
    total = sum(g["reais"] for g in r["gastos"] if g["reais"] is not None)
    return values._json({"itens": items, "preco_do_kwh": r["preco"], **({"total_por_mes": luz_m.brl(total).replace("\u00a0", " ")} if total else {}),
                  **({} if r["preco"] else {"aviso": "Sem o preço do kWh: ele fica no GerencIA (Mais › Configurações › Integrações › Conta de luz)."}),
                  **({"medidores": r["medidores"]} if a.get("medidores") is True else {})})


def _batteries() -> str:
    """{aparelhos: [{id?, nome, comodo, pilha, bateria, fraca, sensores}]}: os que têm a pilha conhecida, a mais fraca antes. O item
    ligado manda no nome e na pilha; um aparelho sem item vem com a do Battery Notes, sem o id."""
    rows, low = [], devices.weak_one()
    for a in devices.read_devices():
        it = next((i for i in store.STORE.data["items"] if set(i.get("ha") or []) & set(a["ids"])), None)
        p = (devices.item_battery(it) if it else None) or a["pilha"]
        if p:
            n = a["bateria"]
            rows.append((101 if n is None else n, {
                **({"id": it["id"]} if it else {}), "nome": (it or {}).get("name") or a["nome"],
                "comodo": ((store.STORE.room(it["room"]) or {}).get("name") if it else a["area"]) or "", "pilha": aparelhos_m.battery_txt(p),
                **({"bateria": aparelhos_m.battery_label(n), "fraca": n <= low, "sensores": a["sensores"]} if n is not None else {})}))
    return values._json({"aparelhos": [x for _n, x in sorted(rows, key=lambda x: (x[0], text.fold(x[1]["nome"])))]})


def _dislike_brand(a, who) -> str:
    _enabled_cons()
    kind = a.get("tipo") or "marca"
    if kind not in clean.DISLIKED_KINDS:
        raise values.ToolError("tipo: marca ou produto.")
    name = " ".join(str(a.get("nome") or "").split())
    if a.get("tirar") is True:
        item_list = store.STORE.disliked()
        o = next((x for x in item_list if a.get("id") and x["id"] == a["id"]), None) or next(
            (x for x in item_list if name and text.fold(x["nome"]) == text.fold(name) and (not a.get("tipo") or x["tipo"] == kind)), None)
        if not o:
            names = "; ".join(f"{x['nome']} ({x['tipo']}, id {x['id']})" for x in item_list) or "nenhum"
            raise values.ToolError(f"Não achei esse nos odiados. Os odiados: {names}.")
        store.STORE.remove_disliked(o["id"])
        return f"{o['nome']} saiu dos odiados: o EconomIA pode sugerir de novo."
    if not name:
        raise values.ToolError("nome: a marca ou o produto que odeiam.")
    body = {"tipo": kind, "nome": name}
    if a.get("por_que") is not None:
        body["porque"] = a["por_que"]
    o = store.STORE.add_disliked(body, who)
    return (f"{'A marca' if o['tipo'] == 'marca' else 'O produto'} {o['nome']} está nos odiados" + (f" (por quê: {o['por']})" if o.get("por") else "")
            + ": o EconomIA não sugere mais." + ("" if o.get("por") else " Se a pessoa disser por quê, guarde em por_que."))
