"""O que o GerencIA oferece aos outros apps da casa (hoje, o CronologIA). Ele grava em /share/gerencia/integracao.json o endereço na rede
interna e uma chave; quem tem a pasta share chama /api/integracao/* com Authorization: Bearer <chave>. Quem já lê a pasta share também lê
os backups do GerencIA que ficam lá: a chave não abre nada que já não estivesse aberto.

GET /api/integracao/contas?de=AAAA-MM-DD&ate=AAAA-MM-DD
    as contas a pagar (e pagas) no período, os avisos do Início, o endereço do app no Home Assistant (painel) e o que o repete da nova
    aceita
POST /api/integracao/pagar {id, valor?, data?}
    dá baixa, como o «Paguei» do app; um aporte soma no investimento. data: o dia em que foi paga (de hoje até 60 dias atrás; sem ela,
    hoje)
POST /api/integracao/desfazer {id}
    volta para «a pagar» e tira do investimento o que o aporte somou
POST /api/integracao/nova {descricao, valor, vencimento, repete: nao|mensal|anual|meses, cada?, categoria?}
    cada: com o repete meses, de quantos em quantos meses (2 a 120; 24 = a cada 2 anos)"""
import json
import math
import re
import secrets
import time
from datetime import date, datetime, timedelta

from services import payment_code
from services import calc
from services import free_trials
from services import investment_quantity
from services import overdue
from services import refund
from shared.text_sizes import NAME, TEXT

MAX_DAYS = 400
WAITING_SHOWN = 10  # as faturas para conferir que vão uma a uma nos avisos; as outras, contadas numa linha


def uid():
    return secrets.token_hex(4) + format(int(time.time() * 1000) % (36 ** 4), "x")


def add_ym(ym, k):
    a, m = int(ym[:4]), int(ym[5:7]) + k
    a += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return f"{a:04d}-{m:02d}"


# ---------------------------------------------------------------- chave e arquivo

# ---------------------------------------------------------------- contas

def _category_name(d, cid):
    for c in d.get("categorias", []):
        if c.get("id") == cid:
            return c.get("nome", "")
    return ""


def _instances(d, ym_start, ym_end, only_open=False):
    """Lançamentos e fixos (ainda não lançados) cuja data do caixa cai entre os dois meses; só os que faltam pagar, com only_open."""
    accounts = calc.accounts_map(d)
    out = []
    for l in d.get("lancamentos", []):
        if l.get("pulado") or (only_open and l.get("pago")):
            continue
        dc = calc.cash_date(l, accounts, d)
        if dc and ym_start <= dc.isoformat()[:7] <= ym_end:
            out.append(dict(l, dc=dc.isoformat()))
    done = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    ym = add_ym(ym_start, -2)  # o cartão empurra a saída até dois meses para frente
    while ym <= add_ym(ym_end, 1):  # E o fim de semana pode trazer o fixo do mês seguinte (a sexta antes)
        a, m = int(ym[:4]), int(ym[5:7])
        for r in d.get("recorrencias", []):
            if not r.get("id") or not calc.active_in(r, ym) or (r["id"], ym) in done:
                continue
            o = dict(r, id=f"v:{r['id']}:{ym}", virtual=True, recorrencia=r["id"], competencia=ym,
                     data=calc.recurring_date(r, a, m).isoformat(), pago=False)
            for k in ("inicio", "fim", "dia", "fds"):
                o.pop(k, None)
            dc = calc.cash_date(o, accounts, d)
            if dc and ym_start <= dc.isoformat()[:7] <= ym_end:
                out.append(dict(o, dc=dc.isoformat()))
        ym = add_ym(ym, 1)
    return out


def _is_account(l):
    # o aporte é um tipo de conta a pagar (o compromisso de aplicar): entra como as outras
    return (l.get("tipo") != "receita" and not l.get("ajuste") and not l.get("desconto")
            and not l.get("vinculo"))


def _code(l):
    """O código do boleto ou do Pix da conta que falta pagar, para o CronologIA copiar, e o que conferir antes."""
    if l.get("pago") or not l.get("codigo"):
        return {}
    notice = payment_code.check(l)
    return {"codigo": l["codigo"], **({"codigo_aviso": notice} if notice else {})}


def _statements_and_bills(d, item_list):
    accounts = calc.accounts_map(d)
    statements, loose = {}, []
    for l in item_list:
        c = accounts.get(l.get("conta")) if l.get("cartao") else None
        if c and c.get("cartao"):
            k = f"f:{l['conta']}|{l['dc']}"
            f = statements.setdefault(k, {"id": k, "tipo": "fatura", "descricao": "Fatura " + calc.account_name(c),
                                       "valor": 0.0, "vencimento": l["dc"], "pago": True,
                                       "categoria": "", "conta": calc.account_name(c), "_itens": []})
            f["valor"] += (-1 if l.get("tipo") == "receita" else 1) * calc.num(l.get("valor"))
            f["_itens"].append(l)
            if not l.get("pago"):
                f["pago"] = False
            continue
        if not _is_account(l):
            continue
        # o fixo do mês tem sempre o mesmo id, lançado ou não: "v:<fixo>:<mês>"
        recurring = l.get("recorrencia") and l.get("competencia")
        loose.append({"id": f"v:{l['recorrencia']}:{l['competencia']}" if recurring else l["id"],
                        "tipo": "fixo" if l.get("recorrencia") else "conta",
                        "descricao": l.get("descricao") or "Conta", "valor": round(calc.num(l.get("valor")), 2),
                        "vencimento": l["dc"], "pago": bool(l.get("pago")),
                        "categoria": _category_name(d, l.get("categoria")),
                        "conta": calc.account_name(accounts.get(l.get("conta"))), **_code(l)})
    for f in statements.values():
        f["valor"] = round(f["valor"], 2)
        f["itens"] = len(calc.merge_purchase(f["_itens"]))  # A compra separada por categoria conta uma vez
    return list(statements.values()), loose


def list_items(d, src, until, today=None):
    today = today or date.today()
    if (until - src).days > MAX_DAYS or until < src:
        raise ValueError("Período inválido.")
    statements, loose = _statements_and_bills(d, _instances(d, min(src.isoformat()[:7], overdue.first_month(d, today)), until.isoformat()[:7]))
    out = []
    for c in statements + loose:
        c.pop("_itens", None)
        if c["tipo"] == "fatura" and c["valor"] <= 0:  # Só com estorno, é um crédito: nada a pagar
            continue
        v = date.fromisoformat(c["vencimento"])
        late = not c["pago"] and v < today
        if src <= v <= until or late:
            c["atrasada"] = late
            out.append(c)
    out.sort(key=lambda c: (c["vencimento"], c["descricao"]))
    # Com a cor, para o Adicionar › Conta do CronologIA mostrar as categorias em botões, na cor de cada uma
    categories = [{"id": c.get("id"), "nome": c.get("nome", ""), **({"cor": c["cor"]} if c.get("cor") else {})} for c in d.get("categorias", [])
                  if c.get("tipo", "despesa") == "despesa"]
    # O que o repete da nova aceita, para o CronologIA só oferecer o Outro quando este GerencIA entende (e o no_mes)
    return {"hoje": today.isoformat(), "contas": out, "categorias": categories, "repete": list(calc.REPEATS), "no_mes": list(IN_MONTH)}


# ---------------------------------------------------------------- avisos
# Os avisos do Início (email_notices, os dos investimentos, indices_notice e benefit_notices na tela), para o Agora do
# CronologIA. As contas atrasadas e as que vencem logo ficam de fora: lá elas já estão em Contas a pagar.
def _plural(n, one, several):
    return f"{n} {one if n == 1 else several}"


def _dd_mm(d):
    return f"{d.day:02d}/{d.month:02d}"


def _benefit_qty(b, v):
    if b.get("tipo") == "saldo":
        txt = calc.fmt_num(v, 2)
        return f"{ {'USD': 'US$'}.get(b.get('moeda'), 'R$') } {txt[:-3] if txt.endswith(',00') else txt}"
    return calc.fmt_num(v, 0)


def _email_notice(it):
    """Uma fatura (ou foto pelo WhatsApp) para conferir: como no email_notices."""
    state, r = it.get("estado"), it.get("resultado") or {}
    entry = calc.without_statement_payments(r.get("lancamentos"))
    if state == "lendo":
        summary = "lendo com IA…"
    elif state == "senha":
        summary = "o PDF tem senha"
    elif state == "erro":
        summary = it.get("erro") or "não consegui ler"
    elif r.get("lancamentos"):
        summary = _plural(len(entry), "lançamento", "lançamentos")
    else:
        summary = _plural(len(r.get("investimentos") or []), "investimento", "investimentos")
    total = sum((-1 if x.get("tipo") == "receita" else 1) * calc.num(x.get("valor")) for x in entry) if state == "conferir" else 0
    zap = it.get("origem") == "whatsapp"
    if it.get("origem") == "celular":
        return {"id": f"compra:{it.get('id')}", "tipo": "compra", "titulo": "Compras do cartão", "texto": f"Para conferir · {summary}",
                "valor": round(total, 2) if total > 0 else None, "caminho": "/agora"}
    if it.get("origem") == "banco":
        return {"id": f"banco:{it.get('id')}", "tipo": "erro" if state == "erro" else "banco", "titulo": f"{it.get('de')} {'vai parar' if it.get('vence') else 'parou'}" if state == "erro" else f"Extrato {it.get('de')}",
                "texto": summary if state == "erro" else f"{it.get('assunto') or 'Para conferir'} · {summary}", "valor": round(total, 2) if total > 0 else None, "caminho": "/agora"}
    return {"id": f"email:{it.get('id')}", "tipo": "erro" if state == "erro" else "senha" if state == "senha" else "whatsapp" if zap else "email",
            "titulo": f"Enviado por {it.get('de')}" if zap else f"Fatura {it.get('de') or it.get('endereco')}",
            "texto": f"{'Pelo WhatsApp' if zap else 'Por e-mail'} · {summary}", "valor": round(total, 2) if total > 0 else None,
            "caminho": "/agora"}


def notices(d, emails_items=(), today=None, promos=(), unread=0):
    """[{id, tipo, titulo, texto, valor?, dias?, n?, caminho}]: tipo diz o ícone (email, whatsapp, senha, erro, venceu, vence, valores,
    indices, beneficio, beneficio_para) e caminho, onde o toque abre o GerencIA. emails_items: os e-mails e fotos pendentes que a tela
    mostra; promos: as assinaturas em promoção dos últimos 7 dias; unread: quantos avisos do banco o app não entendeu (o texto deles não sai daqui)."""
    today = today or date.today()
    waiting = list(emails_items)
    out = [_email_notice(it) for it in waiting[:WAITING_SHOWN]]
    if len(waiting) > WAITING_SHOWN:
        n = len(waiting) - WAITING_SHOWN
        out.append({"id": "email:mais", "tipo": "email", "titulo": f"Mais {n} para conferir", "texto": "Faturas, compras e extratos", "n": n, "caminho": "/agora"})
    if unread:
        out.append({"id": "avisos-banco", "tipo": "compra", "titulo": f"{_plural(unread, 'aviso', 'avisos')} do banco que não entendi", "texto": "Diga se é compra", "caminho": "/agora"})
    for x in free_trials.open_items(d, today):  # O teste grátis que acaba, igual ao Agora daqui
        out.append({"id": f"teste:{x['id']}", "tipo": "vence" if x["faltam"] >= 0 else "venceu", "caminho": "/agora", "valor": x["valor"],
                    "titulo": f"O teste grátis {free_trials.when(x['faltam'])}", "texto": f"{x['nome']}. Cancele ou diga que vai ficar"})
    for x in refund.notices(d, today):  # O que falta pedir de volta e o prazo que passou
        out.append({**x, "tipo": "venceu" if x["id"] == "reembolso:prazo" else "vence", "caminho": "/agora"})
    invs = [i for i in d.get("investimentos") or [] if isinstance(i, dict)]
    expired_items = [i for i in invs if (calc.parse_data(i.get("vencimento")) or today) < today]
    if expired_items:
        out.append({"id": "inv:vencidos", "tipo": "venceu", "caminho": "/agora",
                    "titulo": "Um investimento venceu" if len(expired_items) == 1 else f"{len(expired_items)} investimentos venceram",
                    "texto": ", ".join(str(i.get("nome") or "") for i in expired_items)})
    # Só no dia e na véspera (igual à Agora daqui); Todos os do dia, e não só o primeiro
    for days in (0, 1):
        of_day = [i for i in invs if calc.parse_data(i.get("vencimento")) == today + timedelta(days=days)]
        if of_day:
            out.append({"id": f"inv:vence:{days}" if any(a["id"] == "inv:vence" for a in out) else "inv:vence", "tipo": "vence", "dias": days,
                        "titulo": f"{'Vence' if len(of_day) == 1 else 'Vencem'} {'amanhã' if days else 'hoje'}", "caminho": "/agora",
                        "texto": f"{', '.join(str(i.get('nome') or '') for i in of_day)} · decida para onde vai o dinheiro"})
    stale_list = [i for i in invs if i.get("indexador") != "parado" and (today - (calc.parse_data(i.get("data_valor")) or today)).days > 60]
    if stale_list:
        out.append({"id": "inv:valores", "tipo": "valores", "titulo": "Atualize os valores", "n": len(stale_list), "caminho": "/agora",
                    "texto": (f"{stale_list[0].get('nome') or ''} está" if len(stale_list) == 1 else f"{len(stale_list)} investimentos estão") + " sem atualizar há mais de 2 meses"})
    ind = d.get("indices") or {}
    at = calc.parse_data(str(ind.get("atualizado_em") or "")[:10]) if ind.get("fonte") == "bcb" and ind.get("auto") is not False else None
    if at and (today - at).days > 3:
        out.append({"id": "indices", "tipo": "indices", "titulo": "Índices sem atualizar", "caminho": "/agora",
                    "texto": f"{'O Banco Central não responde' if ind.get('erro') else 'Sem os do Banco Central'} desde {_dd_mm(at)}"})
    use, stop, are_due = [], [], []
    for b in d.get("beneficios") or []:
        if not isinstance(b, dict):
            continue
        if b.get("tipo") == "milhas":  # As milhas que vencem em até 60 dias
            v = calc.miles_of(b, today)["vence"]
            if v and (date.fromisoformat(v["data"]) - today).days <= 60:
                are_due.append(f"{b.get('nome') or 'Milhas'}{' · ' + str(b['pessoa']) if b.get('pessoa') else ''}: "
                              f"{calc.fmt_num(v['qtd'], 0)} em {_dd_mm(date.fromisoformat(v['data']))}")
            continue
        c, o = calc.benefit_cycle(b, today), calc.source_of_benefit(b, d, today)
        if not o["ativa"] and b.get("origem"):
            stop.append(f"{b.get('nome')}: " + (f"o fixo {o['nome']} acabou" if o["tipo"] == "fixo" else "a conta saiu de Bancos"))
        elif (c["restante"] or 0) > 0 and not c["vencido"] and c["ate"] and (date.fromisoformat(c["ate"]) - today).days <= 30:
            use.append(f"{b.get('nome')} ({_benefit_qty(b, c['restante'])}) até {_dd_mm(date.fromisoformat(c['ate']))}")
    if are_due:
        out.append({"id": "ben:milhas", "tipo": "beneficio", "caminho": "/beneficios", "texto": ", ".join(are_due),
                    "titulo": "Milhas que vencem" if len(are_due) == 1 else f"Milhas que vencem em {len(are_due)} programas"})
    if use:
        out.append({"id": "ben:usar", "tipo": "beneficio", "caminho": "/beneficios", "texto": ", ".join(use),
                    "titulo": "Benefício para usar" if len(use) == 1 else f"{len(use)} benefícios para usar"})
    if stop:
        out.append({"id": "ben:parar", "tipo": "beneficio_para", "caminho": "/beneficios", "texto": ", ".join(stop),
                    "titulo": "Benefício que vai parar" if len(stop) == 1 else f"{len(stop)} benefícios que vão parar"})
    if promos:
        names = list(dict.fromkeys(str(x.get("nome") or "") for x in promos))
        out.append({"id": "promocoes", "tipo": "beneficio", "caminho": "/beneficios", "texto": ", ".join(
                    f"{x.get('nome')}: {calc.fmt_brl(x['preco'])} por mês" + (f" por {x['meses']} {'mês' if x['meses'] == 1 else 'meses'}" if x.get("meses") else "")
                    for x in promos[:5]),
                    "titulo": "Assinatura em promoção" if len(names) == 1 else f"{len(names)} assinaturas em promoção"})
    return out


def _materialize(l, **extra):
    o = {"id": uid(), "tipo": l.get("tipo", "despesa"), "descricao": l.get("descricao", ""),
         "valor": calc.num(l.get("valor")), "categoria": l.get("categoria", ""), "conta": l.get("conta", ""),
         "cartao": bool(l.get("cartao")), "data": l.get("data"), "pago": bool(l.get("pago")), "obs": l.get("obs", ""),
         "recorrencia": l.get("recorrencia"), "competencia": l.get("competencia")}
    for k in ("aporte", "vinculo", "partes", "descontos"):
        if l.get(k):
            o[k] = json.loads(json.dumps(l[k]))
    o.update(extra)
    return o


def _find_statement(d, cid):
    account, dc = cid[2:].split("|", 1)
    ym = dc[:7]
    statements, _ = _statements_and_bills(d, _instances(d, ym, ym))
    for f in statements:
        if f["id"] == cid:
            return f
    raise LookupError("Fatura não encontrada.")


def payment_day(v, today=None):
    """A data do pagar, o dia em que a conta foi paga: AAAA-MM-DD, de hoje para trás. Sem ela, None (hoje)."""
    if v in (None, ""):
        return None
    try:
        day = date.fromisoformat(v) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else None
    except (TypeError, ValueError):
        day = None
    if not day or day > (today or date.today()):
        raise ValueError("O dia do pagamento vai até hoje.")
    return day


# ---------------------------------------------------------------- o aporte pago. A mesma conta da tela (o add_contribution da tela). O
# lançamento guarda em qual investimento entrou (investimento) e quanto somou (aplicado): pagar de novo não soma outra vez, e o Desfazer
# tira só isso
def _recurring_of(d, l):
    rid = l.get("recorrencia")
    return next((r for r in d.get("recorrencias", []) if rid and r.get("id") == rid), {})


def is_contribution(d, l):
    return bool(l.get("aporte") or _recurring_of(d, l).get("aporte"))


def applied(l):
    """Quanto o aporte já somou no investimento: o que ficou guardado ao pagar ou, nos pagos sem isso, o valor."""
    if l.get("aplicado") is not None:
        return max(0.0, calc.num(l["aplicado"]))
    return calc.num(l.get("valor")) if l.get("pago") and l.get("investimento") else 0.0


def contribution_investment(d, l):
    """Em qual investimento o aporte entra: o do lançamento, o do fixo ou, com um só que é seu, ele (o que a janela Confirmar
    aporte já traz marcado). None quando não dá para saber."""
    invs = [i for i in d.get("investimentos", []) if i.get("id")]
    for k in (l.get("investimento"), _recurring_of(d, l).get("investimento")):
        inv = next((i for i in invs if k and i["id"] == k), None)
        if inv:
            return inv
    mine_list = [i for i in invs if i.get("titular") != "terceiros"]
    return mine_list[0] if len(mine_list) == 1 else None


def add_contribution(d, x, was_paid, had, today=None):
    """Depois de marcar: o aporte pago soma no investimento, e o que voltou para a pagar tira o que somou. was_paid e tinha (o aplicado):
    como ele estava. Devolve (o investimento, quanto mudou), ou None quando nada mudou."""
    how_much = calc.num(x.get("valor")) if x.get("pago") else 0.0
    if not x.get("pago"):
        x.pop("aplicado", None)
        inv = next((i for i in d.get("investimentos", []) if i.get("id") and i["id"] == x.get("investimento")), None)
        if not inv:  # o investimento foi apagado: a quantidade que ele tinha não conta no próximo
            x.pop("aplicado_qtd", None)
    elif was_paid and not had:  # já estava pago sem somar (sem investimento conhecido): continua assim
        inv = None
    else:
        inv = contribution_investment(d, x)
    if not inv:
        return None
    if x.get("pago"):
        x.update(investimento=inv["id"], aplicado=how_much)
        recurring = _recurring_of(d, x)
        if recurring:
            recurring["investimento"] = inv["id"]
    diff = round(how_much - had, 2)
    if not diff:
        return None
    today = today or date.today()
    ind, fix_up = d.get("indices", {}), calc.fix_values(d)
    calc.set_value(inv, max(0.0, calc.today_value(inv, ind, fix_up, today) + diff), today, ind, fix_up, today)
    moved = investment_quantity.move(inv, diff, None if x.get("pago") else investment_quantity.back(inv, x))
    units = round(calc.num(x.pop("aplicado_qtd", 0)) + moved, 8)
    if x.get("pago") and units:
        x["aplicado_qtd"] = units
    return inv, diff


def _mark(d, l, paid, value=None, day=None, today=None, investment=None):
    """Marca um lançamento (ou a ocorrência de um fixo) como pago ou a pagar. dia: em que dia foi pago (sem ele, hoje);
    investimento: o id de onde o aporte entrou (sem ele, o contribution_investment). Devolve o lançamento real."""
    if l.get("virtual") or str(l.get("id", "")).startswith("v:"):
        x = next((y for y in d["lancamentos"] if y.get("recorrencia") == l.get("recorrencia")
                  and y.get("competencia") == l.get("competencia")), None)
        if x is None:
            if not paid:
                return None
            x = _materialize(l, pago=False)
            d["lancamentos"].append(x)
    else:
        x = next((y for y in d["lancamentos"] if y.get("id") == l.get("id")), None)
        if x is None:
            raise LookupError("Conta não encontrada.")
    was_at, had = bool(x.get("pago")), applied(x)
    x["pago"] = bool(paid)
    if paid and value is not None and math.isfinite(value) and value > 0:
        x["valor"] = round(float(value), 2)
    if paid and day:  # pago antes de vencer, sai do saldo no dia em que foi pago (o calc.dia_pago); depois, no do vencimento
        dc = calc.cash_date(x, calc.accounts_map(d), d)
        if dc and day < dc:
            x["pago_em"] = day.isoformat()
        else:
            x.pop("pago_em", None)
    if is_contribution(d, x):
        if paid and investment:
            x["investimento"], was_at = investment, False
        add_contribution(d, x, was_at, had, today)
    return x


def _find(d, cid):
    if cid.startswith("v:"):
        _, rid, ym = cid.split(":", 2)
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ym):
            raise ValueError("Id inválido.")
        r = next((x for x in d.get("recorrencias", []) if x.get("id") == rid), None)
        if not r:
            raise LookupError("Fixo não encontrado.")
        done = next((y for y in d["lancamentos"] if y.get("recorrencia") == rid and y.get("competencia") == ym), None)
        if done:
            return done
        a, m = int(ym[:4]), int(ym[5:7])
        return dict(r, id=cid, virtual=True, recorrencia=rid, competencia=ym,
                    data=calc.recurring_date(r, a, m).isoformat(), pago=False)
    x = next((y for y in d.get("lancamentos", []) if y.get("id") == cid), None)
    if not x:
        raise LookupError("Conta não encontrada.")
    return x


def statement_diff(d, f, bank, today=None):
    """O total da fatura no banco é outro: a diferença entra nela como um lançamento já pago (dif_fatura), para o app
    e o banco baterem. Devolve quanto (positivo: faltava aqui). O mut_pay_statement da tela."""
    diff = round(bank - f["valor"], 2)
    if not diff:
        return 0.0
    account, dc = f["id"][2:].split("|", 1)
    kind, cat = ("despesa", "c-outros-gastos") if diff > 0 else ("receita", "c-outros-receb")
    day = calc.day_in_statement(calc.accounts_map(d)[account], date.fromisoformat(dc), today or date.today())
    batch = _last_batch(_find_statement(d, f["id"]))
    d["lancamentos"].append({"id": uid(), "tipo": kind, "descricao": "Diferença da fatura", "valor": abs(diff),
                             "categoria": cat if any(c.get("id") == cat for c in d.get("categorias", [])) else "", "conta": account, "cartao": True,
                             "data": day.isoformat(), "pago": True, "fatura": dc, "dif_fatura": True, "obs": "",
                             **({"pago_lote": batch} if batch else {})})
    return diff


def _last_batch(f):
    """O último Paguei desta fatura (o pago_lote que ele deixou em cada compra); "" nas pagas na tela, que não deixam."""
    return max((l.get("pago_lote") or "" for l in f["_itens"] if l.get("pago")), default="")


def pay(d, cid, value=None, paid=True, day=None, today=None):
    """dia: em que dia foi paga (o payment_day; sem ele, hoje), também de cada compra da fatura. Desfazer uma fatura volta só o que o último
    pagamento marcou (o pago_lote), com a diferença que entrou nele (statement_diff): a compra que chegou atrasada não leva as que já estavam pagas."""
    cid = str(cid or "")
    if cid.startswith("f:"):
        f = _find_statement(d, cid)
        batch = datetime.now().isoformat() if paid else _last_batch(f)
        for l in f["_itens"]:
            if bool(l.get("pago")) != paid and (paid or (l.get("pago_lote") or "") == batch):
                x = _mark(d, l, paid, day=day, today=today)
                x.pop("pago_lote", None)
                if paid:
                    x["pago_lote"] = batch
        if not paid:
            outside = {l["id"] for l in f["_itens"] if l.get("dif_fatura") and (l.get("pago_lote") or "") == batch}
            d["lancamentos"] = [l for l in d["lancamentos"] if l.get("id") not in outside]
        return
    l = _find(d, cid)
    if l.get("tipo") == "receita":
        raise ValueError("Isso é um recebimento, não uma conta.")
    if l.get("pulado"):  # apagado só deste mês: pagar não mudaria nada (e o CronologIA mostraria paga)
        raise LookupError("Essa conta foi apagada deste mês.")
    goes = value if value and math.isfinite(value) and value > 0 else l.get("valor") or 0
    if paid and not goes > 0:  # como na tela (o confirm_pay): nada entra pago com R$ 0,00
        raise ValueError("Esta conta está sem valor. Coloque o valor no GerencIA antes de pagar.")
    x = _mark(d, l, paid, value if paid else None, day, today)
    if x:
        calc.match_purchase(d, x)


# A conta de todo mês (ou de tantos em tantos meses) que o CronologIA cria no fim do mês: o fixo do dia 31, que nos meses mais curtos cai no último
# dia; no dia útil, com o fds dos fixos (que também foge do feriado)
IN_MONTH = {"ultimo_dia": {"dia": 31}, "ultimo_dia_util": {"dia": 31, "fds": "sex"}}


def new_one(d, body):
    desc = str(body.get("descricao") or "").strip()[:NAME]
    if not desc:
        raise ValueError("Coloque o nome da conta.")
    try:
        value = round(float(body.get("valor")), 2)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Coloque o valor.") from None
    if not math.isfinite(value) or value <= 0:  # «inf» e «nan» viram Infinity e NaN no arquivo, e a tela não abre mais
        raise ValueError("Coloque o valor.")
    try:
        due_d = date.fromisoformat(str(body.get("vencimento")))
    except ValueError:
        raise ValueError("Data de vencimento inválida.") from None
    cat = str(body.get("categoria") or "")
    if cat and not any(c.get("id") == cat for c in d.get("categorias", [])):
        cat = ""
    repeats = body.get("repete") or "nao"
    # Um recebimento (a venda de um item do InventarIA): tipo receita, já recebido (pago) e com a observação
    kind = "receita" if body.get("tipo") == "receita" else "despesa"
    obs = " ".join(str(body.get("obs") or "").split())[:TEXT]
    base = {"tipo": kind, "descricao": desc, "valor": value, "categoria": cat, "conta": "", "cartao": False, "obs": obs}
    if repeats in ("mensal", "anual", "meses"):
        r = dict(base, id="r-" + uid(), dia=due_d.day, inicio=due_d.isoformat()[:7], fim=None, **calc.repetition(repeats, body.get("cada")))
        if repeats != "anual":
            r.update(IN_MONTH.get(str(body.get("no_mes") or ""), {}))
        d["recorrencias"].append(r)
        return f"v:{r['id']}:{due_d.isoformat()[:7]}"
    l = dict(base, id=uid(), data=due_d.isoformat(), pago=body.get("pago") is True)
    d["lancamentos"].append(l)
    return l["id"]


# ---------------------------------------------------------------- sensores das contas

def _short(c):
    return {"descricao": c["descricao"], "vencimento": c["vencimento"], "valor": c["valor"]}


def _card_id(c, used_items):
    """sensor.gerencia_fatura_<banco_pessoa>: pelo nome do cartão, sem acento; repetido, com o fim do id da conta."""
    base = re.sub(r"[^a-z0-9]+", "_", calc._strip_accent(calc.account_name(c)).lower()).strip("_") or "cartao"
    s = base if base not in used_items else f"{base}_{re.sub(r'[^a-z0-9]', '', str(c['id']).lower())[-4:]}"
    used_items.add(s)
    return "sensor.gerencia_fatura_" + s


def bill_sensors(d, today=None):
    """Os sensores das contas a pagar e dos cartões, {entidade: (estado, atributos)}:
    - sensor.gerencia_proxima_conta: o valor da próxima conta que vence, com o que é, quando e as próximas de 30 dias;
    - binary_sensor.gerencia_conta_vencida: ligado com alguma conta vencida e não paga, como no CronologIA;
    - sensor.gerencia_fatura_<cartão>: a fatura aberta (a que pega uma compra de hoje), quando fecha e vence, a fechada que falta pagar e
    quanto do limite está usado (as compras não pagas)."""
    today = today or date.today()
    accounts = list_items(d, today, today + timedelta(days=60), today)["contas"]
    open_ones = [c for c in accounts if not c["pago"]]
    expired = [c for c in open_ones if c["atrasada"]]
    next_ones = [c for c in open_ones if not c["atrasada"]]
    out = {}
    p = next_ones[0] if next_ones else None
    in30 = [c for c in next_ones if date.fromisoformat(c["vencimento"]) <= today + timedelta(days=30)]
    in7 = [c for c in next_ones if date.fromisoformat(c["vencimento"]) <= today + timedelta(days=7)]
    out["sensor.gerencia_proxima_conta"] = (
        p["valor"] if p else "unknown",
        {"friendly_name": "GerencIA: próxima conta", "icon": "mdi:calendar-alert", "unit_of_measurement": "BRL",
         "device_class": "monetary", "descricao": p["descricao"] if p else None, "vencimento": p["vencimento"] if p else None,
         "dias": (date.fromisoformat(p["vencimento"]) - today).days if p else None, "tipo": p["tipo"] if p else None,
         "conta": (p["conta"] or None) if p else None, "categoria": (p["categoria"] or None) if p else None,
         "vence_hoje": len([c for c in next_ones if c["vencimento"] == today.isoformat()]),
         "a_pagar_7_dias": round(sum(c["valor"] for c in in7), 2), "proximas": [_short(c) for c in in30[:10]]})
    out["binary_sensor.gerencia_conta_vencida"] = (
        "on" if expired else "off",
        {"friendly_name": "GerencIA: conta vencida", "device_class": "problem", "icon": "mdi:cash-remove" if expired else "mdi:cash-check",
         "quantidade": len(expired), "total": round(sum(c["valor"] for c in expired), 2), "contas": [_short(c) for c in expired[:10]]})
    # os cartões: a fatura aberta e a fechada que falta pagar, de todas as faturas que o caixa já tem
    map_data = calc.accounts_map(d)
    statements, _ = _statements_and_bills(d, _instances(d, add_ym(today.isoformat()[:7], -2), add_ym(today.isoformat()[:7], 3)))
    used_items = set()
    for cid, c in map_data.items():
        if not c.get("cartao"):
            continue
        due_d = calc.cash_date({"data": today.isoformat(), "cartao": True, "conta": cid}, map_data)
        close_day = int(calc.num(c.get("fechamento")) or 1)
        closes = calc._month_date(today.year, today.month, close_day)  # num mês mais curto, o último dia (como no calc.fatura_de)
        if today >= closes:
            closes = calc._month_date(today.year, today.month + 1, close_day)
        of_card = [f for f in statements if f["id"].startswith(f"f:{cid}|")]
        opened = next((f for f in of_card if f["vencimento"] == due_d.isoformat()), None)
        closed = min((f for f in of_card if not f["pago"] and today.isoformat() <= f["vencimento"] < due_d.isoformat()),
                      key=lambda f: f["vencimento"], default=None)
        lim = round(calc.num(c.get("limite")), 2)
        used = max(0.0, round(sum((-1 if l.get("tipo") == "receita" else 1) * calc.num(l.get("valor")) for l in d.get("lancamentos", [])
                                   if l.get("conta") == cid and l.get("cartao") and not l.get("pago") and not l.get("pulado")
                                   and not l.get("ajuste")), 2))
        attrs = {"friendly_name": f"GerencIA: fatura {calc.account_name(c)}", "icon": "mdi:credit-card-outline", "unit_of_measurement": "BRL",
                 "device_class": "monetary", "cartao": calc.account_name(c), "fecha": closes.isoformat(), "vence": due_d.isoformat(),
                 "dias_para_fechar": (closes - today).days,
                 "fechada": {"valor": closed["valor"], "vence": closed["vencimento"]} if closed else None}
        if lim > 0:
            attrs.update({"limite": lim, "usado": used, "disponivel": round(lim - used, 2), "uso_limite": round(used / lim * 100, 1)})
        out[_card_id(c, used_items)] = (round(opened["valor"], 2) if opened else 0, attrs)
    return out


def limits(data, today):
    """O que o EconomIA usa para dizer se a lista cabe no mês: {"ate": o último dia do mês do caixa, "limites":
    [{"nome", "gasto", "limite"}]}, só as categorias com Limite por mês; nenhum lançamento vai junto."""
    return {"ate": calc.end_comp(data, calc.comp_ym(data, today)).isoformat(),
            "limites": [{k: x[k] for k in ("nome", "gasto", "limite")} for x in calc.month_limits(data, today)]}
