"""O agora, o resumo da casa, as novidades e a busca nos itens."""

from datetime import timedelta
from data import clean
from data import store
from helpers import dates
from helpers import text_inventaria as text
from integrations import economia
from integrations import gerencia
from services.number_options import number
from services import devices
from services import enabled
from services import news as news_mod
from services import news_settings
from services import receipts
from services import warranty
import settings
from services import spare_parts as pecas_m
from assistant import values_inventaria as values
from assistant import definitions_inventaria as definitions
from assistant import items as assistant_items
from assistant import rooms as assistant_rooms


def _rates():
    """Com o Valor de hoje ligado (a depreciação do GerencIA), as taxas de cada categoria; senão, None."""
    return gerencia.gerencia_rates() if enabled.deprec_enabled() else None


def _days_txt(n: int, past: str, future: str) -> str:
    """«acabou ontem», «acabou há 3 dias», «acaba hoje», «acaba amanhã», «acaba em 5 dias»."""
    if n < 0:
        return f"{past} ontem" if n == -1 else f"{past} há {-n} dias"
    return f"{future} hoje" if n == 0 else f"{future} amanhã" if n == 1 else f"{future} em {n} dias"


def _now() -> str:
    """O que vale agora, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?: atrasado|hoje}], total}. Os recalls por ler na frente;
    depois os consumíveis que acabaram ou acabam em NOW_RUNS_OUT dias e as garantias que acabam nos dias de antecedência do aviso, pela data; no fim,
    as notas fiscais por lançar (NOW_NOTES linhas) e as outras novidades (NOW_NEW), que não tiram o lugar dos outros. O que já está
    na lista de compras do EconomIA diz isso no detalhe e no na_lista. notas_por_lancar e novidades_para_ler dizem quantas são."""
    from datetime import date
    today = news_mod.news_today()
    in_list = economia.known_list(economia.running_out_consumables(definitions.NOW_RUNS_OUT))
    items = []
    for it in enabled.visible_data()[1]:
        name = " ".join(str(it.get("name") or "").split())[:90] or "(sem nome)"
        if values._is_cons(it):
            end = dates.end_of(it)
            n = (date.fromisoformat(end) - today).days if end else None
            if n is not None and n <= definitions.NOW_RUNS_OUT:
                hue = "atrasado" if n < 0 else "hoje" if n == 0 else ""
                na = it["id"] in in_list
                items.append((n, {"texto": name, "detalhe": _days_txt(n, *(("venceu", "vence") if dates.by_expiry(it) else ("acabou", "acaba"))) + (" · na lista de compras" if na else ""),
                                  **({"tom": hue} if hue else {}), "tipo": "consumivel", **({"na_lista": True} if na else {})}))
        else:
            n = warranty.warranty_days(it)
            if n is not None and 0 <= n <= number("garantia_dias"):
                items.append((n, {"texto": name, "detalhe": "garantia " + _days_txt(n, "acabou", "acaba"), **({"tom": "hoje"} if n == 0 else {}), "tipo": "garantia"}))
            if warranty.ticket_missing(it):
                n = (date.fromisoformat(it["warranty"]) - today).days
                items.append((n, {"texto": name, "detalhe": f"emitir o bilhete da garantia do cartão até {dates.br_day(it['warranty'])}", "tipo": "garantia"}))
            p = warranty.return_due_date(it)
            if p and p[0] == "devolver":
                items.append((p[2], {"texto": name, "detalhe": "dá para devolver até " + ("hoje" if p[2] == 0 else "amanhã" if p[2] == 1 else dates.br_day(p[1])),
                                     **({"tom": "hoje"} if p[2] == 0 else {}), "tipo": "garantia"}))
    items.sort(key=lambda x: x[0])
    account, they_fit = {}, []
    for _, row in items:
        account[row["tipo"]] = account.get(row["tipo"], 0) + 1
        if account[row["tipo"]] <= definitions.NOW_MAX:
            they_fit.append(row)
    notes_list = receipts.invoices_to_post()
    role = [{"texto": n["emitente"][:90], "detalhe": " · ".join(x for x in (
        "confira no GerencIA se o gasto entrou" if n.get("gasto_duvida") else "falta lançar o gasto no GerencIA" if n.get("falta_gasto") else "nota por lançar", n["data"],
        f"{n['qtd_itens']} {'item' if n['qtd_itens'] == 1 else 'itens'}", f"R$ {n['total']:.2f}".replace(".", ",")) if x), "tipo": "nota"} for n in notes_list[:definitions.NOW_NOTES]]
    new_list = news_mod.unread_news()
    read = [{"texto": n["nome"][:90], "detalhe": n["titulo"][:90] if n.get("recall") else f"novidade: {n['titulo'][:80]}",
            **({"tom": "atrasado"} if n.get("recall") else {}), "tipo": "recall" if n.get("recall") else "novidade"} for n in new_list[:definitions.NOW_NEW]]
    return values._json({"linhas": [x for x in read if x["tipo"] == "recall"] + they_fit + role + [x for x in read if x["tipo"] == "novidade"],
                  "total": len(items) + len(notes_list) + len(new_list), **({"notas_por_lancar": len(notes_list)} if notes_list else {}),
                  **({"novidades_para_ler": len(new_list)} if new_list else {})})


def _summary() -> str:
    rooms, items = enabled.visible_data(consumables=False)  # o patrimônio; os consumíveis vêm à parte, no fim
    consumables = [i for i in enabled.visible_data()[1] if (store.STORE.room(i.get("room")) or {}).get("kind") == "consumiveis"]
    cats = store.STORE.cat_map()
    rates = _rates()
    val = lambda i: values._gross(i, rates)  # noqa: E731
    zone_list = enabled.zones_enabled()
    by_room = {}
    for it in items:
        by_room.setdefault(it.get("room"), []).append(it)
    room_list, assets = [], None
    for r in sorted(rooms, key=lambda r: r.get("order", 0)):
        its = by_room.get(r["id"], [])
        c = {"id": r["id"], "codigo": r.get("code") or "", "nome": r.get("name") or r["id"], "itens": len(its),
             "valor": round(sum(val(i) for i in its), 2)}
        if r.get("kind") == "bens":
            groups = {}
            for i in its:
                g = cats.get(i.get("cat")) if i.get("cat") in ("imoveis", "veiculos") else "Outros"
                groups[g] = round(groups.get(g, 0) + val(i), 2)
            assets = dict(c, por_tipo=groups)
            continue
        if zone_list:
            zs = []
            for i in sorted(its, key=lambda i: i.get("seq") or 0):
                z = " ".join(str(i.get("zone") or "").split())
                if z and z not in zs:
                    zs.append(z)
            c["zonas"] = zs
        room_list.append(dict(c, **assistant_rooms._checked(r)))
    total = round(sum(val(i) for i in items), 2)
    out = {"total": total, "itens": len(items)}
    if rates:
        out["valores"] = "de hoje, como na tela (Valor de hoje ligado: a depreciação do GerencIA)"
    if assets is not None:
        out["dentro_de_casa"] = round(sum(val(i) for i in items if i.get("room") != assets["id"]), 2)
    out["comodos"] = room_list
    if enabled.assets_enabled():
        out["bens"] = assets or {"itens": 0, "valor": 0, "obs": "Ainda sem bens: o primeiro cadastrado com comodo Bens cria a área."}
    account = {}
    for i in items:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        n, v = account.get(k, (0, 0.0))
        account[k] = (n + 1, v + val(i))
    out["categorias"] = [{"id": k, "nome": v, "itens": account.get(k, (0, 0))[0], "valor": round(account.get(k, (0, 0.0))[1], 2)} for k, v in cats.items()]
    out["mais_valiosos"] = [values._row(i, cats, rates) for i in sorted(items, key=lambda i: -val(i))[:definitions.MAX_SUMMARY]]
    out["ultimos_cadastrados"] = [dict(values._row(i, cats, rates), cadastrado_em=str(i.get("createdAt") or "")[:10])
                                  for i in sorted(items, key=lambda i: str(i.get("createdAt") or ""), reverse=True)[:definitions.MAX_SUMMARY]]
    if enabled.consumables_enabled():
        out["categorias_consumiveis"] = [{"id": c["id"], "nome": c["name"]} for c in store.STORE.cons_cats()]
        out["consumiveis"] = {"itens": len(consumables), "obs": "O que se gasta e se compra de novo; fora do total, sem quantidade e sem valor: "
                                                                 "com a duração estimada (duracao_dias). Cadastre com comodo Consumíveis.",
                              "lista": [values._row(i, cats, rates) for i in sorted(consumables, key=lambda i: i.get("seq") or 0)[:definitions.MAX_SUMMARY * 3]]}
    out["opcoes"] = {"zonas": zone_list, "itens_da_casa": enabled.items_enabled(), "bens": enabled.assets_enabled(), "consumiveis": enabled.consumables_enabled(),
                     "consumiveis_por_comodo": enabled.cons_room_enabled(), "novidades": news_settings.news_enabled(), "garantia": warranty.warranty_enabled()}
    return values._json(out)


def _fetch(a) -> str:
    file = a.get("arquivados")
    if file not in (None, "", True, False):
        raise values.ToolError("arquivados é true ou false.")
    taste = {"amei": "amei", "odiei": "odiei"}.get(a.get("gosto")) if a.get("gosto") not in (None, "") else None
    if a.get("gosto") not in (None, "") and not taste:
        raise values.ToolError("gosto: amei ou odiei.")
    rooms, items = enabled.visible_data(archived=file is True or (taste is not None and file is None))  # O amado arquivado também
    if taste:
        items = [i for i in items if (clean.clean_taste(i.get("gosto")) or {}).get("v") == taste]
    if file is True:  # Só os consumíveis arquivados
        items = [i for i in items if i.get("archived")]
    cats = store.STORE.cat_map()
    room = values._find_room(a["comodo"], create_assets=True) if a.get("comodo") not in (None, "") else None
    only_cons = values._area(room) == "consumiveis" or file is True or any(a.get(k) not in (None, "") for k in definitions.ONLY_CONS)
    if isinstance(room, str):  # a área (Bens ou Consumíveis) ainda não existe: nenhum
        room = {"id": None}
    cat = None
    if a.get("categoria") not in (None, ""):
        try:
            cat = values._find_category(a["categoria"], cons=only_cons)  # o mesmo nome, como Outros, pode haver dos dois lados
        except values.ToolError:
            if only_cons or not enabled.consumables_enabled():
                raise
            cat = values._find_category(a["categoria"], cons=True)
    vmin = values._value(a["valor_min"]) if a.get("valor_min") not in (None, "") else None
    vmax = values._value(a["valor_max"]) if a.get("valor_max") not in (None, "") else None
    no_photo = a.get("sem_foto")
    if no_photo not in (None, "", True, False):
        raise values.ToolError("sem_foto é true ou false.")
    missing = a.get("falta") if a.get("falta") not in (None, "", []) else None
    if missing is not None:
        missing = {missing} if isinstance(missing, str) else set(missing) if isinstance(missing, list) and all(isinstance(x, str) for x in missing) else {""}
        if missing - set(definitions.MISSING):
            raise values.ToolError("falta: foto, valor, nota (uma ou mais).")
        if not enabled.items_enabled():
            raise values.ToolError(definitions.DISABLED["areas"])
    runs_out = a.get("acaba_em_dias")
    if runs_out is not None and (isinstance(runs_out, bool) or not isinstance(runs_out, (int, float)) or runs_out != int(runs_out) or not 0 <= runs_out <= 3650):
        raise values.ToolError("acaba_em_dias: de 0 a 3650 (7 é esta semana).")
    until = (news_mod.news_today() + timedelta(days=int(runs_out))).isoformat() if runs_out is not None else None
    # Um período qualquer do Dura até, como o Outro da tela
    p_of, p_until = (values._day(a.get(k), k) for k in ("acaba_de", "acaba_ate"))
    if p_of and p_until and p_of > p_until:
        raise values.ToolError("acaba_de é depois de acaba_ate.")
    due = a.get("vencimento")
    if due not in (None, "") and due not in dict(definitions.DUE):
        raise values.ToolError("vencimento: " + ", ".join(k for k, _ in definitions.DUE) + ".")
    war = a.get("garantia_em_dias")
    if war is not None and (isinstance(war, bool) or not isinstance(war, (int, float)) or war != int(war) or not 0 <= war <= 3650):
        raise values.ToolError("garantia_em_dias: de 0 a 3650 (60 é os próximos dois meses).")
    if (war is not None or a.get("ordem") == "garantia") and not warranty.warranty_enabled():
        raise values.ToolError(assistant_items.WARRANTY_OFF)
    if vmin is not None and vmax is not None and vmax < vmin:
        raise values.ToolError("valor_max é menor que valor_min.")
    zone_list = enabled.zones_enabled()
    zone = text.fold(" ".join(str(a.get("zona") or "").split())) if a.get("zona") not in (None, "") else None
    if zone is not None and not zone_list:
        raise values.ToolError("As zonas estão desligadas no InventarIA. Busque sem a zona.")
    words = [text.fold(w) for w in str(a.get("texto") or "").split()][:12]
    used = (assistant_items._used_at(a["usado_em"]) or None) if a.get("usado_em") not in (None, "") else None
    sequence = a.get("ordem") or ("acaba" if until or due or p_of or p_until else "garantia" if war is not None else "codigo")
    if sequence not in ("codigo", "valor", "nome", "recentes", "acaba", "garantia"):
        raise values.ToolError("ordem: codigo, valor, nome, recentes, acaba ou garantia.")
    lim = a.get("limite", definitions.LIST_DEFAULT)
    if isinstance(lim, bool) or not isinstance(lim, (int, float)) or not 1 <= int(lim) <= definitions.MAX_LIST:
        raise values.ToolError(f"limite: de 1 a {definitions.MAX_LIST}.")
    rates = _rates()
    findings = []
    for it in items:
        if room and it.get("room") != room["id"]:
            continue
        if used and not (values._is_cons(it) and set(used) & set(store.STORE.home_rooms(it.get("usedIn")))):
            continue
        if cat and (cat.startswith("c-") != values._is_cons(it) or
                    ((it.get("cat") if it.get("cat") in store.STORE.cons_cat_map() else settings.CONS_OTHERS) if values._is_cons(it)
                     else (it.get("cat") if it.get("cat") in cats else "outros")) != cat):
            continue
        v = values._v(it, rates)
        if (vmin is not None and v < vmin) or (vmax is not None and v > vmax):
            continue
        if no_photo and (it.get("photos") or []):
            continue
        if missing and ((store.STORE.room(it.get("room")) or {}).get("kind") or not missing & definitions.missing_in(it)):
            continue
        if a.get("a_venda") is True and not it.get("sale"):
            continue
        if a.get("emprestados") is True and (values._is_cons(it) or not it.get("lentTo")):
            continue
        end = dates.end_of(it) if values._is_cons(it) else ""  # O Dura até ou a validade
        if until and not (end and end <= until):
            continue
        if (p_of or p_until) and not (end and (p_of or "") <= end <= (p_until or "9999")):
            continue
        if due and not (values._is_cons(it) and definitions.due_group(end, news_mod.news_today()) == due):
            continue
        if war is not None and not (not values._is_cons(it) and warranty.warranty_days(it) is not None and 0 <= warranty.warranty_days(it) <= int(war)):
            continue
        if zone is not None and zone not in text.fold(it.get("zone") or ""):
            continue
        if words:  # como a busca da tela (matches na tela), mais a observação
            where = text.fold(" ".join(str(x or "") for x in (it.get("name"), it.get("details"), it.get("zone") if zone_list else "", it.get("flag"), it.get("lote"), it.get("lentTo"), *values._previous(it), pecas_m.search_txt(it.get("pecas")) if devices.parts_on() else "",
                                                            values._room_name(it.get("room")), store.STORE.tag(it), cats.get(it.get("cat"), ""))))
            if not all(w in where for w in words):
                continue
        findings.append(it)
    order = {r["id"]: r.get("order", 0) for r in rooms}
    if sequence == "valor":
        findings.sort(key=lambda i: -values._v(i, rates))
    elif sequence == "nome":
        findings.sort(key=lambda i: text.fold(i.get("name") or ""))
    elif sequence == "recentes":
        findings.sort(key=lambda i: str(i.get("createdAt") or ""), reverse=True)
    elif sequence == "garantia":  # A garantia que acaba antes primeiro; sem garantia, no fim
        findings.sort(key=lambda i: warranty.warranty_until(i) or "9999")
    elif sequence == "acaba":  # Os que acabam antes primeiro; sem duração, no fim
        findings.sort(key=lambda i: (dates.end_of(i) if values._is_cons(i) else "") or "9999")
    else:
        findings.sort(key=lambda i: (order.get(i.get("room"), 999), i.get("seq") or 0))
    show, more = values.page(a, findings, int(lim))
    outside = {r["id"] for r in rooms if r.get("kind") == "consumiveis"}  # os consumíveis não entram na soma (fora do patrimônio)
    return values._json({"encontrados": len(findings), "mostrando": len(show), "valor_total": round(sum(values._gross(i, rates) for i in findings if i.get("room") not in outside), 2),
                  "itens": [values._row(i, cats, rates) for i in show], **more})


SOURCES = {"foto": "catalogado por foto", "informado": "valor informado", "ia": "leitura por IA", "voz": "cadastro por voz",
           "manual": "cadastro manual", "correria": "pelo CorrerIA", "aparelhos": "do Home Assistant"}
NEWS_ITEM_KIND = {"atualizacao": "atualização", "lancamento": "lançamento", "sucessor": "modelo novo", "recall": "recall",
                 "suporte": "fim de suporte", "outro": "outro"}


def _news_items(a) -> str:
    """As novidades guardadas (o que a tela Novidades mostra), sem as que a pessoa apagou nem as de um item que não
    aparece (um tipo desligado). Não confere nada: lê o arquivo."""
    if not news_settings.news_enabled():
        raise values.ToolError("As Novidades estão desligadas no InventarIA (Mais › Configurações › Opções › Novidades).")
    rooms, items = enabled.visible_data(consumables=False)
    room = values._find_room(a["comodo"]) if a.get("comodo") not in (None, "") else None
    if isinstance(room, str):
        room = {"id": None}
    limit = a.get("limite")
    if limit in (None, ""):
        limit = 12
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= definitions.MAX_LIST:
        raise values.ToolError(f"limite vai de 1 a {definitions.MAX_LIST}.")
    new_only = a.get("so_novas")
    if new_only not in (None, "", True, False):
        raise values.ToolError("so_novas é true ou false.")
    d = news_mod.news_read()
    names = {r["id"]: r["name"] for r in rooms}
    exit_, checked_items, when = [], 0, ""
    for it in items:
        if room and it.get("room") != room["id"]:
            continue
        v = d["itens"].get(it["id"])
        news = v.get("news") if isinstance(v, dict) else None
        if not isinstance(news, dict):
            continue
        checked_items += 1
        when = max(when, str(v.get("at") or ""))
        outside = news_mod.news_excluded(news_mod.news_group_ids(it["id"]))
        for n in news.get("novidades") or []:
            if not isinstance(n, dict) or outside.intersection(news_mod.news_keys(n)) or (new_only and not n.get("nova")):
                continue
            exit_.append({"item": it["name"], "id": it["id"], "comodo": names.get(it.get("room"), ""), "tipo": NEWS_ITEM_KIND.get(n.get("tipo"), "outro"),
                          "titulo": n.get("titulo") or "", "resumo": n.get("resumo") or "", "data": n.get("data") or "", "fonte": n.get("fonte") or "",
                          **({"boato": True} if n.get("boato") else {}), **({"nova": True} if n.get("nova") else {})})
    exit_.sort(key=lambda x: (not x.get("nova"), -int("".join(c for c in (x["data"] + "0000-00-00")[:10] if c.isdigit()) or 0), x["item"]))
    show, more = values.page(a, exit_, limit)
    out = {"total": len(exit_), "itens_conferidos": checked_items, "novidades": show, **more}
    if when:
        out["conferido_em"] = when[:10]
    if not checked_items:
        out["aviso"] = "Nenhum equipamento teve as novidades conferidas ainda (na tela: Mais › Novidades › Conferir)."
    return values._json(out)
