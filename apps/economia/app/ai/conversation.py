"""A Conversa: o que ela vê e as respostas."""
import base64
from shared import chat_turns
from shared import manual as manual_do_app
import re
from datetime import datetime

from ai import requests_economia as requests, search_prompts, usage
from assistant import option_tools, restock_tools, store_tools
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from matching import same_item
from services import cheapest, offers, options, popular_pharmacy, restock, shopping_account, tastes
import settings
from stores import site_age
from assistant import schema
from shared.text_sizes import NAME, TEXT

# ---------- Conversa: o balão ao lado do microfone. A IA responde e sugere ações; quem faz é a pessoa, com um toque ----------
CHAT_SCREENS = {"lista": "Agora", "roteiro": "Roteiro", "ofertas": "Ofertas", "mais": "Mais"}
SCREEN_NAMES = {"lista": "lista", "minha lista": "lista", "roteiro": "roteiro", "ofertas": "ofertas", "oferta": "ofertas", "mais": "mais"}
ITEM_ACTIONS = ("por_na_lista", "tirar_da_lista", "comprei", "buscar")
WEEKDAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
MAX_CHAT_ACTIONS = 500  # como no ResolvIA e no CronologIA: o que a pessoa pediu entra inteiro
MAX_CHAT_ITEMS, MAX_CHAT_HIST, MAX_CHAT_COUPONS = 80, 15, 10


MAX_CHAT_RESTOCK, MAX_CHAT_LOVED = 40, 30


def chat_context(screen, cfg=None, of=None):
    """O que a IA sabe do app: a data, a tela aberta, a casa, a lista com os preços, o que mais se compra, ofertas e cupons."""
    cfg = config.load_config() if cfg is None else cfg
    of = tastes.without_disliked((data_files.read_json(settings.OFFERS, {}) or {}) if of is None else of, cfg)
    items, generated = export.list_data(cfg, of)
    info, is_tracking = export.followed_networks(cfg, of)
    today = dates.today_br()
    rows = [f"Hoje é {WEEKDAYS[datetime.strptime(today, '%Y-%m-%d').weekday()]}, {dates.br_date(today)}.",
              f"Tela aberta no EconomIA: {CHAT_SCREENS.get(screen, CHAT_SCREENS['lista'])}."]
    searched = dates.day_of(generated)
    if searched:
        stale = any(p.get("visto") for i in items for p in i["precos"])
        rows.append(f"Preços da última busca, de {dates.br_date(searched)}" + ("; os com «visto em» são de antes dela" if stale else "") + ".")
    home, _, restr, interests = search_prompts.describe_home(cfg)
    rows.append("Casa: " + home + (f"; ninguém da casa come: {', '.join(restr)}" if restr else "")
                  + (f"; interesses: {', '.join(interests)}" if interests else "") + ".")
    clubs = [info[r]["nome"] for r in cfg.get("clubes") or [] if r in info]
    if clubs:
        rows.append("Participa dos clubes de desconto: " + ", ".join(clubs) + ".")
    # As lojas acompanhadas, com a distância, e o total da lista em cada uma (o Roteiro e a melhor loja)
    stores = sorted((r for r in info if is_tracking(r)), key=lambda r: (info[r]["cat"] == "online", info[r]["dist"] if info[r]["dist"] is not None else 99, text.norm(info[r]["nome"])))
    if stores:
        rows.append("Lojas acompanhadas: " + "; ".join(
            f'{info[r]["nome"]} ({(info[r]["tipo"] or info[r]["cat"]).lower()}' + (f', {str(round(info[r]["dist"], 1)).replace(".", ",")} km' if isinstance(info[r]["dist"], (int, float)) else "") + ")"
            for r in stores[:30]) + (f"; e mais {len(stores) - 30}" if len(stores) > 30 else "") + ".")
    order, n_list, plan, _ = offers.totals_by_store(cfg, of, only_missing=True)
    if order:
        rows.append(f"Total {'do que falta comprar' if n_list < len(items) else 'da lista'} em cada loja física (os itens com preço nela, de {n_list}; com a quantidade; o clube só onde é sócia):")
        rows += [f'- {info[r]["nome"]}: {t["itens"]} {"item" if t["itens"] == 1 else "itens"}, {money.br_price(t["total"])}' + (f', {money.br_price(t["economia"])} a menos que a média' if t["economia"] > 0.005 else "")
                   for r, t in order[:10]]
        if len(order) > 10:
            left = len(order) - 10
            rows.append(f"E mais {left} {'loja' if left == 1 else 'lojas'}, com o total no Roteiro.")
        rows += store_tools.plan_rows(plan, info)
    raws = {text.norm(config.name_of_item(i)): i for i in cfg.get("lista") or [] if config.name_of_item(i)}
    ready = {x["id"]: str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")} \
        if (cfg.get("opcoes") or {}).get("listas") is True else None
    if ready:
        pad = config.default_list(cfg)
        names_p = [f"{n} (padrão)" if len(ready) > 1 and pad and lid == pad["id"] else n for lid, n in ready.items()]
        rows.append("Listas prontas: " + ", ".join(names_p) + ".")
    g = tastes.home_tastes(cfg)  # O que a casa ama (o porquê) e o que odeia (nunca sugerir), do InventarIA
    if g["amados"]:
        rows.append("Vocês amam: " + "; ".join(a["nome"] + (f' ({a["porque"]})' if a.get("porque") else "") for a in g["amados"][:MAX_CHAT_LOVED])
                    + (f"; e mais {len(g['amados']) - MAX_CHAT_LOVED}" if len(g["amados"]) > MAX_CHAT_LOVED else "") + ".")
    if g["odiados"]:
        rows.append("Nunca sugira (odiados): " + "; ".join(("a marca " if o["tipo"] == "marca" else "") + o["nome"] for o in g["odiados"]) + ".")
    free_of_charge = popular_pharmacy.home_free_stuff(cfg)
    if items:
        rows.append(f"\nLista de compras ({len(items)} itens):")
        book = cheapest.Prices(cfg, of)
        choices = shopping_account.choices_txt(book)
        for i in items[:MAX_CHAT_ITEMS]:
            parts = [(f'{i["quantidade"]} × ' if i["quantidade"] > 1 else "") + i["produto"]]
            if ready:
                uncooked = raws.get(text.norm(i["produto"]))
                at = [ready[x] for x in (uncooked.get("listas") or []) if x in ready] if isinstance(uncooked, dict) else []
                parts.append("em " + " e ".join(at) if at else "sem lista")
            if i["mais_barato"]:
                mb = i["mais_barato"]
                other_items = ", ".join(f'{p["loja"]} {money.qty_price(p)}{money.similar_txt(p)}{dates.watched_txt(p, " ")}' for p in [p for p in i["precos"] if p is not mb and not p.get("a_parte")][:5])
                parts.append(f'{"só há um parecido, no" if mb.get("parecido") else "mais barato no"} {mb["loja"]} por {money.qty_price(mb, i["quantidade"])}{dates.watched_txt(mb)}'
                              + (f" (também {other_items})" if other_items else ""))
                measure = offers.store_measure(book.entry(i["produto"]).get("base"))
                if measure:
                    parts.append(f"a loja vende de outro jeito: o preço é {measure}")
            elif not site_age.new_sites_txt(i):
                parts.append(tastes.no_price_txt(i))
            if choices.get(text.norm(i["produto"])):
                parts.append(choices[text.norm(i["produto"])])
            if site_age.new_sites_txt(i):
                parts.append(site_age.new_sites_txt(i))
            if free_of_charge.get(text.norm(i["produto"])):
                parts.append(popular_pharmacy.free_txt(free_of_charge[text.norm(i["produto"])]))
            if i.get("amado"):
                a = i["amado"]
                parts.append(f'vocês amam {a["nome"]}' + (f' ({a["porque"]})' if a.get("porque") else "")
                              + (f', {money.br_price(a["preco"])} no {a["loja"]}' if a.get("preco") else ""))
            if i["compras"]:
                n = len(i["compras"])
                parts.append(("comprado 1 vez" if n == 1 else f"comprado {n} vezes") + f', a última em {dates.br_date(i["compras"][-1])}'
                              + (f', costuma comprar a cada {i["compra_a_cada_dias"]} dias' if i["compra_a_cada_dias"] else ""))
            rows.append("- " + "; ".join(parts))
        if len(items) > MAX_CHAT_ITEMS:
            rows.append(f"- e mais {len(items) - MAX_CHAT_ITEMS} itens")
    else:
        rows.append("\nA lista de compras está vazia.")
    in_list = {text.norm(i["produto"]) for i in items}
    hist = sorted((h for h in cfg.get("historico") or [] if isinstance(h, dict) and h.get("produto")
                   and text.norm(h["produto"]) not in in_list and h.get("compras")),
                  key=lambda h: (-len(h.get("compras") or []), str(h.get("saiu") or "")))
    if hist:
        rows.append("\nJá comprou e não está na lista: " + "; ".join(
            f'{h["produto"]} ({len(h["compras"])}x, a última em {dates.br_date(max(d for d in h["compras"] if dates.data_ok(d)))})'
            if any(dates.data_ok(d) for d in h["compras"]) else h["produto"] for h in hist[:MAX_CHAT_HIST])
            + (f"; e mais {len(hist) - MAX_CHAT_HIST}" if len(hist) > MAX_CHAT_HIST else "") + ".")
    offer_list, coupons = offers._live_offers(cfg, of)  # sem as vencidas e as que a tela esconde
    if offer_list:
        n = 40 if screen == "ofertas" else 15
        offer_list.sort(key=lambda o: (bool(o.get("site_novo")), -money._pct(o)))
        rows.append(f"\nOfertas das lojas acompanhadas ({len(offer_list)}; as de maior desconto):")
        for o in offer_list[:n]:
            src = money.number(o.get("preco_normal"))
            rows.append(f'- {o["produto"]}, no {o["_loja"]}: {money.br_price(money.number(o["preco_oferta"]))}'
                          + (f" (era {money.br_price(src)}, {money._pct(o)}% menos)" if money._pct(o) else "")
                          + (" com o clube da loja" if o.get("tipo") == "clube" else "") + site_age.new_site_txt(o))
    if coupons:
        rows.append(f"\nCupons válidos ({len(coupons)}):" if len(coupons) > MAX_CHAT_COUPONS else "\nCupons válidos:")
        for k in offers.coupons_that_fit(coupons, MAX_CHAT_COUPONS):
            rows.append(f'- {k["_loja"]}: {k["beneficio"]}' + (f' (código {k["codigo"]})' if k.get("codigo") else "")
                          + (f' ({k["condicao"]})' if k.get("condicao") else "")
                          + (f' até {dates.br_date(k["valido_ate"])}' if dates.data_ok(k.get("valido_ate")) else "")
                          + (", guardado pela pessoa" if k.get("_meu") else ""))
    # A Reposição (o que a casa compra de tempos em tempos), para a IA saber o que está na hora
    rep = sorted(restock.restock_items(cfg), key=lambda r: (restock.restock_next(r), text.norm(r["nome"])))
    if rep:
        occasion = sum(1 for r in rep if restock.restock_in_now(r, today))  # A conta do Para repor do Agora
        rows.append(f"\nReposição, o que a casa compra de tempos em tempos ({occasion} para repor):")
        for r in rep[:MAX_CHAT_RESTOCK]:
            rows.append(f'- {r["nome"]}: {restock._restock_every(r)}; ' + restock_tools._restock_status(r, today))
        if len(rep) > MAX_CHAT_RESTOCK:
            rows.append(f"- e mais {len(rep) - MAX_CHAT_RESTOCK}")
    return "\n".join(rows)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
AI_FAMILY = ("O EconomIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços), OdisseIA (filmes, séries, jogos e livros) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.")


def chat_instructions(context, messages, files=0, manual=""):
    conversation = "\n".join(("Pessoa: " if src == "eu" else "EconomIA: ") + t for src, t in messages)
    note = (f"Com a última mensagem, a pessoa mandou {'1 arquivo' if files == 1 else f'{files} arquivos'} (foto ou PDF), que vão "
            "junto: olhe o que está neles (uma nota fiscal, um encarte, uma lista, um produto) para responder e, se ajudar, sugerir ações.\n\n"
            if files else "")
    return (
        "Você é a IA do EconomIA, o módulo que compara os preços de mercados, farmácias e pet shops do bairro "
        "e cuida da lista de compras da casa. Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), com respostas curtas e diretas (poucas frases ou "
        "uma lista curta). Use os dados do EconomIA abaixo e não invente preços, lojas nem cupons: se não souber, diga. "
        "Também pode conversar sobre outros assuntos.\n"
        + AI_FAMILY + "\n"  # Os outros apps da casa, para dizer em qual está o que não é daqui
        # Pela busca na web, como está hoje, e não de memória
        "Para avaliar um produto (\"vale a pena?\", \"é bom?\"), use a busca na web agora: a nota e as avaliações de quem "
        "comprou, as reclamações mais comuns e o preço de hoje dele, como estão hoje (não use o que você lembra de antes). Comece com o veredito (Vale a pena, Depende ou Não vale) "
        "e depois diga o porquê em até 4 linhas; se não achar avaliações ou não conseguir usar a busca na web, diga.\n"
        "Para comparar opções (\"Compare e diga o que vale mais a pena\", com a lista numerada): use a busca na web agora. "
        "Comece pelo veredito (qual levar). Depois, uma linha por opção: se a marca é boa e confiável (avaliações, reclamações, "
        "recall, origem) e quanto custa o que se aproveita de verdade (o osso e a pele do frango, a água do congelado, o "
        "concentrado que rende mais, as lavagens por embalagem), em reais por quilo, litro ou uso aproveitado. Diga se o mais "
        "barato compensa ou se a diferença de qualidade justifica pagar mais. Até 8 linhas; se não souber o rendimento, estime e diga "
        "que é uma estimativa.\n"
        "Escreva texto simples, sem Markdown (sem asteriscos nem #); para listas, comece cada linha com \"• \".\n\n"
        "Você não muda nada sozinho. Quando ajudar, sugira ações, e a pessoa confirma com um toque:\n"
        "- por_na_lista (produto): pôr um produto na lista, com o tamanho quando fizer sentido, como \"Café 500 g\".\n"
        "- tirar_da_lista (produto): tirar da lista um item que está nela, com o nome igual ao da lista.\n"
        "- comprei (produto): registrar que comprou hoje um item da lista, com o nome igual ao da lista.\n"
        "- buscar (produto): procurar agora o preço de um item da lista, com o nome igual ao da lista.\n"
        "- abrir (tela): abrir uma tela do EconomIA: lista, roteiro, ofertas ou mais.\n"
        "Uma ação para cada coisa que a pessoa pediu, sem deixar nenhuma de fora: 12 produtos pedidos são 12 ações. "
        "Sem um pedido, sugira poucas, só as que ajudam de verdade; para uma pergunta, nenhuma.\n\n"
        "Responda só com um objeto JSON, sem texto fora dele:\n"
        '{"resposta": "o texto para a pessoa", "acoes": [{"tipo": "por_na_lista", "produto": "Café 500 g"}, {"tipo": "abrir", "tela": "ofertas"}]}\n'
        'Sem ações: "acoes": [].\n\n'
        + (f"{manual}\n\n" if manual else "")  # Os trechos do manual, só na pergunta de como usar o app
        + f"Dados do EconomIA:\n{context}\n\n{note}Conversa (responda à última mensagem da pessoa):\n{conversation}"
    )


def valid_actions(actions, cfg):
    """Só as ações que dá para fazer: item da lista com o nome dela (ou o único que bate), produto novo que não está na lista, tela que existe."""
    item_list = {}
    for i in cfg.get("lista") or []:
        if config.name_of_item(i):
            item_list.setdefault(text.norm(config.name_of_item(i)), config.name_of_item(i))
    out, sights = [], set()
    for a in actions if isinstance(actions, list) else []:
        if not isinstance(a, dict):
            continue
        kind = text.norm(a.get("tipo") or "").replace(" ", "_")
        if kind == "abrir":
            screen = SCREEN_NAMES.get(text.norm(a.get("tela") or a.get("produto") or ""))
            if not screen:
                continue
            action = {"tipo": "abrir", "tela": screen}
        elif kind in ITEM_ACTIONS:
            prod = " ".join(str(a.get("produto") or "").split())[:NAME]
            k = text.norm(prod)
            if len(k) < 2:
                continue
            if kind == "por_na_lista":
                if k in item_list:
                    continue
            else:
                if k not in item_list:
                    answer, found = same_item.find(prod, list(item_list))  # o que só pode ser fica de fora: a ação é feita num toque
                    if answer != same_item.SAME or len(found) != 1:
                        continue
                    k = list(item_list)[found[0]]
                prod = item_list[k]
            action = {"tipo": kind, "produto": prod}
        else:
            continue
        key = (action["tipo"], text.norm(action.get("produto") or action.get("tela")))
        if key not in sights:
            sights.add(key)
            out.append(action)
    return out


CHAT_FILE_KINDS = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


def chat_files(datum):
    """As fotos e os PDFs da última mensagem: [(bytes, tipo, nome)]; até 15 MB cada."""
    item_list = datum.get("anexos") if isinstance(datum.get("anexos"), list) else []
    out = []
    for a in item_list:
        m = re.match(r"^data:([\w/+.-]+);base64,(.+)$", str((a or {}).get("b64") or "") if isinstance(a, dict) else "", re.S)
        raw = b""
        if m and m.group(1) in CHAT_FILE_KINDS:
            try:
                raw = base64.b64decode(m.group(2), validate=False)
            except ValueError:
                raw = b""
        if not raw or len(raw) > 15 * 1024 * 1024:
            raise settings.FileError("Um dos arquivos não abriu. Use uma foto JPG ou PNG, ou um PDF de até 15 MB.")
        kind = m.group(1)
        name = " ".join(str(a.get("nome") or "").split())[:NAME] or ("arquivo.pdf" if kind == "application/pdf" else "foto.jpg")
        out.append((raw, kind, name))
    return out


def talk(datum):
    """Uma resposta da IA para a conversa: {resposta, acoes}. As mensagens vêm da página, e vão as últimas que cabem; com o clipe,
    as fotos ou o PDF vão junto com a última (só o nome fica na conversa)."""
    if not options.is_ai_enabled():
        raise settings.SearchError(options.AI_DISABLED)
    files = chat_files(datum)
    messages = []
    for m in (datum.get("mensagens") if isinstance(datum.get("mensagens"), list) else []):
        if isinstance(m, dict):
            t = "\n".join(" ".join(row.split()) for row in str(m.get("texto") or "").strip().splitlines()).strip()[:TEXT]
            names = [" ".join(str(x).split())[:NAME] for x in (m.get("anexos") if isinstance(m.get("anexos"), list) else []) if str(x).strip()]
            if names and m.get("de") != "ia":
                t = ("[mandou " + ", ".join(names) + "] " + t).strip()
            if t:
                messages.append(("ia" if m.get("de") == "ia" else "eu", t))
    if files and messages and messages[-1][0] == "eu" and not messages[-1][1].startswith("[mandou"):
        messages[-1] = ("eu", ("[mandou " + ", ".join(n for _, _, n in files) + "] " + messages[-1][1]).strip())
    elif files and (not messages or messages[-1][0] != "eu"):
        messages.append(("eu", "[mandou " + ", ".join(n for _, _, n in files) + "]"))
    if not messages or messages[-1][0] != "eu":
        raise settings.SearchError("Escreva a sua pergunta.")
    messages = chat_turns.last_that_fit(messages, lambda m: len(m[1]))
    cfg = config.load_config()
    screen = str(datum.get("tela") or "")
    speeches = [t for src, t in messages if src == "eu"]
    manual = schema.MANUAL.block(speeches, option_tools._tool_options({}, cfg, tastes.without_disliked(data_files.read_json(settings.OFFERS, {}) or {}))) if manual_do_app.how(speeches[-1]) else ""
    instr = chat_instructions(chat_context(screen if screen in CHAT_SCREENS else "lista", cfg), messages, len(files), manual)
    if files:
        r = requests.ai_with_files(usage.task_ai("conversa"), instr, [(b, t) for b, t, _ in files], usage_info="conversa-fotos")
    else:
        r = requests.call_ai_task(usage.task_ai("conversa"), instr, usage_info="avaliar" if datum.get("web") is True else "conversa")
    response = next((r[k] for k in ("resposta", "texto", "mensagem", "answer", "response") if isinstance(r.get(k), str) and r[k].strip()), "")
    actions = valid_actions(r.get("acoes") if "acoes" in r else r.get("actions"), cfg)
    if not response.strip() and not actions:
        raise settings.SearchError("A IA não respondeu. Tente de novo.")
    paths = schema.MANUAL.paths(response) if manual else []  # as telas que a resposta diz: o botão Abrir
    if len(actions) > MAX_CHAT_ACTIONS:  # As que não couberam não somem caladas
        response = response.rstrip() + f"\n(Mais {len(actions) - MAX_CHAT_ACTIONS} ficam para depois: peça de novo.)"
    return {"resposta": response.strip(), "acoes": actions[:MAX_CHAT_ACTIONS], **({"caminhos": paths} if paths else {})}
