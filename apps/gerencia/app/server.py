#!/usr/bin/env python3
"""GerencIA: servidor do app, no Home Assistant ou no site do CorrerIA (só biblioteca padrão do Python).

Dados em /data/gerencia.json, versões em /data/versoes, backups em /share/gerencia.
"""
import settings
from shared import moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receber(settings.DATA_DIR, settings.SHARE_DIR, "gerencia", settings.log)

from shared.http_app import Pedido, Servidor
from shared import access_control
from shared import central_ai
import errno
import json
import os
from shared import people_colors
import re
import sys
import threading
import time
from shared import voice_input
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import urlparse, parse_qs

from services import who_owes
from integrations import notify_gerencia as avisos
from services import house_goods
from integrations import brasilapi
from services import calc
from integrations import exchange_rates
from services import piggy_bank
from integrations import stock_quotes
from integrations import cvm
from services import charts_gerencia as graficos
from services import hourly_salary
from integrations import shared_data
from services import split_purchase
from services import due_notices
from ai import conversation, reading, requests_gerencia as requests, speech, tools, usage, whatsapp
from data import backup, exports, house, imports, store, tables
from helpers import pdf_passwords
from integrations import apps, bill_emails, card_purchases, central_bank, energy, fund_quotas, home_assistant, open_finance, quotes, sensors, unread_purchases
from reports import charts, opportunities, wealth
from services import benefits, card_limit, investment_offers, promotions, savings_tips, work_hours
from shared import ws_ha
from shared import safe_files
from assistant import definitions_gerencia as definitions
from assistant import registers


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- HTTP


# o erro que o app não previu: o texto do programa, em inglês, fica no Registro, e a tela diz o que fazer
NAO_DEU = "O GerencIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do GerencIA."
DISCO_CHEIO = "O disco do Home Assistant está cheio. Nada foi salvo."
COM_FRASE = (home_assistant.ErroHA, voice_input.ErroVoz, house_goods.ErroBens, central_ai.Erro, stock_quotes.Erro, cvm.Erro, exchange_rates.Erro, brasilapi.Erro)


def frase_do_erro(e):
    """O que a tela diz de um erro que chegou até o Handler: a frase dele, quando o erro é do app, ou uma das de cima."""
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT):
        return DISCO_CHEIO
    return (str(e) if isinstance(e, COM_FRASE) else "") or NAO_DEU


# Gravar, trocar, apagar, ligar ou tirar uma chave ou conta da casa é só de quem administra. As rotas que mexem nelas e, em cada uma, o que continua
# de todos: usar o que já está guardado e escolher as contas do extrato
DAS_CHAVES = {"/api/emails/conta": set(), "/api/cotacoes": {"atualizar"}, "/api/fundos": {"atualizar", "procurar"}, "/api/bancos": {"atualizar", "conta", "on"}}


def mexe_nas_chaves(p, corpo):
    """O pedido muda uma chave ou conta da casa? Um campo a mais junto do que é de todos conta: recusa o pedido inteiro, e nada se perde calado."""
    return p in DAS_CHAVES and not (corpo and set(corpo) <= DAS_CHAVES[p])


# Quem abre este app: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só para quem administra
ACESSO = access_control.Acesso(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR), os.path.basename(settings.SHARE_DIR), lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando), todos=False, dev=settings.DEV)


class Handler(Pedido):
    APP, MAX_CORPO = "GerencIA", settings.MAX_CORPO

    @property
    def DEV(self):  # no computador de quem programa, sem o Home Assistant
        return settings.DEV

    @property
    def ACESSO(self):  # quem abre este app
        return ACESSO
    server_version = "GerencIA/" + settings.VERSAO
    perguntar_ha = staticmethod(lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando))

    def permitido(self):
        if self.caminho() in ("/api/integracao/conversa", "/api/integracao/ferramentas"):
            # o CorrerIA (WhatsApp, Claude e Gemini), com a chave de share/gerencia/correria.json
            conversa = self.caminho().endswith("conversa")
            if apps.ligada(apps.CORRERIA, apps.correria_conversa if conversa else apps.correria_ligada) and apps.CORRERIA.autorizado(self.headers, marcar=conversa):
                return True
            self.enviar(401, {"erro": "Chave inválida ou CorrerIA desligado no GerencIA."})
            return False
        if self.caminho().startswith("/api/integracao/"):
            # Outros apps do Home Assistant (CronologIA) chegam pela rede interna, com a chave de share/gerencia.
            if apps.ligada(apps.CONEXAO, apps.integracao_ligada) and apps.CONEXAO.autorizado(self.headers):
                return True
            self.enviar(401, {"erro": "Chave inválida ou conexão com outros módulos desligada no GerencIA."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.PERMITIDOS:
            apps.anotar_tela(self.headers)  # O endereço da tela no navegador, para o Adicionar do CorrerIA
            return self.liberado()
        self.send_error(403, "Use o GerencIA pelo painel do Home Assistant.")
        return False

    # ---- GET
    def do_GET(self):
        if not self.permitido():
            return None
        p = self.caminho()
        q = parse_qs(urlparse(self.path).query)
        try:
            if p == "/api/acesso":
                return self.sobre_acesso(lambda: ACESSO.estado(self.headers.get("X-Remote-User-Id")))
            if p == "/api/state":
                d = store.ler()
                # O ingress do Home Assistant informa quem está usando o app.
                d["usuario"] = (self.headers.get("X-Remote-User-Display-Name")
                                or self.headers.get("X-Remote-User-Name") or None)
                d["integracao_ultimo"] = apps.CONEXAO.ultimo
                d["correria_ultimo"] = apps.CORRERIA.ultimo
                d["correria_uso"] = apps.CORRERIA_USO["ultimo"]
                d["atalho"] = avisos.endereco_app()  # o caminho do app no Home Assistant, para o Atalho no celular
                d["energia_auto"], d["energy_tariff"] = energy.energia_auto(), energy.tariff_notice()
                d["feriados"] = brasilapi.feriados_para_tela()  # Os da BrasilAPI; o ano que falta, a tela calcula
                # As pessoas e os pets da CronologIA com a cor de cada um; a tela acha o dono de um investimento pelo nome
                d["pessoas_cor"] = [{"nome": p["nome"], "cor": p["cor"]} for p in people_colors.ler(settings.CRONOLOGIA_ARQ)]
                d.update(tables.for_screen())  # O cartão Tabelas e o imposto dos investimentos
                return self.enviar(200, store.com_aviso(d))
            if p == "/api/rev":
                return self.enviar(200, {"rev": store.ler()["rev"], "dados": store.dados_aviso(), "integracao_ultimo": apps.CONEXAO.ultimo, "correria_ultimo": apps.CORRERIA.ultimo,
                                         "correria_uso": apps.CORRERIA_USO["ultimo"], "emails": bill_emails.emails_carimbo(),
                                         "energia_auto": energy.energia_auto(), "energy_tariff": energy.tariff_notice()})
            if p == "/api/integracao/ferramentas":
                rec = apps.recursos(store.ler())  # Só as ferramentas do que está ligado
                return self.enviar(200, {"versao": settings.VERSAO, "instrucoes": definitions.instrucoes(rec), "ferramentas": definitions.lista(rec)})
            if p == "/api/integracao/contas":
                hoje = date.today()
                de = date.fromisoformat(q.get("de", [(hoje - timedelta(days=31)).isoformat()])[0])
                ate = date.fromisoformat(q.get("ate", [(hoje + timedelta(days=62)).isoformat()])[0])
                d = store.ler_certo()
                return self.enviar(200, dict(shared_data.listar(d, de, ate, hoje), versao=settings.VERSAO, cofrinhos=piggy_bank.resumo(d), painel=avisos.endereco_app(),
                                             avisos=shared_data.avisos(d, bill_emails.emails_pendentes(d), hoje, promotions.promos_recentes(d, hoje), unread=len(unread_purchases.waiting(d)))))
            if p == "/api/integracao/assinaturas":  # O OdisseIA e os streamings da casa; só os nomes
                return self.enviar(200, {"versao": settings.VERSAO, "assinaturas": registers.nomes_assinaturas(store.ler_certo(), date.today())})
            if p == "/api/integracao/limites":  # O EconomIA e a lista que cabe no mês
                return self.enviar(200, dict(shared_data.limites(store.ler_certo(), date.today()), versao=settings.VERSAO))
            if p == "/api/export/json":
                return self.baixar(json.dumps(store.ler_certo(), ensure_ascii=False, indent=1).encode(),
                                   "application/json", exports.nome_arquivo("json"))
            if p == "/api/export/csv":
                return self.baixar(exports.gerar_csv(store.ler_certo()), "text/csv; charset=utf-8", exports.nome_arquivo("csv"))
            if p == "/api/export/banco":  # Uma cópia do banco inteiro; só quem administra
                if self.recusado("banco", True):
                    return None
                store.ler_certo()
                return self.baixar(store.BANCO.baixar(), "application/vnd.sqlite3", exports.nome_arquivo("db"))
            if p == "/api/export/lancamentos":
                return self.baixar(exports.gerar_csv_lancamentos(store.ler_certo()), "text/csv; charset=utf-8", "lancamentos-" + exports.nome_arquivo("csv")[9:])
            if p.startswith("/fotos/"):
                nome = p[7:]
                arq = os.path.join(settings.FOTOS, nome)
                if not settings.RE_FOTO.fullmatch(nome) or not os.path.isfile(arq):
                    return self.enviar(404, {"erro": "imagem não encontrada"})
                with open(arq, "rb") as f:
                    return self.enviar(200, f.read(), "image/jpeg")
            if p == "/api/beneficios/lote":  # O Procurar de todos andando e o que ele achou para conferir
                return self.enviar(200, benefits.lote_ben_estado())
            if p == "/api/ia/status":
                return self.enviar(200, requests.ia_status(store.ler()))
            if p == "/api/ia/uso":
                return self.enviar(200, usage.resumo_uso())
            if p == "/api/voz/status":
                if q.get("novo"):  # o Verificar de novo do Falar: lê os motores de novo, sem esperar o minuto
                    speech.VOZ.cache = None
                return self.enviar(200, speech.voz_status())
            if p == "/api/energia":  # A conta de luz pelo consumo
                return self.enviar(200, energy.energia_estado())
            if p == "/api/cambio":  # A PTAX do dia (dólar, euro e libra)
                return self.enviar(200, quotes.cambio_estado())
            if p == "/api/bancos/lista":  # A lista oficial dos bancos (BrasilAPI), para o Novo banco
                return self.enviar(200, {"bancos": [dict({k: b.get(k) or "" for k in ("codigo", "ispb", "nome", "oficial")}, comum=b.get("comum") is True)
                                                       for b in brasilapi.LISTA]})
            if p == "/api/cotacoes":  # As cotações da B3 (a chave da brapi, só o fim)
                return self.enviar(200, quotes.cotacoes_estado())
            if p == "/api/fundos":  # A cota dos fundos, pela CVM
                return self.enviar(200, fund_quotas.state())
            if p == "/api/previsao":  # A previsão de gastos do mês (o cartão do Agora)
                return self.enviar(200, calc.previsao_mes(store.ler()))
            if p == "/api/memoria-ia":  # A Memória da IA, de todos os apps
                return self.enviar(200, requests.memoria_estado())
            if p == "/api/chat":
                return self.enviar(200, conversation.chat_estado())
            if p == "/api/backups":
                return self.enviar(200, exports.backups_da_tela())
            if p == "/api/novidades":  # O cartão Novidades da versão, no Sobre
                return self.enviar(200, {"versoes": store.NOVIDADES})
            if p == "/api/dicas":
                return self.enviar(200, savings_tips.dicas_estado(store.ler()))
            if p == "/api/oportunidades":
                return self.enviar(200, investment_offers.oport_estado(store.ler()))
            if p == "/api/promocoes":
                return self.enviar(200, promotions.promos_estado(store.ler()))
            if p == "/api/senhas":
                return self.enviar(200, {"senhas": pdf_passwords.senhas_listar()})
            if p == "/api/emails":
                return self.enviar(200, bill_emails.emails_estado(forcar=bool(q.get("forcar"))))
            if p == "/api/emails/pdf":
                return self.enviar(200, bill_emails.email_pdf_b64((q.get("id") or [""])[0]))
            if p == "/api/emails/arquivo":  # Recebidos › ⋯ › Abrir o PDF: o arquivo do e-mail, para baixar e abrir
                return self.baixar(*bill_emails.email_pdf_arquivo((q.get("id") or [""])[0]))
            if p == "/api/avisos/pessoas":
                try:
                    return self.enviar(200, {"pessoas": savings_tips.pessoas_aviso(self.headers.get("X-Remote-User-Id"))})
                except Exception as e:  # noqa: BLE001
                    return self.enviar(200, {"pessoas": None, "erro": str(e) if isinstance(e, home_assistant.ErroHA) else "Não consegui ver as pessoas da casa."})
            if p == "/api/bens":
                return self.enviar(200, apps.bens_estado(store.ler()))
            if p == "/api/export/zip":
                return self.baixar(exports.gerar_zip(store.ler_certo()), "application/zip", exports.nome_arquivo("zip"))
            if p == "/api/versoes":
                return self.enviar(200, store.listar_versoes())
            # Com os dados que não abriram, nenhum relatório nem PDF da casa vazia (ler_certo)
            if p == "/relatorio.pdf":
                d = store.ler_certo()
                return self.baixar(wealth.gerar_relatorio_pdf(d, wealth.bens_relatorio(d), (q.get("detalhar") or [""])[0] == "1", self.quem_usa()),
                                   "application/pdf", wealth.nome_relatorio())
            if p == "/relatorio-oportunidades.pdf":
                mostrar, d = (q.get("mostrar") or ["tudo"])[0], store.ler_certo()
                return self.baixar(opportunities.gerar_relatorio_ob_pdf(d, mostrar), "application/pdf", opportunities.nome_relatorio_ob(mostrar))
            if p == "/relatorio-graficos.pdf":  # Horas=1, o apontamento das horas
                return self.baixar(charts.gerar_relatorio_graficos_pdf(store.ler_certo(), card_limit.uso_ler(), (q.get("horas") or [""])[0] == "1", charts._ano_ir(q)), "application/pdf",
                                   charts.nome_relatorio_graficos())
            if p in ("/relatorio-graficos", "/relatorio-graficos.html"):
                return self.enviar(200, charts.gerar_relatorio_graficos(store.ler_certo(), (q.get("tema") or [None])[0], (q.get("parte") or [""])[0] == "1",
                                                                 card_limit.uso_ler(), (q.get("horas") or [""])[0] == "1", (q.get("larg") or [None])[0], charts._ano_ir(q)),
                                   "text/html; charset=utf-8")
            if p == "/api/graficos/uso":  # O uso do limite mês a mês, para o gráfico dos Cartões
                return self.enviar(200, {"meses": graficos.uso_da_tela(card_limit.uso_ler())})
            if p in ("/relatorio-oportunidades", "/relatorio-oportunidades.html"):
                return self.enviar(200, opportunities.gerar_relatorio_ob(store.ler_certo(), (q.get("tema") or [None])[0], (q.get("mostrar") or ["tudo"])[0],
                                                           (q.get("parte") or [""])[0] == "1"), "text/html; charset=utf-8")
            if p in ("/relatorio", "/relatorio.html"):
                d = store.ler_certo()
                corpo = wealth.gerar_relatorio(d, (q.get("tema") or [None])[0], wealth.bens_relatorio(d), (q.get("detalhar") or [""])[0] == "1",
                                        self.quem_usa(), (q.get("parte") or [""])[0] == "1")
                if q.get("baixar"):
                    return self.baixar(corpo, "text/html; charset=utf-8", exports.nome_arquivo("html"))
                return self.enviar(200, corpo, "text/html; charset=utf-8")
            return self.arquivo(settings.WWW, p)
        except store.ErroDados as e:
            return self.sem_dados(p, e)
        except ValueError as e:  # pedido inválido (um período ou uma data ruim): 400, não erro do app
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro GET", p, e)
            return self.enviar(500, {"erro": frase_do_erro(e)})

    def sem_dados(self, p, e):
        """Os dados não abriram (ErroDados). Para os outros apps, 503: o CronologIA fica com as contas que já tinha."""
        if p.startswith("/api/integracao/"):
            return self.enviar(503, {"erro": store.NAO_ABRIU_FORA})
        return self.enviar(400, {"erro": str(e), "codigo": e.codigo})

    # ---- PUT/POST
    def do_PUT(self):
        if not self.permitido():
            return None
        p = self.caminho()
        try:
            if p == "/api/state":
                corpo = self.corpo_json()
                if corpo.get("zerar") is True and self.recusado("zerar", corpo_lido=True):
                    return None
                return self.put_state(corpo)
            if p == "/api/indices":
                return self.put_indices(self.corpo_json())
            return self.enviar(404, {"erro": "não encontrado"})
        except store.ErroDados as e:
            return self.sem_dados(p, e)
        except ValueError as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro PUT", p, e)
            return self.enviar(500, {"erro": frase_do_erro(e)})

    def do_POST(self):
        if not self.permitido():
            return None
        p = self.caminho()
        if self.recusado({"/api/importar": "importar", "/api/versoes/restaurar": "restaurar", "/api/backups/restaurar": "restaurar"}.get(p)):
            return None
        try:
            if p == "/api/indices/atualizar":
                return self.enviar(200, store.com_aviso(central_bank.atualizar_indices()))
            if p == "/api/acesso":
                return self.sobre_acesso(lambda: ACESSO.mudar(self.headers.get("X-Remote-User-Id"), self.corpo_json()))
            if p == "/api/dados/entendi":  # O cartão da versão que voltou sai para a casa toda
                store.esquecer_volta()
                return self.enviar(200, {"ok": True, "dados": store.dados_aviso()})
            if p == "/api/backup":
                return self.post_backup()
            if p == "/api/fotos":
                return self.enviar(200, imports.salvar_foto(self.corpo_json()))
            if p == "/api/ia/ler":
                return self.enviar(200, reading.ia_ler(self.corpo_json()))
            if p == "/api/extrato":
                return self.enviar(200, reading.extrato_ler(self.corpo_json()))
            if p == "/api/beneficios/ler":
                return self.enviar(200, benefits.beneficios_ler(self.corpo_json()))
            if p == "/api/beneficios/explicar":
                return self.enviar(200, benefits.beneficios_explicar(self.corpo_json()))
            if p == "/api/beneficios/lote":  # Procurar de todos
                return self.enviar(200, benefits.lote_ben_comecar(self.corpo_json()))
            if p == "/api/beneficios/lote/parar":
                return self.enviar(200, benefits.lote_ben_parar())
            if p == "/api/beneficios/achados/tirar":
                return self.enviar(200, benefits.achado_tirar(self.corpo_json()))
            if p == "/api/milhas/ler":
                return self.enviar(200, benefits.milhas_ler(self.corpo_json()))
            if p == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.enviar(200, tables.refresh_now())
            if p == "/api/bens/atualizar":
                return self.enviar(200, apps.bens_estado(store.ler(), forcar=True))
            if p == "/api/senhas":
                c = self.corpo_json()
                r = {"senhas": pdf_passwords.senha_nova(c.get("nome"), c.get("senha"))}
                bill_emails.reler_emails_com_senha()  # a senha nova pode abrir as faturas do e-mail que esperavam
                return self.enviar(200, r)
            if p in ("/api/emails/ler", "/api/emails/feito", "/api/emails/ignorar"):
                c = self.corpo_json()
                eid = str(c.get("id") or "")
                if p.endswith("ler"):
                    bill_emails.email_ler_depois(eid)
                else:
                    bill_emails.email_fecha(eid, "feito" if p.endswith("feito") else "ignorado", c.get("vistas"))
                return self.enviar(200, bill_emails.emails_estado())
            if p == "/api/emails/resto":  # Lançou parte; a fatura fica para conferir só com o resto
                c = self.corpo_json()
                bill_emails.email_resto(str(c.get("id") or ""), c.get("lancamentos"), c.get("investimentos"), c.get("sem_fixo") is True, c.get("vistas"))
                return self.enviar(200, bill_emails.emails_estado())
            if p in DAS_CHAVES:  # a conta de e-mail sem o Home Assistant, a chave da brapi, a cota dos fundos e os bancos pelo Open Finance
                c = self.corpo_json()
                if mexe_nas_chaves(p, c) and self.recusado("chaves", corpo_lido=True):
                    return None
                return self.enviar(200, {"/api/emails/conta": bill_emails.caixa_mudar, "/api/cotacoes": quotes.cotacoes_mudar, "/api/fundos": fund_quotas.change, "/api/bancos": open_finance.bancos_mudar}[p](c))
            if p == "/api/emails/procurar":
                return self.enviar(200, bill_emails.email_procurar())
            if p == "/api/emails/simular":
                return self.enviar(200, bill_emails.email_simular(self.corpo_json()))
            if p == "/api/pix":  # O Cobrar pelo Pix do Acerto
                c = self.corpo_json()
                return self.enviar(200, who_owes.cobrar(c.get("chave"), c.get("nome"), c.get("valor")))
            if p == "/api/energia":
                return self.enviar(200, energy.energia_mudar(self.corpo_json()))
            if p == "/api/senhas/apagar":
                return self.enviar(200, {"senhas": pdf_passwords.senha_apagar(str(self.corpo_json().get("id") or ""))})
            if p == "/api/avisos/testar":
                tipo = self.corpo_json().get("tipo")
                tipo = tipo if tipo in ("email", "energia", "beneficios", "horas", *due_notices.ASSUNTOS) else "dicas"
                return self.enviar(200, savings_tips.testar_aviso(self.headers.get("X-Remote-User-Id"), tipo))
            if p == "/api/avisos/banco":  # O aviso do banco que o app não entendeu: a pessoa diz se é compra
                return self.enviar(200, unread_purchases.answer(self.corpo_json()))
            if p == "/api/oportunidades/conferir":
                if not investment_offers.oport_on():
                    return self.enviar(400, {"erro": promotions.OPORT_DESLIGADAS})
                forcar = self.corpo_json().get("forcar") is not False
                investment_offers.iniciar_oport(forcar=forcar, manual=True)
                return self.enviar(200, investment_offers.oport_estado(store.ler(), disparar=False))
            if p == "/api/oportunidades/testar":
                return self.enviar(200, investment_offers.testar_oport(self.headers.get("X-Remote-User-Id")))
            if p == "/api/promocoes/conferir":
                promotions.iniciar_promos(forcar=True)
                return self.enviar(200, promotions.promos_estado(store.ler(), disparar=False))
            if p == "/api/dicas/conferir":
                savings_tips.iniciar_conferencia(forcar=True, manual=True)
                return self.enviar(200, savings_tips.dicas_estado(store.ler(), disparar=False))
            if p == "/api/voz":
                return self.enviar(200, speech.voz_texto(self.corpo()))
            if p == "/api/memoria-ia":
                return self.enviar(200, requests.memoria_mudar(self.corpo_json(), self.quem_usa()))
            if p == "/api/chat":
                return self.enviar(200, conversation.chat_enviar(self.corpo_json(), self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name")))
            if p == "/api/chat/acao":
                c = self.corpo_json()
                return self.enviar(200, {"mensagens": conversation.CHAT.marcar(str(c.get("id") or ""), c.get("grupo"), c.get("estado"))})
            if p == "/api/chat/limpar":
                return self.enviar(200, {"mensagens": conversation.CHAT.limpar()})
            if p == "/api/backups/restaurar":
                return self.enviar(200, store.com_aviso(exports.restaurar_backup(self.corpo_json().get("nome", ""))))
            if p == "/api/importar":
                d = imports.importar(self.corpo(grande=settings.GRANDE_IMPORTAR), self.headers.get("X-Nome-Arquivo"))
                return self.enviar(200, store.com_aviso(d))
            if p == "/api/versoes/restaurar":
                return self.restaurar(self.corpo_json().get("nome", ""))
            if p in ("/api/integracao/pagar", "/api/integracao/desfazer", "/api/integracao/nova", "/api/integracao/cofrinho"):
                return self.post_integracao(p.rsplit("/", 1)[1], self.corpo_json())
            if p == "/api/integracao/conversa":
                return self.enviar(200, whatsapp.conversa_correria(self.corpo_json()))
            if p == "/api/integracao/ferramentas":
                return self.enviar(200, tools.usar_ferramenta(self.corpo_json()))
            return self.enviar(404, {"erro": "não encontrado"})
        except (KeyError, IndexError) as e:  # um campo que faltou é erro do programa; o LookupError traz a frase de quem não achou
            settings.log("Erro POST", p, repr(e))
            return self.enviar(500, {"erro": frase_do_erro(e)})
        except LookupError as e:
            return self.enviar(404, {"erro": str(e)})
        except store.ErroDados as e:
            return self.sem_dados(p, e)
        except (ValueError, zipfile.BadZipFile) as e:  # com o código, quando há (senha_pdf: a tela pede a senha do PDF)
            return self.enviar(400, {"erro": str(e), **({"codigo": e.codigo} if getattr(e, "codigo", None) else {})})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro POST", p, e)
            return self.enviar(500, {"erro": frase_do_erro(e)})

    def post_integracao(self, acao, corpo):
        with store.TRAVA:
            d = store.ler_certo()
            feito = {}
            if acao == "nova" and "partes" in corpo:  # A nota do InventarIA, separada por categoria
                feito = split_purchase.nova(d, corpo)
                novo = feito["id"]
            elif acao == "desfazer" and str(corpo.get("id") or "").startswith("compra:"):
                novo = corpo["id"]
                split_purchase.tirar(d, novo[7:])
            elif acao == "nova":
                novo = shared_data.nova(d, corpo)
            elif acao == "cofrinho":  # A mesada dos pontos do CronologIA
                novo = piggy_bank.receber(d, corpo, date.today(), shared_data.uid)["id"]
            else:
                v, pago = corpo.get("valor"), acao == "pagar"
                dia = shared_data.dia_do_pagamento(corpo.get("data")) if pago else None  # O Pagar em outro dia do CronologIA
                shared_data.pagar(d, corpo.get("id"), house.numero_de_fora(v) if v not in (None, "") else None, pago=pago, dia=dia)
                novo = corpo.get("id")
            d["rev"] = d["rev"] + 1
            store.salvar(d)
        settings.log("Conexão:", apps.CONEXAO.ultimo["app"] if apps.CONEXAO.ultimo else "app", acao, novo)
        return self.enviar(200, dict(feito, ok=True, id=novo, rev=d["rev"]))

    def put_state(self, corpo):
        with store.TRAVA:
            atual = store.ler()
            rev = corpo.get("rev", -1)
            if isinstance(rev, bool) or not isinstance(rev, (int, float, str)):
                raise ValueError("rev inválida.")
            try:
                rev = int(rev)
            except (ValueError, OverflowError):
                raise ValueError("rev inválida.") from None
            # O número desta gravação. A resposta que se perde na rede deixa a mudança guardada sem a tela saber: antes da seguinte ela pergunta se o
            # número está aqui (o persistir da tela), e o mesmo pedido de novo não grava outra vez
            pedido, guardados = corpo.get("pedido"), atual.get("pedidos") or []
            if isinstance(pedido, str) and pedido in guardados:
                return self.enviar(200, store.com_aviso(atual))
            if rev != atual["rev"]:
                return self.enviar(409, store.com_aviso(atual))
            atual["pedidos"] = guardados + [pedido]  # o normalizar tira o que não é um número destes
            antes, sem_backup = apps.publicado_antes(atual), atual["ajustes"].get("backup_auto") is False
            for k in apps.CAMPOS_USUARIO:
                if k in corpo:
                    atual[k] = corpo[k]
            if corpo.get("substituir_historico") and isinstance(corpo.get("historico"), list):
                atual["historico"] = corpo["historico"]
            d = house.normalizar(atual)
            d["rev"] = atual["rev"] + 1
            if corpo.get("zerar") is not True:
                hourly_salary.aplicar(d, date.today(), shared_data.uid)  # O salário pelas horas (a tela já faz o mesmo)
            if corpo.get("zerar") is True:
                # Começar do zero: a cópia de antes fica em Versões anteriores na hora
                store.guardar_versao("antes-de-apagar", forcar=True)
                # com o gerencia.json que não abre, o Começar do zero grava assim mesmo (o ruim já tem a cópia ao lado,
                # gerencia.json.ruim-<quando>, do _arquivo_ruim)
                store.salvar(d, versao=False, por_cima=True)
                backup.zerar_extras()
            else:
                store.salvar(d)
        apps.publicar_se_mudou(antes, d)
        if sem_backup and d["ajustes"]["backup_auto"]:  # Ligou o Criar backup sozinho: se falta o da semana, ele sai já
            threading.Thread(target=backup.backup_sozinho, daemon=True).start()
        return self.enviar(200, store.com_aviso(d))

    def put_indices(self, corpo):
        with store.TRAVA:
            d = store.ler()
            ind = d["indices"]
            mudou = False
            for k in ("cdi", "selic", "ipca", "tr"):
                if k in corpo:
                    v = house.numero_de_fora(corpo[k], k)
                    if not -50 < v < 200:
                        raise ValueError("Valor fora do esperado.")
                    if v != ind.get(k):
                        ind[k] = v
                        mudou = True
            if mudou:
                ind["auto"] = False  # valor digitado à mão não é sobrescrito sozinho
            if "auto" in corpo:
                ind["auto"] = bool(corpo["auto"])
            if mudou:
                ind["fonte"] = "manual"
                ind["atualizado_em"] = settings.agora_iso()
                ind["erro"] = None
            store.salvar(d, versao=False)
        return self.enviar(200, store.com_aviso(d))

    def post_backup(self):
        return self.enviar(200, backup.fazer_backup())

    def restaurar(self, nome):
        if not re.fullmatch(r"gerencia-[\w\-]+\.json", nome or ""):
            raise ValueError("Versão inválida.")
        origem = os.path.join(settings.VERSOES, nome)
        if not os.path.isfile(origem):
            raise ValueError("Essa versão não existe mais.")
        with open(origem, encoding="utf-8") as f:
            antiga = house.normalizar(json.load(f))
        with store.TRAVA:
            atual = store.ler()
            antes = apps.publicado_antes(atual)
            store.guardar_versao("antes-de-restaurar", forcar=True)
            antiga["rev"] = atual["rev"] + 1
            if antes is not None:  # os dados não abriram: ficam os índices da versão
                antiga["indices"] = atual["indices"]
            store.salvar(antiga, versao=False, por_cima=True)
        apps.publicar_se_mudou(antes, antiga)
        return self.enviar(200, store.com_aviso(antiga))


def rotina():
    """Atualiza índices (a cada 12 h), grava o ponto do dia e republica os sensores a cada 15 min."""
    while True:
        try:
            d = store.ler_certo()  # Com os dados que não abriram, nada (o limpar_fotos apagaria as fotos da casa)
            ind = d["indices"]
            precisa = ind.get("auto", True) and (
                not ind.get("atualizado_em")
                or ind.get("fonte") == "padrao"
                or datetime.now() - datetime.fromisoformat(ind["atualizado_em"]) > timedelta(hours=12))
            if precisa:
                d = central_bank.atualizar_indices()
            if energy.energia_na_hora():  # A conta de luz pelo consumo
                energy.energia_sem_erro()
            if energy.energia_preco_na_hora():  # O preço do kWh, de tempos em tempos
                energy.energia_preco_auto()
            if energy._energia_ler().get("ligado") is True:  # A bandeira do mês, direto da ANEEL
                energy.ANEEL.bandeira()
            if energy.energia_hora_na_hora():
                energy.energia_por_hora()
            if energy.tariff_is_due():
                energy.check_tariff()
            if d["ajustes"]["openfinance"] and open_finance.BANCOS.na_hora():  # O extrato dos bancos
                open_finance.bancos_sem_erro()
                d = store.ler()
            if work_hours.horas_na_hora():  # O salário por hora acompanha o dia útil que passa e o mês que vira
                d = store.ler()
            if quotes.cotacoes_na_hora():
                quotes.atualizar_cotacoes()
                d = store.ler()
            if fund_quotas.is_due():
                fund_quotas.quietly()
                d = store.ler()
            hoje = date.today().isoformat()
            if d.get("investimentos") and not any(h.get("d") == hoje for h in d.get("historico", [])):
                with store.TRAVA:
                    d = store.ler()
                    store.salvar(d, versao=False)
            else:
                sensors.publicar_sensores_async(d)
            imports.limpar_fotos(d)
            apps.publicar_integracao(d)
            apps.publicar_correria(d)
            savings_tips.dicas_estado(d)  # confere assinaturas novas e, a partir das 8h, os preços mais velhos que a frequência escolhida
            savings_tips.avisar_dicas(d)  # uma dica nova vai para o celular de quem foi escolhido
            usage.publicar_uso_sensor()  # zera na virada do dia e volta depois que o Home Assistant reinicia
            card_limit.uso_registrar(d)  # O uso do limite dos cartões no mês
            quotes.brasilapi_atualizar()  # Os feriados e os bancos
            tables.TABLES.refresh()  # Uma vez por dia
        except store.ErroDados:
            pass  # já está no registro
        except Exception as e:  # noqa: BLE001
            settings.log("Rotina:", e)
        unread_purchases.tidy_quietly()  # À parte, para o prazo dos textos valer sempre; depois da tabela, que pode entender um aviso que esperava
        time.sleep(15 * 60)


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.abrir_banco()
    if os.path.exists(pdf_passwords.SENHAS_ARQ):  # O de antes foi gravado sem a proteção
        safe_files.so_o_app_le(pdf_passwords.SENHAS_ARQ)
    apps.publicar_integracao()
    apps.publicar_correria()
    threading.Thread(target=rotina, daemon=True).start()
    threading.Thread(target=sensors.laco_sensores, daemon=True).start()  # Os sensores de volta depois que o Home Assistant reinicia
    threading.Thread(target=ACESSO.laco, daemon=True).start()  # Quem abre, para os outros apps e o menu do Home Assistant
    threading.Thread(target=backup.laco_backup, daemon=True).start()  # O Criar backup sozinho
    threading.Thread(target=investment_offers.rotina_oport, daemon=True).start()  # oportunidades: o aviso no horário escolhido
    threading.Thread(target=quotes.brasilapi_atualizar, daemon=True).start()  # Os feriados e os bancos logo ao abrir
    # as faturas do e-mail que ficaram esperando a senha e que uma senha já cadastrada abre
    threading.Thread(target=bill_emails.reler_emails_com_senha, daemon=True).start()
    if bill_emails.ESCUTA:
        bill_emails.ESCUTA.iniciar()  # faturas por e-mail: só conecta com a opção ligada
        card_purchases.ESCUTA_COMPRAS.iniciar()  # Idem, a compra do cartão pelo aviso do banco
    bill_emails.CAIXAS.iniciar(bill_emails._email_ligado, bill_emails.email_chegou)
    srv = Servidor(("0.0.0.0", settings.PORTA), Handler)
    settings.log(f"GerencIA {settings.VERSAO} ouvindo na porta {settings.PORTA} (dados em {settings.DATA_DIR})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
