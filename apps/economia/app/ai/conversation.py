"""A Conversa: o que ela vê e as respostas."""
import base64
from shared import manual as manual_do_app
import re
from datetime import datetime

from ai import requests_economia as requests, search_prompts, usage
from assistant import option_tools, restock_tools
from data import config, export, files as data_files
from helpers import dates, money, text_economia as text
from search import compare
from services import offers, options, popular_pharmacy, restock, tastes
import settings
from stores import site_age
from assistant import schema

# ---------- Conversa: o balão ao lado do microfone. A IA responde e sugere ações; quem faz é a pessoa, com um toque ----------
TELAS_CHAT = {"lista": "Agora", "roteiro": "Roteiro", "ofertas": "Ofertas", "mais": "Mais"}
NOMES_TELA = {"lista": "lista", "minha lista": "lista", "roteiro": "roteiro", "ofertas": "ofertas", "oferta": "ofertas", "mais": "mais"}
ACOES_ITEM = ("por_na_lista", "tirar_da_lista", "comprei", "buscar")
DIAS_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
MAX_TURNOS_CHAT, MAX_TEXTO_CHAT, MAX_ACOES_CHAT = 12, 2000, 6
MAX_ITENS_CHAT, MAX_HIST_CHAT, MAX_CUPONS_CHAT = 80, 15, 10


MAX_REPOR_CHAT = 40


def contexto_chat(tela, cfg=None, of=None):
    """O que a IA sabe do app: a data, a tela aberta, a casa, a lista com os preços, o que mais se compra, ofertas e cupons."""
    cfg = config.ler_config() if cfg is None else cfg
    of = tastes.sem_odiados((data_files.ler_json(settings.OFERTAS, {}) or {}) if of is None else of, cfg)
    itens, gerado = export.dados_lista(cfg, of)
    info, acompanha = export.redes_acompanhadas(cfg, of)
    hoje = dates.hoje_br()
    linhas = [f"Hoje é {DIAS_SEMANA[datetime.strptime(hoje, '%Y-%m-%d').weekday()]}, {dates.br_data(hoje)}.",
              f"Tela aberta no EconomIA: {TELAS_CHAT.get(tela, TELAS_CHAT['lista'])}."]
    if dates.data_ok(str(gerado or "")[:10]):
        velho = any(p.get("visto") for i in itens for p in i["precos"])
        linhas.append(f"Preços da última busca, de {dates.br_data(gerado[:10])}" + ("; os com «visto em» são de antes dela" if velho else "") + ".")
    casa, _, restr, interesses = search_prompts.descreve_casa(cfg)
    linhas.append("Casa: " + casa + (f"; restrições: {', '.join(restr)}" if restr else "")
                  + (f"; interesses: {', '.join(interesses)}" if interesses else "") + ".")
    clubes = [info[r]["nome"] for r in cfg.get("clubes") or [] if r in info]
    if clubes:
        linhas.append("Participa dos clubes de desconto: " + ", ".join(clubes) + ".")
    # As lojas acompanhadas, com a distância, e o total da lista em cada uma (o Roteiro e a melhor loja)
    lojas = sorted((r for r in info if acompanha(r)), key=lambda r: (info[r]["cat"] == "online", info[r]["dist"] if info[r]["dist"] is not None else 99, text.norm(info[r]["nome"])))
    if lojas:
        linhas.append("Lojas acompanhadas: " + "; ".join(
            f'{info[r]["nome"]} ({(info[r]["tipo"] or info[r]["cat"]).lower()}' + (f', {str(round(info[r]["dist"], 1)).replace(".", ",")} km' if isinstance(info[r]["dist"], (int, float)) else "") + ")"
            for r in lojas[:30]) + ".")
    ordem, n_lista, _ = offers.totais_por_loja(cfg, of, so_falta=True)
    if ordem:
        linhas.append(f"Total {'do que falta comprar' if n_lista < len(itens) else 'da lista'} em cada loja física (os itens com preço nela, de {n_lista}; com a quantidade; o clube só onde é sócia):")
        linhas += [f'- {info[r]["nome"]}: {t["itens"]} {"item" if t["itens"] == 1 else "itens"}, {money.br_preco(t["total"])}' + (f', {money.br_preco(t["economia"])} a menos que a média' if t["economia"] > 0.005 else "")
                   for r, t in ordem[:10]]
    crus = {text.norm(config.nome_item(i)): i for i in cfg.get("lista") or [] if config.nome_item(i)}
    prontas = {x["id"]: str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")} \
        if (cfg.get("opcoes") or {}).get("listas") is True else None
    if prontas:
        pad = config.lista_padrao(cfg)
        nomes_p = [f"{n} (padrão)" if len(prontas) > 1 and pad and lid == pad["id"] else n for lid, n in prontas.items()]
        linhas.append("Listas prontas: " + ", ".join(nomes_p) + ".")
    g = tastes.gostos_casa(cfg)  # O que a casa ama (o porquê) e o que odeia (nunca sugerir), do InventarIA
    if g["amados"]:
        linhas.append("Vocês amam: " + "; ".join(a["nome"] + (f' ({a["porque"]})' if a.get("porque") else "") for a in g["amados"][:30]) + ".")
    if g["odiados"]:
        linhas.append("Nunca sugira (odiados): " + "; ".join(("a marca " if o["tipo"] == "marca" else "") + o["nome"] for o in g["odiados"][:30]) + ".")
    gratis = popular_pharmacy.de_graca_da_casa(cfg)
    if itens:
        linhas.append(f"\nLista de compras ({len(itens)} itens):")
        for i in itens[:MAX_ITENS_CHAT]:
            partes = [(f'{i["quantidade"]} × ' if i["quantidade"] > 1 else "") + i["produto"]]
            if prontas:
                cru = crus.get(text.norm(i["produto"]))
                em = [prontas[x] for x in (cru.get("listas") or []) if x in prontas] if isinstance(cru, dict) else []
                partes.append("em " + " e ".join(em) if em else "sem lista")
            if i["mais_barato"]:
                outros = ", ".join(f'{p["loja"]} {money.br_preco(p["preco"])}{dates.visto_txt(p, " ")}' for p in [p for p in i["precos"] if p is not i["mais_barato"] and not p.get("site_novo")][:5])
                partes.append(f'mais barato no {i["mais_barato"]["loja"]} por {money.br_preco(i["mais_barato"]["preco"])}{dates.visto_txt(i["mais_barato"])}'
                              + (f" (também {outros})" if outros else ""))
            elif not site_age.sites_novos_txt(i):
                partes.append("sem preço na última busca")
            if site_age.sites_novos_txt(i):
                partes.append(site_age.sites_novos_txt(i))
            if gratis.get(text.norm(i["produto"])):
                partes.append(popular_pharmacy.de_graca_txt(gratis[text.norm(i["produto"])]))
            if i.get("amado"):
                a = i["amado"]
                partes.append(f'vocês amam {a["nome"]}' + (f' ({a["porque"]})' if a.get("porque") else "")
                              + (f', {money.br_preco(a["preco"])} no {a["loja"]}' if a.get("preco") else ""))
            if i["compras"]:
                n = len(i["compras"])
                partes.append(("comprado 1 vez" if n == 1 else f"comprado {n} vezes") + f', a última em {dates.br_data(i["compras"][-1])}'
                              + (f', costuma comprar a cada {i["compra_a_cada_dias"]} dias' if i["compra_a_cada_dias"] else ""))
            linhas.append("- " + "; ".join(partes))
        if len(itens) > MAX_ITENS_CHAT:
            linhas.append(f"- e mais {len(itens) - MAX_ITENS_CHAT} itens")
    else:
        linhas.append("\nA lista de compras está vazia.")
    na_lista = {text.norm(i["produto"]) for i in itens}
    hist = sorted((h for h in cfg.get("historico") or [] if isinstance(h, dict) and h.get("produto")
                   and text.norm(h["produto"]) not in na_lista and h.get("compras")),
                  key=lambda h: (-len(h.get("compras") or []), str(h.get("saiu") or "")))
    if hist:
        linhas.append("\nJá comprou e não está na lista: " + "; ".join(
            f'{h["produto"]} ({len(h["compras"])}x, a última em {dates.br_data(max(d for d in h["compras"] if dates.data_ok(d)))})'
            if any(dates.data_ok(d) for d in h["compras"]) else h["produto"] for h in hist[:MAX_HIST_CHAT])
            + (f"; e mais {len(hist) - MAX_HIST_CHAT}" if len(hist) > MAX_HIST_CHAT else "") + ".")
    ofertas, cupons = [], []
    for c in of.get("categorias") or []:
        if not isinstance(c, dict):
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and acompanha(o.get("rede")) and money.numero(o.get("preco_oferta")) and o.get("produto") \
                    and not compare.oferta_escondida(cfg, o):
                ofertas.append(o)
        for k in c.get("cupons") or []:
            if isinstance(k, dict) and acompanha(k.get("rede")) and k.get("status") == "confirmado" and k.get("beneficio") \
                    and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= hoje):
                cupons.append(k)
    for k in cfg.get("cupons_meus") or []:
        if isinstance(k, dict) and k.get("beneficio") and (not dates.data_ok(k.get("valido_ate")) or k["valido_ate"] >= hoje):
            cupons.append(dict(k, meu=True))
    if ofertas:
        n = 40 if tela == "ofertas" else 15
        ofertas.sort(key=lambda o: (bool(o.get("site_novo")), -money._pct(o)))
        linhas.append(f"\nOfertas das lojas acompanhadas ({len(ofertas)}; as de maior desconto):")
        for o in ofertas[:n]:
            loja = (info.get(o.get("rede")) or {}).get("nome") or o.get("rede")
            de = money.numero(o.get("preco_normal"))
            linhas.append(f'- {o["produto"]}, no {loja}: {money.br_preco(money.numero(o["preco_oferta"]))}'
                          + (f" (era {money.br_preco(de)}, {money._pct(o)}% menos)" if money._pct(o) else "")
                          + (" com o clube da loja" if o.get("tipo") == "clube" else "") + site_age.site_novo_txt(o))
    if cupons:
        linhas.append(f"\nCupons válidos ({len(cupons)}):" if len(cupons) > MAX_CUPONS_CHAT else "\nCupons válidos:")
        for k in cupons[:MAX_CUPONS_CHAT]:
            loja = (info.get(k.get("rede")) or {}).get("nome") or k.get("rede")
            linhas.append(f'- {loja}: {k["beneficio"]}' + (f' (código {k["codigo"]})' if k.get("codigo") else "")
                          + (f' ({k["condicao"]})' if k.get("condicao") else "")
                          + (f' até {dates.br_data(k["valido_ate"])}' if dates.data_ok(k.get("valido_ate")) else "")
                          + (", guardado pela pessoa" if k.get("meu") else ""))
    # A Reposição (o que a casa compra de tempos em tempos), para a IA saber o que está na hora
    rep = sorted(restock.itens_reposicao(cfg), key=lambda r: (restock.repor_proxima(r), text.norm(r["nome"])))
    if rep:
        vez = sum(1 for r in rep if restock.repor_no_agora(r, hoje))  # A conta do Para repor do Agora
        linhas.append(f"\nReposição, o que a casa compra de tempos em tempos ({vez} para repor):")
        for r in rep[:MAX_REPOR_CHAT]:
            linhas.append(f'- {r["nome"]}: {restock._repor_cada(r)}; ' + restock_tools._repor_situacao(r, hoje))
    return "\n".join(linhas)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
FAMILIA_IA = ("O EconomIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.")


def instrucoes_chat(contexto, mensagens, arquivos=0, manual=""):
    conversa = "\n".join(("Pessoa: " if de == "eu" else "EconomIA: ") + t for de, t in mensagens)
    nota = (f"Com a última mensagem, a pessoa mandou {'1 arquivo' if arquivos == 1 else f'{arquivos} arquivos'} (foto ou PDF), que vão "
            "junto: olhe o que está neles (uma nota fiscal, um encarte, uma lista, um produto) para responder e, se ajudar, sugerir ações.\n\n"
            if arquivos else "")
    return (
        "Você é a IA do EconomIA, o módulo que compara os preços de mercados, farmácias e pet shops do bairro "
        "e cuida da lista de compras da casa. Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), com respostas curtas e diretas (poucas frases ou "
        "uma lista curta). Use os dados do EconomIA abaixo e não invente preços, lojas nem cupons: se não souber, diga. "
        "Também pode conversar sobre outros assuntos.\n"
        + FAMILIA_IA + "\n"  # Os outros apps da casa, para dizer em qual está o que não é daqui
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
        f"No máximo {MAX_ACOES_CHAT - 2} ações, só as que a pessoa pediu ou que ajudam de verdade; para uma pergunta, nenhuma.\n\n"
        "Responda só com um objeto JSON, sem texto fora dele:\n"
        '{"resposta": "o texto para a pessoa", "acoes": [{"tipo": "por_na_lista", "produto": "Café 500 g"}, {"tipo": "abrir", "tela": "ofertas"}]}\n'
        'Sem ações: "acoes": [].\n\n'
        + (f"{manual}\n\n" if manual else "")  # Os trechos do manual, só na pergunta de como usar o app
        + f"Dados do EconomIA:\n{contexto}\n\n{nota}Conversa (responda à última mensagem da pessoa):\n{conversa}"
    )


def acoes_validas(acoes, cfg):
    """Só as ações que dá para fazer: item da lista com o nome dela (ou o único que bate), produto novo que não está na lista, tela que existe."""
    lista = {}
    for i in cfg.get("lista") or []:
        if config.nome_item(i):
            lista.setdefault(text.norm(config.nome_item(i)), config.nome_item(i))
    out, vistas = [], set()
    for a in acoes if isinstance(acoes, list) else []:
        if not isinstance(a, dict):
            continue
        tipo = text.norm(a.get("tipo") or "").replace(" ", "_")
        if tipo == "abrir":
            tela = NOMES_TELA.get(text.norm(a.get("tela") or a.get("produto") or ""))
            if not tela:
                continue
            acao = {"tipo": "abrir", "tela": tela}
        elif tipo in ACOES_ITEM:
            prod = " ".join(str(a.get("produto") or "").split())[:120]
            k = text.norm(prod)
            if len(k) < 2:
                continue
            if tipo == "por_na_lista":
                if k in lista:
                    continue
            else:
                if k not in lista:
                    parecidos = [n for kk, n in lista.items() if f" {k} " in f" {kk} " or f" {kk} " in f" {k} "]
                    if len(parecidos) != 1:
                        continue
                    k = text.norm(parecidos[0])
                prod = lista[k]
            acao = {"tipo": tipo, "produto": prod}
        else:
            continue
        chave = (acao["tipo"], text.norm(acao.get("produto") or acao.get("tela")))
        if chave not in vistas:
            vistas.add(chave)
            out.append(acao)
    return out[:MAX_ACOES_CHAT]


MAX_ARQ_CHAT = 6  # O clipe da Conversa (Tirar foto, Escolher fotos, Escolher arquivo); Até 6, fotos e PDFs juntos
TIPOS_ARQ_CHAT = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


def arquivos_chat(dado):
    """As fotos e os PDFs da última mensagem: [(bytes, tipo, nome)]; até 6, até 15 MB cada."""
    lista = dado.get("anexos") if isinstance(dado.get("anexos"), list) else []
    if len(lista) > MAX_ARQ_CHAT:
        raise settings.ErroBusca(f"No máximo {MAX_ARQ_CHAT} arquivos de cada vez.")
    out = []
    for a in lista:
        m = re.match(r"^data:([\w/+.-]+);base64,(.+)$", str((a or {}).get("b64") or "") if isinstance(a, dict) else "", re.S)
        bruto = b""
        if m and m.group(1) in TIPOS_ARQ_CHAT:
            try:
                bruto = base64.b64decode(m.group(2), validate=False)
            except ValueError:
                bruto = b""
        if not bruto or len(bruto) > 15 * 1024 * 1024:
            raise settings.ErroBusca("Um dos arquivos não abriu. Use uma foto JPG ou PNG, ou um PDF de até 15 MB.")
        tipo = m.group(1)
        nome = " ".join(str(a.get("nome") or "").split())[:80] or ("arquivo.pdf" if tipo == "application/pdf" else "foto.jpg")
        out.append((bruto, tipo, nome))
    return out


def conversar(dado):
    """Uma resposta da IA para a conversa: {resposta, acoes}. As mensagens vêm da página (as últimas 12); com o clipe,
    as fotos ou o PDF vão junto com a última (só o nome fica na conversa)."""
    if not options.ia_ligada():
        raise settings.ErroBusca(options.IA_DESLIGADA)
    arquivos = arquivos_chat(dado)
    mensagens = []
    for m in (dado.get("mensagens") if isinstance(dado.get("mensagens"), list) else [])[-MAX_TURNOS_CHAT:]:
        if isinstance(m, dict):
            t = "\n".join(" ".join(linha.split()) for linha in str(m.get("texto") or "").strip().splitlines()).strip()[:MAX_TEXTO_CHAT]
            nomes = [" ".join(str(x).split())[:80] for x in (m.get("anexos") if isinstance(m.get("anexos"), list) else []) if str(x).strip()][:MAX_ARQ_CHAT]
            if nomes and m.get("de") != "ia":
                t = ("[mandou " + ", ".join(nomes) + "] " + t).strip()
            if t:
                mensagens.append(("ia" if m.get("de") == "ia" else "eu", t))
    if arquivos and mensagens and mensagens[-1][0] == "eu" and not mensagens[-1][1].startswith("[mandou"):
        mensagens[-1] = ("eu", ("[mandou " + ", ".join(n for _, _, n in arquivos) + "] " + mensagens[-1][1]).strip())
    elif arquivos and (not mensagens or mensagens[-1][0] != "eu"):
        mensagens.append(("eu", "[mandou " + ", ".join(n for _, _, n in arquivos) + "]"))
    if not mensagens or mensagens[-1][0] != "eu":
        raise settings.ErroBusca("Escreva a sua pergunta.")
    cfg = config.ler_config()
    tela = str(dado.get("tela") or "")
    falas = [t for de, t in mensagens if de == "eu"]
    manual = schema.MANUAL.bloco(falas, option_tools._ferr_opcoes({}, cfg, tastes.sem_odiados(data_files.ler_json(settings.OFERTAS, {}) or {}))) if manual_do_app.como(falas[-1]) else ""
    instr = instrucoes_chat(contexto_chat(tela if tela in TELAS_CHAT else "lista", cfg), mensagens, len(arquivos), manual)
    if arquivos:
        r = requests.ia_com_arquivos(usage.tarefa_ia("conversa"), instr, [(b, t) for b, t, _ in arquivos], uso="conversa-fotos")
    else:
        r = requests.chamar_ai_task(usage.tarefa_ia("conversa"), instr, uso="avaliar" if dado.get("web") is True else "conversa")
    resposta = next((r[k] for k in ("resposta", "texto", "mensagem", "answer", "response") if isinstance(r.get(k), str) and r[k].strip()), "")
    acoes = acoes_validas(r.get("acoes") if "acoes" in r else r.get("actions"), cfg)
    if not resposta.strip() and not acoes:
        raise settings.ErroBusca("A IA não respondeu. Tente de novo.")
    caminhos = schema.MANUAL.caminhos(resposta) if manual else []  # as telas que a resposta diz: o botão Abrir
    return {"resposta": resposta.strip()[:6000], "acoes": acoes, **({"caminhos": caminhos} if caminhos else {})}
