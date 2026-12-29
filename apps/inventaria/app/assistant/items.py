"""Um item: ver, cadastrar, editar, mover, juntar, apagar e trazer de volta."""

import json
import re
from ai import conversation
from ai import requests_inventaria as requests
from data import clean
from data import store
from helpers import dates
from helpers import text_inventaria as text
from integrations import cronologia
from integrations import resolvia
from integrations import vehicle_prices
from services import deleted
from services import devices
from services import enabled
from services import features
from services import merge
from services import news as news_mod
from services import opinion
from services import warranty
import settings
from integrations import ha_devices as aparelhos_m
from integrations import fipe as fipe_m
from services import merge_rules as juntar_m
from services import item_energy as luz_m
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions
from assistant import overview
from assistant import rooms as assistant_rooms
from assistant import consumables
from assistant import sales
from assistant import files


def _usado_em(v):
    """Os ids dos cômodos onde o consumível é usado ([] tira). Só com Consumíveis por cômodo ligado.
    Mais de um, separados por ponto e vírgula («Cozinha; Lavanderia») ou numa lista."""
    if not enabled.cons_comodo_enabled():
        raise values.ErroFerramenta("usado_em: os Consumíveis por cômodo estão desligados no InventarIA (Mais › Configurações › Opções). Mande sem usado_em.")
    nomes = v if isinstance(v, list) else str(v or "").split(";")
    ids = []
    for nome in (str(x).strip() for x in nomes):
        if not nome:
            continue
        room = values._achar_comodo(nome)
        if isinstance(room, str) or values._area(room):
            raise values.ErroFerramenta("usado_em: um cômodo da casa (não Bens nem Consumíveis).")
        if room["id"] not in ids:
            ids.append(room["id"])
    return ids


def _item_das_tarefas(a):
    if not resolvia.resolvia_on():
        raise values.ErroFerramenta("Ligue Usar equipamentos no ResolvIA (Mais › Configurações › Integrações › InventarIA) para ver e criar tarefas dos itens.")
    with store.STORE.lock:
        it = dict(values._achar_item(a.get("id")))
        if values._eh_cons(it):
            raise values.ErroFerramenta("Um consumível não tem tarefas no ResolvIA: vale num item da casa ou num bem.")
    return it


def _fipe(a) -> str:
    """O valor na Tabela FIPE de agora, de um bem com o código ou de um código e ano; só lê."""
    it = None
    if a.get("id") not in (None, ""):
        with store.STORE.lock:
            it = dict(values._achar_item(a["id"]))
        if not it.get("fipe"):
            raise values.ErroFerramenta("Esse item não tem o código da Tabela FIPE: mande codigo e ano, ou guarde com inventario_editar_item (fipe).")
        cod, ano = it["fipe"], int(it.get("fipeYear") or 0)
    else:
        cod, ano = fipe_m.codigo(a.get("codigo")), fipe_m.ano(a.get("ano"))
        if not cod or not ano:
            raise values.ErroFerramenta("Mande o id de um bem com o código FIPE, ou codigo (como 001234-5) e ano.")
    r = vehicle_prices.fipe_de(cod, ano)
    out = {"codigo": r["codigo"], "ano": r["ano"], "veiculo": " ".join(x for x in (r["marca"], r["modelo"]) if x), "tabela_de": r["mes"]}
    if r["valor"]:
        out["valor_fipe"] = r["valor"]
        if r["combustivel"]:
            out["combustivel"] = r["combustivel"]
    else:
        out["aviso"] = f"O código não tem o ano {ano} na tabela."
        out["anos_do_codigo"] = r["anos"]
    if it:
        out["item"], out["id"], out["valor_gravado"] = it.get("name") or "", it["id"], it.get("value") or 0
        if r["valor"] and out["valor_gravado"]:
            out["diferenca"] = round(r["valor"] - out["valor_gravado"], 2)
    if r.get("lido"):
        out["lido_em"] = r["lido"]
    out["nota"] = "Referência de mercado da FIPE. O valor do bem só muda se a pessoa pedir."
    return values._json(out)


def _tarefas_do_item(a) -> str:
    """As Tarefas no ResolvIA da ficha do item (resolvia_tarefas) e as listas do Nova tarefa (resolvia_listas)."""
    it = _item_das_tarefas(a)
    ts = resolvia.resolvia_tarefas(it["id"])
    return values._json({"item": it.get("name") or "", "id": it["id"],
                  "tarefas": [{"tarefa": t["tarefa"], "lista": t["nome_lista"], **({"prazo": t["prazo"]} if t.get("prazo") else {}),
                               **({"iguais": t["iguais"]} if t.get("iguais") else {})} for t in ts],
                  "listas": [{"id": x["id"], "nome": x["nome"], "aceita_prazo": bool(x.get("prazo"))} for x in resolvia.resolvia_listas()]})


def _criar_tarefa_do_item(a, quem) -> str:
    it = _item_das_tarefas(a)
    listas = resolvia.resolvia_listas()
    v = " ".join(str(a.get("lista") or "").split())
    if v:
        n = text.fold(v)
        achadas = [x for x in listas if x["id"] == v] or [x for x in listas if text.fold(x["nome"]) == n] or [x for x in listas if n in text.fold(x["nome"])]
    else:
        achadas = listas if len(listas) == 1 else []
    if len(achadas) != 1:
        raise values.ErroFerramenta(("Lista não encontrada" if v and not achadas else "Diga a lista") + ". As listas do ResolvIA: " + (", ".join(x["nome"] for x in listas) or "nenhuma") + ".")
    r = resolvia.resolvia_nova({"item": it["id"], "lista": achadas[0]["id"], "tarefa": a.get("tarefa"), "prazo": a.get("prazo") or ""}, quem)
    return (f"{'A tarefa já existia' if r['ja_existia'] else 'Tarefa criada'} em {r['nome_lista']}: {r['tarefa']}"
            + (f", para {dates.dia_br(a['prazo'])}" if a.get("prazo") and not r["ja_existia"] else "")
            + (f", ligada a {it.get('name')}." if r["ligada"] else f". O ResolvIA não respondeu: a ligação com {it.get('name')} {'e o prazo vão' if r.get('prazo_depois') else 'vai'} depois."))


def _concluir_tarefa_do_item(a, quem) -> str:
    """O ✓ das Tarefas no ResolvIA da ficha (resolvia_concluir), achando a tarefa pelo nome (e a lista)."""
    it = _item_das_tarefas(a)
    ts = resolvia.resolvia_tarefas(it["id"])
    n, v = text.fold(" ".join(str(a.get("tarefa") or "").split())), " ".join(str(a.get("lista") or "").split())
    achadas = [t for t in ts if text.fold(t["tarefa"]) == n] or [t for t in ts if n and n in text.fold(t["tarefa"])]
    if v:
        lv = text.fold(v)
        achadas = [t for t in achadas if t["lista"] == v or text.fold(t["nome_lista"]) == lv]
    if len(achadas) != 1:
        abertas = "; ".join(f"{t['tarefa']} ({t['nome_lista']})" for t in ts) or "nenhuma"
        raise values.ErroFerramenta(("Diga a lista" if achadas else "Tarefa não encontrada") + ". As tarefas abertas do item: " + abertas + ".")
    t = achadas[0]
    r = resolvia.resolvia_concluir({"item": it["id"], "lista": t["lista"], "uid": t.get("uid") or "", "tarefa": t["tarefa"]}, quem)
    return f"Tarefa concluída em {r['nome_lista']}: {r['tarefa']} ({it.get('name')})."


GARANTIA_OFF = "A garantia está desligada. Para usar, ligue Controlar garantia em Mais › Configurações › Opções (ou mudar_opcoes com garantia)."


def _garantia(v, cons=False) -> str:
    """A Garantia até (AAAA-MM-DD ou DD/MM/AAAA; vazio tira), só num item da casa ou num bem."""
    if not warranty.garantia_enabled():  # A opção Controlar garantia
        raise values.ErroFerramenta(GARANTIA_OFF)
    if cons:
        raise values.ErroFerramenta("Um consumível não tem garantia: garantia_ate vale num item da casa ou num bem.")
    try:
        return clean.clean_warranty(v)
    except settings.ApiError as e:
        raise values.ErroFerramenta("garantia_ate: uma data, AAAA-MM-DD (" + e.msg + ")") from None


def _ver(a) -> str:
    it = values._achar_item(a.get("id"), arquivados=True)
    cats = store.STORE.cat_map()
    room = store.STORE.room(it.get("room")) or {}
    out = {"id": it["id"], "codigo": store.STORE.tag(it), "nome": it.get("name") or "",
           "comodo": {"id": room.get("id") or it.get("room"), "codigo": room.get("code") or "", "nome": room.get("name") or it.get("room")}}
    if room.get("kind") == "bens":
        out["comodo"]["obs"] = "Bens: o que fica fora de casa"
    if room.get("kind") == "consumiveis":
        out["comodo"]["obs"] = "Consumíveis: o que se gasta e se compra de novo; fora do patrimônio"
    if enabled.zones_enabled():
        out["zona"] = it.get("zone") or ""
    if room.get("kind") == "consumiveis":  # A categoria dos consumíveis e a duração; sem quantidade e sem valor
        ccats = store.STORE.cons_cat_map()
        cid = it.get("cat") if it.get("cat") in ccats else settings.CONS_OUTROS
        out["categoria"] = {"id": cid, "nome": ccats.get(cid, "Outros")}
        out["duracao_dias"], out["duracao"] = clean.clean_dur(it.get("dur")), dates.dur_text(it.get("dur")) or "sem duração"
        if enabled.used_in(it):
            out["usado_em"] = enabled.used_in_text(it)
        if dates.dur_until(it):
            out["dura_ate"] = dates.dur_until(it)
        out.update({k: v for k, v in (("validade", dates.validade_de(it)), ("lote", it.get("lote"))) if v})
        out["vencimento"] = dict(definitions.VENCE)[definitions.vence_grupo(dates.fim_de(it), news_mod.news_today())]  # o grupo do Vencimento da tela
        p = opinion.par_of(it["id"])
        if p:  # O parecer guardado do Avaliar com IA
            out["parecer"] = {"nota": p.get("nota"), "resumo": p.get("resumo"), "em": (p.get("at") or "")[:10]}
        if it.get("archived"):  # Nos arquivados, e o que entrou no lugar
            out["arquivado_em"] = str(it["archived"])[:10]
            nv = store.STORE.item(it.get("replacedBy")) if it.get("replacedBy") else None
            if nv:
                out["substituido_por"] = {"id": nv["id"], "nome": nv.get("name") or ""}
    else:
        cid = it.get("cat") if it.get("cat") in cats else "outros"
        out["categoria"] = {"id": cid, "nome": cats.get(cid, "Outros")}
        out["quantidade"] = str(it.get("qty") or "1")
        taxas = overview._taxas()
        out["valor"] = values._v(it, taxas)
        if taxas:
            out["valor_gravado"] = values._num(it.get("value"))
        cons = resolvia.resolvia_consertos(it["id"])  # Quem consertou (do ResolvIA), sem o telefone
        if cons:
            out["consertos"] = [{k: v for k, v in (("quem", c["nome"]), ("oque", c["oque"]), ("data", c["data"]), ("valor", c["valor"]), ("garantia_ate", c["garantia"])) if v} for c in cons]
        carro = cronologia.carro_de(it["id"])  # Os quilômetros e as manutenções, do CronologIA
        if carro:
            out["carro"] = {k: v for k, v in (("km", carro["km"]), ("km_em", carro["em"]), ("km_por_mes", carro["por_mes"])) if v}
            out["carro"]["manutencoes"] = [{k: v for k, v in m.items() if v and k != "por"} for m in carro["manutencoes"]]
        m = re.match(r"\s*(\d+)", out["quantidade"])
        n = int(m.group(1)) if m else 1
        if n > 1:
            out["valor_de_cada"] = round(out["valor"] / n, 2)
        out["valor_desde"] = str(it.get("valueAt") or it.get("createdAt") or "")[:10]
        if it.get("fipe"):  # O código da Tabela FIPE (o valor de agora, pela inventario_fipe)
            out["fipe"] = f"{it['fipe']} {it.get('fipeYear') or ''}".strip()
        if warranty.warranty_days(it) is not None:
            d = warranty.warranty_days(it)
            out["garantia_ate"] = warranty.garantia_ate(it)
            out["garantia"] = "acabou" if d < 0 else "acaba hoje" if d == 0 else f"faltam {d} dias"
            out.update(values._do_cartao(it))
        out.update(values._prazo(it))
        if it.get("lentTo"):
            out["emprestado_para"], out["emprestado_desde"] = it["lentTo"], it.get("lentAt") or ""
        if devices.aparelhos_on() and devices.pilha_do_item(it):
            out["pilha"] = aparelhos_m.pilha_txt(devices.pilha_do_item(it))
        if devices.pecas_on() and it.get("pecas") and not values._area(store.STORE.room(it["room"])):
            out["usa"] = [files._peca(p) for p in it["pecas"]]
        gasto = next((g for g in consumables._luz_de()["gastos"] if g["id"] == it["id"]), None) if devices.luz_on() else None
        if gasto:
            out["luz"] = luz_m.txt(gasto).replace("\u00a0", " ")
    rec = features.rec_of(it["id"]) if requests.ai_enabled() else {}
    if rec.get("recursos"):  # Os recursos guardados (os de Pesquisas da IA › Recursos)
        out["recursos"] = [r.get("nome") for r in rec["recursos"] if r.get("nome")]
    out["detalhes"] = it.get("details") or ""
    out["observacao"] = it.get("flag") or ""
    out["fotos"] = len(it.get("photos") or [])
    if values._de_antes(it):
        out["recebeu"] = values._de_antes(it)
    out["origem"] = overview.ORIGENS.get(it.get("source"), "cadastro manual")
    out["cadastrado"] = {"em": str(it.get("createdAt") or "")[:16].replace("T", " "), "por": it.get("createdBy") or ""}
    if it.get("updatedAt") and it.get("updatedAt") != it.get("createdAt"):
        out["alterado"] = {"em": str(it["updatedAt"])[:16].replace("T", " "), "por": it.get("updatedBy") or ""}
    return values._json(out)


def _cadastrar(a, quem, fotos=None) -> str:
    lote = a.get("itens")
    if not isinstance(lote, list) or not lote:
        raise values.ErroFerramenta("Mande os itens numa lista: itens: [{nome, valor, quantidade, categoria}].")
    if len(lote) > definitions.MAX_LOTE:
        raise values.ErroFerramenta(f"No máximo {definitions.MAX_LOTE} itens de cada vez.")
    room = values._achar_comodo(a.get("comodo"), criar_bens=True)
    # Itens com duracao_dias ou usado_em são consumíveis, mesmo com o comodo de um cômodo da casa (a IA manda o cômodo da ronda): vão para os
    # Consumíveis e, com Consumíveis por cômodo, esse cômodo vira o usado_em de quem não disse outro.
    de_cons = lambda x: isinstance(x, dict) and (x.get("duracao_dias") not in (None, 0) or x.get("usado_em") not in (None, "") or x.get("validade") not in (None, ""))
    if not values._area(room) and enabled.consumiveis_enabled() and all(de_cons(x) for x in lote):
        if enabled.cons_comodo_enabled():
            lote = [dict(x, usado_em=x.get("usado_em") or room.get("name")) for x in lote]
        room = values._achar_comodo("Consumíveis", criar_bens=True)
    bem = bool(values._area(room))
    cons = values._area(room) == "consumiveis"
    zona_geral = values._texto(a.get("zona"), 120, "zona") if a.get("zona") not in (None, "") else ""
    values._zona_ok(room, bool(zona_geral))
    corpos, soltas = [], []
    for n, x in enumerate(lote, 1):
        if not isinstance(x, dict):
            raise values.ErroFerramenta(f"Item {n}: mande um objeto, como {{\"nome\": \"Abajur\", \"valor\": 120}}.")
        sobra = sorted(set(x) - set(definitions.POR_NOME["cadastrar_itens"]["entrada"]["properties"]["itens"]["items"]["properties"]))
        if sobra:
            raise values.ErroFerramenta(f"Item {n}: campo desconhecido: {', '.join(sobra)}. Valem: nome, valor, quantidade, categoria, duracao_dias, usado_em, detalhes, observacao, zona, garantia_ate, chegou_em, cartao, comprado_em, fipe, validade, lote.")
        try:
            if cons:
                values._sem_valor(x)
            elif x.get("duracao_dias") not in (None, 0):
                raise values.ErroFerramenta("A duração só vale num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            if x.get("usado_em") not in (None, "") and not cons:
                raise values.ErroFerramenta("O cômodo onde é usado só vale num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            if (x.get("validade") or x.get("lote")) and not cons:
                raise values.ErroFerramenta("A validade e o lote só valem num consumível: mande comodo \"Consumíveis\" (com Usar consumíveis ligado no InventarIA).")
            zona = values._texto(x.get("zona"), 120, "zona") if x.get("zona") not in (None, "") else zona_geral
            values._zona_ok(room, x.get("zona") not in (None, ""))
            corpos.append({"name": values._texto(x.get("nome"), 200, "nome", obrig=True), "value": values._valor(x.get("valor")),
                           "qty": values._qtd(x.get("quantidade")), "cat": values._achar_categoria(x.get("categoria"), cons=cons, soltas=soltas),
                           **({"dur": values._duracao(x["duracao_dias"])} if cons and x.get("duracao_dias") is not None else {}),
                           **({"usedIn": _usado_em(x["usado_em"])} if cons and x.get("usado_em") not in (None, "") else {}),
                           **(values._embalagem(x) if cons else {}),
                           "details": values._texto(x.get("detalhes"), 4000, "detalhes", linhas=True), "flag": values._texto(x.get("observacao"), 200, "observação"),
                           **({"warranty": _garantia(x["garantia_ate"], cons)} if x.get("garantia_ate") not in (None, "") else {}),
                           **({"arrived": values._chegou(x["chegou_em"], cons)} if x.get("chegou_em") not in (None, "") else {}),
                           **({"card": values._card(x, None, cons)} if x.get("cartao") or x.get("comprado_em") else {}),
                           **({"fipe": x["fipe"]} if x.get("fipe") not in (None, "") else {}),
                           "zone": "" if bem else zona, "source": "correria"})
        except (values.ErroFerramenta, settings.ApiError) as e:
            raise values.ErroFerramenta(f"Item {n}: {getattr(e, 'msg', None) or e}") from None
    room = values._criar_area(room)  # o primeiro bem (ou consumível) cria a área, como na tela
    for c in corpos:
        c["room"] = room["id"]
    if fotos and isinstance(fotos[0], list):  # As fotos de cada item (cadastrar_por_foto com itens)
        for c, f in zip(corpos, fotos):
            if f:
                c["photos"] = list(f)
    elif fotos and len(corpos) == 1:  # A foto da conversa (cadastrar_por_foto)
        corpos[0]["photos"] = list(fotos)
    _, items = enabled.visible_data()
    iguais = {text.fold(i.get("name") or ""): i for i in items if i.get("room") == room["id"]}
    tirei = text.tirar_ids(corpos)  # O IMEI, a série e o telefone não entram, e a IA conta para a pessoa
    novos = store.STORE.create_items(corpos, quem)
    txt = (f"Cadastrado em {room.get('name')}: " if len(novos) == 1 else f"Cadastrados {len(novos)} itens em {room.get('name')}: ")
    txt += "; ".join(values._frase(it) for it in novos) + "." + (f" {tirei}" if tirei else "")
    if len(novos) > 1 and not cons:
        txt += f" Total: {conversation._money(sum(values._num(i.get('value')) for i in novos))}."
    if soltas:
        soltas = list(dict.fromkeys(soltas))
        txt += (f" A categoria {soltas[0]} não existe: ficou em Outros." if len(soltas) == 1 else f" As categorias {', '.join(soltas)} não existem: ficaram em Outros.")
    repetidos = [(it, iguais[text.fold(it['name'])]) for it in novos if text.fold(it["name"]) in iguais]
    if repetidos:
        txt += "\nAtenção: já havia " + "; ".join(f"{velho.get('name')} ({store.STORE.tag(velho)}, id {velho['id']})" for _, velho in repetidos) \
               + f" em {room.get('name')}. Se foi engano, apague um deles."
    return txt


def _editar(a, quem) -> str:
    it = values._achar_item(a.get("id"))
    room = store.STORE.room(it.get("room")) or {}
    novo = {}
    cons = room.get("kind") == "consumiveis"
    if cons:
        values._sem_valor(a)
        a = {k: v for k, v in a.items() if k not in ("valor", "quantidade")}
        if "duracao_dias" in a:
            novo["dur"] = values._duracao(a["duracao_dias"])
        if "usado_em" in a:
            novo["usedIn"] = _usado_em(a["usado_em"])
        novo.update(values._embalagem(a))
    elif "validade" in a or "lote" in a:
        raise values.ErroFerramenta("validade e lote só valem num consumível.")
    elif "duracao_dias" in a:
        raise values.ErroFerramenta("duracao_dias só vale num consumível.")
    elif "usado_em" in a:
        raise values.ErroFerramenta("usado_em só vale num consumível.")
    if "garantia_ate" in a:  # Vazio tira
        novo["warranty"] = _garantia(a["garantia_ate"], cons)
    if "chegou_em" in a:  # Vazio tira
        novo["arrived"] = values._chegou(a["chegou_em"], cons)
    if any(k in a for k in ("cartao", "comprado_em", "bilhete_emitido")):  # Vazio tira
        novo["card"] = values._card(a, it.get("card"), cons)
        if novo["card"] == {k: v for k, v in (it.get("card") or {}).items() if k != "ate"}:
            novo["card"] = it.get("card") or {}
    if "emprestado_para" in a or "emprestado_desde" in a:  # Vazio, devolvido
        if cons:
            raise values.ErroFerramenta("emprestado_para só vale num item da casa ou num bem.")
        quem_tem = clean.clean_lent(a.get("emprestado_para") if "emprestado_para" in a else it.get("lentTo"))
        if not quem_tem and a.get("emprestado_desde"):
            raise values.ErroFerramenta("Diga com quem está em emprestado_para.")
        mesmo = text.fold(quem_tem) == text.fold(it.get("lentTo") or "")
        novo["lentTo"] = quem_tem
        novo["lentAt"] = (clean.clean_lent_at(a.get("emprestado_desde")) or (it.get("lentAt") if mesmo else "") or news_mod.news_today().isoformat()) if quem_tem else ""
    if "pilha" in a:  # Vazio tira
        if cons:
            raise values.ErroFerramenta("pilha só vale num item da casa ou num bem.")
        novo["pilha"] = aparelhos_m.clean_pilha(a["pilha"])
    if "medidor_de_luz" in a:  # Vazio volta ao do aparelho associado
        if cons:
            raise values.ErroFerramenta("medidor_de_luz só vale num item da casa ou num bem.")
        novo["medidor"] = luz_m.clean_medidor(a["medidor_de_luz"])
        if a["medidor_de_luz"] and novo["medidor"] not in {m["id"] for m in consumables._luz_de()["medidores"]}:
            raise values.ErroFerramenta("Não achei esse medidor. Os ids vêm do inventario_gasto_de_luz com medidores: true.")
    if "fipe" in a:  # Só num veículo; vazio tira
        if a["fipe"] not in (None, "") and (cons or (a.get("categoria") is None and it.get("cat") != "veiculos")):
            raise values.ErroFerramenta("fipe só vale num veículo (um bem do tipo Veículos).")
        novo["fipe"] = a["fipe"] or ""
    if "nome" in a:
        novo["name"] = values._texto(a["nome"], 200, "nome", obrig=True)
    if "valor" in a:
        if a["valor"] is None or a["valor"] == "":
            raise values.ErroFerramenta("Valor vazio: mande 0 para tirar o valor.")
        novo["value"] = values._valor(a["valor"])
    if "quantidade" in a:
        novo["qty"] = values._qtd(a["quantidade"])
    if "categoria" in a:
        if a["categoria"] in (None, ""):
            raise values.ErroFerramenta("Categoria vazia: mande Outros para tirar a categoria.")
        novo["cat"] = values._achar_categoria(a["categoria"], cons=cons)
    if "zona" in a:
        z = values._texto(a["zona"], 120, "zona")
        values._zona_ok(room, True)
        novo["zone"] = z
    if "detalhes" in a:
        novo["details"] = values._texto(a["detalhes"], 4000, "detalhes", linhas=True)
    if "observacao" in a:
        novo["flag"] = values._texto(a["observacao"], 200, "observação") or None
    tirei = text.tirar_ids([novo], antes=it)
    if not novo:
        raise values.ErroFerramenta("Diga o que muda: nome, categoria, duracao_dias, validade, lote, detalhes ou observacao." if cons
                             else "Diga o que muda: nome, valor, quantidade, categoria, zona, detalhes ou observacao.")
    rotulo = {"usedIn": "usado em", "name": "nome", "value": "valor", "qty": "quantidade", "cat": "categoria", "zone": "zona", "details": "detalhes", "flag": "observação",
              "dur": "duração", "warranty": "garantia até", "arrived": "chegou em", "card": "cartão da compra", "fipe": "Tabela FIPE", "fipeYear": "ano da FIPE", "validade": "validade", "lote": "lote",
              "lentTo": "emprestado para", "lentAt": "emprestado desde", "pilha": "pilha", "medidor": "medidor de luz"}
    cats = store.STORE.cons_cat_map() if cons else store.STORE.cat_map()

    def mostra(k, v):
        if k == "value":
            return conversation._money(v)
        if k == "cat":
            return cats.get(v, "Outros")
        if k == "dur":
            return dates.dur_text(v) or "(sem)"
        if k in ("warranty", "arrived", "validade"):
            return dates.dia_br(v) or "(sem)"
        if k == "card":
            return "".join((v["nome"], f", comprado em {dates.dia_br(v['em'])}" if v.get("em") else "", ", com o bilhete emitido" if v.get("bilhete") else "",
                            f" (garantia até {dates.dia_br(v['ate'])}, com a do cartão)" if v.get("ate") else "")) if v else "(sem)"
        if k == "lentTo":
            return v or "ninguém"
        if k == "pilha":
            return aparelhos_m.pilha_txt(v) or "(sem)"
        if k == "medidor":
            return v or "o do aparelho associado"
        if k == "lentAt":
            return dates.dia_br(v) or "(sem)"
        if k == "usedIn":
            return ", ".join(store.STORE.room(r)["name"] for r in store.STORE.home_rooms(v)) or "(nenhum)"
        if k == "details":
            v = " ".join(str(v or "").split())
            return f"\"{v[:80]}{'…' if len(v) > 80 else ''}\"" if v else "(vazio)"
        return f"\"{v}\"" if v not in (None, "") else "(vazio)"

    antes = {k: (it.get(k) if k != "cat" else (it.get("cat") if it.get("cat") in cats else (settings.CONS_OUTROS if cons else "outros"))) for k in novo}
    mudou = [k for k in novo if (antes[k] or None) != (novo[k] or None) and not (k == "value" and values._num(antes[k]) == values._num(novo[k]))]
    if not mudou:
        return f"Nada mudou: {values._frase(it)} já estava assim." + (f" {tirei}" if tirei else "")
    if "lentTo" in novo:  # os dois juntos: sem o desde, o servidor contaria de hoje
        mudou = [k for k in mudou if k != "lentAt" or novo["lentTo"]]  # devolvido: só o com quem estava
    feito = store.STORE.update_item(it["id"], {k: novo[k] for k in (*mudou, *(("lentTo", "lentAt") if novo.get("lentTo") else ()))}, quem)
    partes = [f"{rotulo[k]}: {mostra(k, antes[k])} → {mostra(k, feito.get(k))}" for k in mudou]
    return f"Alterado: {values._frase(feito)}. " + "; ".join(partes) + "." + (f" {tirei}" if tirei else "")


def _mover(a, quem) -> str:
    ids = a.get("ids")
    if isinstance(ids, str):
        ids = [ids]
    if not isinstance(ids, list) or not ids:
        raise values.ErroFerramenta("Mande os ids numa lista: ids: [\"sal-003\"].")
    if len(ids) > definitions.MAX_MOVER:
        raise values.ErroFerramenta(f"No máximo {definitions.MAX_MOVER} itens de cada vez.")
    itens, vistos = [], set()
    for v in ids:
        it = values._achar_item(v)
        if it["id"] not in vistos:
            vistos.add(it["id"])
            itens.append(it)
    room = values._achar_comodo(a.get("comodo"), criar_bens=True)
    zona_dada = a.get("zona") not in (None, "")
    zona = values._texto(a.get("zona"), 120, "zona") if zona_dada else ""
    values._zona_ok(room, zona_dada)
    room = values._criar_area(room)
    feitos, ficaram = [], []
    for it in itens:
        if it["room"] == room["id"] and (not zona_dada or (it.get("zone") or "") == zona):
            ficaram.append(it)
            continue
        de = store.STORE.tag(it)
        # como o Mover da tela: num cômodo novo a zona antiga não vai junto (sem zonas, ou sem dizer a zona)
        corpo = {"room": room["id"], "zone": zona} if it["room"] != room["id"] else {"zone": zona}
        feito = store.STORE.update_item(it["id"], corpo, quem)
        feitos.append((de, feito))
    partes = []
    if feitos:
        partes.append((f"Movido para {room.get('name')}: " if len(feitos) == 1 else f"Movidos {len(feitos)} itens para {room.get('name')}: ")
                      + "; ".join(f"{f.get('name')} ({de} → {store.STORE.tag(f)}{', zona ' + f['zone'] if enabled.zones_enabled() and f.get('zone') else ''}, id {f['id']})"
                                  for de, f in feitos) + ".")
    if ficaram:
        partes.append(f"Já estava{'m' if len(ficaram) > 1 else ''} lá: " + "; ".join(values._frase(it) for it in ficaram) + ".")
    return " ".join(partes)


def _juntar(a, quem) -> str:
    """Fala com o ResolvIA (as tarefas mudam de item), fora da trava do Store."""
    ids = a.get("ids")
    if not isinstance(ids, list):
        raise values.ErroFerramenta("Mande os ids numa lista, de 2 a 6.")
    como = str(a.get("quantidade") or "somar").strip().lower()
    if como not in ("somar", "mesmo_item"):
        raise values.ErroFerramenta("quantidade: somar ou mesmo_item.")
    ids = [values._achar_item(x, arquivados=True)["id"] for x in ids]
    r = merge.juntar_itens(values._achar_item(a["fica"], arquivados=True)["id"] if a.get("fica") not in (None, "") else "", ids, quem, como == "somar")
    n = len(r["saem"])
    return " ".join(x for x in (f"Juntado em {values._frase(r['item'])}.", f"D{'os outros' if n > 1 else 'o outro'}: {r['vem']}." if r["vem"] else "",
                                juntar_m.nao_cabe(r["veio"]), *(_devolve(i["id"]) for i in r["saem"][:1] if n == 1),
                                *([f"Por 30 dias, inventario_trazer_de_volta devolve os outros ({', '.join(i['id'] for i in r['saem'])})."] if n > 1 else [])) if x)


def _apagar(a, quem) -> str:
    it = values._achar_item(a.get("id"))
    frase = values._frase(it)
    store.STORE.delete_item(it["id"])
    return f"Apagado: {frase}. {_devolve(it['id'])}"


def _devolve(iid) -> str:
    return f"Por 30 dias, inventario_trazer_de_volta com o id {iid} devolve com tudo."


def _apagados(a) -> str:
    """Mais › Configurações › Dados › Apagados."""
    q = text.fold(str(a.get("busca") or ""))
    tipo = lambda x: {"vendido": "vendido", "comodo": "cômodo"}.get(x["tipo"]) or {"bens": "bem", "consumiveis": "consumível"}.get(x["area"], "item")  # noqa: E731
    lista = [{"id": x["item"], "nome": x["nome"], "tipo": tipo(x), **({"de": x["comodo"]} if x["comodo"] else {}),
              "juntado_em" if x["junto"] else "apagado_em": x["em"][:10]} for x in deleted.apagados_lista() if q in text.fold(x["nome"])]
    return json.dumps({"apagados": lista, "total": len(lista)}, ensure_ascii=False)


def _trazer_de_volta(a) -> str:
    alvo = str(a.get("id") or "").strip()
    if not alvo:
        raise values.ErroFerramenta("Falta o id (de inventario_apagados).")
    lista = deleted.apagados_lista()
    acha = [x for x in lista if alvo.lower() in (x["item"].lower(), x["id"])] or [x for x in lista if text.fold(x["nome"]) == text.fold(alvo)]
    if not acha:
        raise values.ErroFerramenta(f"{alvo} não está nos Apagados dos últimos 30 dias. Veja os ids com inventario_apagados.")
    if len({x["item"] for x in acha}) > 1:
        raise values.ErroFerramenta(f"Há {len(acha)} apagados com esse nome. Mande o id de um: {', '.join(x['item'] for x in acha)}.")
    r = deleted.trazer_de_volta(acha[0]["id"])  # do mesmo id, o último que saiu
    return f"De volta em {r['onde']}: {values._frase(r['item']) if r['tipo'] == 'item' else acha[0]['nome']}." + (f" {r['ligou']}" if r.get("ligou") else "")


def _alterar_itens(a, quem) -> str:
    """O Alterar do Buscar › Selecionar: a categoria (e, nos consumíveis, o usado_em) de vários, pelo update_items."""
    v = a.get("ids")
    if not isinstance(v, list) or not v:
        raise values.ErroFerramenta("ids: uma lista com os ids ou os códigos dos itens.")
    if a.get("categoria") in (None, "") and "usado_em" not in a and "mais_dias" not in a and a.get("tipo") in (None, "") and "garantia" not in a:
        raise values.ErroFerramenta("Diga o que muda: categoria, usado_em ou mais_dias (nos bens, tipo ou garantia).")
    its = list({i["id"]: i for i in (values._achar_item(x) for x in v)}.values())
    rooms = {r["id"]: r for r in store.STORE.data["rooms"]}
    bens = [i for i in its if (rooms.get(i.get("room")) or {}).get("kind") == "bens"]
    if bens and len(bens) < len(its):
        raise values.ErroFerramenta("Uma seleção é de um lado só: mande só bens, só itens da casa ou só consumíveis.")
    if bens and "mais_dias" in a:
        raise values.ErroFerramenta("mais_dias é só dos consumíveis.")
    if bens:
        return assistant_rooms._alterar_bens(its, a, quem)
    if a.get("tipo") not in (None, "") or "garantia" in a:
        raise values.ErroFerramenta("tipo e garantia mudam só nos bens (Bens › Selecionar).")
    lados = {values._eh_cons(i) for i in its}
    if len(lados) > 1:
        raise values.ErroFerramenta("Uma seleção é de um lado só: mande só itens da casa ou só consumíveis.")
    cons = lados.pop()
    muda = {}
    if a.get("categoria") not in (None, ""):
        muda["cat"] = values._achar_categoria(a["categoria"], cons=cons)
    if "usado_em" in a:
        if not cons:
            raise values.ErroFerramenta("usado_em é só dos consumíveis.")
        muda["usedIn"] = _usado_em(a["usado_em"])
    sem_dur = []
    if "mais_dias" in a:
        if not cons:
            raise values.ErroFerramenta("mais_dias é só dos consumíveis.")
        n = a["mais_dias"]
        if isinstance(n, str) and re.fullmatch(r"\s*[+-]?\d{1,4}\s*", n):
            n = int(n)
        if isinstance(n, bool) or not isinstance(n, (int, float)) or int(n) != n or not n or not -3650 <= n <= 3650:
            raise values.ErroFerramenta("mais_dias: um número inteiro de dias, como 7 para estender ou -7 para diminuir (de -3650 a 3650, sem o zero).")
        muda["durMais"] = int(n)
        sem_dur = [i.get("name") for i in its if not clean.clean_dur(i.get("dur"))]
    store.STORE.update_items([dict(muda, id=i["id"]) for i in its], quem)
    o_que = " e ".join(([f"categoria {(store.STORE.cons_cat_map() if cons else store.STORE.cat_map()).get(muda['cat'], muda['cat'])}"] if "cat" in muda else [])
                       + ([("usados em " + ", ".join(rooms[r]["name"] for r in muda["usedIn"])) if muda["usedIn"] else "sem cômodo de uso"] if "usedIn" in muda else [])
                       + ([f"duração {muda['durMais']:+d} {'dia' if abs(muda['durMais']) == 1 else 'dias'}"] if "durMais" in muda else []))
    fim = f" Sem duração, ficaram como estavam: {', '.join(sem_dur)}." if sem_dur else ""
    return f"{len(its)} {'item alterado' if len(its) == 1 else 'itens alterados'} ({o_que}).{fim}"


TIPOS_BEM = {"imovel": ("imoveis", "Imóvel"), "veiculo": ("veiculos", "Veículo"), "outro": ("outros", "Outro")}


def _duplicar_item(a, quem) -> str:
    """O Duplicar da ficha (o openEditor com dup da tela): os mesmos campos, num item novo."""
    it = values._achar_item(a.get("id"))
    room = store.STORE.room(it["room"])
    if a.get("comodo") not in (None, ""):
        room = values._achar_comodo(a.get("comodo"))
        if isinstance(room, str):
            raise values.ErroFerramenta(room)
        if (room.get("kind") == "consumiveis") != (store.STORE.room(it["room"]).get("kind") == "consumiveis"):
            raise values.ErroFerramenta("Um consumível se duplica nos Consumíveis, e um item da casa num cômodo da casa.")
    vezes = a.get("vezes") if isinstance(a.get("vezes"), int) and not isinstance(a.get("vezes"), bool) else 1
    if not 1 <= vezes <= 10:
        raise values.ErroFerramenta("vezes: de 1 a 10.")
    corpo = {k: it[k] for k in sales.COPIA if it.get(k) not in (None, "", [])}
    corpo["room"] = room["id"]
    if a.get("nome") not in (None, ""):
        corpo["name"] = a["nome"]
    if a.get("zona") is not None:
        corpo["zone"] = a["zona"]
    elif room["id"] != it["room"]:
        corpo.pop("zone", None)
    feitos = store.STORE.create_items([dict(corpo) for _ in range(vezes)], quem)
    return (f"{'Cópia criada' if vezes == 1 else f'{vezes} cópias criadas'} de {it.get('name')}: "
            + ", ".join(values._frase(x) for x in feitos) + ".")


def _tirar_fotos(a, quem) -> str:
    it = values._achar_item(a.get("id"))
    fotos = list(it.get("photos") or [])
    if not fotos:
        raise values.ErroFerramenta(f"{it.get('name')} não tem fotos.")
    if a.get("todas") is True:
        fica = []
    else:
        quais = sorted({int(n) for n in a.get("quais") or [] if isinstance(n, int) and not isinstance(n, bool)})
        if not quais:
            raise values.ErroFerramenta(f"Diga quais (os números, de 1 a {len(fotos)}) ou todas true.")
        fora = [n for n in quais if not 1 <= n <= len(fotos)]
        if fora:
            raise values.ErroFerramenta(f"{it.get('name')} tem {'1 foto' if len(fotos) == 1 else f'{len(fotos)} fotos'}: a {fora[0]} não existe.")
        fica = [f for k, f in enumerate(fotos) if k + 1 not in quais]
    store.STORE.update_item(it["id"], {"photos": fica}, quem)
    t = len(fotos) - len(fica)
    return f"{'1 foto tirada' if t == 1 else f'{t} fotos tiradas'} de {it.get('name')} ({store.STORE.tag(it)})" + (f"; {'fica 1' if len(fica) == 1 else f'ficam {len(fica)}'}." if fica else ".")
