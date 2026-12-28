"""A Conversa: o que ela vê e as respostas."""
import base64
from shared import central_ia
import json
from shared import manual
import os
import time

from ai import requests, usage
from data import backup, clean, restore, store
from helpers import dates, text
from integrations import gerencia
from services import enabled, news, opinion
import settings
from assistant import definitions
from assistant import options

# ---------------------------------------------------------------------------
# Conversar: um chat com a IA do Home Assistant a qualquer momento, sobre o que está na tela ou outro assunto.
# Sem memória no servidor: a tela manda as últimas mensagens e onde a pessoa está; o app junta os dados do inventário.

CHAT_TURNS = 12
CHAT_MAX_CHARS = 2000
MOCK_CHAT = "Exemplo da IA simulada: no Home Assistant, a IA responde de verdade, com os dados desta tela."
MOCK_CHAT_ARQ = "Exemplo da IA simulada: li o arquivo. No Home Assistant, a IA responde de verdade sobre a foto ou o PDF."
CHAT_ANEXOS_MAX = 6  # Tirar foto, Escolher fotos, Escolher arquivo; Até 6, as fotos e os PDFs juntos


def chat_anexos(body: dict) -> list:
    """Os arquivos da última mensagem: [(bytes, tipo, nome)], fotos (JPG, PNG, WebP) e PDFs, até 15 MB cada."""
    lista = body.get("anexos") if isinstance(body.get("anexos"), list) else []
    if len(lista) > CHAT_ANEXOS_MAX:
        raise settings.ApiError(400, f"No máximo {CHAT_ANEXOS_MAX} arquivos de cada vez.")
    out = []
    for a in lista:
        raw = str((a or {}).get("b64") or "") if isinstance(a, dict) else ""
        try:
            dado = base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw, validate=True)
        except (ValueError, TypeError):
            dado = b""
        tipo = clean.tipo_do_arquivo(dado)
        if not tipo or len(dado) > 15 * 1024 * 1024:
            raise settings.ApiError(400, "Um dos arquivos não abriu. Use uma foto em JPG ou PNG ou um PDF de até 15 MB.")
        nome = " ".join(str(a.get("nome") or "").split())[:80] or ("arquivo.pdf" if tipo == "application/pdf" else "foto.jpg")
        out.append((dado, tipo, nome))
    return out


def _money(v) -> str:
    try:
        x = float(v or 0)
    except (TypeError, ValueError):
        x = 0.0
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return "R$ " + (s[:-3] if s.endswith(",00") else s)


MAX_ITENS_CHAT = 600  # A lista de todos os itens que vai para a Conversar


def _item_line(it: dict, cats: dict, valor=None) -> str:
    room = store.STORE.room(it.get("room")) or {}
    bits = [f"{store.STORE.tag(it)} {it.get('name', '')}", room.get("name", ""), cats.get(it.get("cat"), "Outros"),
            f"qtd {it.get('qty') or '1'}", _money(valor(it) if valor else it.get("value"))]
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
    rooms, items = enabled.visible_data(consumiveis=False)  # com Usar bens desligado, a IA não vê os bens
    no_patrimonio = {i["id"] for i in items}
    consumiveis = [i for i in enabled.visible_data()[1] if i["id"] not in no_patrimonio]  # À parte, fora do patrimônio
    # Os valores da tela: com o Valor de hoje ligado (a depreciação do GerencIA), o de hoje, não o gravado
    taxas = gerencia.gerencia_taxas() if enabled.deprec_enabled() else None
    val = (lambda i: enabled.item_hoje(i, taxas)) if taxas else (lambda i: float(i.get("value") or 0))  # noqa: E731
    # e os Bens (o que fica fora de casa) à parte: não são um cômodo
    bens_ids = {r["id"] for r in rooms if r.get("kind") == "bens"}
    casa = [r for r in rooms if r["id"] not in bens_ids]
    em_casa = [i for i in items if i["room"] not in bens_ids]
    bens = [i for i in items if i["room"] in bens_ids]
    total = sum(val(i) for i in em_casa)
    lines = [f"Inventário da casa: {len(em_casa)} itens em {len(casa)} cômodos, total {_money(total)}." if enabled.itens_enabled()
             else "Os itens da casa (os cômodos) estão desligados neste inventário."]
    if taxas:
        lines.append("Os valores são os de hoje, como na tela: o valor de cada item com a perda por ano da categoria "
                     "(a depreciação do GerencIA), desde a data do valor.")
    by_room = []
    for r in sorted(casa, key=lambda r: r.get("order", 0)):
        its = [i for i in items if i["room"] == r["id"]]
        by_room.append(f"{r['code']} {r['name']}: {len(its)} itens, {_money(sum(val(i) for i in its))}")
    if by_room:
        lines.append("Cômodos: " + "; ".join(by_room) + ".")
    if bens:
        lines.append(f"Bens (o que fica fora de casa, como imóveis e veículos; não é um cômodo): {len(bens)} itens, "
                     f"{_money(sum(val(i) for i in bens))}. Com eles, o patrimônio é {_money(total + sum(val(i) for i in bens))}.")
    top = sorted(items, key=lambda i: -val(i))[:10]
    if top:
        lines.append("Mais valiosos: " + "; ".join(f"{i.get('name')} ({_money(val(i))})" for i in top) + ".")
    # Cada categoria, como a tela Gráficos (antes a IA não tinha como dizer quantos eletrônicos há)
    conta: dict = {}
    for i in items:
        k = i.get("cat") if i.get("cat") in cats else "outros"
        n, v = conta.get(k, (0, 0.0))
        conta[k] = (n + 1, v + val(i))
    if conta:
        lines.append("Categorias (com os bens): " + "; ".join(
            f"{cats.get(k, 'Outros')}: {n} {'item' if n == 1 else 'itens'}, {_money(v)}" for k, (n, v) in sorted(conta.items(), key=lambda kv: -kv[1][1])) + ".")
    fora = [i for i in items if i.get("lentTo")]  # Com quem está o que saiu de casa
    if fora:
        lines.append(f"Emprestados ({len(fora)}): " + "; ".join(f"{store.STORE.tag(i)} {i.get('name')} ({clean.emprestado_txt(i)})" for i in fora[:60]) + ".")
    view = str(screen.get("view") or "")
    where = {"home": "Início", "search": "Buscar", "rooms": "Cômodos", "room": "um cômodo", "item": "a ficha de um item",
             "report": "Relatório", "data": "Mais", "bens": "Bens (o que fica fora de casa)", "graficos": "Gráficos",
             "news": "Novidades", "categorias": "Categorias", "config": "Configurações"}.get(view, "o app")
    lines.append(f"A pessoa está em: {where}.")
    it = store.STORE.item(str(screen.get("item") or "")) if screen.get("item") else None
    room = store.STORE.room(str(screen.get("room") or "")) if screen.get("room") else None
    if it:
        lines.append("Item na tela: " + _item_line(it, cats, val) + ".")
        if it.get("details"):
            lines.append("Detalhes: " + " ".join(str(it["details"]).split())[:600])
        lines.append(f"Fotos: {len(it.get('photos') or [])}. Cadastrado em {str(it.get('createdAt') or '')[:10]}.")
        saved = (news.news_read()["itens"].get(it["id"]) or {}).get("news") or {}
        for n in (saved.get("novidades") or [])[:5]:
            lines.append(f"Novidade conferida: [{n.get('tipo')}] {n.get('titulo')} ({n.get('data') or 'sem data'}, {n.get('site') or ''}).")
    elif room:
        its = [i for i in store.STORE.sorted_items() if i["room"] == room["id"]]
        lines.append(f"Cômodo na tela: {room['code']} {room['name']}, {len(its)} itens:")
        lines += ["- " + _item_line(i, cats, val) for i in its[:80]]
        if len(its) > 80:
            lines.append(f"- … e mais {len(its) - 80} que não couberam aqui (são {len(its)} ao todo).")
    elif view == "search" and isinstance(screen.get("ids"), list):
        # Os itens que a tela achou, na ordem dela (com os filtros de cômodo, categoria e tipo, e os mesmos campos: nome, detalhes, zona, cômodo,
        # código e categoria); antes, a IA buscava de novo, só no nome e nos detalhes
        q = " ".join(str(screen.get("q") or "").split())[:100]
        filtros = " ".join(str(screen.get("filtros") or "").split())[:120]
        vis = {i["id"]: i for i in items}
        hits = [vis[x] for x in screen["ids"][:40] if isinstance(x, str) and x in vis]
        try:
            n = max(len(hits), min(100000, int(screen.get("total") or 0)))
        except (TypeError, ValueError):
            n = len(hits)
        head = "Busca na tela" + (f' "{q}"' if q else "") + (f" ({filtros})" if filtros else "")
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
    elif view == "news" or (view == "data" and screen.get("tab") == "novidades"):  # a tela Novidades (antes, uma aba de Mais)
        d = news.news_read()
        com, seen = [], set()
        for k, v in d["itens"].items():
            it = store.STORE.item(k)
            if it and (v.get("news") or {}).get("novidades") and news.news_group_key(it) not in seen:  # o mesmo equipamento uma vez só
                seen.add(news.news_group_key(it))
                com.append((it, v))
        lines.append(f"Tela Pesquisas da IA › Novidades: {len(com)} eletrônicos com novidades conferidas.")
        for i, v in com[:20]:
            ns = v["news"]["novidades"]
            lines.append(f"- {i['name']}: " + "; ".join(f"[{n.get('tipo')}] {n.get('titulo')}" for n in ns[:3]))
        if enabled.consumiveis_enabled():  # A aba Pareceres, com a nota de cada consumível avaliado
            pars = [(i, opinion.par_of(i["id"])) for i in store.STORE.sorted_items() if store.STORE.is_cons(i["room"])]
            com_p = [(i, p) for i, p in pars if p.get("resumo") or p.get("fortes")]
            lines.append(f"Pareceres: {len(com_p)} de {len(pars)} consumíveis avaliados.")
            for i, p in sorted(com_p, key=lambda x: -(x[1].get("nota") or 0))[:20]:
                nota = f"{p['nota']:g}".replace(".", ",") if isinstance(p.get("nota"), (int, float)) else "?"
                lines.append(f"- {i['name']}: nota {nota}; {' '.join(str(p.get('resumo') or '').split())[:160]}")
    # Todos os itens (antes, fora de um cômodo ou da busca, a IA só via os totais e os 10 mais valiosos), na ordem da tela: os cômodos e, por último,
    # os Bens
    ordem = {r["id"]: (1 if r.get("kind") == "bens" else 0, r.get("order", 0)) for r in rooms}
    todos = sorted(items, key=lambda i: (ordem.get(i.get("room"), (2, 0)), i.get("seq") or 0))
    if todos:
        lines.append(f"Todos os itens ({len(todos)}; código e nome | cômodo | categoria | quantidade | valor):")
        lines += ["- " + _item_line(i, cats, val) for i in todos[:MAX_ITENS_CHAT]]
        if len(todos) > MAX_ITENS_CHAT:
            lines.append(f"- … e mais {len(todos) - MAX_ITENS_CHAT} que não couberam aqui (são {len(todos)} ao todo).")
    if consumiveis:  # O que se gasta (Mais > Consumíveis): com o que é e para que serve, para achar pelo uso
        lines.append(f"Consumíveis ({len(consumiveis)}; o que se gasta e se compra de novo; não são um cômodo e não contam no patrimônio; "
                     "sem quantidade e sem valor; código e nome | categoria | quanto dura (estimado) | a validade | amado ou odiado, com o porquê | o que é e para que serve):")
        for i in sorted(consumiveis, key=lambda i: i.get("seq") or 0)[:MAX_ITENS_CHAT]:
            lines.append("- " + " | ".join(b for b in (f"{store.STORE.tag(i)} {i.get('name', '')}", store.STORE.cat_of(i),
                                                     f"dura {dates.dur_text(i.get('dur'))}" + (f", até {dates.dia_br(dates.dur_until(i))}" if dates.dur_until(i) else "") if clean.clean_dur(i.get("dur")) else "",
                                                     f"validade {dates.dia_br(dates.validade_de(i))}" if dates.validade_de(i) else "",
                                                     f"usado em {enabled.used_in_text(i)}" if enabled.used_in(i) else "",
                                                     enabled.gosto_txt(i),
                                                     " ".join(str(i.get("details") or "").split())[:200]) if b))
    if enabled.consumiveis_enabled() and store.STORE.amados():  # Os amados de fora do inventário (marcados no EconomIA)
        lines.append("Marcas e produtos amados (fora do inventário): " + "; ".join(clean.odiado_txt(o) for o in store.STORE.amados()) + ".")
    if enabled.consumiveis_enabled() and store.STORE.odiados():  # Nunca sugerir
        lines.append("Marcas e produtos odiados (nunca sugira nem recomende nenhum deles): "
                     + "; ".join(clean.odiado_txt(o) for o in store.STORE.odiados()) + ".")
    return "\n".join(lines)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
FAMILIA_IA = ("Este app é um dos apps da casa (a família da CorrerIA Code), cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças), InventarIA (inventário da casa), MemorIA (blocos de anotações), EconomIA (lista de compras e preços) e CorrerIA (os apps no WhatsApp e em outras IAs). Você só vê os dados deste app: se a pessoa perguntar algo que é de outro, diga em qual app está, sem inventar.")


def chat_do_manual(messages: list[dict]) -> str:
    """O que o manual do app (o DOCS.md) diz e o que está ligado, quando a última mensagem
    pergunta como usar o app; "" nas outras."""
    falas = [m["text"] for m in messages if m["role"] == "user"]
    return definitions.MANUAL.bloco(falas, options._opcoes({})) if falas and manual.como(falas[-1]) else ""


def chat_prompt(messages: list[dict], screen: dict, user: str | None, anexos: int = 0, do_manual: str = "") -> str:
    conv = []
    for m in messages[-CHAT_TURNS:]:
        who = "Pessoa" if m["role"] == "user" else "Assistente"
        arqs = f"[mandou {', '.join(m['anexos'])}] " if m.get("anexos") else ""
        conv.append(f"{who}: {arqs}{m['text']}".rstrip())
    return "\n".join([
        "Você é o assistente do InventarIA, o app de inventário da casa.",
        FAMILIA_IA,  # Os outros apps da casa, para dizer em qual está o que não é daqui
        # Quem usa agora (cada item diz quem cadastrou): "você" é essa pessoa
        *([f"Quem está usando agora: {user}. Cada item diz quem o cadastrou; os itens são da casa toda."] if user else []),
        "Responda em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, em texto simples (no máximo uma lista curta).",
        "Pode responder sobre o que está na tela, sobre o inventário ou sobre qualquer outro assunto.",
        "Use só os dados do inventário abaixo; não invente itens nem valores. Você não muda o inventário: se pedirem, diga como fazer no app.",
        "",
        "Dados do inventário:",
        chat_context(screen),
        "",
        "Conversa até agora:",
        *conv,
        "",
        *([f"Com a última mensagem, a Pessoa mandou {'1 arquivo' if anexos == 1 else f'{anexos} arquivos'} (foto ou PDF), que vão junto: "
           "olhe o que está neles (um item, uma nota fiscal, um manual, uma etiqueta) para responder.", ""] if anexos else []),
        *([do_manual, ""] if do_manual else []),
        "Responda à última mensagem da Pessoa. Só o texto da resposta.",
    ])


def chat_com_arquivos(prompt: str, entity: str, anexos: list, tarefa: str = "InventarIA: conversa"):
    """A conversa com os arquivos junto (pelo caminho único, ia_gerar: a pasta media do Home Assistant, apagados depois,
    ou, pelo CorrerIA, em base64; o nome do arquivo não vai)."""
    if not os.path.isdir(settings.MEDIA_ROOT) and not central_ia.eh_central(entity):
        raise settings.ApiError(500, restore.SEM_MIDIA)
    return requests.ia_gerar(tarefa, prompt, entity, [(dado, tipo) for dado, tipo, _ in anexos], timeout=180)


def ai_chat(body: dict, user: str | None) -> dict:
    requests.need_ai_on()
    backup.exigir_dados()
    raw = body.get("messages") if isinstance(body, dict) else None
    if not isinstance(raw, list) or not raw:
        raise settings.ApiError(400, "Escreva uma mensagem.")
    msgs = []
    for m in raw[-CHAT_TURNS:]:
        if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
            raise settings.ApiError(400, "Conversa inválida.")
        t = " ".join(str(m.get("text") or "").split()) if m["role"] == "user" else str(m.get("text") or "").strip()
        arqs = [" ".join(str(x).split())[:80] for x in (m.get("anexos") or []) if str(x).strip()][:CHAT_ANEXOS_MAX] if m["role"] == "user" and isinstance(m.get("anexos"), list) else []
        if not t and not arqs:
            continue
        msgs.append({"role": m["role"], "text": t[:CHAT_MAX_CHARS], **({"anexos": arqs} if arqs else {})})
    anexos = chat_anexos(body)
    if not msgs or msgs[-1]["role"] != "user":
        raise settings.ApiError(400, "Escreva uma mensagem.")
    if anexos:
        msgs[-1]["anexos"] = [n for _, _, n in anexos]
    do_manual = chat_do_manual(msgs)
    prompt = chat_prompt(msgs, body.get("screen") or {}, user, len(anexos), do_manual)
    # com arquivo, a IA de ler fotos (a da conversa pode não aceitar anexos)
    entity = requests.photo_entity() if anexos else requests.chat_entity()
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK and not central_ia.eh_central(entity):
        raise settings.ApiError(503, restore.NO_API)
    with usage.AiCall("chat", "ai_task.simulado" if requests.simulado(entity) else entity, prompt, images=len(anexos)) as call:
        if requests.simulado(entity):
            time.sleep(0.4)
            reply = MOCK_CHAT_ARQ if anexos else MOCK_CHAT
            if do_manual and not anexos:  # a primeira tela de que o manual fala
                telas = definitions.MANUAL.caminhos(definitions.MANUAL.texto(msgs[-1]["text"]), 1)
                reply = f"Fica em {' › '.join(telas[0])}." if telas else "Não achei isso no manual do InventarIA."
        else:
            res = chat_com_arquivos(prompt, entity, anexos) if anexos else requests.ai_call_text("InventarIA: conversa", prompt, entity, timeout=120)
            if isinstance(res, dict):  # tarefa de IA às vezes devolve um objeto
                res = res.get("text") or res.get("resposta") or json.dumps(res, ensure_ascii=False)
            reply = str(res or "").strip()
            if not reply:
                call.result = "formato"
                raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(reply)
    caminhos = definitions.MANUAL.caminhos(reply[:6000]) if do_manual else []  # as telas que a resposta diz: o botão Abrir
    return {"reply": reply[:6000], "entity": entity or "padrão do Home Assistant", **({"caminhos": caminhos} if caminhos else {})}
