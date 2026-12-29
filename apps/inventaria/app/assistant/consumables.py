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


def _comprei(a, quem) -> str:
    it = values._achar_item(a.get("id"))
    if not values._eh_cons(it):
        raise values.ErroFerramenta(f"{it.get('name')} não é um consumível: o Comprei é dos consumíveis.")
    mud = {"_comprado": True}
    if a.get("duracao_dias") is not None:
        dias = values._duracao(a["duracao_dias"])
        if not dias:
            raise values.ErroFerramenta("duracao_dias: de 1 a 3650 dias.")
        mud["dur"] = dias
    elif not clean.clean_dur(it.get("dur")) and not dates.validade_de(it):
        raise values.ErroFerramenta(f"{it.get('name')} não tem duração estimada: mande duracao_dias (quanto costuma durar).")
    mud.update(values._embalagem(a))
    novo = store.STORE.update_item(it["id"], mud, quem)
    return (f"Comprei anotado: {novo.get('name')} dura {dates.dur_text(novo.get('dur'))}, até {dates.dia_br(dates.dur_until(novo))}"
            if dates.dur_until(novo) else f"Comprei anotado: {novo.get('name')}") \
        + (f"; validade {dates.dia_br(dates.validade_de(novo))}" if dates.validade_de(novo) else "") + "."


# -- Substituir e Arquivar (os consumíveis)
def _cons_por(v):
    """Um consumível pelo id, pelo código ou pelo nome exato (sem acento nem maiúscula), também nos arquivados; o que está
    em uso primeiro. None se não há."""
    s = " ".join(str(v or "").split())
    if not s:
        return None
    _, items = enabled.visible_data(arquivados=True)
    cons = [i for i in items if values._eh_cons(i)]
    low, nome = s.lower(), text.fold(s)
    achados = [i for i in cons if i.get("id") == s or str(i.get("id") or "").lower() == low or store.STORE.tag(i).lower() == low]
    achados = achados or clean.pelo_nome(cons, nome)
    return next((i for i in achados if not i.get("archived")), achados[0] if achados else None)


def _antigo(v) -> dict:
    it = values._achar_item(v, arquivados=True)
    if not values._eh_cons(it):
        raise values.ErroFerramenta(f"{it.get('name')} não é um consumível: só os consumíveis são substituídos.")
    return it


def _substituiu(out) -> str:
    v, n = out["antigo"], out["novo"]
    ate = dates.dia_br(dates.dur_until(n))
    dura = f", dura {dates.dur_text(n.get('dur'))}" + (f", até {ate}" if ate else "") if clean.clean_dur(n.get("dur")) else ""
    como = "voltou dos arquivados" if out["reativado"] else "cadastrado agora" if out["criado"] else "já estava cadastrado"
    return (f"Substituído: {v.get('name')} foi para os arquivados (o parecer dele fica guardado). No lugar, {n.get('name')} "
            f"({store.STORE.tag(n)}, {como}{dura}).")


def _substituir(a, quem) -> str:
    old = _antigo(a.get("antigo"))
    corpo = {}
    if a.get("duracao_dias") not in (None, 0):
        corpo["dur"] = values._duracao(a["duracao_dias"])
    achado = _cons_por(a.get("novo"))
    if achado:
        corpo["id"] = achado["id"]
    else:
        corpo["name"] = " ".join(str(a.get("novo") or "").split())
    return _substituiu(store.STORE.substitute(old["id"], corpo, quem))


def _substituir_por_foto(a, quem, anexo, anexos=None) -> str:
    """A foto da conversa no consumível que entra; sem o nome, a IA daqui lê a foto (fora da trava do Store). Todas as fotos da mensagem são do que
    entra (a IA lê a primeira)."""
    with store.STORE.lock:
        old = _antigo(a.get("antigo"))
        if old.get("archived"):
            raise values.ErroFerramenta(f"{old.get('name')} já está nos arquivados.")
    dur = values._duracao(a["duracao_dias"]) if a.get("duracao_dias") not in (None, 0) else 0
    arquivos = files._fotos_dos_anexos(anexo, anexos, 6)
    nome, detalhes, cat = " ".join(str(a.get("nome") or "").split()), "", ""
    if not nome:
        def erro(msg):
            files._sem_arquivos(arquivos)
            return values.ErroFerramenta(msg)
        if not requests.ai_enabled():
            raise erro("A foto chegou, mas a IA do InventarIA está desligada e não dá para ler o que é. Pergunte o nome do produto e chame de novo com nome.")
        try:
            lidos = photo_items.ai_identify({"file": arquivos[0], "mode": "single", "consumivel": True}).get("items") or []
        except settings.ApiError as e:
            raise erro(f"Não consegui ler a foto ({e.msg}) Pergunte o nome do produto e chame de novo com nome.") from None
        if not lidos:
            raise erro("Não reconheci o produto na foto. Pergunte o nome e chame de novo com nome.")
        nome, detalhes, cat = lidos[0]["name"], lidos[0].get("details") or "", lidos[0].get("cat") or ""
    with store.STORE.lock:
        achado = _cons_por(nome)
        corpo = {"dur": dur} if dur else {}
        if achado:
            corpo["id"] = achado["id"]
            if not achado.get("photos"):  # o que já existia fica com as fotos só se não tinha nenhuma
                store.STORE.update_item(achado["id"], {"photos": arquivos}, quem)
            else:
                files._sem_arquivos(arquivos)
        else:
            corpo.update({"name": nome, "details": detalhes, "photos": arquivos, "source": "ia"})
            if cat:
                corpo["cat"] = cat
        return _substituiu(store.STORE.substitute(old["id"], corpo, quem))


def _arquivar(a, quem) -> str:
    voltar = a.get("voltar_a_usar") is True
    if a.get("ids") is not None:  # Vários de uma vez, como o Arquivar do Selecionar dos Consumíveis
        if not isinstance(a["ids"], list) or not a["ids"]:
            raise values.ErroFerramenta("ids: uma lista com os ids ou os códigos dos consumíveis.")
        its = list({i["id"]: i for i in (_antigo(x) for x in a["ids"])}.values())
        mudam = [i for i in its if bool(i.get("archived")) == voltar]
        if mudam:
            store.STORE.update_items([{"id": i["id"], "archived": not voltar} for i in mudam], quem)
        nomes = lambda xs: ", ".join(str(i.get("name") or "") for i in xs)
        ja = [i for i in its if i not in mudam]
        txt = (f"Voltaram a ser usados: {nomes(mudam)}." if voltar else f"Foram para os arquivados: {nomes(mudam)} (o parecer de cada um fica guardado).") if mudam else ""
        return " ".join(x for x in (txt, f"{'Já estavam em uso' if voltar else 'Já estavam nos arquivados'}: {nomes(ja)}." if ja else "") if x)
    it = _antigo(a.get("id"))
    if voltar and not it.get("archived"):
        return f"{it.get('name')} já está em uso (não está nos arquivados)."
    if not voltar and it.get("archived"):
        return f"{it.get('name')} já está nos arquivados."
    novo = store.STORE.archive_item(it["id"], not voltar, quem)
    return (f"{novo.get('name')} voltou a ser usado." if voltar
            else f"{novo.get('name')} foi para os arquivados (o parecer dele fica guardado; volta com voltar_a_usar).")


# -- o Amei e o Odiei (o que o coração da linha e o Vocês gostaram? da ficha fazem)
def _gosto(a, quem) -> str:
    g = {"amei": "amei", "odiei": "odiei", "tirar": ""}.get(a.get("gosto"))
    if g is None:
        raise values.ErroFerramenta("gosto: amei, odiei ou tirar.")
    if a.get("ids") is not None:
        if not isinstance(a["ids"], list) or not a["ids"]:
            raise values.ErroFerramenta("ids: uma lista com os ids ou os códigos dos consumíveis.")
        its = list({i["id"]: i for i in (_antigo(x) for x in a["ids"])}.values())
    else:
        its = [_antigo(a.get("id"))]
    corpo = {"gosto": g}
    if a.get("por_que") is not None and g:
        corpo["porque"] = " ".join(str(a["por_que"]).split())
    feitos = [store.STORE.set_gosto(i["id"], corpo, quem) for i in its]
    nomes = ", ".join(str(i.get("name") or "") for i in feitos)
    if not g:
        return f"Sem o Amei e sem o Odiei: {nomes}."
    por = (feitos[0].get("gosto") or {}).get("por") if len(feitos) == 1 else corpo.get("porque")
    return (f"{'Amados' if g == 'amei' else 'Odiados (o EconomIA não sugere mais)'}: {nomes}" + (f" (por quê: {por})" if por else "") + "."
            + ("" if por or len(feitos) > 1 else " Se a pessoa disser por quê, guarde em por_que."))


# -- as marcas e os produtos odiados (Mais › Amados e odiados)
def _cons_ligados():
    if not enabled.consumiveis_enabled():
        raise values.ErroFerramenta("Os consumíveis estão desligados (Mais › Configurações › Opções › Usar consumíveis). Diga isso à pessoa.")


def _amados_e_odiados() -> str:
    _cons_ligados()
    cats = {}
    for it in store.STORE.sorted_items():
        g = clean.clean_gosto(it.get("gosto"))
        if not g or not values._eh_cons(it):
            continue
        linha = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "categoria": store.STORE.cat_of(it)}
        if g.get("por"):
            linha["por_que"] = g["por"]
        if it.get("archived"):
            linha["arquivado"] = True
        cats.setdefault("amados" if g["v"] == "amei" else "odiados", []).append(linha)
    marcas = lambda lista: [{"id": o["id"], "tipo": o["tipo"], "nome": o["nome"], **({"por_que": o["por"]} if o.get("por") else {})}  # noqa: E731
                            for o in lista]
    # E as marcas e os produtos amados de fora do inventário (marcados no Escolher a marca do EconomIA)
    return values._json({"amados": cats.get("amados", []), "odiados": cats.get("odiados", []), "marcas_e_produtos_amados": marcas(store.STORE.amados()),
                  "marcas_e_produtos_odiados": marcas(store.STORE.odiados())})


def _luz_de() -> dict:
    """O luz_ler do devices.py; sem o Home Assistant, vazio com o erro."""
    try:
        return devices.luz_ler()
    except settings.ApiError as e:
        return {"gastos": [], "preco": None, "medidores": [], "erro": e.msg}


def _gasto_de_luz(a) -> str:
    """{itens: [{id, codigo, nome, comodo, por_mes, kwh_por_mes, dias_medidos}], total_por_mes, preco_do_kwh}, do que mais gasta para o que menos."""
    r = _luz_de()
    if r.get("erro"):
        raise values.ErroFerramenta(r["erro"])
    itens = []
    for g in r["gastos"]:
        it = store.STORE.item(g["id"])
        itens.append({"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "", "comodo": (store.STORE.room(it["room"]) or {}).get("name") or "",
                      "por_mes": luz_m.txt(g).replace("\u00a0", " "), "kwh_por_mes": g["kwh"], "dias_medidos": g["dias"]})
    total = sum(g["reais"] for g in r["gastos"] if g["reais"] is not None)
    return values._json({"itens": itens, "preco_do_kwh": r["preco"], **({"total_por_mes": luz_m.reais(total).replace("\u00a0", " ")} if total else {}),
                  **({} if r["preco"] else {"aviso": "Sem o preço do kWh: ele fica no GerencIA (Mais › Configurações › Integrações › Conta de luz)."}),
                  **({"medidores": r["medidores"]} if a.get("medidores") is True else {})})


def _pilhas() -> str:
    """{aparelhos: [{id?, nome, comodo, pilha, bateria, fraca, sensores}]}: os que têm a pilha conhecida, a mais fraca antes. O item
    ligado manda no nome e na pilha; um aparelho sem item vem com a do Battery Notes, sem o id."""
    linhas = []
    for a in devices.aparelhos_ler():
        it = next((i for i in store.STORE.data["items"] if set(i.get("ha") or []) & set(a["ids"])), None)
        p = (devices.pilha_do_item(it) if it else None) or a["pilha"]
        if p:
            n = a["bateria"]
            linhas.append((101 if n is None else n, {
                **({"id": it["id"]} if it else {}), "nome": (it or {}).get("name") or a["nome"],
                "comodo": ((store.STORE.room(it["room"]) or {}).get("name") if it else a["area"]) or "", "pilha": aparelhos_m.pilha_txt(p),
                **({"bateria": aparelhos_m.bateria_txt(n), "fraca": n <= aparelhos_m.FRACA, "sensores": a["sensores"]} if n is not None else {})}))
    return values._json({"aparelhos": [x for _n, x in sorted(linhas, key=lambda x: (x[0], text.fold(x[1]["nome"])))]})


def _odiar_marca(a, quem) -> str:
    _cons_ligados()
    tipo = a.get("tipo") or "marca"
    if tipo not in clean.TIPOS_ODIADO:
        raise values.ErroFerramenta("tipo: marca ou produto.")
    nome = " ".join(str(a.get("nome") or "").split())
    if a.get("tirar") is True:
        lista = store.STORE.odiados()
        o = next((x for x in lista if a.get("id") and x["id"] == a["id"]), None) or next(
            (x for x in lista if nome and text.fold(x["nome"]) == text.fold(nome) and (not a.get("tipo") or x["tipo"] == tipo)), None)
        if not o:
            nomes = "; ".join(f"{x['nome']} ({x['tipo']}, id {x['id']})" for x in lista) or "nenhum"
            raise values.ErroFerramenta(f"Não achei esse nos odiados. Os odiados: {nomes}.")
        store.STORE.remove_odiado(o["id"])
        return f"{o['nome']} saiu dos odiados: o EconomIA pode sugerir de novo."
    if not nome:
        raise values.ErroFerramenta("nome: a marca ou o produto que odeiam.")
    corpo = {"tipo": tipo, "nome": nome}
    if a.get("por_que") is not None:
        corpo["porque"] = a["por_que"]
    o = store.STORE.add_odiado(corpo, quem)
    return (f"{'A marca' if o['tipo'] == 'marca' else 'O produto'} {o['nome']} está nos odiados" + (f" (por quê: {o['por']})" if o.get("por") else "")
            + ": o EconomIA não sugere mais." + ("" if o.get("por") else " Se a pessoa disser por quê, guarde em por_que."))
