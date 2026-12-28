"""A Reposição: o que volta de tempos em tempos."""
import time
from datetime import datetime, timedelta

from data import config
from helpers import dates, text
from integrations import inventory, purchases
from assistant import schema


def repor_ligado(cfg, app):
    """Mais › Configurações › Opções › Reposição: cada app com a sua chave, desligada de início."""
    r = (cfg or {}).get("repor")
    return isinstance(r, dict) and r.get(app) is True


# ---------- a Reposição pelas ferramentas: a mesma conta da página (repProxima) ----------
REPOR_UN = {"dia": ("dia", "dias"), "semana": ("semana", "semanas"), "mes": ("mês", "meses")}
REPOR_ARG = {"dias": "dia", "dia": "dia", "semanas": "semana", "semana": "semana", "meses": "mes", "mes": "mes", "mês": "mes"}


def itens_reposicao(cfg):
    """Os itens da Reposição que valem (como o normaliza da página): nome, cada (1 a 365), unidade e desde."""
    out = []
    for r in cfg.get("reposicao") or []:
        if not isinstance(r, dict) or not str(r.get("nome") or "").strip() or not dates.data_ok(str(r.get("desde") or "")):
            continue
        try:
            n = int(round(float(r.get("cada"))))
        except (TypeError, ValueError):
            n = 30
        r["cada"], r["unidade"] = (n if 1 <= n <= 365 else 30), (r.get("unidade") if r.get("unidade") in REPOR_UN else "dia")
        out.append(r)
    return out


def repor_desde(r):
    """De onde o item conta: o desde dele ou, no que veio do InventarIA, a compra anotada lá depois (o Dura até menos a duração).
    Antes, o Comprei de lá não chegava aqui, e o que a casa já tinha comprado seguia como «Hora de repor»."""
    lido = inventory._inv_lido() if r.get("origem") == "inventario" else None
    if lido is None:
        return r["desde"]
    k = text.norm(r["nome"])
    ja = inventory._INV_MEM["lido"].setdefault("achados", {})  # a busca pelo nome, uma vez por leitura
    c = ja[k] if k in ja else ja.setdefault(k, purchases.consumivel_de(r["nome"], lido["itens"]))
    if not c or not c.get("dias") or not c.get("dura_ate"):
        return r["desde"]
    conta = (datetime.strptime(c["dura_ate"], "%Y-%m-%d") - timedelta(days=c["dias"])).date().isoformat()
    return max(r["desde"], conta) if conta <= dates.hoje_br() else r["desde"]


def repor_proxima(r, desde=None):
    """Quando o item volta: de onde ele conta (ou do desde pedido) mais o intervalo; os meses pelo calendário (o mesmo dia, ou o último do mês)."""
    d = datetime.strptime(desde or repor_desde(r), "%Y-%m-%d").date()
    if r["unidade"] != "mes":
        return (d + timedelta(days=r["cada"] * (7 if r["unidade"] == "semana" else 1))).isoformat()
    m = d.month - 1 + r["cada"]
    ano, mes = d.year + m // 12, m % 12 + 1
    fim = (datetime(ano + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)).day
    return f"{ano:04d}-{mes:02d}-{min(d.day, fim):02d}"


def _repor_cada(r):
    return f'a cada {r["cada"]} {REPOR_UN[r["unidade"]][1 if r["cada"] > 1 else 0]}'


def _repor_item(cfg, nome):
    """O item da Reposição pelo nome: igual, ou o único que contém (ou está contido em) o nome dado."""
    itens, k = itens_reposicao(cfg), text.norm(nome)
    achados = [r for r in itens if text.norm(r["nome"]) == k] or [r for r in itens if k in text.norm(r["nome"]) or text.norm(r["nome"]) in k]
    if len(achados) != 1:
        raise schema.ErroFerramenta((f'"{nome}" não está na Reposição.' if not achados else f'"{nome}" bate com mais de um item: ' + ", ".join(r["nome"] for r in achados) + ".")
                             + " Veja os nomes em economia_reposicao.")
    return achados[0]


# ---------- Os consumíveis do InventarIA que acabaram ou acabam em até ACABANDO_DIAS dias, para o agora e o por_acabando (na página, o cartão
# Acabando no InventarIA: invAcabando) ----------
ACABANDO_DIAS = 7
_CONS_GUARDADOS = {"t": 0.0, "itens": None}


def repor_no_agora(r, hoje):
    """(; "Sim, 7 dias
    antes"; "e também mostra as que já venceram na reposição"): o item da Reposição entra no Para repor do Agora vencido (de
    qualquer data), no dia ou até ACABANDO_DIAS dias antes, como o Acabando no InventarIA. Nunca antes de um dia da contagem
    (o de 1 semana entra 6 dias antes; o de 1 dia, só no dia): o Já tenho e o Pôr na lista, que recomeçam de hoje, tiram o
    item do cartão. A mesma conta da página (repNoAgora)."""
    prox = repor_proxima(r)
    dia = lambda s: datetime.strptime(s, "%Y-%m-%d").date()
    folga = min(ACABANDO_DIAS, (dia(prox) - dia(repor_desde(r))).days - 1)
    return prox <= (dia(hoje) + timedelta(days=folga)).isoformat()


def _repor_quando_txt(prox, hoje):
    """«venceu em 12/12», «hora de repor», «repor amanhã» ou «repor em 19/12» (a mesma conta da página: repAgoraTxt)."""
    if prox < hoje:
        return f"venceu em {dates.br_data(prox)[:5]}"
    amanha = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=1)).date().isoformat()
    return "hora de repor" if prox == hoje else "repor amanhã" if prox == amanha else f"repor em {dates.br_data(prox)[:5]}"


def listas_ligadas(cfg):
    return (cfg.get("opcoes") or {}).get("listas") is True


def _comprados_da(l):
    """Os nomes já comprados nesta rodada da lista pronta `l` (até o Começar de novo)."""
    return {text.norm(k) for k in l.get("comprados") or [] if isinstance(k, str)}


def _nomes_na_lista(cfg, alvo):
    """Os nomes (sem acento) do que está na lista: na lista pronta `alvo` ou, sem ela, na lista toda. O comprado nesta rodada da lista pronta não
    conta, como na página (naListaSel)."""
    return {text.norm(config.nome_item(i)) for i in cfg.get("lista") or []
            if config.nome_item(i) and (not alvo or (isinstance(i, dict) and alvo["id"] in (i.get("listas") or [])))} - (_comprados_da(alvo) if alvo else set())


def nomes_para_comprar(cfg):
    """Os nomes do que está em alguma
    lista para comprar; o comprado nesta rodada em todas as dele, não (o vaiComprar da página)."""
    feitos = {l.get("id"): _comprados_da(l) for l in cfg.get("listas") or [] if isinstance(l, dict)} if listas_ligadas(cfg) else {}
    out = set()
    for i in cfg.get("lista") or []:
        k, ls = text.norm(config.nome_item(i)), (i.get("listas") or [] if isinstance(i, dict) else [])
        if k and not (feitos and ls and all(k in feitos.get(l, ()) for l in ls)):
            out.add(k)
    return out


def falta_comprar(cfg):
    """Os nomes do que falta comprar, como no Roteiro da tela (faltaComprar): numa lista pronta, o que não está marcado
    nela, mesmo comprado hoje (o Começar de novo pede tudo outra vez); sem lista, o que não foi comprado hoje."""
    falta, hoje = nomes_para_comprar(cfg), dates.hoje_br()
    prontas = {l.get("id") for l in cfg.get("listas") or [] if isinstance(l, dict)} if listas_ligadas(cfg) else set()
    return falta - {text.norm(config.nome_item(i)) for i in cfg.get("lista") or []
                    if isinstance(i, dict) and hoje in (i.get("compras") or []) and not prontas & set(i.get("listas") or [])}


def _consumiveis_guardados():
    """Os consumíveis do InventarIA para o agora, que o CorrerIA relê a cada minuto: lidos de novo depois de 60 s."""
    if _CONS_GUARDADOS["itens"] is None or time.monotonic() - _CONS_GUARDADOS["t"] > 60:
        r = inventory.consumiveis_inventario()
        _CONS_GUARDADOS.update(t=time.monotonic(), itens=r["itens"], aviso=r["aviso"])
    return _CONS_GUARDADOS["itens"]


def _nomes_das_vezes(vez):
    """Os nomes do que está no Para repor, também o do consumível do InventarIA que é cada um (com outro nome lá, o mesmo item aparecia nos dois
    cartões)."""
    cons = (inventory._inv_lido() or {}).get("itens") or []
    delas = [purchases.consumivel_de(r["nome"], cons) for r in vez if r.get("origem") == "inventario"]
    return {text.norm(r["nome"]) for r in vez} | {text.norm(c["nome"]) for c in delas if c}


def consumiveis_acabando(cfg, itens):
    """Dos consumíveis do InventarIA já lidos, os que acabaram ou acabam em até ACABANDO_DIAS dias (o dura_ate), o mais perto
    primeiro; só com Consumíveis do InventarIA ligado."""
    if not repor_ligado(cfg, "inventario"):
        return []
    ate = (datetime.strptime(dates.hoje_br(), "%Y-%m-%d") + timedelta(days=ACABANDO_DIAS)).date().isoformat()
    return sorted((c for c in itens or [] if isinstance(c, dict) and c.get("nome") and dates.data_ok(str(c.get("dura_ate") or "")) and c["dura_ate"] <= ate),
                  key=lambda c: (c["dura_ate"], text.norm(c["nome"])))


def _acaba_txt(ate, hoje):
    """«acabou em 12/12», «acaba hoje», «acaba amanhã» ou «acaba em 19/12» (a mesma conta da página: invAcabaTxt)."""
    if ate < hoje:
        return f"acabou em {dates.br_data(ate)[:5]}"
    amanha = (datetime.strptime(hoje, "%Y-%m-%d") + timedelta(days=1)).date().isoformat()
    return "acaba hoje" if ate == hoje else "acaba amanhã" if ate == amanha else f"acaba em {dates.br_data(ate)[:5]}"
