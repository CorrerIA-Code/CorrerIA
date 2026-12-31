"""A Conversa: o que ela vê e as respostas."""
import base64
from shared import central_ai
from shared import chat_turns
import json
from shared import manual
from shared.text_sizes import TEXT
import os
import time

from ai import requests_inventaria as requests, usage
from data import backup, clean, restore, store
from helpers import dates, text_inventaria as text
from integrations import gerencia
from services import enabled, news, news_settings, opinion
import settings
from assistant import definitions_inventaria as definitions
from assistant import options

# A Conversa, sobre o que está na tela ou outro assunto. Sem memória no servidor: a tela manda as últimas mensagens e onde a pessoa está; o
# app junta os dados do inventário.

CHAT_MAX_CHARS = TEXT  # cada mensagem de antes, no pedido: o tamanho que a IA relê. A de agora vai inteira
CHAT_MESSAGE = 60_000  # só contra um texto que nenhuma IA leria de uma vez
MOCK_CHAT = "Exemplo da IA simulada: no Home Assistant, a IA responde de verdade, com os dados desta tela."
MOCK_CHAT_FILE = "Exemplo da IA simulada: li o arquivo. No Home Assistant, a IA responde de verdade sobre a foto ou o PDF."


def chat_attachments(body: dict) -> list:
    """Os arquivos da última mensagem: [(bytes, tipo, nome)], fotos (JPG, PNG, WebP) e PDFs, até 15 MB cada."""
    item_list = body.get("anexos") if isinstance(body.get("anexos"), list) else []
    out = []
    for a in item_list:
        raw = str((a or {}).get("b64") or "") if isinstance(a, dict) else ""
        try:
            datum = base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw, validate=True)
        except (ValueError, TypeError):
            datum = b""
        kind = clean.file_kind(datum)
        if not kind or len(datum) > 15 * 1024 * 1024:
            raise settings.ApiError(400, "Um dos arquivos não abriu. Use uma foto em JPG ou PNG ou um PDF de até 15 MB.")
        name = " ".join(str(a.get("nome") or "").split())[:80] or ("arquivo.pdf" if kind == "application/pdf" else "foto.jpg")
        out.append((datum, kind, name))
    return out


def _money(v) -> str:
    try:
        x = float(v or 0)
    except (TypeError, ValueError):
        x = 0.0
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + (s[:-3] if s.endswith(",00") else s)


MAX_CHAT_ITEMS = 600  # A lista de todos os itens que vai para a Conversar


def _item_line(it: dict, cats: dict, value=None) -> str:
    room = store.STORE.room(it.get("room")) or {}
    bits = [f"{store.STORE.tag(it)} {it.get('name', '')}", room.get("name", ""), cats.get(it.get("cat"), "Outros"),
            f"qtd {it.get('qty') or '1'}", _money(value(it) if value else it.get("value"))]
    if it.get("zone") and enabled.zones_enabled():
        bits.insert(2, f"zona {it['zone']}")
    # A observação e quem cadastrou, como a ficha mostra
    if str(it.get("flag") or "").strip():
        bits.append("obs: " + " ".join(str(it["flag"]).split())[:120])
    if str(it.get("createdBy") or "").strip():
        bits.append(f"cadastrado por {' '.join(str(it['createdBy']).split())[:60]}")
    return " | ".join(b for b in bits if b)


def chat_context(screen: dict) -> str:
    """O que a IA precisa saber: o resumo da casa e o que está na tela (um item, um cômodo, uma busca, Novidades…)."""
    screen = screen if isinstance(screen, dict) else {}
    cats = store.STORE.cat_map()
    rooms, items = enabled.visible_data(consumables=False)  # com Usar bens desligado, a IA não vê os bens
    in_wealth = {i["id"] for i in items}
    consumables = [i for i in enabled.visible_data()[1] if i["id"] not in in_wealth]  # À parte, fora do patrimônio
    # Os valores da tela: com o Valor de hoje ligado (a depreciação do GerencIA), o de hoje, não o gravado
    rates = gerencia.gerencia_rates() if enabled.deprec_enabled() else None
    val = (lambda i: enabled.item_today(i, rates)) if rates else (lambda i: float(i.get("value") or 0))  # noqa: E731
    # e os Bens (o que fica fora de casa) à parte: não são um cômodo
    asset_ids = {r["id"] for r in rooms if r.get("kind") == "bens"}
    home = [r for r in rooms if r["id"] not in asset_ids]
    at_home = [i for i in items if i["room"] not in asset_ids]
    assets = [i for i in items if i["room"] in asset_ids]
    total = sum(val(i) for i in at_home)
    lines = [f"Inventário da casa: {len(at_home)} itens em {len(home)} cômodos, total {_money(total)}." if enabled.items_enabled()
             else "Os itens da casa (os cômodos) estão desligados neste inventário."]
    if rates:
        lines.append("Os valores são os de hoje, como na tela: o valor de cada item com a perda por ano da categoria "
                     "(a depreciação do GerencIA), desde a data do valor.")
    by_room = []
    for r in sorted(home, key=lambda r: r.get("order", 0)):
        its = [i for i in items if i["room"] == r["id"]]
        by_room.append(f"{r['code']} {r['name']}: {len(its)} itens, {_money(sum(val(i) for i in its))}")
    if by_room:
        lines.append("Cômodos: " + "; ".join(by_room) + ".")
    if assets:
        lines.append(f"Bens (o que fica fora de casa, como imóveis e veículos; não é um cômodo): {len(assets)} itens, "
                     f"{_money(sum(val(i) for i in assets))}. Com eles, o patrimônio é {_money(total + sum(val(i) for i in assets))}.")
    top = sorted(items, key=lambda i: -val(i))[:10]
    if top:
        lines.append("Mais valiosos: " + "; ".join(f"{i.get('name')} ({_money(val(i))})" for i in top) + ".")
    # Cada categoria, como a tela Gráficos: é daqui que a IA diz quantos eletrônicos há
    account: dict = {}
    for i in items:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        n, v = account.get(k, (0, 0.0))
        account[k] = (n + 1, v + val(i))
    if account:
        lines.append("Categorias (com os bens): " + "; ".join(
            f"{cats.get(k, 'Outros')}: {n} {'item' if n == 1 else 'itens'}, {_money(v)}" for k, (n, v) in sorted(account.items(), key=lambda kv: -kv[1][1])) + ".")
    outside = [i for i in items if i.get("lentTo")]  # Com quem está o que saiu de casa
    if outside:
        lines.append(f"Emprestados ({len(outside)}): " + "; ".join(f"{store.STORE.tag(i)} {i.get('name')} ({clean.lent_txt(i)})" for i in outside[:60]) + ".")
    view = str(screen.get("view") or "")
    where = {"home": "Início", "search": "Buscar", "rooms": "Cômodos", "room": "um cômodo", "item": "a ficha de um item",
             "report": "Relatório", "data": "Mais", "bens": "Bens (o que fica fora de casa)", "graficos": "Gráficos",
             "news": "Novidades", "categorias": "Categorias", "config": "Configurações"}.get(view, "o InventarIA")
    lines.append(f"A pessoa está em: {where}.")
    it = store.STORE.item(str(screen.get("item") or "")) if screen.get("item") else None
    room = store.STORE.room(str(screen.get("room") or "")) if screen.get("room") else None
    if it:
        lines.append("Item na tela: " + _item_line(it, cats, val) + ".")
        if it.get("details"):
            lines.append("Detalhes: " + " ".join(str(it["details"]).split())[:600])
        lines.append(f"Fotos: {len(it.get('photos') or [])}. Cadastrado em {str(it.get('createdAt') or '')[:10]}.")
        saved = ((news.news_read()["itens"].get(it["id"]) or {}).get("news") or {}) if news_settings.news_enabled() else {}
        for n in (saved.get("novidades") or [])[:5]:
            lines.append(f"Novidade conferida: [{n.get('tipo')}] {n.get('titulo')} ({n.get('data') or 'sem data'}, {n.get('site') or ''}).")
    elif room:
        its = [i for i in store.STORE.sorted_items() if i["room"] == room["id"]]
        lines.append(f"Cômodo na tela: {room['code']} {room['name']}, {len(its)} itens:")
        lines += ["- " + _item_line(i, cats, val) for i in its[:80]]
        if len(its) > 80:
            lines.append(f"- … e mais {len(its) - 80} que não couberam aqui (são {len(its)} ao todo).")
    elif view == "search" and isinstance(screen.get("ids"), list):
        # Os itens que a tela achou, na ordem dela, com os filtros e os mesmos campos (nome, detalhes, zona, cômodo, código e categoria)
        q = " ".join(str(screen.get("q") or "").split())[:100]
        filters = " ".join(str(screen.get("filtros") or "").split())[:120]
        vis = {i["id"]: i for i in items}
        hits = [vis[x] for x in screen["ids"][:40] if isinstance(x, str) and x in vis]
        try:
            n = max(len(hits), min(100000, int(screen.get("total") or 0)))
        except (TypeError, ValueError):
            n = len(hits)
        head = "Busca na tela" + (f' "{q}"' if q else "") + (f" ({filters})" if filters else "")
        lines.append(f"{head}: {n} {'item' if n == 1 else 'itens'}" + (", na ordem da tela:" if hits else "."))
        lines += ["- " + _item_line(i, cats, val) for i in hits]
        if n > len(hits):
            lines.append(f"- … e mais {n - len(hits)} que não couberam aqui (são {n} ao todo).")
    elif view == "search":
        q = " ".join(str(screen.get("q") or "").split())[:100]
        if q:
            lines.append(f"Busca na tela: \"{q}\".")
            words = [text.fold(w) for w in q.split()]
            hits = [i for i in items if all(w in text.fold(f"{i.get('name')} {i.get('details')} {i.get('zone')}") for w in words)][:40]
            lines += ["- " + _item_line(i, cats, val) for i in hits] or ["(nenhum item encontrado)"]
    elif view == "news" or (view == "data" and screen.get("tab") == "novidades"):  # a tela Novidades
        if news_settings.news_enabled():
            d = news.news_read()
            with_, seen = [], set()
            for k, v in d["itens"].items():
                it = store.STORE.item(k)
                if it and (v.get("news") or {}).get("novidades") and news.news_group_key(it) not in seen:  # o mesmo equipamento uma vez só
                    seen.add(news.news_group_key(it))
                    with_.append((it, v))
            lines.append(f"Tela Pesquisas da IA › Novidades: {len(with_)} eletrônicos com novidades conferidas.")
            for i, v in with_[:20]:
                ns = v["news"]["novidades"]
                lines.append(f"- {i['name']}: " + "; ".join(f"[{n.get('tipo')}] {n.get('titulo')}" for n in ns[:3]))
        if enabled.consumables_enabled():  # A aba Pareceres, com a nota de cada consumível avaliado
            pairz = [(i, opinion.par_of(i["id"])) for i in store.STORE.sorted_items() if store.STORE.is_cons(i["room"])]
            with_p = [(i, p) for i, p in pairz if p.get("resumo") or p.get("fortes")]
            lines.append(f"Pareceres: {len(with_p)} de {len(pairz)} consumíveis avaliados.")
            for i, p in sorted(with_p, key=lambda x: -(x[1].get("nota") or 0))[:20]:
                note = f"{p['nota']:g}".replace(".", ",") if isinstance(p.get("nota"), (int, float)) else "?"
                lines.append(f"- {i['name']}: nota {note}; {' '.join(str(p.get('resumo') or '').split())[:160]}")
    # Todos os itens, na ordem da tela: os cômodos e, por último, os Bens
    order = {r["id"]: (1 if r.get("kind") == "bens" else 0, r.get("order", 0)) for r in rooms}
    all_items = sorted(items, key=lambda i: (order.get(i.get("room"), (2, 0)), i.get("seq") or 0))
    if all_items:
        lines.append(f"Todos os itens ({len(all_items)}; código e nome | cômodo | categoria | quantidade | valor):")
        lines += ["- " + _item_line(i, cats, val) for i in all_items[:MAX_CHAT_ITEMS]]
        if len(all_items) > MAX_CHAT_ITEMS:
            lines.append(f"- … e mais {len(all_items) - MAX_CHAT_ITEMS} que não couberam aqui (são {len(all_items)} ao todo).")
    if consumables:  # O que se gasta (Mais > Consumíveis): com o que é e para que serve, para achar pelo uso
        lines.append(f"Consumíveis ({len(consumables)}; o que se gasta e se compra de novo; não são um cômodo e não contam no patrimônio; "
                     "sem quantidade e sem valor; código e nome | categoria | quanto dura (estimado) | a validade | amado ou odiado, com o porquê | o que é e para que serve):")
        for i in sorted(consumables, key=lambda i: i.get("seq") or 0)[:MAX_CHAT_ITEMS]:
            lines.append("- " + " | ".join(b for b in (f"{store.STORE.tag(i)} {i.get('name', '')}", store.STORE.cat_of(i),
                                                     f"dura {dates.dur_text(i.get('dur'))}" + (f", até {dates.br_day(dates.dur_until(i))}" if dates.dur_until(i) else "") if clean.clean_dur(i.get("dur")) else "",
                                                     f"validade {dates.br_day(dates.validity_of(i))}" if dates.validity_of(i) else "",
                                                     f"usado em {enabled.used_in_text(i)}" if enabled.used_in(i) else "",
                                                     enabled.taste_txt(i),
                                                     " ".join(str(i.get("details") or "").split())[:200]) if b))
    if enabled.consumables_enabled() and store.STORE.loved():  # Os amados de fora do inventário (marcados no EconomIA)
        lines.append("Marcas e produtos amados (fora do inventário): " + "; ".join(clean.disliked_txt(o) for o in store.STORE.loved()) + ".")
    if enabled.consumables_enabled() and store.STORE.disliked():  # Nunca sugerir
        lines.append("Marcas e produtos odiados (nunca sugira nem recomende nenhum deles): "
                     + "; ".join(clean.disliked_txt(o) for o in store.STORE.disliked()) + ".")
    return "\n".join(lines)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
AI_FAMILY = ("O InventarIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços), OdisseIA (filmes, séries, jogos e livros) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.")


def manual_chat(messages: list[dict]) -> str:
    """O que o manual do app (o DOCS.md) diz e o que está ligado, quando a última mensagem
    pergunta como usar o app; "" nas outras."""
    speeches = [m["text"] for m in messages if m["role"] == "user"]
    return definitions.MANUAL.block(speeches, options._options({})) if speeches and manual.how(speeches[-1]) else ""


def chat_prompt(messages: list[dict], screen: dict, user: str | None, attachments: int = 0, of_manual: str = "") -> str:
    conv = []
    for m in chat_turns.last_that_fit(messages, lambda m: len(m["text"])):
        who = "Pessoa" if m["role"] == "user" else "Assistente"
        file_list = f"[mandou {', '.join(m['anexos'])}] " if m.get("anexos") else ""
        conv.append(f"{who}: {file_list}{m['text']}".rstrip())
    return "\n".join([
        "Você é o assistente do InventarIA, o módulo de inventário da casa.",
        AI_FAMILY,  # Os outros apps da casa, para dizer em qual está o que não é daqui
        # Quem usa agora (cada item diz quem cadastrou): "você" é essa pessoa
        *([f"Quem está usando agora: {user}. Cada item diz quem o cadastrou; os itens são da casa toda."] if user else []),
        "Responda em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, em texto simples (no máximo uma lista curta).",
        "Pode responder sobre o que está na tela, sobre o inventário ou sobre qualquer outro assunto.",
        "Use só os dados do inventário abaixo; não invente itens nem valores. Você não muda o inventário: se pedirem, diga como fazer no InventarIA.",
        "",
        "Dados do inventário:",
        chat_context(screen),
        "",
        "Conversa até agora:",
        *conv,
        "",
        *([f"Com a última mensagem, a Pessoa mandou {'1 arquivo' if attachments == 1 else f'{attachments} arquivos'} (foto ou PDF), que vão junto: "
           "olhe o que está neles (um item, uma nota fiscal, um manual, uma etiqueta) para responder.", ""] if attachments else []),
        *([of_manual, ""] if of_manual else []),
        "Responda à última mensagem da Pessoa. Só o texto da resposta.",
    ])


def chat_with_files(prompt: str, entity: str, attachments: list, task: str = "InventarIA: conversa"):
    """A conversa com os arquivos junto (pelo caminho único, ai_generate: a pasta media do Home Assistant, apagados depois,
    ou, pelo CorrerIA, em base64; o nome do arquivo não vai)."""
    if not os.path.isdir(settings.MEDIA_ROOT) and not central_ai.is_central(entity):
        raise settings.ApiError(500, restore.NO_MEDIA)
    return requests.ai_generate(task, prompt, entity, [(datum, kind) for datum, kind, _ in attachments], timeout=180)


def ai_chat(body: dict, user: str | None) -> dict:
    requests.need_ai_on()
    backup.require_data()
    raw = body.get("messages") if isinstance(body, dict) else None
    if not isinstance(raw, list) or not raw:
        raise settings.ApiError(400, "Escreva uma mensagem.")
    msgs = []
    for m in raw:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            raise settings.ApiError(400, "Conversa inválida.")
        t = " ".join(str(m.get("text") or "").split()) if m["role"] == "user" else str(m.get("text") or "").strip()
        file_list = [" ".join(str(x).split())[:80] for x in (m.get("anexos") or []) if str(x).strip()] if m["role"] == "user" and isinstance(m.get("anexos"), list) else []
        if not t and not file_list:
            continue
        if m is raw[-1] and len(t) > CHAT_MESSAGE:
            raise settings.ApiError(400, "A mensagem é comprida demais. Mande em partes.")
        if m is not raw[-1] and len(t) > CHAT_MAX_CHARS:
            t = t[:CHAT_MAX_CHARS] + " […]"
        msgs.append({"role": m["role"], "text": t, **({"anexos": file_list} if file_list else {})})
    attachments = chat_attachments(body)
    if not msgs or msgs[-1]["role"] != "user":
        raise settings.ApiError(400, "Escreva uma mensagem.")
    if attachments:
        msgs[-1]["anexos"] = [n for _, _, n in attachments]
    of_manual = manual_chat(msgs)
    prompt = chat_prompt(msgs, body.get("screen") or {}, user, len(attachments), of_manual)
    # com arquivo, a IA de ler fotos (a da conversa pode não aceitar anexos)
    entity = requests.photo_entity() if attachments else requests.chat_entity()
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK and not central_ai.is_central(entity):
        raise settings.ApiError(503, restore.NO_API)
    with usage.AiCall("chat", "ai_task.simulado" if requests.mocked(entity) else entity, prompt, images=len(attachments)) as call:
        if requests.mocked(entity):
            time.sleep(0.4)
            reply = MOCK_CHAT_FILE if attachments else MOCK_CHAT
            if of_manual and not attachments:  # a primeira tela de que o manual fala
                screen_list = definitions.MANUAL.paths(definitions.MANUAL.text(msgs[-1]["text"]), 1)
                reply = f"Fica em {' › '.join(screen_list[0])}." if screen_list else "Não achei isso no manual do InventarIA."
        else:
            res = chat_with_files(prompt, entity, attachments) if attachments else requests.ai_call_text("InventarIA: conversa", prompt, entity, timeout=120)
            if isinstance(res, dict):  # tarefa de IA às vezes devolve um objeto
                res = res.get("text") or res.get("resposta") or json.dumps(res, ensure_ascii=False)
            reply = str(res or "").strip()
            if not reply:
                call.result = "formato"
                raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(reply)
    paths = definitions.MANUAL.paths(reply) if of_manual else []  # as telas que a resposta diz: o botão Abrir
    return {"reply": reply, "entity": entity or "padrão do Home Assistant", **({"caminhos": paths} if paths else {})}
