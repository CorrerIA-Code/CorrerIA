"""Ferramentas: a Reposição e o Agora."""
import json
import secrets
from datetime import datetime

from assistant import common
from data import config, export
from helpers import dates, money, text
from services import popular_pharmacy, restock
from assistant import schema

AGORA_MAX = 40  # As linhas do agora (eram 8, e um quadro do CorrerIA dizia que não havia nada do que ficou de fora)


def _ferr_agora(a, cfg, of):
    """O que vale agora, em linhas curtas, para o Agora do CorrerIA: {linhas: [{texto, detalhe?, tom?}], total}. O que está para repor e ainda não
    está na lista (o Para repor do Agora, repor_no_agora) e, cada item da lista, na ordem dela: quantas unidades e o mais barato da última busca
    (`_agora_detalhe`); o total conta todos, e o CorrerIA diz «e mais N» dos que não couberam. Precisam_de_atencao, o número do Agora da tela (o
    pedemAcao): os do Para repor e do Acabando no InventarIA que não estão em nenhuma lista para comprar (`nomes_para_comprar`); sem nenhum, não
    vem."""
    hoje = dates.hoje_br()
    na_lista = {text.norm(config.nome_item(i)) for i in cfg.get("lista") or [] if config.nome_item(i)}
    vai, pedem = restock.nomes_para_comprar(cfg), 0
    # «já está na lista» é na lista em que a IA põe (com as listas prontas, a padrão), como o Agora da tela faz com a lista aberta; e os consumíveis
    # do InventarIA que acabaram ou acabam em até 7 dias (o cartão Acabando no InventarIA)
    na_alvo = restock._nomes_na_lista(cfg, config.lista_padrao(cfg) if restock.listas_ligadas(cfg) else None)
    itens, vez = [], set()
    cons = restock._consumiveis_guardados() if restock.repor_ligado(cfg, "inventario") else []  # Antes do Para repor, que conta da compra de lá
    # O Para repor da tela (repor_no_agora): o vencido, o do dia e o que vence em até 7 dias, o mais atrasado primeiro
    for r in sorted(restock.itens_reposicao(cfg), key=lambda r: (restock.repor_proxima(r), text.norm(r["nome"]))):
        prox = restock.repor_proxima(r)
        k = text.norm(r["nome"])
        if restock.repor_no_agora(r, hoje):
            vez |= restock._nomes_das_vezes([r])
            pedem += k not in vai
            if k not in na_alvo:
                itens.append({"texto": r["nome"], "detalhe": restock._repor_quando_txt(prox, hoje) + (" · já em outra lista" if k in vai else ""),
                              **({"tom": "hoje"} if prox <= hoje else {}), "tipo": "repor"})
    for c in restock.consumiveis_acabando(cfg, cons):
        k = text.norm(c["nome"])
        if k not in vez:
            vez.add(k)
            pedem += k not in vai
            if k not in na_alvo:
                itens.append({"texto": c["nome"], "detalhe": restock._acaba_txt(c["dura_ate"], hoje) + " no InventarIA" + (" · já em outra lista" if k in vai else ""),
                              **({"tom": "hoje"} if c["dura_ate"] <= hoje else {}), "tipo": "inventario"})
    vistos = set()
    for i in (export.dados_lista(cfg, of)[0] if na_lista else []):
        if text.norm(i["produto"]) in vistos:
            continue
        vistos.add(text.norm(i["produto"]))
        itens.append({"texto": i["produto"], **({"detalhe": d} if (d := _agora_detalhe(i)) else {}), "tipo": "compras"})
    return json.dumps({"linhas": itens[:AGORA_MAX], "total": len(itens), **({"precisam_de_atencao": pedem} if pedem else {})}, ensure_ascii=False)


def _agora_detalhe(i):
    """A linha de baixo de um item da lista no agora: «2 unidades · R$ 4,99 · Mercado» (só o que há)."""
    partes = [f'{i["quantidade"]} unidades'] if i.get("quantidade", 1) > 1 else []
    if i.get("mais_barato"):
        partes.append(f'{money.br_preco(i["mais_barato"]["preco"])} · {i["mais_barato"]["loja"]}{dates.visto_txt(i["mais_barato"], " · ")}')
    return " · ".join(partes)


def _repor_situacao(r, hoje, na=()):
    """«na hora de repor, desde 30/10/2026», «volta em 08/11/2026, já no Para repor» ou «volta em 19/11/2026», e se já está na
    lista. O quadro Compras da semana do CorrerIA lê o começo daqui (quadro.py: REPOR_RE)."""
    prox = restock.repor_proxima(r)
    t = "na hora de repor" + (f", desde {dates.br_data(prox)}" if prox < hoje else "") if prox <= hoje else \
        f"volta em {dates.br_data(prox)}" + (", já no Para repor" if restock.repor_no_agora(r, hoje) else "")
    return t + ("; já está na lista" if text.norm(r["nome"]) in na else "")


def _ferr_reposicao(a, cfg, of):
    """A Reposição para a IA. O para repor é o do Agora e do por_acabando (repor_no_agora: o vencido, o do dia e o que vence em até 7 dias, fora da
    lista), e no fim vem o cartão Acabando no InventarIA: antes a pessoa ouvia «1 na hora de repor», e o Pôr todos punha seis."""
    hoje = dates.hoje_br()
    cons = restock._consumiveis_guardados() if restock.repor_ligado(cfg, "inventario") else []
    itens = sorted(restock.itens_reposicao(cfg), key=lambda r: (restock.repor_proxima(r), text.norm(r["nome"])))
    na = restock._nomes_na_lista(cfg, config.lista_padrao(cfg) if restock.listas_ligadas(cfg) else None)
    vez = [r for r in itens if restock.repor_no_agora(r, hoje)]
    falta = sum(1 for r in vez if text.norm(r["nome"]) not in na)
    linhas = [f"Reposição ({len(itens)} {'item' if len(itens) == 1 else 'itens'}; {falta} para repor)."] if itens else ["A Reposição está vazia."]
    gratis = popular_pharmacy.de_graca_da_casa(cfg)
    for r in itens:
        de = {"cronologia": " (remédio do CronologIA)", "inventario": " (consumível do InventarIA)"}.get(r.get("origem"), "")
        g = popular_pharmacy.de_graca_txt(gratis.get(text.norm(r["nome"])))
        linhas.append(f'- {r["nome"]}{de}: {restock._repor_cada(r)}; ' + _repor_situacao(r, hoje, na) + (f"; {g}" if g else ""))
    fora = na | restock._nomes_das_vezes(vez)
    inv = [c for c in restock.consumiveis_acabando(cfg, cons) if text.norm(c["nome"]) not in fora]
    if inv:
        linhas.append(f"Acabando no InventarIA ({len(inv)}): " + ", ".join(f'{c["nome"]} ({restock._acaba_txt(c["dura_ate"], hoje)})' for c in inv) + ".")
    return "\n".join(linhas)


def _ferr_repor(a, cfg, of):
    nome = common._texto_arg(a, "item")
    try:
        n = int(a.get("a_cada"))
    except (TypeError, ValueError):
        n = 0
    un = restock.REPOR_ARG.get(text.norm(str(a.get("unidade") or "dias")).replace(" ", ""))
    if not 1 <= n <= 365 or isinstance(a.get("a_cada"), bool) or not un:
        raise schema.ErroFerramenta("a_cada vale de 1 a 365, e unidade, dias, semanas ou meses.")
    itens = restock.itens_reposicao(cfg)
    r = next((x for x in itens if text.norm(x["nome"]) == text.norm(nome)), None)
    if r:
        if (r["cada"], r["unidade"]) == (n, un):
            return f'{r["nome"]} já está na Reposição, {restock._repor_cada(r)}.', None
        r["cada"], r["unidade"] = n, un
        return f'{r["nome"]} agora volta {restock._repor_cada(r)}: a próxima em {dates.br_data(restock.repor_proxima(r))}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}
    if len(itens) >= 200:
        raise schema.ErroFerramenta("A Reposição chegou a 200 itens.")
    r = {"id": "r" + secrets.token_hex(4), "nome": nome, "cada": n, "unidade": un, "desde": dates.hoje_br()}
    cfg["reposicao"] = [*itens, r]
    return f'Pus {nome} na Reposição, {restock._repor_cada(r)}: volta em {dates.br_data(restock.repor_proxima(r))}.', {"tipo": "repor", "produto": nome, "item": dict(r)}


def _ferr_repor_dias(a, cfg, of):
    """O − e o + da linha (a página: repPasso). Em dias, de 1 a 365; a contagem continua do desde."""
    r = restock._repor_item(cfg, common._texto_arg(a, "item"))
    n = a.get("dias")
    if isinstance(n, bool) or not isinstance(n, int) or not n or not -365 <= n <= 365:
        raise schema.ErroFerramenta("dias vale de -365 a 365 (sem o zero): os dias a mais, ou a menos com o sinal de menos.")
    atual = (datetime.strptime(restock.repor_proxima(r), "%Y-%m-%d") - datetime.strptime(restock.repor_desde(r), "%Y-%m-%d")).days
    if atual + n > 365:
        raise schema.ErroFerramenta(f'{r["nome"]} volta {restock._repor_cada(r)}: em dias, o intervalo vai até 365. Para mais, use economia_repor com semanas ou meses.')
    novo = max(1, atual + n)
    if novo == atual:
        return f'{r["nome"]} já volta a cada 1 dia: não fica abaixo disso.', None
    r["cada"], r["unidade"] = novo, "dia"
    return f'{r["nome"]} agora volta {restock._repor_cada(r)}: a próxima em {dates.br_data(restock.repor_proxima(r))}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}


def _ferr_reposto(a, cfg, of):
    r = restock._repor_item(cfg, common._texto_arg(a, "item"))
    hoje = dates.hoje_br()
    if r["desde"] == hoje:
        return f'A contagem de {r["nome"]} já começou hoje: volta em {dates.br_data(restock.repor_proxima(r))}.', None
    r["desde"] = hoje
    return f'{r["nome"]}: a contagem recomeçou hoje; volta em {dates.br_data(restock.repor_proxima(r))}.', {"tipo": "repor", "produto": r["nome"], "item": dict(r)}


def _ferr_tirar_rep(a, cfg, of):
    r = restock._repor_item(cfg, common._texto_arg(a, "item"))
    cfg["reposicao"] = [x for x in cfg.get("reposicao") or [] if not (isinstance(x, dict) and (x.get("id") == r.get("id") or text.norm(x.get("nome")) == text.norm(r["nome"])))]
    return f"Tirado da Reposição: {r['nome']}.", common._refaz("tirar_da_reposicao", {"item": r["nome"]}, r["nome"])
