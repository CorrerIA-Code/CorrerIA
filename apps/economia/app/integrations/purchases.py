"""As compras que os outros apps da casa pedem."""
import copy
import hmac
import json
import os
import time
from datetime import datetime, timedelta
from functools import lru_cache

from services import limpeza
from assistant import common, list_tools, restock_tools
from data import config, files as data_files, journal, versions
from helpers import dates, text
from integrations import google_routes, inventory
from matching import vocabulary
from services import list_sync, receipt, restock, shopping_list
import settings
import state
from assistant import schema
from shared import ligacao

# ---------- Compras no EconomIA: o InventarIA mostra, na ficha de um consumível, as compras dele daqui ----------
# Só com Mais › Configurações › Opções › Reposição ligada para quem pede: o arquivo share/economia/integracao.json leva o
# endereço e uma chave própria (nenhum dado da casa), e a rota /api/integracao/compras responde pelo nome do consumível: se
# está na lista, as datas de compra e a Reposição dele. 1.151.0: também o CronologIA, para o remédio que está acabando ir para a
# lista. Quem pede vem no X-App, e cada um só vale com a chave dele ligada; o `compras_de` do arquivo diz quem pode.
# 1.154.0: e o MemorIA, para os ingredientes de uma folha irem para a lista. Cada um: a chave do `repor` e onde ela fica nas Opções.
COMPRAS_APPS = {"InventarIA": ("inventario", "Reposição › Consumíveis do InventarIA"), "CronologIA": ("cronologia", "Reposição › Remédios do CronologIA"),
                "MemorIA": ("memoria", "Lista de compras › Receitas do MemorIA")}
INTEGRACAO_VISTO = {"de": None, "sair": False}  # quem o último integracao.json gravado deixa pedir


def compras_ligadas(cfg):
    """Os apps que podem pedir as compras daqui, pelas chaves de Mais › Configurações › Opções."""
    return [app for app, (chave, _) in COMPRAS_APPS.items() if restock.repor_ligado(cfg, chave)]


def compras_quem(headers):
    """Quem pede, pelo X-App; sem ele, o InventarIA (como antes da 1.151.0). None: um app que não pede compras."""
    quem = text.norm(headers.get("X-App") or "InventarIA").replace(" ", "")
    return next((app for app, (chave, _) in COMPRAS_APPS.items() if quem in (text.norm(app), chave)), None)


def integracao_chave():
    return ligacao.chave_de(settings.INTEGRACAO_CHAVE)


def integracao_conferir(cfg):
    """Depois de gravar a configuração: o integracao.json de novo só se mudou quem pode pedir. Ligada pela tela, a Reposição só gravava o arquivo
    quando o app reiniciava."""
    if (compras_ligadas(cfg), google_routes.sair_ligado(cfg)) != (INTEGRACAO_VISTO["de"], INTEGRACAO_VISTO["sair"]):
        publicar_integracao(cfg)


def publicar_integracao(cfg=None):
    """Grava (com algum app ligado em Opções › Reposição) ou apaga share/economia/integracao.json."""
    try:
        cfg = config.ler_config() if cfg is None else cfg
        if config.NAO_ABRIU:
            return
        de, sair = compras_ligadas(cfg), google_routes.sair_ligado(cfg)
        if not de and not sair:
            if os.path.exists(settings.INTEGRACAO_ARQ):
                os.remove(settings.INTEGRACAO_ARQ)
            INTEGRACAO_VISTO.update(de=de, sair=sair)
            return
        url, ip_url = ligacao.endereco("OFERTAS_URL_INTERNA", settings.PORT)
        corpo = {"app": "economia", "nome": "EconomIA", "versao": settings.VERSAO, "gravado_em": dates.agora(),
                 "url": url, "ip_url": ip_url, "chave": integracao_chave(), "compras": "/api/integracao/compras", "compras_de": de,
                 **({"nota": True} if "InventarIA" in de else {}),  # O InventarIA pode mandar a nota fiscal (nota_ver)
                 **({"limpeza": "/api/integracao/limpeza"} if "CronologIA" in de else {}),  # O dia da diarista (limpeza_falta)
                 **({"sair": "/api/integracao/sair"} if sair else {})}
        os.makedirs(settings.SHARE, exist_ok=True)
        tmp = settings.INTEGRACAO_ARQ + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(corpo, f, ensure_ascii=False, indent=1)
        os.chmod(tmp, 0o600)
        os.replace(tmp, settings.INTEGRACAO_ARQ)
        INTEGRACAO_VISTO.update(de=de, sair=sair)
    except OSError as e:
        settings.log(f"integração: não consegui gravar {settings.INTEGRACAO_ARQ} ({e})")


def integracao_autorizada(headers):
    h = headers.get("Authorization") or ""
    return h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), integracao_chave().encode())


def limpeza_falta(cfg):
    """Os nomes dos produtos de limpeza que faltam: os do InventarIA que acabam em até 7 dias, os da Reposição na hora
    de repor e os da lista de compras (limpeza.py)."""
    hoje = dates.hoje_br()
    ate = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=7)).strftime("%Y-%m-%d")
    daqui = inventory.consumiveis_inventario()["itens"] if restock.repor_ligado(cfg, "inventario") else []
    vencidos = [r["nome"] for r in restock.itens_reposicao(cfg) if restock.repor_proxima(r) <= hoje]
    falta = restock.nomes_para_comprar(cfg)
    return limpeza.faltam(daqui, vencidos, [n for n in map(config.nome_item, cfg.get("lista") or []) if text.norm(n) in falta], ate, nome_parecido)


@lru_cache(maxsize=4096)  # O na_lista compara cada consumível com a lista inteira
def _chave_parecida(nome):
    """As palavras que contam de um nome (sem tamanho, sem "de" e "para", sem o plural): "Creme de Mãos" e "Creme de mão 50 g"
    dão as mesmas."""
    return tuple(w[:-1] if len(w) > 3 and w.endswith("s") else w for w in vocabulary.palavras_busca(nome))


def nome_parecido(nome, nomes):
    """Qual dos `nomes` é o item de `nome` (o do app que pede): o igual (o mesmo `norm`) ou, sem ele, o
    parecido: o mesmo tipo (a primeira palavra) e as palavras de um dentro das do outro ("Creme de Mãos" acha "Creme de mãos
    50 g" e "Creme de mãos Nivea"; não acha "Creme de leite"). Entre vários, o de nome mais perto; None se nenhum."""
    k = text.norm(nome)
    for n in nomes:
        if text.norm(n) == k:
            return n
    a = _chave_parecida(nome)
    if not a:
        return None
    melhor = None
    for n in nomes:
        b = _chave_parecida(n)
        if not b or b[0] != a[0] or not (set(a) <= set(b) or set(b) <= set(a)):
            continue
        # primeiro o que tem todas as palavras do nome (o item daqui é mais completo); depois, o de menos palavras de diferença
        nota = (0 if set(a) <= set(b) else 1, abs(len(set(b)) - len(set(a))))
        if melhor is None or nota < melhor[0]:
            melhor = (nota, n)
    return melhor[1] if melhor else None


def consumivel_de(nome, cons):
    """O consumível do InventarIA que é o item `nome`: o de nome igual; o que já teve esse nome ou foi juntado com quem tinha
    (tambem); ou o parecido. None sem nenhum. A mesma escolha da página (consDe)."""
    cons, k = [c for c in cons or [] if isinstance(c, dict) and c.get("nome")], text.norm(nome)
    achado = next((c for c in cons if text.norm(c["nome"]) == k), None) or next((c for c in cons if k in [text.norm(n) for n in c.get("tambem") or []]), None)
    if achado:
        return achado
    n = nome_parecido(nome, [c["nome"] for c in cons])
    return next(c for c in cons if c["nome"] == n) if n else None


def _inv_nomes(cfg):
    """{o nome sem acento: os outros nomes dele} dos consumíveis do InventarIA, da última leitura."""
    return {text.norm(c["nome"]): c.get("tambem") or [] for c in (inventory._inv_lido() or {}).get("itens") or []} if restock.repor_ligado(cfg, "inventario") else {}


def _inv_dono(nome, de_la):
    """O consumível, em _inv_nomes, que tem este nome ou já teve; None sem ele."""
    k = text.norm(nome)
    return k if k in de_la else next((d for d, outros in de_la.items() if k in map(text.norm, outros)), None)


def _compras_do_nome(nome, de_la, app=""):
    """Quem acha, entre os nomes daqui, o que é este (o igual ou o parecido). Também pelos outros nomes do consumível no
    InventarIA; e o nome igual ao de outro consumível de lá é esse outro, não um parecido: o Shampoo Aurora na lista não é o Shampoo
    Aurora Kids, que o InventarIA dava como na lista e o Tirar daqui tirava. `de_la`: os _inv_nomes; o achador recebe {nome: norm}.
    App, quem pergunta. O InventarIA diz o nome certo de um consumível dele; na compra daqui (""), vale o que o produto é, o
    parecido também (o consumivel_de); e o CronologIA pergunta por um remédio, que pode ser um consumível: a Dipirona é a Dipirona 500 mg. O MemorIA também, por um ingrediente: o leite é o Leite integral 1 L.
    O que só se parece com o consumível não leva os parecidos dele: o Sabonete Dove comprado (consumível: Sabonete) recomeçava
    a Reposição do Sabonete líquido."""
    k, de_la = text.norm(nome), {} if app in ("CronologIA", "MemorIA") else de_la
    certo = _inv_dono(nome, de_la)
    dono = certo or (nome_parecido(nome, de_la) if not app else None)
    seus = [nome] + ([dono] if dono and dono != k else []) + de_la.get(dono, [])
    iguais = {text.norm(n) for n in seus}

    def do_nome(nomes):
        igual = next((n for n, x in nomes.items() if x == k), None) or next((n for n, x in nomes.items() if x in iguais), None)
        if igual:
            return igual
        nomes = [n for n, x in nomes.items() if x not in de_la]
        return next((p for p in (nome_parecido(n, nomes) for n in (seus if certo else [nome])) if p), None)
    return do_nome


def _com_norm(nomes):
    return {n: text.norm(n) for n in nomes}


def _repor_do_nome(cfg, reps, produto):
    """O item da Reposição do que foi comprado: o de nome igual ou o parecido, nunca o de outro consumível do InventarIA (a
    compra do Shampoo Aurora Kids recomeçava a do Shampoo Aurora). A mesma escolha da página (repDoNome)."""
    n = _compras_do_nome(produto, _inv_nomes(cfg))(_com_norm(x["nome"] for x in reps))
    return next((x for x in reps if x["nome"] == n), None) if n else None


def _compras_achar(nome, cfg, app=""):
    """O item da lista, o do histórico e o da Reposição que são deste nome."""
    do_nome = _compras_do_nome(nome, _inv_nomes(cfg), app)
    lista = [i for i in cfg.get("lista") or [] if config.nome_item(i)]
    n = do_nome(_com_norm(config.nome_item(i) for i in lista))
    na = next((i for i in lista if config.nome_item(i) == n), None) if n else None
    hist = [x for x in cfg.get("historico") or [] if isinstance(x, dict) and x.get("produto")]
    n = do_nome(_com_norm(x["produto"] for x in hist))
    h = next((x for x in hist if x["produto"] == n), None) if n else None
    reps = restock.itens_reposicao(cfg)
    n = do_nome(_com_norm(x["nome"] for x in reps))
    r = next((x for x in reps if x["nome"] == n), None) if n else None
    return na, h, r


def compras_de(nome, cfg=None, app="InventarIA"):
    """O que o EconomIA sabe de um consumível do InventarIA ou de um remédio do CronologIA, pelo nome (o igual ou, 1.48.0, o
    parecido; `item` diz qual achou): se está na lista, as datas de compra (da lista ou do histórico; as 5 últimas, a mais nova
    primeiro) e a Reposição dele. Com as listas prontas ligadas e mais de uma, `listas` leva os nomes, para o Pôr na lista perguntar.
    O que já foi comprado nesta rodada das listas dele não está mais na lista: antes, o InventarIA dizia «na lista» e tirava
    o consumível acabado do número do Agora."""
    cfg = config.ler_config() if cfg is None else cfg
    na, h, r = _compras_achar(nome, cfg, app)
    de = na if isinstance(na, dict) else (h if na is None else None)
    datas = sorted((c for c in ((de or {}).get("compras") or []) if dates.data_ok(c)), reverse=True)
    rep = None
    if r:
        prox = restock.repor_proxima(r)
        rep = {"nome": r["nome"], "cada": r["cada"], "unidade": r["unidade"], "texto": restock._repor_cada(r), "proxima": prox, "na_hora": prox <= dates.hoje_br()}
    prontas = [str(x["nome"]) for x in cfg.get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")] if (cfg.get("opcoes") or {}).get("listas") is True else []
    pad = config.lista_padrao(cfg) if prontas else None
    return {"versao": settings.VERSAO, "nome": nome, "item": config.nome_item(na) if na is not None else (h["produto"] if h else ""),
            "na_lista": na is not None and text.norm(config.nome_item(na)) in restock.nomes_para_comprar(cfg), "vezes": len(datas), "ultima": datas[0] if datas else "",
            "compras": datas[:5], "reposicao": rep, "listas": prontas if len(prontas) > 1 else [],
            "lista_padrao": str(pad["nome"]) if pad else ""}


def compras_na_lista(nomes):
    """Dos nomes pedidos, os que estão na lista para comprar (o na_lista do compras_de), de uma vez: o InventarIA pinta o
    carrinho de cada consumível, e antes só sabia dos que estavam acabando."""
    cfg = config.ler_config()
    pedidos = [n for n in dict.fromkeys(" ".join(str(x).split())[:120] for x in (nomes if isinstance(nomes, list) else [])[:500]) if len(text.norm(n)) >= 2]
    lista, vai, de_la = _com_norm(config.nome_item(i) for i in cfg.get("lista") or [] if config.nome_item(i)), restock.nomes_para_comprar(cfg), _inv_nomes(cfg)
    return {"versao": settings.VERSAO, "na_lista": [n for n in pedidos if text.norm(_compras_do_nome(n, de_la, "InventarIA")(lista) or "") in vai]}


def _dias_em_cada(dias):
    """A duração do consumível (em dias, até 3650) no A cada da Reposição: 180 → 6 meses, 14 → 2 semanas, 45 → 45 dias, 730 → 24 meses."""
    try:
        d = int(dias)
    except (TypeError, ValueError):
        return None
    if isinstance(dias, bool) or d < 1:
        return None
    if d > 3650:
        return None
    for tam, un in ((30, "meses"), (7, "semanas"), (1, "dias")):
        if d % tam == 0 and d // tam <= 365:
            return d // tam, un
    return round(d / 30), "meses"  # mais de um ano, numa conta quebrada (730 dias): os meses mais próximos


_TIRADOS = {}  # {nome sem acento: (quando, o item como era, a posição dele)}: o que o Tirar da lista de outro app levou
TIRADO_VALE = 900


def _volta_pra_lista(nome, cfg):
    """O Desfazer do Tirar da lista de outro app: o item volta como era (a quantidade, o setor, as listas prontas), no lugar
    dele. None sem ele guardado, depois de TIRADO_VALE segundos ou se já entrou de novo."""
    quando, item, pos = _TIRADOS.pop(text.norm(nome), (0, None, 0))
    k, lista = text.norm(config.nome_item(item or "")), cfg.setdefault("lista", [])
    if not item or time.monotonic() - quando > TIRADO_VALE or any(text.norm(config.nome_item(i)) == k for i in lista):
        return None
    lista.insert(min(pos, len(lista)), item)
    shopping_list.do_historico(cfg, item)
    return f"{config.nome_item(item)} voltou para a lista.", {"tipo": "novo", "produto": config.nome_item(item), "item": item}


def compras_varios(acao, nomes, app):
    """Os ingredientes de uma folha do MemorIA, de uma vez. saber_varios só lê: de cada nome, o item daqui
    que é ele (o igual ou o parecido), se está na lista para comprar e a última compra. lista_varios põe com o nome que veio: a pessoa
    escolheu na tela, e o parecido é outro produto (o Alho não é o Alho poró); `postos` são os que entraram agora, e
    `novos`, os que o Desfazer pode tirar.
    tirar_varios tira só o item de nome igual, e o que já esteve na lista volta a ser histórico."""
    vistos, pedidos = set(), []
    for x in (nomes if isinstance(nomes, list) else [])[:100]:
        n = " ".join(str(x).split())[:120]
        if len(text.norm(n)) >= 2 and text.norm(n) not in vistos:
            vistos.add(text.norm(n))
            pedidos.append(n)
    if not pedidos:
        raise schema.ErroFerramenta("Mande nomes, de 1 a 100.")
    if acao == "saber_varios":
        cfg, itens = config.ler_config(), []
        for n in pedidos:
            c = compras_de(n, cfg, app)
            itens.append({"nome": n, "item": c["item"], "na_lista": c["na_lista"], "ultima": c["ultima"]})
        return {"versao": settings.VERSAO, "itens": itens}
    por, feitos, novos, mudancas = acao == "lista_varios", [], [], []
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    with state._cfg_trava:
        cfg = config.ler_config()
        for n in pedidos:
            na = next((config.nome_item(i) for i in cfg.get("lista") or [] if text.norm(config.nome_item(i)) == text.norm(n)), None)
            if not por and na is None:
                continue
            _, mudanca = (list_tools._ferr_por if por else list_tools._ferr_tirar)({"produto": na or n}, cfg, of)
            if mudanca:
                mudancas.append(mudanca)
                feitos.append(n)
                if mudanca["tipo"] == "novo":  # o que já existia e só voltou a faltar não sai no Desfazer
                    novos.append(n)
        if mudancas:
            try:
                versions.guardar_versao("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            rev = config.gravar_config(cfg, por=app)["rev"]
            journal._no_diario(mudancas, rev)
            settings.log(f"{app}: {acao} {len(feitos)}")
    if mudancas and list_sync.sync_ligado(cfg):
        list_sync._sincronizar_logo()
    pad = config.lista_padrao(cfg) if (cfg.get("opcoes") or {}).get("listas") is True and len(cfg.get("listas") or []) > 1 else None
    return {"versao": settings.VERSAO, **({"postos": feitos, "novos": novos} if por else {"tirados": feitos}), "lista": str(pad["nome"]) if pad else ""}


def compras_fazer(dado, app="InventarIA"):
    """O Pôr na lista, o Tirar da lista, o Repor e o Tirar da Reposição da ficha do consumível e do remédio: as mesmas regras
    das ferramentas (`_ferr_por`, `_ferr_tirar`, `_ferr_repor`, `_ferr_tirar_rep`), com a revisão nova e o diário, para a
    página aberta juntar ao gravar. app: quem pediu (COMPRAS_APPS), no aviso da página, no registro e na origem da Reposição."""
    acao = str(dado.get("acao") or "")
    if acao == "na_lista":  # só lê
        return compras_na_lista(dado.get("nomes"))
    if acao in ("saber_varios", "lista_varios", "tirar_varios"):
        return compras_varios(acao, dado.get("nomes"), app)
    if acao in receipt.NOTA_ACOES and app == "InventarIA":
        return receipt.NOTA_ACOES[acao](dado, app)
    nome = common._texto_arg(dado, "nome")
    if acao not in ("lista", "repor", "tirar_lista", "tirar_repor"):
        raise schema.ErroFerramenta("acao vale lista, repor, tirar_lista ou tirar_repor.")
    cada = _dias_em_cada(dado.get("dias")) if acao == "repor" else None
    if acao == "repor" and not cada:
        raise schema.ErroFerramenta("Para repor, mande dias (a duração do consumível), de 1 a 3650.")
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    with state._cfg_trava:
        cfg = config.ler_config()
        # O item parecido que já existe é o mesmo (não entra outro com o nome do app que pede)
        na, h, r = _compras_achar(nome, cfg, app)
        alvo = config.nome_item(na) if na is not None else (h["produto"] if h else nome)
        if acao == "lista":
            a = {"produto": alvo}
            if dado.get("lista"):
                a["lista"] = " ".join(str(dado.get("lista")).split())[:60]
            texto, mudanca = (_volta_pra_lista(nome, cfg) if dado.get("desfazer") is True else None) or list_tools._ferr_por(a, cfg, of)
        elif acao == "tirar_lista":
            if na is None:
                texto, mudanca = f"{nome} não está na lista.", None
            else:
                tirado = (time.monotonic(), copy.deepcopy(na) if isinstance(na, dict) else {"produto": config.nome_item(na), "compras": []}, cfg["lista"].index(na))
                texto, mudanca = list_tools._ferr_tirar({"produto": config.nome_item(na)}, cfg, of)
                _TIRADOS[text.norm(nome)] = tirado
        elif acao == "tirar_repor":
            if r is None:
                texto, mudanca = f"{nome} não está na Reposição.", None
            else:
                texto, mudanca = restock_tools._ferr_tirar_rep({"item": r["nome"]}, cfg, of)
        else:
            alvo = r["nome"] if r else alvo
            texto, mudanca = restock_tools._ferr_repor({"item": alvo, "a_cada": cada[0], "unidade": cada[1]}, cfg, of)
        if mudanca:
            if acao == "repor":  # a origem fica marcada, como ao escolher de outro app
                for x in cfg.get("reposicao") or []:
                    if isinstance(x, dict) and text.norm(x.get("nome")) == text.norm(alvo):
                        x["origem"] = COMPRAS_APPS[app][0]
                        mudanca["item"] = dict(x)  # Também no diário (a página aberta que gravava depois perdia a origem)
            try:
                versions.guardar_versao("auto")
            except OSError as e:
                settings.log(f"versão anterior: {e}")
            rev = config.gravar_config(cfg, por=app)["rev"]
            journal._no_diario([mudanca], rev)
            settings.log(f"{app}: {acao} {mudanca['produto']}")
    if mudanca and acao not in ("repor", "tirar_repor") and list_sync.sync_ligado(cfg):
        list_sync._sincronizar_logo()
    return dict(compras_de(nome, app=app), texto=texto)
