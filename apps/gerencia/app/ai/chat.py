"""A Conversa: o resumo dos dados que a IA recebe, as instruções, as ações que ela propõe (a pessoa confirma na tela) e a conversa guardada
(as últimas mensagens, no banco). Aqui, nada de rede: quem chama a IA, limpa as ações com as mesmas regras da leitura por IA e grava é o
servidor."""
import re
import secrets
import threading
from datetime import date, datetime, timedelta

from services import calc
from services import piggy_bank
from services import financing
from services.house_goods import notice_sentence
from services import free_trials
from services import hourly_salary
from services import investment_tax
from services import overdue
from data import tables
from integrations import shared_data
from shared import chat_turns, manual
from services import refund
from shared.text_sizes import TEXT

SHOWN = 60       # as que a janela abre mostrando; as de antes vêm quando a pessoa pede. Nenhuma sai
MAX_TEXT = TEXT     # cada mensagem de antes, no pedido: o tamanho que a IA relê. A de agora vai inteira
MESSAGE = 60_000    # só contra um texto que nenhuma IA leria de uma vez
MAX_SCREEN = 3000      # o texto da tela que a pessoa está vendo
LATE_SHOWN = 40  # as contas atrasadas que vão uma a uma, com o id para pagar
MANUAL = manual.Manual("GerencIA")  # O DOCS.md, para o «Como faço para…?»
GROUPS = ("lancamentos", "investimentos", "pagar")
STATES = ("feito", "dispensado")
WRITTEN_STATE = {"feito": "confirmado", "dispensado": "deixado de lado"}  # como a IA lê
DAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
TABS = {"inicio": "Agora", "caixa": "Caixa", "investimentos": "Investimentos", "mais": "Mais"}


def uid():
    return secrets.token_hex(6)


def now():
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- a conversa guardada

class Conversation:
    """As mensagens: {id, papel: "eu" | "ia", texto, em, fala?, acoes?: {lancamentos, investimentos, pagar}, estado?: {grupo: feito|dispensado}}."""

    def __init__(self, open_, write):
        self.open_, self.write = open_, write  # Abrir e gravar({mensagens}), no banco do server.py
        self.lock = threading.Lock()

    def read(self):
        try:
            d = self.open_()
        except (OSError, ValueError):
            return []
        m = d.get("mensagens") if isinstance(d, dict) else None
        return [x for x in m if isinstance(x, dict) and x.get("papel") in ("eu", "ia")] if isinstance(m, list) else []

    def save(self, messages):
        self.write({"mensagens": messages})
        return messages

    def view(self, messages=None, n=SHOWN):
        """{mensagens: as últimas n, antigas: quantas há antes delas}."""
        every_one = self.read() if messages is None else messages
        n = max(1, n)
        return {"mensagens": every_one[-n:], **({"antigas": len(every_one) - n} if len(every_one) > n else {})}

    def append(self, *new_list):
        with self.lock:
            return self.save(self.read() + list(new_list))

    def clear(self):
        with self.lock:
            return self.save([])

    def mark(self, mid, key, state):
        """Uma ação confirmada (feito) ou deixada de lado (dispensado): o cartão dela muda na conversa.
        chave: "lancamentos" e "investimentos" (um cartão para o grupo) ou "pagar.<n>" (um cartão por conta)."""
        m_ch = re.fullmatch(r"(lancamentos|investimentos)|pagar\.(\d{1,2})", str(key or ""))
        if not m_ch or state not in STATES:
            raise ValueError("Ação inválida.")
        group = m_ch.group(1) or "pagar"
        with self.lock:
            msgs = self.read()
            m = next((x for x in msgs if x.get("id") == mid and x.get("papel") == "ia"), None)
            item_list = (m.get("acoes") or {}).get(group) if m else None
            if not item_list or (m_ch.group(2) is not None and int(m_ch.group(2)) >= len(item_list)):
                raise LookupError("Essa mensagem não está mais na conversa.")
            m.setdefault("estado", {})[key] = state
            return self.save(msgs)


# ---------------------------------------------------------------- o que a IA sabe dos dados

def _brl(v):
    return calc.fmt_brl(v)


def bills_to_pay(d, today):
    """Do jeito do CronologIA (o mesmo id serve para pagar): todas as atrasadas e as dos próximos 45 dias."""
    try:
        return shared_data.list_items(d, today, today + timedelta(days=45), today)["contas"]
    except (ValueError, KeyError, TypeError):
        return []


def message(value):
    """O que a pessoa escreveu, inteiro. O que passa de MESSAGE é recusado, e não cortado."""
    text = str(value or "").strip()
    if len(text) > MESSAGE:
        raise ValueError("A mensagem é comprida demais. Mande em partes.")
    return text


def _said(m, last):
    text = str(m.get("texto") or "").strip()
    return text if last or len(text) <= MAX_TEXT else text[:MAX_TEXT] + " […]"



def remembered(history_log):
    """As mensagens que a IA relê: as últimas que cabem."""
    return chat_turns.last_that_fit(history_log, lambda m: len(_said(m, m is history_log[-1])))


def _more(L, total, shown, the_what):
    """Uma lista cortada diz quantos ficaram de fora, para a IA não responder como se fossem todos."""
    if total > shown:
        L.append(f"… e mais {total - shown} {the_what} que não couberam aqui (são {total} ao todo).")


def summary(d, today=None, assets=None, extras=""):
    """bens: os bens da casa do InventarIA, como a tela (o assets_state do apps.py); sem eles, só os daqui. extras: o que o servidor junta da tela
    (as dicas, as oportunidades de investimento e as promoções)."""
    today = today or date.today()
    accounts = calc.accounts_map(d)
    cats = {c.get("id"): c.get("nome", "") for c in d.get("categorias", [])}
    L = [f"Hoje é {DAYS[today.weekday()]}, {today:%d/%m/%Y}."]

    if accounts:
        L.append("\nContas no banco (id | banco · pessoa | cartão de crédito):")
        for cid, c in accounts.items():
            cart = f"cartão, fecha dia {c.get('fechamento')}, vence dia {c.get('vencimento')}" if c.get("cartao") else "sem cartão"
            if c.get("debito") is False:
                cart += "; sem cartão de débito (só Pix)"
            if c.get("debito_global"):
                cart += f"; cartão de débito global em {c['debito_global']}" + (  # Com o adicional
                    (" com adicional" + (f" para {c['debito_global_para']}" if c.get("debito_global_para") else "")) if c.get("debito_global_adicional") else "")
            if c.get("credito_global"):
                cart += f"; cartão de crédito global em {c['credito_global']}" + (
                    (" com adicional" + (f" para {c['credito_global_para']}" if c.get("credito_global_para") else "")) if c.get("credito_global_adicional") else "")
            L.append(f"{cid} | {calc.account_name(c) or c.get('banco_nome', '')} | {cart}")

    cx = calc.box(d, today)
    L.append(f"\nCaixa: saldo de hoje {_brl(cx['saldo'])}. Neste mês: entrou {_brl(cx['entrou_mes'])}, saiu {_brl(cx['saiu_mes'])}, "
             f"a receber {_brl(cx['a_receber_mes'])}, a pagar {_brl(cx['a_pagar_mes'])}. Atrasado: {_brl(cx['atrasado'])}.")
    m = calc.until_same_day(d, today)  # A linha do alto do Caixa
    if m:
        how = f"{calc.fmt_brl(abs(m['dif']), 0)} a {'mais' if m['dif'] > 0 else 'menos'}" if m["dif"] else "o mesmo"
        L.append(f"Gastos de {hourly_salary.month_name(m['mes'])} até o dia {m['dia']} (pela data da compra): {_brl(m['atual'])}, {how} que em "
                 f"{hourly_salary.month_name(m['antes'])} até o mesmo dia ({_brl(m['anterior'])}).")
    lim = calc.month_limits(d, today)  # O Limite por mês das categorias
    if lim:
        L.append("\nLimite por mês das categorias (categoria | gasto neste mês, pela data da compra | limite):")
        L += [f"{x['nome']} | {_brl(x['gasto'])} | {_brl(x['limite'])}" for x in lim]

    ap = bills_to_pay(d, today)
    if ap:
        L.append("\nContas a pagar (id | descrição | valor | vencimento | situação):")
        late, rest = [c for c in ap if c["atrasada"]], [c for c in ap if not c["atrasada"]]
        for c in rest[:60]:
            L.append(f"{c['id']} | {c['descricao']} | {_brl(c['valor'])} | {c['vencimento']} | {'paga' if c['pago'] else 'a pagar'}")
        _more(L, len(rest), 60, "contas")
        for c in late[-LATE_SHOWN:]:
            L.append(f"{c['id']} | {c['descricao']} | {_brl(c['valor'])} | {c['vencimento']} | ATRASADA")
        if len(late) > LATE_SHOWN:  # As mais velhas, juntas pelo nome: a IA sabe de todas
            _more(L, len(late), LATE_SHOWN, "atrasadas, mais velhas")
            L += [f"{g['vezes']} de {g['descricao']}, {_brl(g['valor'])}, desde {g['desde']}" for g in overdue.by_name(late[:-LATE_SHOWN])]

    since = (today - timedelta(days=45)).isoformat()
    entry = sorted((l for l in d.get("lancamentos", []) if not l.get("pulado") and str(l.get("data") or "") >= since),
                  key=lambda l: str(l.get("data") or ""), reverse=True)
    if entry:
        L.append("\nLançamentos dos últimos 45 dias e os já lançados para a frente (data | tipo | descrição | valor | categoria | situação | conta):")
        for l in entry[:80]:
            rec, est = l.get("tipo") == "receita", calc.reversal(l)
            status = (("descontado" if est else "recebido" if rec else "pago") if l.get("pago")
                   else ("a descontar" if est else "a receber" if rec else "a pagar"))
            account = calc.account_name(accounts.get(l.get("conta"))) + (" (cartão)" if l.get("cartao") else "")
            kind = "aporte" if l.get("aporte") else "estorno" if est else "recebimento" if rec else "gasto"
            # A parcela, os descontos (de um salário bruto) e a observação, como a tela mostra
            more = [f"parcela {l['parcela']}" if l.get("parcela") else "",
                    "descontos: " + ", ".join(f"{x.get('descricao') or 'desconto'} {_brl(x['valor'])}" for x in calc.discounts_of(l)) if calc.discounts_of(l) else "",
                    f"obs: {' '.join(str(l['obs']).split())[:120]}" if l.get("obs") else ""]
            more = "; ".join(x for x in more if x)
            L.append(f"{l.get('data')} | {kind} | {l.get('descricao', '')} | {_brl(calc.num(l.get('valor')))} | {cats.get(l.get('categoria'), '')} | {status} | {account}" + (f" | {more}" if more else ""))
        _more(L, len(entry), 80, "lançamentos (os mais antigos)")

    # Os últimos 12 meses (o que entrou e o que saiu de cada um, pela data)
    months = []
    for k in range(12):
        ym = calc._month_date(today.year, today.month - k, 1).isoformat()[:7]
        ent = leaves = 0.0
        for l in calc.date_instances(d, ym):
            if l.get("ajuste") or l.get("pulado"):
                continue
            v = calc.num(l.get("valor"))
            if calc.reversal(l):
                leaves -= v
            elif l.get("tipo") == "receita":
                ent += v
            else:
                leaves += v
        ent, leaves = calc.without_negative(ent, leaves)
        if ent or leaves:
            months.append(f"{ym[5:7]}/{ym[:4]} | {_brl(ent)} | {_brl(leaves)} | {_brl(ent - leaves)}")
    if months:
        L.append("\nMeses, do mais novo (mês | entrou | saiu | sobrou; inclui o que ainda vai ser pago ou recebido):")
        L += months

    recurrings = [r for r in d.get("recorrencias", []) if not r.get("fim") or str(r.get("fim")) >= today.isoformat()[:7]]
    if recurrings:
        L.append("\nFixos (descrição | tipo | valor | quando | categoria):")
        for r in recurrings[:40]:
            when = calc.recurring_when(r)
            if calc.months_recurring(r) not in (1, 12):  # Sem o começo, não dá para saber em que mês cai o de 3 em 3
                when += f", desde {str(r.get('inicio') or '')[5:7]}/{str(r.get('inicio') or '')[:4]}"
            if calc.weekend_of(r):
                when += f" ({calc.FDS_TXT[calc.weekend_of(r)]})"
            if r.get("gratis") and free_trials.runs_out(r):
                when += f", em teste grátis até {free_trials.runs_out(r):%d/%m/%Y}"
            kind = "aporte" if r.get("aporte") else "recebimento" if r.get("tipo") == "receita" else "gasto"
            L.append(f"{r.get('descricao', '')} | {kind} | {_brl(calc.num(r.get('valor')))} | {when} | {cats.get(r.get('categoria'), '')}")
        _more(L, len(recurrings), 40, "fixos")
    e = hourly_salary.state(d, today)
    if e["pronto"]:  # O Salário por hora
        L.append(f"\nSalário por hora ({e['fixo_nome']}, {_brl(e['valor'])} a hora): em {hourly_salary.month_name(e['mes'])}, {hourly_salary.fmt_h(e['horas'])} h "
                 f"lançadas em {e['uteis']} de {e['uteis_mes']} dias úteis; previsão de {hourly_salary.fmt_h(e['previsao'])} h, {_brl(e['projetado'])} "
                 f"no salário que entra em {e['entra']}.")

    invs = d.get("investimentos", [])
    if invs:
        banks = {b.get("id"): b.get("nome", "") for b in d.get("bancos", [])}
        ind, fix_up = d.get("indices", {}), calc.fix_values(d)
        L.append("\nInvestimentos (id | nome | banco | de quem | valor hoje | rendimento | vencimento | liquidez | imposto de renda):")
        for i in invs[:80]:
            src = "meu" if i.get("titular") != "terceiros" else (i.get("terceiro") or "terceiros")
            L.append(f"{i.get('id')} | {i.get('nome', '')} | {banks.get(i.get('banco'), '')} | {src} | {_brl(calc.today_value(i, ind, fix_up, today))} | "
                     f"{calc.rate_label(i)} | {i.get('vencimento') or '-'} | {'diária' if i.get('liquidez') == 'diaria' else 'no vencimento'} | "
                     f"{investment_tax.brief(investment_tax.tax_bands(i, today))}")
        _more(L, len(invs), 80, "investimentos (os totais abaixo contam todos)")
        ix = d.get("indices", {})
        L.append(f"Índices ao ano: CDI {calc.fmt_pct(ix.get('cdi', 0))}%, Selic {calc.fmt_pct(ix.get('selic', 0))}%, IPCA {calc.fmt_pct(ix.get('ipca', 0))}%.")
    home = assets.get("hoje") or 0 if isinstance(assets, dict) and assets.get("ok") and assets.get("n") and d.get("ajustes", {}).get("bens") is not False else 0
    if invs or home:
        # O patrimônio da tela (o placar do Agora): só o seu, investido mais os bens (os do InventarIA com o valor de hoje)
        p = calc.wealth(d, today, home)
        L.append(f"Patrimônio (como na tela; o dinheiro de outras pessoas fica fora): {_brl(p['patrimonio'])} = investido "
                 f"{_brl(p['investido'])} + bens {_brl(p['bens'])}" + (f" - o que falta dos financiamentos {_brl(p['falta_pagar'])}" if p["falta_pagar"] else "")
                 + (f" (os bens da casa do InventarIA, com o valor de hoje: {_brl(p['bens_da_casa'])}, {assets.get('n')} itens)" if home else "")
                 + f". De outras pessoas: {_brl(p['de_outras_pessoas'])}. Os investimentos rendem uns {_brl(p['rende_mes'])} por mês, antes do IR.")
        if d.get("ajustes", {}).get("bens") is not False and notice_sentence(assets):
            L.append(notice_sentence(assets))

    if invs:
        # A Evolução sem aportes (as taxas de hoje, antes do IR): quanto os seus investimentos e bens valem à frente
        ind_, fix_ = d.get("indices", {}), calc.fix_values(d)
        my_items = [i for i in invs if i.get("titular") != "terceiros"]
        if my_items:
            at = {a: sum(calc.value_at(i, ind_, a, fix_, today) for i in my_items) for a in (1, 5, 10)}
            L.append(f"Projeção dos seus investimentos e bens daqui (sem aportes, antes do IR, com as taxas de hoje): em 1 ano {_brl(at[1])}, "
                     f"em 5 anos {_brl(at[5])}, em 10 anos {_brl(at[10])}.")

    L += benefit_rows(d, today)

    L.append("\n" + investment_tax.describe_table())
    if extras:
        L.append("\n" + extras.strip())
    if cats:
        L.append("\nCategorias (id: nome, tipo): " + "; ".join(f"{c.get('id')}: {c.get('nome', '')}, {c.get('tipo', 'despesa')}" for c in d.get("categorias", [])))
    return "\n".join(L)


def benefit_rows(d, today):
    """Mais › Benefícios no texto (o resumo e a ferramenta beneficios do CorrerIA): os benefícios com o que
     sobra, as milhas e as oportunidades dos benefícios."""
    L = []
    others_b = [b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("tipo") != "milhas"]
    if others_b:  # Mais › Benefícios: as salas VIP, os créditos e as vantagens
        L.append("\nBenefícios (nome | de onde | o que é | situação):")
        for b in others_b[:30]:
            cb = calc.benefit_cycle(b, today)
            if b.get("tipo") == "vantagem":
                status = "vantagem"
            elif b.get("tipo") == "saldo":
                status = f"sobra {_brl(cb['restante'] or 0)} de {_brl(calc.num(b.get('total')))}"
            else:
                status = f"sobram {calc.fmt_num(cb['restante'] or 0, 0)} de {calc.fmt_num(calc.num(b.get('total')), 0)}"
            status += (f", até {cb['ate']}" if cb.get("ate") else "") + (" (vencido)" if cb.get("vencido") else "")
            L.append(f"{b.get('nome', '')} | {calc.source_of_benefit(b, d, today)['nome']} | {' '.join(str(b.get('descricao') or '').split())[:120] or '-'} | {status}")
        _more(L, len(others_b), 30, "benefícios")

    thousand = [b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("tipo") == "milhas"]
    if thousand:  # Mais › Benefícios › Milhas: o saldo de hoje, o nível, o que vence e o que dá para trocar
        L.append("\nMilhas (programa | de quem | saldo | nível | vencem | trocas que já dão):")
        for b in thousand[:20]:
            m = calc.miles_of(b, today)
            due = f"{calc.fmt_num(m['vence']['qtd'], 0)} em {m['vence']['data']}" if m["vence"] else "-"
            of_it = "; ".join(f"{r['nome']} ({calc.fmt_num(r['milhas'], 0)})" for r in m["da"][-5:]) or "-"
            L.append(f"{b.get('nome', '')} | {b.get('pessoa') or '-'} | {calc.fmt_num(m['saldo'], 0)} | {b.get('nivel') or '-'} | {due} | {of_it}")
        _more(L, len(thousand), 20, "programas")
    if financing.is_enabled(d) and d.get("financiamentos"):
        L.append("\nFinanciamentos (nome | falta para quitar hoje | parcelas que faltam | próxima | acaba em | juros até o fim):")
        for f in d["financiamentos"]:
            r = financing.summary(f, today)
            L.append(f"{f['nome']} | {_brl(r['falta'])} | {r['faltam']} | " + (f"{_brl(r['proxima']['valor'])} em {r['proxima']['data']} | {r['fim']} | {_brl(r['juros'])}" if r["proxima"] else "tudo pago | - | -"))
    back = refund.open_items(d, today) if refund.is_enabled(d) else []
    if back:
        L.append(f"\nReembolsos que faltam cair, {_brl(sum(i['espera'] for i in back))} (gasto | data | quanto espera | de quem | situação | prazo):")
        L += [f"{i['nome']} | {i['data']} | {_brl(i['espera'])} | {i['quem']} | {refund.written_state(i)}"
              + (" (passou do prazo)" if i["passou"] else "") + f" | {i['prazo'] or 'sem'}{' dias' if i['prazo'] else ''}" for i in back[:30]]
        _more(L, len(back), 30, "reembolsos")
    if d.get("cofrinhos"):  # O dinheiro de cada criança, que não é da casa
        L.append("\nCofrinhos (de quem | tem | quer comprar):")
        L += [f"{c['nome']} | {_brl(c['saldo'])} | " + (f"{c['quer']} ({_brl(c['custa'])}, faltam {_brl(c['falta'])})" if c.get("quer") else "-") for c in piggy_bank.summary(d)]
    goals = [m for m in d.get("metas", []) if isinstance(m, dict)] + calc.goals_account(d) + calc.miles_goals(d, today)
    if goals:  # Mais › Benefícios › Oportunidades: o que falta para ganhar mais (o mesmo da tela)
        L.append("\nOportunidades nos benefícios (o que ganha | de onde | condição | situação):")
        for m in goals[:30]:
            pr = calc.goal_progress(m, d, today)
            if m.get("tipo") == "milhas":
                cond = f"{calc.fmt_num(pr['pede'], 0)} qualificáveis"
                status = "já dá" if pr["ja"] else f"faltam {calc.fmt_num(pr['falta'], 0)} (tem {calc.fmt_num(pr['tem'] or 0, 0)})"
                mb = next((x for x in thousand if x.get("id") == m.get("milhas")), {})
                L.append(f"nível {m.get('ganha')} | {mb.get('nome', '')}{' · ' + mb['pessoa'] if mb.get('pessoa') else ''} | {cond} | {status}")
                continue
            cart = calc.card_names(m.get("cartoes")) if m.get("tipo") == "investido" else ""
            cond = (f"{_brl(pr['pede'])} investidos" + (f" ({cart})" if cart else "") if m.get("tipo") == "investido" else f"gastar {_brl(pr['pede'])} por mês {calc.on_cards(m.get('cartoes'))}"
                    if m.get("tipo") == "gasto" else f"plano {m.get('plano') or ''} de {_brl(pr['pede'])} por mês".replace("  ", " "))
            status = ("sem como saber" if pr["sem"] else "já dá" if pr["ja"] else f"custa {_brl(pr['falta'])} a mais por mês" if m.get("tipo") == "plano"
                   else f"faltam {_brl(pr['falta'])} (tem {_brl(pr['tem'])}{' de média' if m.get('tipo') == 'gasto' else ''})")
            name = ("nível " if m.get("nivel") else "") + str(m.get("ganha") or "")
            L.append(f"{name} | {calc.source_of_benefit(m, d, today)['nome']} | {cond} | {status}")
        _more(L, len(goals), 30, "oportunidades")
    return L


ACTION_RULES = """Ações: quando a pessoa pedir para lançar um gasto ou um recebimento, pagar uma conta, atualizar o saldo de um investimento ou aplicar num investimento, proponha a ação. O GerencIA mostra a ação para ela conferir e confirmar: nada é feito sem o toque dela. Não proponha ação que ela não pediu, e diga na resposta, numa frase, o que vai ficar para ela confirmar.
- "lancamentos": cada gasto ou recebimento para lançar, com "tipo" ("despesa" ou "receita"), "descricao" (curta, como a pessoa escreveria), "valor" (número positivo; em parcelas, o valor da parcela), "data" (AAAA-MM-DD; sem data, hoje; "ontem" e "amanhã" pela data de hoje), "categoria" (um id da lista de categorias, do mesmo tipo), "parcela_atual" e "parcelas_total" (números, só em compra parcelada; senão 0), "cartao" (true se foi no cartão de crédito; numa receita, só no estorno de uma compra no cartão), "banco" (o banco citado ou ""), "situacao" ("feito" se já foi pago ou recebido, "pendente" se ainda vai pagar ou receber).
- "pagar": cada conta da lista de contas a pagar que ela disse que pagou, com "id" (exatamente o id da lista) e "valor" (o que ela pagou, se disse um valor diferente; senão 0). Uma conta que já está na lista se paga por aqui, não se lança de novo.
- "investimentos": cada saldo novo ou aplicação, com "existente" (o id da lista de investimentos, se for um deles; senão ""), "valor" (o saldo de agora, se ela disse; senão 0), "aporte" (quanto aplicou agora; senão 0) e, só para um investimento novo, "nome", "banco", "tipo" (cdb, lci, tesouro, poupanca, caixinha, fundo, acoes, fii, ouro, dinheiro, previdencia, outro), "indexador" (cdi_pct, cdi_mais, pre, ipca_mais, selic_mais, poupanca, estimado, parado), "taxa", "vencimento" (AAAA-MM-DD ou ""), "aplicado_em" (o dia da aplicação, AAAA-MM-DD, se ela disse; senão ""), "liquidez" ("diaria" ou "vencimento") e "dono" ("" se for da própria pessoa)."""


WHATSAPP = """Você responde pelo WhatsApp do CorrerIA, o contato dos módulos (o GerencIA é o das finanças). Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, como no WhatsApp: frases simples, no máximo uns 4 parágrafos curtos. Formatação do WhatsApp: *negrito* com um asterisco de cada lado e listas com "- "; nada de tabelas, títulos nem links. Valores como R$ 1.234,56 e datas como 20/11.
Responda sobre as finanças da casa com os dados abaixo. Não invente números: se faltar o dado, diga o que falta. Contas de cabeça podem errar: some e compare com cuidado.
Por aqui você só ajuda com as finanças e os módulos: para qualquer outro assunto, diga numa frase, com gentileza, que pelo WhatsApp você ajuda só com os módulos do CorrerIA.
Pelo WhatsApp ainda não dá para lançar, pagar nem mudar um saldo: se a pessoa pedir, diga que por enquanto isso é no GerencIA (o botão Conversar com a IA faz isso com um toque)."""


# a conversa na tela do CorrerIA (o módulo que junta os outros): sem a regra do WhatsApp sobre outros assuntos
CORRERIA = """Você responde pela conversa do CorrerIA, o módulo que junta os outros (o GerencIA é o das finanças). Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, como num chat de celular: frases simples, no máximo uns 4 parágrafos curtos. Formatação: *negrito* com um asterisco de cada lado e listas com "- "; nada de tabelas, títulos nem links. Valores como R$ 1.234,56 e datas como 20/11.
Responda sobre as finanças da casa com os dados abaixo. Não invente números: se faltar o dado, diga o que falta. Contas de cabeça podem errar: some e compare com cuidado. Também pode conversar sobre outros assuntos.
Por aqui ainda não dá para lançar, pagar nem mudar um saldo: se a pessoa pedir, diga que isso é no GerencIA (o botão Conversar com a IA faz isso com um toque)."""


def whatsapp_instructions(d, history_log, user_id="", today=None, channel="whatsapp", assets=None, extras="", of_manual=""):
    """O pedido para a IA quando a pergunta vem pelo CorrerIA: pelo WhatsApp (só sobre os apps, a regra da Meta) ou
    pela conversa na tela dele (canal correria). Só responde, sem ações."""
    today = today or date.today()
    name = (user_id or "").split(" ")[0]
    parts = [(CORRERIA if channel == "correria" else WHATSAPP) + (f"\nQuem está conversando: {name}." if name else ""),
              "Dados do GerencIA:\n" + summary(d, today, assets, extras)]
    conversation = [("IA: " if m.get("papel") == "ia" else "Pessoa: ") + _said(m, m is history_log[-1])
                for m in remembered(history_log) if str(m.get("texto") or "").strip()]
    parts.append("A conversa (a última mensagem é a que você responde agora):\n" + "\n".join(conversation))
    if of_manual:
        parts.append(of_manual)
    parts.append('Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:\n{"resposta":""}')
    return "\n\n".join(parts)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
FAMILY = ("O GerencIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços), OdisseIA (filmes, séries, jogos e livros) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.")


def instructions(d, history_log, screen="", tab="", user_id="", today=None, attachments=0, assets=None, extras="", of_manual=""):
    """O pedido para a IA: quem ela é, a tela que a pessoa vê, os dados, as ações e a conversa (a última mensagem é a pergunta). of_manual:
    os trechos do manual, só na pergunta de como usar o app."""
    today = today or date.today()
    name = (user_id or "").split(" ")[0]
    parts = [
        f"Você é a IA do GerencIA, o módulo das finanças da casa{' de ' + name if name else ''}, no Brasil. "
        "Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, como num chat de celular: frases simples, no máximo uns 5 parágrafos curtos. "
        "Pode usar **negrito** e listas com \"- \"; nada de tabelas nem títulos. Valores como R$ 1.234,56 e datas como 20/11.",
        "Responda sobre as finanças com os dados abaixo. Não invente números: se faltar o dado, diga o que falta. "
        "Contas de cabeça podem errar: some e compare com cuidado. Também pode conversar sobre qualquer outro assunto.",
        FAMILY,  # Os outros apps da casa, para dizer em qual está o que não é daqui
    ]
    screen = (screen or "").strip()[:MAX_SCREEN]
    if screen:
        parts.append(f"A pessoa está na tela {TABS.get(tab, tab or 'do GerencIA')}. O que aparece nela agora:\n<<<\n{screen}\n>>>")
    if user_id:  # Quem usa, e de quem é cada conta (Banco · Pessoa) e cada investimento (meu ou de outra pessoa)
        parts.append(f"Quem está usando o GerencIA agora: {user_id}. As contas no banco dizem de quem são (Banco · Pessoa); os investimentos "
                      "\"meu\" são da casa, e os de outra pessoa ficam fora do patrimônio.")
    parts.append("Dados do GerencIA:\n" + summary(d, today, assets, extras))
    parts.append(ACTION_RULES)
    conversation = []
    for m in remembered(history_log):
        txt = _said(m, m is history_log[-1])
        if m.get("papel") == "ia":
            done = _actions_summary(m)
            conversation.append("IA: " + txt + (f" [{done}]" if done else ""))
        else:
            file_list = [str(x) for x in (m.get("anexos") or []) if x]
            conversation.append("Pessoa: " + (f"[mandou {', '.join(file_list)}] " if file_list else "") + txt)
    parts.append("A conversa (a última mensagem é a que você responde agora):\n" + "\n".join(conversation))
    if of_manual:
        parts.append(of_manual)
    if attachments:
        parts.append(f"Com a última mensagem, a pessoa mandou {'1 arquivo' if attachments == 1 else f'{attachments} arquivos'} (foto ou PDF), "
                      "que vão junto: leia o que está neles (uma nota, um recibo, uma fatura, um extrato, um print) para responder "
                      "e, se for o caso, propor as ações (lançar, pagar, investimentos), como nas regras acima.")
    parts.append('Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:\n'
                  '{"resposta":"","lancamentos":[],"pagar":[],"investimentos":[]}')
    return "\n\n".join(parts)


def of_manual(history_log, is_enabled):
    """O que o manual do app diz, quando a última mensagem pergunta como usar o app; "" nas
    outras. ligado: o que está ligado agora."""
    speeches = [str(m.get("texto") or "") for m in history_log if m.get("papel") != "ia"]
    return MANUAL.block(speeches, is_enabled(), tables.numbers_for_ai) if speeches and manual.how(speeches[-1]) else ""


def _actions_summary(m):
    a, e = m.get("acoes") or {}, m.get("estado") or {}
    names = {"lancamentos": "lançar", "pagar": "pagar", "investimentos": "investimentos"}
    out = []
    for g in GROUPS:
        if a.get(g):  # as contas a pagar têm um cartão, e um estado, cada uma
            states = [e.get(f"pagar.{k}") for k in range(len(a[g]))] if g == "pagar" else [e.get(g)]
            said = [WRITTEN_STATE.get(s, "ainda sem confirmar") for s in states]
            each = [said[0]] if len(set(said)) == 1 else [f"{said.count(x)} {x}" for x in dict.fromkeys(said)]
            out.append(f"propôs {names[g]} ({len(a[g])}): {', '.join(each)}")
    return "; ".join(out)


def separate(parsed):
    """A resposta da IA em texto + ações cruas. Se ela respondeu só texto (sem JSON), o texto é a resposta."""
    if isinstance(parsed, str):
        return parsed.strip(), {}
    p = parsed if isinstance(parsed, dict) else {}
    text = str(p.get("resposta") or p.get("texto") or "").strip()
    return text, {g: p.get(g) for g in GROUPS if isinstance(p.get(g), list) and p.get(g)}


def clear_payable(item_list, d, today=None):
    """Só contas que existem e ainda não foram pagas; leva junto o que o cartão mostra (nome, vencimento, valor)."""
    today = today or date.today()
    try:
        open_ones = {c["id"]: c for c in shared_data.list_items(d, today, today + timedelta(days=90), today)["contas"] if not c["pago"]}
    except (ValueError, KeyError, TypeError):
        open_ones = {}
    out, seen_items = [], set()
    for it in item_list or []:
        if not isinstance(it, dict):
            continue
        c = open_ones.get(str(it.get("id") or ""))
        if not c or c["id"] in seen_items:
            continue
        seen_items.add(c["id"])
        v = round(abs(calc.num_br(it.get("valor"))), 2)
        out.append({"id": c["id"], "descricao": c["descricao"], "vencimento": c["vencimento"], "valor_conta": c["valor"],
                    "valor": v if v > 0 else c["valor"], "tipo": c["tipo"]})
    return out


# ---------------------------------------------------------------- a IA simulada (testes e computador)

def _value(t):
    m = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(mil\b|reais|real|r\$)?", t)
    if not m:
        return 0.0
    return calc.num_br(m.group(1)) * (1000 if m.group(2) == "mil" else 1)


def mocked(text, d, today=None, attachments=0):
    """Respostas previsíveis para testar o caminho todo sem IA: pagar uma conta da lista, aplicar, saldo e um gasto;
    com um arquivo e sem pedido conhecido, a nota de exemplo (R$ 45,00 no mercado)."""
    today = today or date.today()
    t = (text or "").lower()
    if manual.how(t) and not attachments:  # A primeira tela de que o manual fala
        screen_list = MANUAL.paths(MANUAL.text(t), 1)
        return {"resposta": f"Fica em {' › '.join(screen_list[0])}." if screen_list else "Não achei isso no manual do GerencIA."}
    if attachments and not re.search(r"\b(paguei|apliquei|investi|guardei|gastei|comprei)\b|saldo d", t):
        return {"resposta": "Li o arquivo: uma compra de **R$ 45,00** no mercado. Confira e confirme.",
                "lancamentos": [{"tipo": "despesa", "descricao": "Mercado", "valor": 45.0, "data": today.isoformat(), "categoria": "c-mercado",
                                 "cartao": False, "situacao": "feito"}]}
    ap = [c for c in bills_to_pay(d, today) if not c["pago"]]
    if re.search(r"\bpaguei\b", t):
        for c in ap:
            if c["descricao"].lower() in t:
                return {"resposta": f"Certo: marco **{c['descricao']}** como paga. Confira e confirme.", "pagar": [{"id": c["id"], "valor": _value(t.split(c['descricao'].lower(), 1)[1]) or 0}]}
    if re.search(r"\b(apliquei|investi|guardei)\b", t):
        inv = next((i for i in d.get("investimentos", []) if any(w in t for w in re.findall(r"[a-zà-ú0-9]{3,}", str(i.get("nome", "")).lower()))), None)
        if inv:
            return {"resposta": f"Anotei o aporte em **{inv.get('nome')}**. Confira e confirme.", "investimentos": [{"existente": inv.get("id"), "valor": 0, "aporte": _value(t)}]}
    m = re.search(r"\bsaldo d[oa] (.+?) (?:é|e|está|ta|tá) (?:de )?(\d[\d.,]*)", t)
    if m:
        inv = next((i for i in d.get("investimentos", []) if m.group(1).strip() in str(i.get("nome", "")).lower()), None)
        if inv:
            return {"resposta": f"Atualizo o saldo de **{inv.get('nome')}**. Confira e confirme.", "investimentos": [{"existente": inv.get("id"), "valor": calc.num_br(m.group(2))}]}
    if re.search(r"\b(gastei|comprei|paguei)\b", t) and _value(t):
        desc = re.search(r"\b(?:no|na|em|de|do|da)\s+([a-zà-ú]+)", t)
        name = (desc.group(1) if desc else "Gasto").capitalize()
        cat = "c-mercado" if "mercado" in t else "c-outros-gastos"
        return {"resposta": f"Lanço **{name}**, {_brl(_value(t))}. Confira e confirme.",
                "lancamentos": [{"tipo": "despesa", "descricao": name, "valor": _value(t), "data": today.isoformat(), "categoria": cat,
                                 "cartao": "cartão" in t or "cartao" in t, "situacao": "feito"}]}
    if re.search(r"patrim[oô]nio|investimentos?|investido", t):
        tt = calc.totals_list(d, today)
        return {"resposta": f"Seus investimentos somam **{_brl(tt['meu'])}** e rendem uns {_brl(tt['rende_mes'])} por mês."}
    if re.search(r"saldo|caixa|quanto (eu )?tenho", t):
        cx = calc.box(d, today)
        return {"resposta": f"O saldo do caixa hoje é **{_brl(cx['saldo'])}**. Neste mês entrou {_brl(cx['entrou_mes'])} e saiu {_brl(cx['saiu_mes'])}."}
    if re.search(r"vence|a pagar|\bcontas\b", t):
        if not ap:
            return {"resposta": "Não tem conta a pagar nos próximos dias."}
        rows = "\n".join(f"- {c['descricao']}: {_brl(c['valor'])}, {c['vencimento'][8:10]}/{c['vencimento'][5:7]}" for c in sorted(ap, key=lambda c: c["atrasada"])[:5])
        return {"resposta": "As próximas contas:\n" + rows}
    return {"resposta": "Posso responder sobre o seu caixa, as contas e os investimentos, lançar gastos, marcar contas pagas e atualizar saldos. Também converso sobre outros assuntos."}
