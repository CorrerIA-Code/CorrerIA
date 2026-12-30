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
from services.house_goods import frase_aviso
from services import free_trials
from services import hourly_salary
from services import investment_tax
from data import tables
from integrations import shared_data
from shared import manual
from services import refund

MAX_GUARDADAS = 60   # mensagens que ficam guardadas
MAX_HISTORICO = 16   # as últimas que vão para a IA, para ela lembrar da conversa
MAX_TEXTO = 2000     # uma mensagem da pessoa
MAX_TELA = 3000      # o texto da tela que a pessoa está vendo
MAX_RESPOSTA = 4000
MANUAL = manual.Manual("GerencIA")  # O DOCS.md, para o «Como faço para…?»
GRUPOS = ("lancamentos", "investimentos", "pagar")
ESTADOS = ("feito", "dispensado")
DIAS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")
ABAS = {"inicio": "Agora", "caixa": "Caixa", "investimentos": "Investimentos", "mais": "Mais"}


def uid():
    return secrets.token_hex(6)


def agora():
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- a conversa guardada

class Conversa:
    """As mensagens: {id, papel: "eu" | "ia", texto, em, fala?, acoes?: {lancamentos, investimentos, pagar}, estado?: {grupo: feito|dispensado}}."""

    def __init__(self, abrir, gravar):
        self.abrir, self.gravar = abrir, gravar  # Abrir e gravar({mensagens}), no banco do server.py
        self.trava = threading.Lock()

    def ler(self):
        try:
            d = self.abrir()
        except (OSError, ValueError):
            return []
        m = d.get("mensagens") if isinstance(d, dict) else None
        return [x for x in m if isinstance(x, dict) and x.get("papel") in ("eu", "ia")] if isinstance(m, list) else []

    def salvar(self, mensagens):
        mensagens = mensagens[-MAX_GUARDADAS:]
        self.gravar({"mensagens": mensagens})
        return mensagens

    def acrescentar(self, *novas):
        with self.trava:
            return self.salvar(self.ler() + list(novas))

    def limpar(self):
        with self.trava:
            return self.salvar([])

    def marcar(self, mid, chave, estado):
        """Uma ação confirmada (feito) ou deixada de lado (dispensado): o cartão dela muda na conversa.
        chave: "lancamentos" e "investimentos" (um cartão para o grupo) ou "pagar.<n>" (um cartão por conta)."""
        m_ch = re.fullmatch(r"(lancamentos|investimentos)|pagar\.(\d{1,2})", str(chave or ""))
        if not m_ch or estado not in ESTADOS:
            raise ValueError("Ação inválida.")
        grupo = m_ch.group(1) or "pagar"
        with self.trava:
            msgs = self.ler()
            m = next((x for x in msgs if x.get("id") == mid and x.get("papel") == "ia"), None)
            lista = (m.get("acoes") or {}).get(grupo) if m else None
            if not lista or (m_ch.group(2) is not None and int(m_ch.group(2)) >= len(lista)):
                raise LookupError("Essa mensagem não está mais na conversa.")
            m.setdefault("estado", {})[chave] = estado
            return self.salvar(msgs)


# ---------------------------------------------------------------- o que a IA sabe dos dados

def _brl(v):
    return calc.fmt_brl(v)


def contas_a_pagar(d, hoje):
    """Do jeito do CronologIA (o mesmo id serve para pagar): atrasadas dos últimos 2 meses e as dos próximos 45 dias."""
    try:
        return shared_data.listar(d, hoje, hoje + timedelta(days=45), hoje)["contas"]
    except (ValueError, KeyError, TypeError):
        return []


def _mais(L, total, mostrados, o_que):
    """Uma lista cortada diz quantos ficaram de fora, para a IA não responder como se fossem todos."""
    if total > mostrados:
        L.append(f"… e mais {total - mostrados} {o_que} que não couberam aqui (são {total} ao todo).")


def resumo(d, hoje=None, bens=None, extras=""):
    """bens: os bens da casa do InventarIA, como a tela (o bens_estado do apps.py); sem eles, só os daqui. extras: o que o servidor junta da tela
    (as dicas, as oportunidades de investimento e as promoções)."""
    hoje = hoje or date.today()
    contas = calc.mapa_contas(d)
    cats = {c.get("id"): c.get("nome", "") for c in d.get("categorias", [])}
    L = [f"Hoje é {DIAS[hoje.weekday()]}, {hoje:%d/%m/%Y}."]

    if contas:
        L.append("\nContas no banco (id | banco · pessoa | cartão de crédito):")
        for cid, c in contas.items():
            cart = f"cartão, fecha dia {c.get('fechamento')}, vence dia {c.get('vencimento')}" if c.get("cartao") else "sem cartão"
            if c.get("debito") is False:
                cart += "; sem cartão de débito (só Pix)"
            if c.get("debito_global"):
                cart += f"; cartão de débito global em {c['debito_global']}" + (  # Com o adicional
                    (" com adicional" + (f" para {c['debito_global_para']}" if c.get("debito_global_para") else "")) if c.get("debito_global_adicional") else "")
            if c.get("credito_global"):
                cart += f"; cartão de crédito global em {c['credito_global']}" + (
                    (" com adicional" + (f" para {c['credito_global_para']}" if c.get("credito_global_para") else "")) if c.get("credito_global_adicional") else "")
            L.append(f"{cid} | {calc.nome_conta(c) or c.get('banco_nome', '')} | {cart}")

    cx = calc.caixa(d, hoje)
    L.append(f"\nCaixa: saldo de hoje {_brl(cx['saldo'])}. Neste mês: entrou {_brl(cx['entrou_mes'])}, saiu {_brl(cx['saiu_mes'])}, "
             f"a receber {_brl(cx['a_receber_mes'])}, a pagar {_brl(cx['a_pagar_mes'])}. Atrasado: {_brl(cx['atrasado'])}.")
    m = calc.ate_mesmo_dia(d, hoje)  # A linha do alto do Caixa
    if m:
        como = f"{calc.fmt_brl(abs(m['dif']), 0)} a {'mais' if m['dif'] > 0 else 'menos'}" if m["dif"] else "o mesmo"
        L.append(f"Gastos de {hourly_salary.nome_mes(m['mes'])} até o dia {m['dia']} (pela data da compra): {_brl(m['atual'])}, {como} que em "
                 f"{hourly_salary.nome_mes(m['antes'])} até o mesmo dia ({_brl(m['anterior'])}).")
    lim = calc.limites_do_mes(d, hoje)  # O Limite por mês das categorias
    if lim:
        L.append("\nLimite por mês das categorias (categoria | gasto neste mês, pela data da compra | limite):")
        L += [f"{x['nome']} | {_brl(x['gasto'])} | {_brl(x['limite'])}" for x in lim]

    ap = contas_a_pagar(d, hoje)
    if ap:
        L.append("\nContas a pagar (id | descrição | valor | vencimento | situação):")
        for c in ap[:60]:
            sit = "paga" if c["pago"] else "ATRASADA" if c.get("atrasada") else "a pagar"
            L.append(f"{c['id']} | {c['descricao']} | {_brl(c['valor'])} | {c['vencimento']} | {sit}")
        _mais(L, len(ap), 60, "contas")

    desde = (hoje - timedelta(days=45)).isoformat()
    lanc = sorted((l for l in d.get("lancamentos", []) if not l.get("pulado") and str(l.get("data") or "") >= desde),
                  key=lambda l: str(l.get("data") or ""), reverse=True)
    if lanc:
        L.append("\nLançamentos dos últimos 45 dias e os já lançados para a frente (data | tipo | descrição | valor | categoria | situação | conta):")
        for l in lanc[:80]:
            rec, est = l.get("tipo") == "receita", calc.estorno(l)
            sit = (("descontado" if est else "recebido" if rec else "pago") if l.get("pago")
                   else ("a descontar" if est else "a receber" if rec else "a pagar"))
            conta = calc.nome_conta(contas.get(l.get("conta"))) + (" (cartão)" if l.get("cartao") else "")
            tipo = "aporte" if l.get("aporte") else "estorno" if est else "recebimento" if rec else "gasto"
            # A parcela, os descontos (de um salário bruto) e a observação, como a tela mostra
            mais = [f"parcela {l['parcela']}" if l.get("parcela") else "",
                    "descontos: " + ", ".join(f"{x.get('descricao') or 'desconto'} {_brl(x['valor'])}" for x in calc.descontos_de(l)) if calc.descontos_de(l) else "",
                    f"obs: {' '.join(str(l['obs']).split())[:120]}" if l.get("obs") else ""]
            mais = "; ".join(x for x in mais if x)
            L.append(f"{l.get('data')} | {tipo} | {l.get('descricao', '')} | {_brl(calc.num(l.get('valor')))} | {cats.get(l.get('categoria'), '')} | {sit} | {conta}" + (f" | {mais}" if mais else ""))
        _mais(L, len(lanc), 80, "lançamentos (os mais antigos)")

    # Os últimos 12 meses (o que entrou e o que saiu de cada um, pela data)
    meses = []
    for k in range(12):
        ym = calc._data_mes(hoje.year, hoje.month - k, 1).isoformat()[:7]
        ent = sai = 0.0
        for l in calc.ocorrencias_da_data(d, ym):
            if l.get("ajuste") or l.get("pulado"):
                continue
            v = calc.num(l.get("valor"))
            if calc.estorno(l):
                sai -= v
            elif l.get("tipo") == "receita":
                ent += v
            else:
                sai += v
        ent, sai = calc.sem_negativo(ent, sai)
        if ent or sai:
            meses.append(f"{ym[5:7]}/{ym[:4]} | {_brl(ent)} | {_brl(sai)} | {_brl(ent - sai)}")
    if meses:
        L.append("\nMeses, do mais novo (mês | entrou | saiu | sobrou; inclui o que ainda vai ser pago ou recebido):")
        L += meses

    fixos = [r for r in d.get("recorrencias", []) if not r.get("fim") or str(r.get("fim")) >= hoje.isoformat()[:7]]
    if fixos:
        L.append("\nFixos (descrição | tipo | valor | quando | categoria):")
        for r in fixos[:40]:
            quando = calc.quando_fixo(r)
            if calc.meses_fixo(r) not in (1, 12):  # Sem o começo, não dá para saber em que mês cai o de 3 em 3
                quando += f", desde {str(r.get('inicio') or '')[5:7]}/{str(r.get('inicio') or '')[:4]}"
            if calc.fds_de(r):
                quando += f" ({calc.FDS_TXT[calc.fds_de(r)]})"
            if r.get("gratis") and free_trials.acaba(r):
                quando += f", em teste grátis até {free_trials.acaba(r):%d/%m/%Y}"
            tipo = "aporte" if r.get("aporte") else "recebimento" if r.get("tipo") == "receita" else "gasto"
            L.append(f"{r.get('descricao', '')} | {tipo} | {_brl(calc.num(r.get('valor')))} | {quando} | {cats.get(r.get('categoria'), '')}")
        _mais(L, len(fixos), 40, "fixos")
    e = hourly_salary.estado(d, hoje)
    if e["pronto"]:  # O Salário por hora
        L.append(f"\nSalário por hora ({e['fixo_nome']}, {_brl(e['valor'])} a hora): em {hourly_salary.nome_mes(e['mes'])}, {hourly_salary.fmt_h(e['horas'])} h "
                 f"lançadas em {e['uteis']} de {e['uteis_mes']} dias úteis; previsão de {hourly_salary.fmt_h(e['previsao'])} h, {_brl(e['projetado'])} "
                 f"no salário que entra em {e['entra']}.")

    invs = d.get("investimentos", [])
    if invs:
        bancos = {b.get("id"): b.get("nome", "") for b in d.get("bancos", [])}
        ind, corrigir = d.get("indices", {}), calc.corrige_valores(d)
        L.append("\nInvestimentos (id | nome | banco | de quem | valor hoje | rendimento | vencimento | liquidez | imposto de renda):")
        for i in invs[:80]:
            de = "meu" if i.get("titular") != "terceiros" else (i.get("terceiro") or "terceiros")
            L.append(f"{i.get('id')} | {i.get('nome', '')} | {bancos.get(i.get('banco'), '')} | {de} | {_brl(calc.valor_hoje(i, ind, corrigir, hoje))} | "
                     f"{calc.rotulo_taxa(i)} | {i.get('vencimento') or '-'} | {'diária' if i.get('liquidez') == 'diaria' else 'no vencimento'} | "
                     f"{investment_tax.brief(investment_tax.tax_bands(i, hoje))}")
        _mais(L, len(invs), 80, "investimentos (os totais abaixo contam todos)")
        ix = d.get("indices", {})
        L.append(f"Índices ao ano: CDI {calc.fmt_pct(ix.get('cdi', 0))}%, Selic {calc.fmt_pct(ix.get('selic', 0))}%, IPCA {calc.fmt_pct(ix.get('ipca', 0))}%.")
    casa = bens.get("hoje") or 0 if isinstance(bens, dict) and bens.get("ok") and bens.get("n") and d.get("ajustes", {}).get("bens") is not False else 0
    if invs or casa:
        # O patrimônio da tela (o placar do Agora): só o seu, investido mais os bens (os do InventarIA com o valor de hoje)
        p = calc.patrimonio(d, hoje, casa)
        L.append(f"Patrimônio (como na tela; o dinheiro de outras pessoas fica fora): {_brl(p['patrimonio'])} = investido "
                 f"{_brl(p['investido'])} + bens {_brl(p['bens'])}" + (f" - o que falta dos financiamentos {_brl(p['falta_pagar'])}" if p["falta_pagar"] else "")
                 + (f" (os bens da casa do InventarIA, com o valor de hoje: {_brl(p['bens_da_casa'])}, {bens.get('n')} itens)" if casa else "")
                 + f". De outras pessoas: {_brl(p['de_outras_pessoas'])}. Os investimentos rendem uns {_brl(p['rende_mes'])} por mês, antes do IR.")
        if d.get("ajustes", {}).get("bens") is not False and frase_aviso(bens):
            L.append(frase_aviso(bens))

    if invs:
        # A Evolução sem aportes (as taxas de hoje, antes do IR): quanto os seus investimentos e bens valem à frente
        ind_, corr_ = d.get("indices", {}), calc.corrige_valores(d)
        meus_ = [i for i in invs if i.get("titular") != "terceiros"]
        if meus_:
            em = {a: sum(calc.valor_em(i, ind_, a, corr_, hoje) for i in meus_) for a in (1, 5, 10)}
            L.append(f"Projeção dos seus investimentos e bens daqui (sem aportes, antes do IR, com as taxas de hoje): em 1 ano {_brl(em[1])}, "
                     f"em 5 anos {_brl(em[5])}, em 10 anos {_brl(em[10])}.")

    L += beneficios_linhas(d, hoje)

    L.append("\n" + investment_tax.describe_table())
    if extras:
        L.append("\n" + extras.strip())
    if cats:
        L.append("\nCategorias (id: nome, tipo): " + "; ".join(f"{c.get('id')}: {c.get('nome', '')}, {c.get('tipo', 'despesa')}" for c in d.get("categorias", [])))
    return "\n".join(L)


def beneficios_linhas(d, hoje):
    """Mais › Benefícios no texto (o resumo e a ferramenta beneficios do CorrerIA): os benefícios com o que
     sobra, as milhas e as oportunidades dos benefícios."""
    L = []
    outros_b = [b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("tipo") != "milhas"]
    if outros_b:  # Mais › Benefícios: as salas VIP, os créditos e as vantagens
        L.append("\nBenefícios (nome | de onde | o que é | situação):")
        for b in outros_b[:30]:
            cb = calc.ciclo_beneficio(b, hoje)
            if b.get("tipo") == "vantagem":
                sit = "vantagem"
            elif b.get("tipo") == "saldo":
                sit = f"sobra {_brl(cb['restante'] or 0)} de {_brl(calc.num(b.get('total')))}"
            else:
                sit = f"sobram {calc.fmt_num(cb['restante'] or 0, 0)} de {calc.fmt_num(calc.num(b.get('total')), 0)}"
            sit += (f", até {cb['ate']}" if cb.get("ate") else "") + (" (vencido)" if cb.get("vencido") else "")
            L.append(f"{b.get('nome', '')} | {calc.origem_beneficio(b, d, hoje)['nome']} | {' '.join(str(b.get('descricao') or '').split())[:120] or '-'} | {sit}")

    mil = [b for b in d.get("beneficios", []) if isinstance(b, dict) and b.get("tipo") == "milhas"]
    if mil:  # Mais › Benefícios › Milhas: o saldo de hoje, o nível, o que vence e o que dá para trocar
        L.append("\nMilhas (programa | de quem | saldo | nível | vencem | trocas que já dão):")
        for b in mil[:20]:
            m = calc.milhas_de(b, hoje)
            vence = f"{calc.fmt_num(m['vence']['qtd'], 0)} em {m['vence']['data']}" if m["vence"] else "-"
            da = "; ".join(f"{r['nome']} ({calc.fmt_num(r['milhas'], 0)})" for r in m["da"][-5:]) or "-"
            L.append(f"{b.get('nome', '')} | {b.get('pessoa') or '-'} | {calc.fmt_num(m['saldo'], 0)} | {b.get('nivel') or '-'} | {vence} | {da}")
    if financing.ligado(d) and d.get("financiamentos"):
        L.append("\nFinanciamentos (nome | falta para quitar hoje | parcelas que faltam | próxima | acaba em | juros até o fim):")
        for f in d["financiamentos"]:
            r = financing.resumo(f, hoje)
            L.append(f"{f['nome']} | {_brl(r['falta'])} | {r['faltam']} | " + (f"{_brl(r['proxima']['valor'])} em {r['proxima']['data']} | {r['fim']} | {_brl(r['juros'])}" if r["proxima"] else "tudo pago | - | -"))
    volta = refund.abertos(d, hoje) if refund.ligado(d) else []
    if volta:
        L.append(f"\nReembolsos que faltam cair, {_brl(sum(i['espera'] for i in volta))} (gasto | data | quanto espera | de quem | situação | prazo):")
        L += [f"{i['nome']} | {i['data']} | {_brl(i['espera'])} | {i['quem']} | {refund.estado_escrito(i)}"
              + (" (passou do prazo)" if i["passou"] else "") + f" | {i['prazo'] or 'sem'}{' dias' if i['prazo'] else ''}" for i in volta[:30]]
    if d.get("cofrinhos"):  # O dinheiro de cada criança, que não é da casa
        L.append("\nCofrinhos (de quem | tem | quer comprar):")
        L += [f"{c['nome']} | {_brl(c['saldo'])} | " + (f"{c['quer']} ({_brl(c['custa'])}, faltam {_brl(c['falta'])})" if c.get("quer") else "-") for c in piggy_bank.resumo(d)]
    metas = [m for m in d.get("metas", []) if isinstance(m, dict)] + calc.metas_conta(d) + calc.metas_milhas(d, hoje)
    if metas:  # Mais › Benefícios › Oportunidades: o que falta para ganhar mais (o mesmo da tela)
        L.append("\nOportunidades nos benefícios (o que ganha | de onde | condição | situação):")
        for m in metas[:30]:
            pr = calc.progresso_meta(m, d, hoje)
            if m.get("tipo") == "milhas":
                cond = f"{calc.fmt_num(pr['pede'], 0)} qualificáveis"
                sit = "já dá" if pr["ja"] else f"faltam {calc.fmt_num(pr['falta'], 0)} (tem {calc.fmt_num(pr['tem'] or 0, 0)})"
                mb = next((x for x in mil if x.get("id") == m.get("milhas")), {})
                L.append(f"nível {m.get('ganha')} | {mb.get('nome', '')}{' · ' + mb['pessoa'] if mb.get('pessoa') else ''} | {cond} | {sit}")
                continue
            cart = calc.nome_cartoes(m.get("cartoes")) if m.get("tipo") == "investido" else ""
            cond = (f"{_brl(pr['pede'])} investidos" + (f" ({cart})" if cart else "") if m.get("tipo") == "investido" else f"gastar {_brl(pr['pede'])} por mês {calc.no_cartoes(m.get('cartoes'))}"
                    if m.get("tipo") == "gasto" else f"plano {m.get('plano') or ''} de {_brl(pr['pede'])} por mês".replace("  ", " "))
            sit = ("sem como saber" if pr["sem"] else "já dá" if pr["ja"] else f"custa {_brl(pr['falta'])} a mais por mês" if m.get("tipo") == "plano"
                   else f"faltam {_brl(pr['falta'])} (tem {_brl(pr['tem'])}{' de média' if m.get('tipo') == 'gasto' else ''})")
            nome = ("nível " if m.get("nivel") else "") + str(m.get("ganha") or "")
            L.append(f"{nome} | {calc.origem_beneficio(m, d, hoje)['nome']} | {cond} | {sit}")
    return L


REGRAS_ACOES = """Ações: quando a pessoa pedir para lançar um gasto ou um recebimento, pagar uma conta, atualizar o saldo de um investimento ou aplicar num investimento, proponha a ação. O GerencIA mostra a ação para ela conferir e confirmar: nada é feito sem o toque dela. Não proponha ação que ela não pediu, e diga na resposta, numa frase, o que vai ficar para ela confirmar.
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


def instrucoes_whatsapp(d, historico, usuario="", hoje=None, canal="whatsapp", bens=None, extras="", do_manual=""):
    """O pedido para a IA quando a pergunta vem pelo CorrerIA: pelo WhatsApp (só sobre os apps, a regra da Meta) ou
    pela conversa na tela dele (canal correria). Só responde, sem ações."""
    hoje = hoje or date.today()
    nome = (usuario or "").split(" ")[0]
    partes = [(CORRERIA if canal == "correria" else WHATSAPP) + (f"\nQuem está conversando: {nome}." if nome else ""),
              "Dados do GerencIA:\n" + resumo(d, hoje, bens, extras)]
    conversa = [("IA: " if m.get("papel") == "ia" else "Pessoa: ") + str(m.get("texto") or "").strip()[:MAX_TEXTO]
                for m in historico[-MAX_HISTORICO:] if str(m.get("texto") or "").strip()]
    partes.append("A conversa (a última mensagem é a que você responde agora):\n" + "\n".join(conversa))
    if do_manual:
        partes.append(do_manual)
    partes.append('Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:\n{"resposta":""}')
    return "\n\n".join(partes)


# O contexto da família, igual em todos os apps: a IA só vê os dados daqui e diz em qual app está o resto
FAMILIA = ("O GerencIA é um dos módulos do CorrerIA, cada um com o seu assunto: ResolvIA (listas de tarefas), CronologIA (agenda, rotinas, remédios e recompensas), GerencIA (finanças: caixa, contas, cartões, investimentos, metas e benefícios), InventarIA (inventário da casa: itens, garantias, notas, manuais, consumíveis e bens), MemorIA (blocos de anotações), EconomIA (lista de compras e preços) e CorrerIA (os módulos no WhatsApp e em outras IAs). Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar.")


def instrucoes(d, historico, tela="", aba="", usuario="", hoje=None, anexos=0, bens=None, extras="", do_manual=""):
    """O pedido para a IA: quem ela é, a tela que a pessoa vê, os dados, as ações e a conversa (a última mensagem é a pergunta). do_manual:
    os trechos do manual, só na pergunta de como usar o app."""
    hoje = hoje or date.today()
    nome = (usuario or "").split(" ")[0]
    partes = [
        f"Você é a IA do GerencIA, o módulo das finanças da casa{' de ' + nome if nome else ''}, no Brasil. "
        "Converse em português do Brasil, com todos os acentos e o ç (você, às, não, alimentação), curto e direto, como num chat de celular: frases simples, no máximo uns 5 parágrafos curtos. "
        "Pode usar **negrito** e listas com \"- \"; nada de tabelas nem títulos. Valores como R$ 1.234,56 e datas como 20/11.",
        "Responda sobre as finanças com os dados abaixo. Não invente números: se faltar o dado, diga o que falta. "
        "Contas de cabeça podem errar: some e compare com cuidado. Também pode conversar sobre qualquer outro assunto.",
        FAMILIA,  # Os outros apps da casa, para dizer em qual está o que não é daqui
    ]
    tela = (tela or "").strip()[:MAX_TELA]
    if tela:
        partes.append(f"A pessoa está na tela {ABAS.get(aba, aba or 'do GerencIA')}. O que aparece nela agora:\n<<<\n{tela}\n>>>")
    if usuario:  # Quem usa, e de quem é cada conta (Banco · Pessoa) e cada investimento (meu ou de outra pessoa)
        partes.append(f"Quem está usando o GerencIA agora: {usuario}. As contas no banco dizem de quem são (Banco · Pessoa); os investimentos "
                      "\"meu\" são da casa, e os de outra pessoa ficam fora do patrimônio.")
    partes.append("Dados do GerencIA:\n" + resumo(d, hoje, bens, extras))
    partes.append(REGRAS_ACOES)
    conversa = []
    for m in historico[-MAX_HISTORICO:]:
        txt = str(m.get("texto") or "").strip()
        if m.get("papel") == "ia":
            feitos = _resumo_acoes(m)
            conversa.append("IA: " + txt + (f" [{feitos}]" if feitos else ""))
        else:
            arqs = [str(x) for x in (m.get("anexos") or []) if x]
            conversa.append("Pessoa: " + (f"[mandou {', '.join(arqs)}] " if arqs else "") + txt)
    partes.append("A conversa (a última mensagem é a que você responde agora):\n" + "\n".join(conversa))
    if do_manual:
        partes.append(do_manual)
    if anexos:
        partes.append(f"Com a última mensagem, a pessoa mandou {'1 arquivo' if anexos == 1 else f'{anexos} arquivos'} (foto ou PDF), "
                      "que vão junto: leia o que está neles (uma nota, um recibo, uma fatura, um extrato, um print) para responder "
                      "e, se for o caso, propor as ações (lançar, pagar, investimentos), como nas regras acima.")
    partes.append('Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:\n'
                  '{"resposta":"","lancamentos":[],"pagar":[],"investimentos":[]}')
    return "\n\n".join(partes)


def do_manual(historico, ligado):
    """O que o manual do app diz, quando a última mensagem pergunta como usar o app; "" nas
    outras. ligado: o que está ligado agora."""
    falas = [str(m.get("texto") or "") for m in historico if m.get("papel") != "ia"]
    return MANUAL.bloco(falas, ligado(), tables.numbers_for_ai) if falas and manual.como(falas[-1]) else ""


def _resumo_acoes(m):
    a, e = m.get("acoes") or {}, m.get("estado") or {}
    nomes = {"lancamentos": "lançar", "pagar": "pagar", "investimentos": "investimentos"}
    out = []
    for g in GRUPOS:
        if a.get(g):
            est = {"feito": "confirmado", "dispensado": "deixado de lado"}.get(e.get(g), "ainda sem confirmar")
            out.append(f"propôs {nomes[g]} ({len(a[g])}): {est}")
    return "; ".join(out)


def separar(parsed):
    """A resposta da IA em texto + ações cruas. Se ela respondeu só texto (sem JSON), o texto é a resposta."""
    if isinstance(parsed, str):
        return parsed.strip()[:MAX_RESPOSTA], {}
    p = parsed if isinstance(parsed, dict) else {}
    texto = str(p.get("resposta") or p.get("texto") or "").strip()[:MAX_RESPOSTA]
    return texto, {g: p.get(g) for g in GRUPOS if isinstance(p.get(g), list) and p.get(g)}


def limpar_pagar(lista, d, hoje=None):
    """Só contas que existem e ainda não foram pagas; leva junto o que o cartão mostra (nome, vencimento, valor)."""
    hoje = hoje or date.today()
    try:
        abertas = {c["id"]: c for c in shared_data.listar(d, hoje - timedelta(days=62), hoje + timedelta(days=90), hoje)["contas"] if not c["pago"]}
    except (ValueError, KeyError, TypeError):
        abertas = {}
    out, vistos = [], set()
    for it in (lista or [])[:20]:
        if not isinstance(it, dict):
            continue
        c = abertas.get(str(it.get("id") or ""))
        if not c or c["id"] in vistos:
            continue
        vistos.add(c["id"])
        v = round(abs(calc.num_br(it.get("valor"))), 2)
        out.append({"id": c["id"], "descricao": c["descricao"], "vencimento": c["vencimento"], "valor_conta": c["valor"],
                    "valor": v if v > 0 else c["valor"], "tipo": c["tipo"]})
    return out


# ---------------------------------------------------------------- a IA simulada (testes e computador)

def _valor(t):
    m = re.search(r"(\d+(?:[.,]\d{1,2})?)\s*(mil\b|reais|real|r\$)?", t)
    if not m:
        return 0.0
    return calc.num_br(m.group(1)) * (1000 if m.group(2) == "mil" else 1)


def simulado(texto, d, hoje=None, anexos=0):
    """Respostas previsíveis para testar o caminho todo sem IA: pagar uma conta da lista, aplicar, saldo e um gasto;
    com um arquivo e sem pedido conhecido, a nota de exemplo (R$ 45,00 no mercado)."""
    hoje = hoje or date.today()
    t = (texto or "").lower()
    if manual.como(t) and not anexos:  # A primeira tela de que o manual fala
        telas = MANUAL.caminhos(MANUAL.texto(t), 1)
        return {"resposta": f"Fica em {' › '.join(telas[0])}." if telas else "Não achei isso no manual do GerencIA."}
    if anexos and not re.search(r"\b(paguei|apliquei|investi|guardei|gastei|comprei)\b|saldo d", t):
        return {"resposta": "Li o arquivo: uma compra de **R$ 45,00** no mercado. Confira e confirme.",
                "lancamentos": [{"tipo": "despesa", "descricao": "Mercado", "valor": 45.0, "data": hoje.isoformat(), "categoria": "c-mercado",
                                 "cartao": False, "situacao": "feito"}]}
    ap = [c for c in contas_a_pagar(d, hoje) if not c["pago"]]
    if re.search(r"\bpaguei\b", t):
        for c in ap:
            if c["descricao"].lower() in t:
                return {"resposta": f"Certo: marco **{c['descricao']}** como paga. Confira e confirme.", "pagar": [{"id": c["id"], "valor": _valor(t.split(c['descricao'].lower(), 1)[1]) or 0}]}
    if re.search(r"\b(apliquei|investi|guardei)\b", t):
        inv = next((i for i in d.get("investimentos", []) if any(w in t for w in re.findall(r"[a-zà-ú0-9]{3,}", str(i.get("nome", "")).lower()))), None)
        if inv:
            return {"resposta": f"Anotei o aporte em **{inv.get('nome')}**. Confira e confirme.", "investimentos": [{"existente": inv.get("id"), "valor": 0, "aporte": _valor(t)}]}
    m = re.search(r"\bsaldo d[oa] (.+?) (?:é|e|está|ta|tá) (?:de )?(\d[\d.,]*)", t)
    if m:
        inv = next((i for i in d.get("investimentos", []) if m.group(1).strip() in str(i.get("nome", "")).lower()), None)
        if inv:
            return {"resposta": f"Atualizo o saldo de **{inv.get('nome')}**. Confira e confirme.", "investimentos": [{"existente": inv.get("id"), "valor": calc.num_br(m.group(2))}]}
    if re.search(r"\b(gastei|comprei|paguei)\b", t) and _valor(t):
        desc = re.search(r"\b(?:no|na|em|de|do|da)\s+([a-zà-ú]+)", t)
        nome = (desc.group(1) if desc else "Gasto").capitalize()
        cat = "c-mercado" if "mercado" in t else "c-outros-gastos"
        return {"resposta": f"Lanço **{nome}**, {_brl(_valor(t))}. Confira e confirme.",
                "lancamentos": [{"tipo": "despesa", "descricao": nome, "valor": _valor(t), "data": hoje.isoformat(), "categoria": cat,
                                 "cartao": "cartão" in t or "cartao" in t, "situacao": "feito"}]}
    if re.search(r"patrim[oô]nio|investimentos?|investido", t):
        tt = calc.totais(d, hoje)
        return {"resposta": f"Seus investimentos somam **{_brl(tt['meu'])}** e rendem uns {_brl(tt['rende_mes'])} por mês."}
    if re.search(r"saldo|caixa|quanto (eu )?tenho", t):
        cx = calc.caixa(d, hoje)
        return {"resposta": f"O saldo do caixa hoje é **{_brl(cx['saldo'])}**. Neste mês entrou {_brl(cx['entrou_mes'])} e saiu {_brl(cx['saiu_mes'])}."}
    if re.search(r"vence|a pagar|\bcontas\b", t):
        if not ap:
            return {"resposta": "Não tem conta a pagar nos próximos dias."}
        linhas = "\n".join(f"- {c['descricao']}: {_brl(c['valor'])}, {c['vencimento'][8:10]}/{c['vencimento'][5:7]}" for c in ap[:5])
        return {"resposta": "As próximas contas:\n" + linhas}
    return {"resposta": "Posso responder sobre o seu caixa, as contas e os investimentos, lançar gastos, marcar contas pagas e atualizar saldos. Também converso sobre outros assuntos."}
