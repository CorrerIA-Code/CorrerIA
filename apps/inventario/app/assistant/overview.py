"""O agora, o resumo da casa, as novidades e a busca nos itens."""

from datetime import timedelta
from data import clean
from data import store
from helpers import dates
from helpers import text
from integrations import economia
from integrations import gerencia
from services import devices
from services import enabled
from services import news as news_mod
from services import news_settings
from services import receipts
from services import warranty
import settings
from services import pecas as pecas_m
from assistant import values
from assistant import definitions
from assistant import items as assistant_items
from assistant import rooms as assistant_rooms


def _taxas():
    """Com o Valor de hoje ligado (a depreciação do GerencIA), as taxas de cada categoria; senão, None."""
    return gerencia.gerencia_taxas() if enabled.deprec_enabled() else None


def _dias_txt(n: int, passado: str, futuro: str) -> str:
    """«acabou ontem», «acabou há 3 dias», «acaba hoje», «acaba amanhã», «acaba em 5 dias»."""
    if n < 0:
        return f"{passado} ontem" if n == -1 else f"{passado} há {-n} dias"
    return f"{futuro} hoje" if n == 0 else f"{futuro} amanhã" if n == 1 else f"{futuro} em {n} dias"


def _agora() -> str:
    """O que vale agora, em linhas curtas, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. Os consumíveis que
    acabaram ou acabam em AGORA_ACABA dias (o Dura até ou a validade) e as garantias que acabam em AGORA_GARANTIA dias; o que já passou primeiro,
    depois o de hoje, depois o resto pela data. O que já está na lista de compras do EconomIA diz isso no detalhe e no na_lista; as notas fiscais
    por lançar (AGORA_NOTAS linhas) e as novidades que ninguém leu (AGORA_NOVAS), sem tirar o lugar dos outros: os recalls na frente de tudo, as
    notas e as outras novidades no fim; notas_por_lancar e novidades_para_ler dizem quantas são."""
    from datetime import date
    hoje = news_mod.news_today()
    na_lista = economia.lista_sabida(economia.consumiveis_acabando(definitions.AGORA_ACABA))
    itens = []
    for it in enabled.visible_data()[1]:
        nome = " ".join(str(it.get("name") or "").split())[:90] or "(sem nome)"
        if values._eh_cons(it):
            fim = dates.fim_de(it)
            n = (date.fromisoformat(fim) - hoje).days if fim else None
            if n is not None and n <= definitions.AGORA_ACABA:
                tom = "atrasado" if n < 0 else "hoje" if n == 0 else ""
                na = it["id"] in na_lista
                itens.append((n, {"texto": nome, "detalhe": _dias_txt(n, *(("venceu", "vence") if dates.pela_validade(it) else ("acabou", "acaba"))) + (" · na lista de compras" if na else ""),
                                  **({"tom": tom} if tom else {}), "tipo": "consumivel", **({"na_lista": True} if na else {})}))
        else:
            n = warranty.warranty_days(it)
            if n is not None and 0 <= n <= definitions.AGORA_GARANTIA:
                itens.append((n, {"texto": nome, "detalhe": "garantia " + _dias_txt(n, "acabou", "acaba"), **({"tom": "hoje"} if n == 0 else {}), "tipo": "garantia"}))
            if warranty.bilhete_falta(it):  # IN-P01
                n = (date.fromisoformat(it["warranty"]) - hoje).days
                itens.append((n, {"texto": nome, "detalhe": f"emitir o bilhete da garantia do cartão até {dates.dia_br(it['warranty'])}", "tipo": "garantia"}))
            p = warranty.prazo_devolver(it)
            if p and p[0] == "devolver":  # IN-S01
                itens.append((p[2], {"texto": nome, "detalhe": "dá para devolver até " + ("hoje" if p[2] == 0 else "amanhã" if p[2] == 1 else dates.dia_br(p[1])),
                                     **({"tom": "hoje"} if p[2] == 0 else {}), "tipo": "garantia"}))
    itens.sort(key=lambda x: x[0])
    conta, cabem = {}, []
    for _, linha in itens:
        conta[linha["tipo"]] = conta.get(linha["tipo"], 0) + 1
        if conta[linha["tipo"]] <= definitions.AGORA_MAX:
            cabem.append(linha)
    notas = receipts.notas_por_lancar()
    papel = [{"texto": n["emitente"][:90], "detalhe": " · ".join(x for x in (
        "confira no GerencIA se o gasto entrou" if n.get("gasto_duvida") else "falta lançar o gasto no GerencIA" if n.get("falta_gasto") else "nota por lançar", n["data"],
        f"{n['qtd_itens']} {'item' if n['qtd_itens'] == 1 else 'itens'}", f"R$ {n['total']:.2f}".replace(".", ",")) if x), "tipo": "nota"} for n in notas[:definitions.AGORA_NOTAS]]
    novas = news_mod.novas_por_ler()
    ler = [{"texto": n["nome"][:90], "detalhe": n["titulo"][:90] if n.get("recall") else f"novidade: {n['titulo'][:80]}",
            **({"tom": "atrasado"} if n.get("recall") else {}), "tipo": "recall" if n.get("recall") else "novidade"} for n in novas[:definitions.AGORA_NOVAS]]
    return values._json({"linhas": [x for x in ler if x["tipo"] == "recall"] + cabem + papel + [x for x in ler if x["tipo"] == "novidade"],
                  "total": len(itens) + len(notas) + len(novas), **({"notas_por_lancar": len(notas)} if notas else {}),
                  **({"novidades_para_ler": len(novas)} if novas else {})})


def _resumo() -> str:
    rooms, items = enabled.visible_data(consumiveis=False)  # o patrimônio; os consumíveis vêm à parte, no fim
    consumiveis = [i for i in enabled.visible_data()[1] if (store.STORE.room(i.get("room")) or {}).get("kind") == "consumiveis"]
    cats = store.STORE.cat_map()
    taxas = _taxas()
    val = lambda i: values._bruto(i, taxas)  # noqa: E731
    zonas = enabled.zones_enabled()
    por_comodo = {}
    for it in items:
        por_comodo.setdefault(it.get("room"), []).append(it)
    comodos, bens = [], None
    for r in sorted(rooms, key=lambda r: r.get("order", 0)):
        its = por_comodo.get(r["id"], [])
        c = {"id": r["id"], "codigo": r.get("code") or "", "nome": r.get("name") or r["id"], "itens": len(its),
             "valor": round(sum(val(i) for i in its), 2)}
        if r.get("kind") == "bens":
            grupos = {}
            for i in its:
                g = cats.get(i.get("cat")) if i.get("cat") in ("imoveis", "veiculos") else "Outros"
                grupos[g] = round(grupos.get(g, 0) + val(i), 2)
            bens = dict(c, por_tipo=grupos)
            continue
        if zonas:
            zs = []
            for i in sorted(its, key=lambda i: i.get("seq") or 0):
                z = " ".join(str(i.get("zone") or "").split())
                if z and z not in zs:
                    zs.append(z)
            c["zonas"] = zs
        comodos.append(dict(c, **assistant_rooms._conferido(r)))
    total = round(sum(val(i) for i in items), 2)
    out = {"total": total, "itens": len(items)}
    if taxas:
        out["valores"] = "de hoje, como na tela (Valor de hoje ligado: a depreciação do GerencIA)"
    if bens is not None:
        out["dentro_de_casa"] = round(sum(val(i) for i in items if i.get("room") != bens["id"]), 2)
    out["comodos"] = comodos
    if enabled.bens_enabled():
        out["bens"] = bens or {"itens": 0, "valor": 0, "obs": "Ainda sem bens: o primeiro cadastrado com comodo Bens cria a área."}
    conta = {}
    for i in items:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        n, v = conta.get(k, (0, 0.0))
        conta[k] = (n + 1, v + val(i))
    out["categorias"] = [{"id": k, "nome": v, "itens": conta.get(k, (0, 0))[0], "valor": round(conta.get(k, (0, 0.0))[1], 2)} for k, v in cats.items()]
    out["mais_valiosos"] = [values._linha(i, cats, taxas) for i in sorted(items, key=lambda i: -val(i))[:definitions.MAX_RESUMO]]
    out["ultimos_cadastrados"] = [dict(values._linha(i, cats, taxas), cadastrado_em=str(i.get("createdAt") or "")[:10])
                                  for i in sorted(items, key=lambda i: str(i.get("createdAt") or ""), reverse=True)[:definitions.MAX_RESUMO]]
    if enabled.consumiveis_enabled():
        out["categorias_consumiveis"] = [{"id": c["id"], "nome": c["name"]} for c in store.STORE.cons_cats()]
        out["consumiveis"] = {"itens": len(consumiveis), "obs": "O que se gasta e se compra de novo; fora do total, sem quantidade e sem valor: "
                                                                 "com a duração estimada (duracao_dias). Cadastre com comodo Consumíveis.",
                              "lista": [values._linha(i, cats, taxas) for i in sorted(consumiveis, key=lambda i: i.get("seq") or 0)[:definitions.MAX_RESUMO * 3]]}
    out["opcoes"] = {"zonas": zonas, "itens_da_casa": enabled.itens_enabled(), "bens": enabled.bens_enabled(), "consumiveis": enabled.consumiveis_enabled(),
                     "consumiveis_por_comodo": enabled.cons_comodo_enabled(), "novidades": news_settings.news_enabled(), "garantia": warranty.garantia_enabled()}
    return values._json(out)


def _buscar(a) -> str:
    arq = a.get("arquivados")
    if arq not in (None, "", True, False):
        raise values.ErroFerramenta("arquivados é true ou false.")
    gosto = {"amei": "amei", "odiei": "odiei"}.get(a.get("gosto")) if a.get("gosto") not in (None, "") else None
    if a.get("gosto") not in (None, "") and not gosto:
        raise values.ErroFerramenta("gosto: amei ou odiei.")
    rooms, items = enabled.visible_data(arquivados=arq is True or (gosto is not None and arq is None))  # O amado arquivado também
    if gosto:
        items = [i for i in items if (clean.clean_gosto(i.get("gosto")) or {}).get("v") == gosto]
    if arq is True:  # Só os consumíveis arquivados
        items = [i for i in items if i.get("archived")]
    cats = store.STORE.cat_map()
    room = values._achar_comodo(a["comodo"], criar_bens=True) if a.get("comodo") not in (None, "") else None
    if isinstance(room, str):  # a área (Bens ou Consumíveis) ainda não existe: nenhum
        room = {"id": None}
    cat = None
    if a.get("categoria") not in (None, ""):
        try:
            cat = values._achar_categoria(a["categoria"])
        except values.ErroFerramenta:
            if not enabled.consumiveis_enabled():
                raise
            cat = values._achar_categoria(a["categoria"], cons=True)  # Uma categoria dos consumíveis
    vmin = values._valor(a["valor_min"]) if a.get("valor_min") not in (None, "") else None
    vmax = values._valor(a["valor_max"]) if a.get("valor_max") not in (None, "") else None
    sem_foto = a.get("sem_foto")
    if sem_foto not in (None, "", True, False):
        raise values.ErroFerramenta("sem_foto é true ou false.")
    falta = a.get("falta") if a.get("falta") not in (None, "", []) else None
    if falta is not None:
        falta = {falta} if isinstance(falta, str) else set(falta) if isinstance(falta, list) and all(isinstance(x, str) for x in falta) else {""}
        if falta - set(definitions.FALTA):
            raise values.ErroFerramenta("falta: foto, valor, nota (uma ou mais).")
        if not enabled.itens_enabled():
            raise values.ErroFerramenta(definitions.DESLIGADO["areas"])
    acaba = a.get("acaba_em_dias")
    if acaba is not None and (isinstance(acaba, bool) or not isinstance(acaba, (int, float)) or acaba != int(acaba) or not 0 <= acaba <= 3650):
        raise values.ErroFerramenta("acaba_em_dias: de 0 a 3650 (7 é esta semana).")
    ate = (news_mod.news_today() + timedelta(days=int(acaba))).isoformat() if acaba is not None else None
    # Um período qualquer do Dura até, como o Outro da tela
    p_de, p_ate = (values._dia(a.get(k), k) for k in ("acaba_de", "acaba_ate"))
    if p_de and p_ate and p_de > p_ate:
        raise values.ErroFerramenta("acaba_de é depois de acaba_ate.")
    vence = a.get("vencimento")
    if vence not in (None, "") and vence not in dict(definitions.VENCE):
        raise values.ErroFerramenta("vencimento: " + ", ".join(k for k, _ in definitions.VENCE) + ".")
    gar = a.get("garantia_em_dias")
    if gar is not None and (isinstance(gar, bool) or not isinstance(gar, (int, float)) or gar != int(gar) or not 0 <= gar <= 3650):
        raise values.ErroFerramenta("garantia_em_dias: de 0 a 3650 (60 é os próximos dois meses).")
    if (gar is not None or a.get("ordem") == "garantia") and not warranty.garantia_enabled():
        raise values.ErroFerramenta(assistant_items.GARANTIA_OFF)
    if vmin is not None and vmax is not None and vmax < vmin:
        raise values.ErroFerramenta("valor_max é menor que valor_min.")
    zonas = enabled.zones_enabled()
    zona = text.fold(" ".join(str(a.get("zona") or "").split())) if a.get("zona") not in (None, "") else None
    if zona is not None and not zonas:
        raise values.ErroFerramenta("As zonas estão desligadas no InventarIA. Busque sem a zona.")
    palavras = [text.fold(w) for w in str(a.get("texto") or "").split()][:12]
    usado = (assistant_items._usado_em(a["usado_em"]) or None) if a.get("usado_em") not in (None, "") else None
    ordem = a.get("ordem") or ("acaba" if ate or vence or p_de or p_ate else "garantia" if gar is not None else "codigo")
    if ordem not in ("codigo", "valor", "nome", "recentes", "acaba", "garantia"):
        raise values.ErroFerramenta("ordem: codigo, valor, nome, recentes, acaba ou garantia.")
    lim = a.get("limite", definitions.PADRAO_LISTA)
    if isinstance(lim, bool) or not isinstance(lim, (int, float)) or not 1 <= int(lim) <= definitions.MAX_LISTA:
        raise values.ErroFerramenta(f"limite: de 1 a {definitions.MAX_LISTA}.")
    taxas = _taxas()
    achados = []
    for it in items:
        if room and it.get("room") != room["id"]:
            continue
        if usado and not (values._eh_cons(it) and set(usado) & set(store.STORE.home_rooms(it.get("usedIn")))):
            continue
        if cat and (cat.startswith("c-") != values._eh_cons(it) or
                    ((it.get("cat") if it.get("cat") in store.STORE.cons_cat_map() else settings.CONS_OUTROS) if values._eh_cons(it)
                     else (it.get("cat") if it.get("cat") in cats else "outros")) != cat):
            continue
        v = values._v(it, taxas)
        if (vmin is not None and v < vmin) or (vmax is not None and v > vmax):
            continue
        if sem_foto and (it.get("photos") or []):
            continue
        if falta and ((store.STORE.room(it.get("room")) or {}).get("kind") or not falta & definitions.falta_no(it)):
            continue
        if a.get("a_venda") is True and not it.get("sale"):
            continue
        if a.get("emprestados") is True and (values._eh_cons(it) or not it.get("lentTo")):
            continue
        fim = dates.fim_de(it) if values._eh_cons(it) else ""  # O Dura até ou a validade
        if ate and not (fim and fim <= ate):
            continue
        if (p_de or p_ate) and not (fim and (p_de or "") <= fim <= (p_ate or "9999")):
            continue
        if vence and not (values._eh_cons(it) and definitions.vence_grupo(fim, news_mod.news_today()) == vence):
            continue
        if gar is not None and not (not values._eh_cons(it) and warranty.warranty_days(it) is not None and 0 <= warranty.warranty_days(it) <= int(gar)):
            continue
        if zona is not None and zona not in text.fold(it.get("zone") or ""):
            continue
        if palavras:  # como a busca da tela (matches no app.js), mais a observação
            onde = text.fold(" ".join(str(x or "") for x in (it.get("name"), it.get("details"), it.get("zone") if zonas else "", it.get("flag"), it.get("lote"), it.get("lentTo"), *values._de_antes(it), pecas_m.busca_txt(it.get("pecas")) if devices.pecas_on() else "",
                                                            values._nome_comodo(it.get("room")), store.STORE.tag(it), cats.get(it.get("cat"), ""))))
            if not all(w in onde for w in palavras):
                continue
        achados.append(it)
    order = {r["id"]: r.get("order", 0) for r in rooms}
    if ordem == "valor":
        achados.sort(key=lambda i: -values._v(i, taxas))
    elif ordem == "nome":
        achados.sort(key=lambda i: text.fold(i.get("name") or ""))
    elif ordem == "recentes":
        achados.sort(key=lambda i: str(i.get("createdAt") or ""), reverse=True)
    elif ordem == "garantia":  # A garantia que acaba antes primeiro; sem garantia, no fim
        achados.sort(key=lambda i: warranty.garantia_ate(i) or "9999")
    elif ordem == "acaba":  # Os que acabam antes primeiro; sem duração, no fim
        achados.sort(key=lambda i: (dates.fim_de(i) if values._eh_cons(i) else "") or "9999")
    else:
        achados.sort(key=lambda i: (order.get(i.get("room"), 999), i.get("seq") or 0))
    mostrar = achados[:int(lim)]
    fora = {r["id"] for r in rooms if r.get("kind") == "consumiveis"}  # os consumíveis não entram na soma (fora do patrimônio)
    return values._json({"encontrados": len(achados), "mostrando": len(mostrar), "valor_total": round(sum(values._bruto(i, taxas) for i in achados if i.get("room") not in fora), 2),
                  "itens": [values._linha(i, cats, taxas) for i in mostrar]})


ORIGENS = {"foto": "catalogado por foto", "informado": "valor informado", "ia": "leitura por IA", "voz": "cadastro por voz",
           "manual": "cadastro manual", "correria": "pelo CorrerIA", "aparelhos": "do Home Assistant"}
NOVIDADE_TIPO = {"atualizacao": "atualização", "lancamento": "lançamento", "sucessor": "modelo novo", "recall": "recall",
                 "suporte": "fim de suporte", "outro": "outro"}


def _novidades(a) -> str:
    """As novidades guardadas (o que a tela Novidades mostra), sem as que a pessoa apagou nem as de um item que não
    aparece (um tipo desligado). Não confere nada: lê o arquivo."""
    if not news_settings.news_enabled():
        raise values.ErroFerramenta("As Novidades estão desligadas no InventarIA (Mais › Configurações › Opções › Novidades).")
    rooms, items = enabled.visible_data(consumiveis=False)
    room = values._achar_comodo(a["comodo"]) if a.get("comodo") not in (None, "") else None
    if isinstance(room, str):
        room = {"id": None}
    limite = a.get("limite")
    if limite in (None, ""):
        limite = 12
    if not isinstance(limite, int) or isinstance(limite, bool) or not 1 <= limite <= 30:
        raise values.ErroFerramenta("limite vai de 1 a 30.")
    so_novas = a.get("so_novas")
    if so_novas not in (None, "", True, False):
        raise values.ErroFerramenta("so_novas é true ou false.")
    d = news_mod.news_read()
    nomes = {r["id"]: r["name"] for r in rooms}
    saida, conferidos, quando = [], 0, ""
    for it in items:
        if room and it.get("room") != room["id"]:
            continue
        v = d["itens"].get(it["id"])
        news = v.get("news") if isinstance(v, dict) else None
        if not isinstance(news, dict):
            continue
        conferidos += 1
        quando = max(quando, str(v.get("at") or ""))
        fora = news_mod.news_fora(news_mod.news_group_ids(it["id"]))
        for n in news.get("novidades") or []:
            if not isinstance(n, dict) or fora.intersection(news_mod.news_keys(n)) or (so_novas and not n.get("nova")):
                continue
            saida.append({"item": it["name"], "id": it["id"], "comodo": nomes.get(it.get("room"), ""), "tipo": NOVIDADE_TIPO.get(n.get("tipo"), "outro"),
                          "titulo": n.get("titulo") or "", "resumo": n.get("resumo") or "", "data": n.get("data") or "", "fonte": n.get("fonte") or "",
                          **({"boato": True} if n.get("boato") else {}), **({"nova": True} if n.get("nova") else {})})
    saida.sort(key=lambda x: (not x.get("nova"), -int("".join(c for c in (x["data"] + "0000-00-00")[:10] if c.isdigit()) or 0), x["item"]))
    out = {"total": len(saida), "itens_conferidos": conferidos, "novidades": saida[:limite]}
    if quando:
        out["conferido_em"] = quando[:10]
    if not conferidos:
        out["aviso"] = "Nenhum equipamento teve as novidades conferidas ainda (na tela: Mais › Novidades › Conferir)."
    return values._json(out)
