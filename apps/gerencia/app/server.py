#!/usr/bin/env python3
"""GerencIA: servidor do app, no Home Assistant ou no site do CorrerIA (só biblioteca padrão do Python).

Dados em /data/gerencia.json, versões em /data/versoes, backups em /share/gerencia.
"""
import settings
from shared import moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receive(settings.DATA_DIR, settings.SHARE_DIR, "gerencia", settings.log)

from shared.http_app import Request, Server
from shared import access_control
from shared import central_ai
import errno
import json
import os
from shared import people_colors
from shared import upload_parts
import re
import sys
import threading
import time
from shared import voice_input
import zipfile
from datetime import date, datetime, timedelta
from urllib.parse import urlparse, parse_qs

from services import who_owes
from integrations import notify_gerencia as notices
from services import house_goods
from integrations import brasilapi
from services import calc
from integrations import exchange_rates
from services import piggy_bank
from integrations import stock_quotes
from integrations import cvm
from services import charts_gerencia as chart_list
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
FAILED_MSG = "O GerencIA falhou ao fazer isso. Tente de novo; se repetir, veja o Registro do GerencIA."
DISK_FULL = "O disco do Home Assistant está cheio. Nada foi salvo."
WITH_SENTENCE = (home_assistant.HaError, voice_input.ErroVoz, house_goods.AssetsError, central_ai.Err, stock_quotes.Err, cvm.Err, exchange_rates.Err, brasilapi.Err)


def error_sentence(e):
    """O que a tela diz de um erro que chegou até o Handler: a frase dele, quando o erro é do app, ou uma das de cima."""
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT):
        return DISK_FULL
    return (str(e) if isinstance(e, WITH_SENTENCE) else "") or FAILED_MSG


# Gravar, trocar, apagar, ligar ou tirar uma chave ou conta da casa é só de quem administra. As rotas que mexem nelas e, em cada uma, o que continua
# de todos: usar o que já está guardado e escolher as contas do extrato
OF_KEYS = {"/api/emails/conta": set(), "/api/cotacoes": {"atualizar"}, "/api/fundos": {"atualizar", "procurar"}, "/api/bancos": {"atualizar", "conta", "on"}}


def touches_keys(p, body):
    """O pedido muda uma chave ou conta da casa? Um campo a mais junto do que é de todos conta: recusa o pedido inteiro, e nada se perde calado."""
    return p in OF_KEYS and not (body and set(body) <= OF_KEYS[p])


# Quem abre este app: quem decide é o app, não o menu do Home Assistant (panel_admin: false). Nasce só para quem administra
ACCESS = access_control.Access(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR), os.path.basename(settings.SHARE_DIR), lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command), all_items=False, dev=settings.DEV)


class Handler(Request):
    APP, MAX_BODY = "GerencIA", settings.MAX_BODY

    @property
    def DEV(self):  # no computador de quem programa, sem o Home Assistant
        return settings.DEV

    @property
    def ACCESS(self):  # quem abre este app
        return ACCESS
    server_version = "GerencIA/" + settings.VERSION
    ask_ha = staticmethod(lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command))

    def is_allowed(self):
        if self.full_path() in ("/api/integracao/conversa", "/api/integracao/ferramentas"):
            # o CorrerIA (WhatsApp, Claude e Gemini), com a chave de share/gerencia/correria.json
            chat = self.full_path().endswith("conversa")
            if apps.is_enabled(apps.CORRERIA, apps.correria_chat if chat else apps.correria_is_enabled) and apps.CORRERIA.authorized(self.headers, mark=chat):
                return True
            self.submit(401, {"erro": "Chave inválida ou CorrerIA desligado no GerencIA."})
            return False
        if self.full_path().startswith("/api/integracao/"):
            # Outros apps do Home Assistant (CronologIA) chegam pela rede interna, com a chave de share/gerencia.
            if apps.is_enabled(apps.CONNECTION, apps.is_integration_enabled) and apps.CONNECTION.authorized(self.headers):
                return True
            self.submit(401, {"erro": "Chave inválida ou conexão com outros módulos desligada no GerencIA."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.ALLOWED:
            apps.note_screen(self.headers)  # O endereço da tela no navegador, para o Adicionar do CorrerIA
            return self.is_released()
        self.send_error(403, "Use o GerencIA pelo painel do Home Assistant.")
        return False

    # ---- GET
    def do_GET(self):
        if not self.is_allowed():
            return None
        p = self.full_path()
        q = parse_qs(urlparse(self.path).query)
        try:
            if p == "/api/acesso":
                return self.about_access(lambda: ACCESS.state(self.headers.get("X-Remote-User-Id")))
            if p == "/api/state":
                d = store.load()
                # O ingress do Home Assistant informa quem está usando o app.
                d["usuario"] = (self.headers.get("X-Remote-User-Display-Name")
                                or self.headers.get("X-Remote-User-Name") or None)
                d["integracao_ultimo"] = apps.CONNECTION.last
                d["correria_ultimo"] = apps.CORRERIA.last
                d["correria_uso"] = apps.CORRERIA_USAGE["ultimo"]
                d["atalho"] = notices.app_address()  # o caminho do app no Home Assistant, para o Atalho no celular
                d["energia_auto"], d["energy_tariff"] = energy.energy_auto(), energy.tariff_notice()
                d["feriados"] = brasilapi.screen_holidays()  # Os da BrasilAPI; o ano que falta, a tela calcula
                # As pessoas e os pets da CronologIA com a cor de cada um; a tela acha o dono de um investimento pelo nome
                d["pessoas_cor"] = [{"nome": p["nome"], "cor": p["cor"]} for p in people_colors.read(settings.CRONOLOGIA_FILE)]
                d.update(tables.for_screen())  # O cartão Tabelas e o imposto dos investimentos
                return self.submit(200, store.with_notice(d))
            if p == "/api/rev":
                return self.submit(200, {"rev": store.revision(), "dados": store.notice_data(), "integracao_ultimo": apps.CONNECTION.last, "correria_ultimo": apps.CORRERIA.last,
                                         "correria_uso": apps.CORRERIA_USAGE["ultimo"], "emails": bill_emails.emails_stamp(),
                                         "energia_auto": energy.energy_auto(), "energy_tariff": energy.tariff_notice()})
            if p == "/api/integracao/ferramentas":
                rec = apps.features(store.load())  # Só as ferramentas do que está ligado
                return self.submit(200, {"versao": settings.VERSION, "instrucoes": definitions.instructions(rec), "ferramentas": definitions.item_list(rec)})
            if p == "/api/integracao/contas":
                today = date.today()
                src = date.fromisoformat(q.get("de", [(today - timedelta(days=31)).isoformat()])[0])
                until = date.fromisoformat(q.get("ate", [(today + timedelta(days=62)).isoformat()])[0])
                d = store.read_correctly()
                return self.submit(200, dict(shared_data.list_items(d, src, until, today), versao=settings.VERSION, cofrinhos=piggy_bank.summary(d), painel=notices.app_address(),
                                             avisos=shared_data.notices(d, bill_emails.pending_emails(d), today, promotions.recent_promos(d, today), unread=len(unread_purchases.waiting(d)))))
            if p == "/api/integracao/assinaturas":  # O OdisseIA e os streamings da casa; só os nomes
                return self.submit(200, {"versao": settings.VERSION, "assinaturas": registers.subscription_names(store.read_correctly(), date.today())})
            if p == "/api/integracao/limites":  # O EconomIA e a lista que cabe no mês
                return self.submit(200, dict(shared_data.limits(store.read_correctly(), date.today()), versao=settings.VERSION))
            if p == "/api/export/json":
                return self.download(json.dumps(store.read_correctly(), ensure_ascii=False, indent=1).encode(),
                                   "application/json", exports.file_name("json"))
            if p == "/api/export/csv":
                return self.download(exports.generate_csv(store.read_correctly()), "text/csv; charset=utf-8", exports.file_name("csv"))
            if p == "/api/export/banco":  # Uma cópia do banco inteiro; só quem administra
                if self.refused("banco", True):
                    return None
                store.read_correctly()
                return self.download(store.DATABASE.download(), "application/vnd.sqlite3", exports.file_name("db"))
            if p == "/api/export/lancamentos":
                return self.download(exports.generate_entries_csv(store.read_correctly()), "text/csv; charset=utf-8", "lancamentos-" + exports.file_name("csv")[9:])
            if p.startswith("/fotos/"):
                name = p[7:]
                file = os.path.join(settings.PHOTOS, name)
                if not settings.RE_PHOTO.fullmatch(name) or not os.path.isfile(file):
                    return self.submit(404, {"erro": "imagem não encontrada"})
                with open(file, "rb") as f:
                    return self.submit(200, f.read(), "image/jpeg")
            if p == "/api/beneficios/lote":  # O Procurar de todos andando e o que ele achou para conferir
                return self.submit(200, benefits.benefit_batch_state())
            if p == "/api/ia/status":
                return self.submit(200, requests.ia_status(store.load()))
            if p == "/api/ia/uso":
                return self.submit(200, usage.usage_summary())
            if p == "/api/voz/status":
                if q.get("novo"):  # o Verificar de novo do Falar: lê os motores de novo, sem esperar o minuto
                    speech.VOICE_PT.cache = None
                return self.submit(200, speech.spoken_status())
            if p == "/api/energia":  # A conta de luz pelo consumo
                return self.submit(200, energy.energy_state())
            if p == "/api/cambio":  # A PTAX do dia (dólar, euro e libra)
                return self.submit(200, quotes.exchange_state())
            if p == "/api/bancos/lista":  # A lista oficial dos bancos (BrasilAPI), para o Novo banco
                return self.submit(200, {"bancos": [dict({k: b.get(k) or "" for k in ("codigo", "ispb", "nome", "oficial")}, comum=b.get("comum") is True)
                                                       for b in brasilapi.ITEM_LIST]})
            if p == "/api/cotacoes":  # As cotações da B3 (a chave da brapi, só o fim)
                return self.submit(200, quotes.quotes_state())
            if p == "/api/fundos":  # A cota dos fundos, pela CVM
                return self.submit(200, fund_quotas.state())
            if p == "/api/previsao":  # A previsão de gastos do mês (o cartão do Agora)
                return self.submit(200, calc.month_forecast(store.load()))
            if p == "/api/memoria-ia":  # A Memória da IA, de todos os apps
                return self.submit(200, requests.memory_state())
            if p == "/api/chat":
                n = parse_qs(urlparse(self.path).query).get("n", [""])[0]
                return self.submit(200, conversation.chat_state(int(n) if n.isdigit() else None))
            if p == "/api/backups":
                return self.submit(200, exports.screen_backups())
            if p == "/api/novidades":  # O cartão Novidades da versão, no Sobre
                return self.submit(200, {"versoes": store.NEWS_ITEMS})
            if p == "/api/dicas":
                return self.submit(200, savings_tips.tips_state(store.load()))
            if p == "/api/oportunidades":
                return self.submit(200, investment_offers.oport_state(store.load()))
            if p == "/api/promocoes":
                return self.submit(200, promotions.promos_state(store.load()))
            if p == "/api/senhas":
                return self.submit(200, {"senhas": pdf_passwords.list_passwords()})
            if p == "/api/emails":
                return self.submit(200, bill_emails.emails_state(force=bool(q.get("forcar"))))
            if p == "/api/emails/pdf":
                return self.submit(200, bill_emails.email_pdf_b64((q.get("id") or [""])[0]))
            if p == "/api/emails/arquivo":  # Recebidos › ⋯ › Abrir o PDF: o arquivo do e-mail, para baixar e abrir
                return self.download(*bill_emails.email_pdf_file((q.get("id") or [""])[0]))
            if p == "/api/avisos/pessoas":
                try:
                    return self.submit(200, {"pessoas": savings_tips.notice_people(self.headers.get("X-Remote-User-Id"))})
                except Exception as e:  # noqa: BLE001
                    return self.submit(200, {"pessoas": None, "erro": str(e) if isinstance(e, home_assistant.HaError) else "Não consegui ver as pessoas da casa."})
            if p == "/api/bens":
                return self.submit(200, apps.assets_state(store.load()))
            if p == "/api/export/zip":
                return self.download(exports.generate_zip(store.read_correctly()), "application/zip", exports.file_name("zip"))
            if p == "/api/versoes":
                return self.submit(200, store.list_versions())
            # Com os dados que não abriram, nenhum relatório nem PDF da casa vazia (read_correctly)
            if p == "/relatorio.pdf":
                d = store.read_correctly()
                return self.download(wealth.generate_report_pdf(d, wealth.assets_report(d), (q.get("detalhar") or [""])[0] == "1", self.who_uses()),
                                   "application/pdf", wealth.report_name())
            if p == "/relatorio-oportunidades.pdf":
                show, d = (q.get("mostrar") or ["tudo"])[0], store.read_correctly()
                return self.download(opportunities.generate_ob_report_pdf(d, show), "application/pdf", opportunities.report_name_ob(show, d))
            if p == "/relatorio-graficos.pdf":  # Horas=1, o apontamento das horas
                return self.download(charts.generate_charts_report_pdf(store.read_correctly(), card_limit.read_usage(), (q.get("horas") or [""])[0] == "1", charts._tax_year(q)), "application/pdf",
                                   charts.chart_report_name())
            if p in ("/relatorio-graficos", "/relatorio-graficos.html"):
                return self.submit(200, charts.generate_charts_report(store.read_correctly(), (q.get("tema") or [None])[0], (q.get("parte") or [""])[0] == "1",
                                                                 card_limit.read_usage(), (q.get("horas") or [""])[0] == "1", (q.get("larg") or [None])[0], charts._tax_year(q)),
                                   "text/html; charset=utf-8")
            if p == "/api/graficos/uso":  # O uso do limite mês a mês, para o gráfico dos Cartões
                return self.submit(200, {"meses": chart_list.screen_usage(card_limit.read_usage())})
            if p in ("/relatorio-oportunidades", "/relatorio-oportunidades.html"):
                return self.submit(200, opportunities.generate_ob_report(store.read_correctly(), (q.get("tema") or [None])[0], (q.get("mostrar") or ["tudo"])[0],
                                                           (q.get("parte") or [""])[0] == "1"), "text/html; charset=utf-8")
            if p in ("/relatorio", "/relatorio.html"):
                d = store.read_correctly()
                body = wealth.generate_report(d, (q.get("tema") or [None])[0], wealth.assets_report(d), (q.get("detalhar") or [""])[0] == "1",
                                        self.who_uses(), (q.get("parte") or [""])[0] == "1")
                if q.get("baixar"):
                    return self.download(body, "text/html; charset=utf-8", exports.file_name("html"))
                return self.submit(200, body, "text/html; charset=utf-8")
            return self.file(settings.WWW, p)
        except store.DataError as e:
            return self.no_data(p, e)
        except ValueError as e:  # pedido inválido (um período ou uma data ruim): 400, não erro do app
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro GET", p, e)
            return self.submit(500, {"erro": error_sentence(e)})

    def no_data(self, p, e):
        """Os dados não abriram (DataError). Para os outros apps, 503: o CronologIA fica com as contas que já tinha."""
        if p.startswith("/api/integracao/"):
            return self.submit(503, {"erro": store.DID_NOT_OPEN_OUTSIDE})
        return self.submit(400, {"erro": str(e), "codigo": e.code})

    # ---- PUT/POST
    def do_PUT(self):
        if not self.is_allowed():
            return None
        p = self.full_path()
        try:
            if p == "/api/state":
                body = self.json_body()
                if body.get("zerar") is True and self.refused("zerar", read_body=True):
                    return None
                return self.put_state(body)
            if p == "/api/indices":
                return self.put_indices(self.json_body())
            return self.submit(404, {"erro": "não encontrado"})
        except store.DataError as e:
            return self.no_data(p, e)
        except ValueError as e:
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro PUT", p, e)
            return self.submit(500, {"erro": error_sentence(e)})

    def do_POST(self):
        if not self.is_allowed():
            return None
        p = self.full_path()
        if self.refused("importar" if p.startswith("/api/importar/") else {"/api/importar": "importar", "/api/versoes/restaurar": "restaurar", "/api/backups/restaurar": "restaurar"}.get(p)):
            return None
        try:
            if p == "/api/indices/atualizar":
                return self.submit(200, store.with_notice(central_bank.refresh_indexes()))
            if p == "/api/acesso":
                return self.about_access(lambda: ACCESS.do_change(self.headers.get("X-Remote-User-Id"), self.json_body()))
            if p == "/api/dados/entendi":  # O cartão da versão que voltou sai para a casa toda
                store.forget_return()
                return self.submit(200, {"ok": True, "dados": store.notice_data()})
            if p == "/api/backup":
                return self.post_backup()
            if p == "/api/fotos":
                return self.submit(200, imports.save_photo(self.json_body()))
            if p == "/api/ia/ler":
                return self.submit(200, reading.ai_read(self.json_body()))
            if p == "/api/extrato":
                return self.submit(200, reading.read_bank_statement(self.json_body()))
            if p == "/api/beneficios/ler":
                return self.submit(200, benefits.benefits_read(self.json_body()))
            if p == "/api/beneficios/explicar":
                return self.submit(200, benefits.benefits_explain(self.json_body()))
            if p == "/api/beneficios/lote":  # Procurar de todos
                return self.submit(200, benefits.start_benefit_batch(self.json_body()))
            if p == "/api/beneficios/lote/parar":
                return self.submit(200, benefits.stop_benefit_batch())
            if p == "/api/beneficios/achados/tirar":
                return self.submit(200, benefits.remove_find(self.json_body()))
            if p == "/api/milhas/ler":
                return self.submit(200, benefits.read_miles(self.json_body()))
            if p == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.submit(200, tables.refresh_now())
            if p == "/api/bens/atualizar":
                return self.submit(200, apps.assets_state(store.load(), force=True))
            if p == "/api/senhas":
                c = self.json_body()
                r = {"senhas": pdf_passwords.new_password(c.get("nome"), c.get("senha"))}
                bill_emails.reread_emails_with_password()  # a senha nova pode abrir as faturas do e-mail que esperavam
                return self.submit(200, r)
            if p in ("/api/emails/ler", "/api/emails/feito", "/api/emails/ignorar"):
                c = self.json_body()
                eid = str(c.get("id") or "")
                if p.endswith("ler"):
                    bill_emails.email_read_later(eid)
                else:
                    bill_emails.email_close(eid, "feito" if p.endswith("feito") else "ignorado", c.get("vistas"))
                return self.submit(200, bill_emails.emails_state())
            if p == "/api/emails/resto":  # Lançou parte; a fatura fica para conferir só com o resto
                c = self.json_body()
                bill_emails.email_rest(str(c.get("id") or ""), c.get("lancamentos"), c.get("investimentos"), c.get("sem_fixo") is True, c.get("vistas"))
                return self.submit(200, bill_emails.emails_state())
            if p in OF_KEYS:  # a conta de e-mail sem o Home Assistant, a chave da brapi, a cota dos fundos e os bancos pelo Open Finance
                c = self.json_body()
                if touches_keys(p, c) and self.refused("chaves", read_body=True):
                    return None
                return self.submit(200, {"/api/emails/conta": bill_emails.box_change, "/api/cotacoes": quotes.change_quotes, "/api/fundos": fund_quotas.change, "/api/bancos": open_finance.banks_change}[p](c))
            if p == "/api/emails/procurar":
                return self.submit(200, bill_emails.email_search())
            if p == "/api/emails/simular":
                return self.submit(200, bill_emails.simulate_email(self.json_body()))
            if p == "/api/pix":  # O Cobrar pelo Pix do Acerto
                c = self.json_body()
                return self.submit(200, who_owes.charge(c.get("chave"), c.get("nome"), c.get("valor")))
            if p == "/api/energia":
                return self.submit(200, energy.change_energy(self.json_body()))
            if p == "/api/senhas/apagar":
                return self.submit(200, {"senhas": pdf_passwords.delete_password(str(self.json_body().get("id") or ""))})
            if p == "/api/avisos/testar":
                kind = self.json_body().get("tipo")
                kind = kind if kind in ("email", "energia", "beneficios", "horas", *due_notices.SUBJECTS) else "dicas"
                return self.submit(200, savings_tips.testar_aviso(self.headers.get("X-Remote-User-Id"), kind))
            if p == "/api/avisos/banco":  # O aviso do banco que o app não entendeu: a pessoa diz se é compra
                return self.submit(200, unread_purchases.answer(self.json_body()))
            if p == "/api/oportunidades/conferir":
                if not investment_offers.oport_on():
                    return self.submit(400, {"erro": promotions.OPPORT_DISABLED})
                force = self.json_body().get("forcar") is not False
                investment_offers.start_opportunities(force=force, manual=True)
                return self.submit(200, investment_offers.oport_state(store.load(), fire=False))
            if p == "/api/oportunidades/testar":
                return self.submit(200, investment_offers.testar_oport(self.headers.get("X-Remote-User-Id")))
            if p == "/api/promocoes/conferir":
                promotions.start_promos(force=True)
                return self.submit(200, promotions.promos_state(store.load(), fire=False))
            if p == "/api/dicas/conferir":
                if savings_tips.yearly_tips_on(store.load()):
                    savings_tips.start_check(force=True, manual=True)
                return self.submit(200, savings_tips.tips_state(store.load(), fire=False))
            if p == "/api/voz":
                return self.submit(200, speech.spoken_text(self.body()))
            if p == "/api/memoria-ia":
                return self.submit(200, requests.memory_change(self.json_body(), self.who_uses()))
            if p == "/api/chat":
                return self.submit(200, conversation.chat_send(self.json_body(), self.headers.get("X-Remote-User-Display-Name") or self.headers.get("X-Remote-User-Name")))
            if p == "/api/chat/acao":
                c = self.json_body()
                return self.submit(200, conversation.CHAT.view(conversation.CHAT.mark(str(c.get("id") or ""), c.get("grupo"), c.get("estado"))))
            if p == "/api/chat/limpar":
                return self.submit(200, conversation.CHAT.view(conversation.CHAT.clear()))
            if p == "/api/backups/restaurar":
                return self.submit(200, store.with_notice(exports.restore_backup(self.json_body().get("nome", ""))))
            if p == "/api/importar":
                d = imports.do_import(self.body(big=settings.BIG_IMPORT), self.headers.get("X-Nome-Arquivo"))
                return self.submit(200, store.with_notice(d))
            if p == "/api/importar/parte":  # os bytes no corpo, e de quem são no endereço
                q = parse_qs(urlparse(self.path).query)
                where = {k: q.get(k, ["0"])[0] for k in ("id", "de")}
                return self.submit(200, imports.in_parts("parte", {**where, "de": where["de"] if where["de"].isdigit() else -1}, self.body(4 * upload_parts.PART)))
            if p in ("/api/importar/comecar", "/api/importar/fim", "/api/importar/desistir"):
                action = p.rsplit("/", 1)[1]
                d = imports.in_parts(action, self.json_body())
                return self.submit(200, store.with_notice(d) if action == "fim" else d)
            if p == "/api/versoes/restaurar":
                return self.restore(self.json_body().get("nome", ""))
            if p in ("/api/integracao/pagar", "/api/integracao/desfazer", "/api/integracao/nova", "/api/integracao/cofrinho"):
                return self.post_integration(p.rsplit("/", 1)[1], self.json_body())
            if p == "/api/integracao/conversa":
                return self.submit(200, whatsapp.correria_conversation(self.json_body()))
            if p == "/api/integracao/ferramentas":
                return self.submit(200, tools.use_tool(self.json_body()))
            return self.submit(404, {"erro": "não encontrado"})
        except (KeyError, IndexError) as e:  # um campo que faltou é erro do programa; o LookupError traz a frase de quem não achou
            settings.log("Erro POST", p, repr(e))
            return self.submit(500, {"erro": error_sentence(e)})
        except LookupError as e:
            return self.submit(404, {"erro": str(e)})
        except store.DataError as e:
            return self.no_data(p, e)
        except (ValueError, zipfile.BadZipFile) as e:  # com o código, quando há (senha_pdf: a tela pede a senha do PDF)
            return self.submit(400, {"erro": str(e), **({"codigo": e.code} if getattr(e, "code", None) else {})})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro POST", p, e)
            return self.submit(500, {"erro": error_sentence(e)})

    def post_integration(self, action, body):
        with store.LOCK:
            d = store.read_correctly()
            done = {}
            if action == "nova" and "partes" in body:  # A nota do InventarIA, separada por categoria
                done = split_purchase.new_one(d, body)
                new_item = done["id"]
            elif action == "desfazer" and str(body.get("id") or "").startswith("compra:"):
                new_item = body["id"]
                split_purchase.remove(d, new_item[7:])
            elif action == "nova":
                new_item = shared_data.new_one(d, body)
            elif action == "cofrinho":  # A mesada dos pontos do CronologIA
                new_item = piggy_bank.receive(d, body, date.today(), shared_data.uid)["id"]
            else:
                v, paid = body.get("valor"), action == "pagar"
                day = shared_data.payment_day(body.get("data")) if paid else None  # O Pagar em outro dia do CronologIA
                shared_data.pay(d, body.get("id"), house.outside_number(v) if v not in (None, "") else None, paid=paid, day=day)
                new_item = body.get("id")
            d["rev"] = d["rev"] + 1
            store.save(d)
        settings.log("Conexão:", apps.CONNECTION.last["app"] if apps.CONNECTION.last else "app", action, new_item)
        return self.submit(200, dict(done, ok=True, id=new_item, rev=d["rev"]))

    def put_state(self, body):
        with store.LOCK:
            current = store.load()
            rev = body.get("rev", -1)
            if isinstance(rev, bool) or not isinstance(rev, (int, float, str)):
                raise ValueError("rev inválida.")
            try:
                rev = int(rev)
            except (ValueError, OverflowError):
                raise ValueError("rev inválida.") from None
            # O número desta gravação. A resposta que se perde na rede deixa a mudança guardada sem a tela saber: antes da seguinte ela pergunta se o
            # número está aqui (o persistir da tela), e o mesmo pedido de novo não grava outra vez
            request, stored = body.get("pedido"), current.get("pedidos") or []
            if isinstance(request, str) and request in stored:
                return self.submit(200, store.with_notice(current))
            if rev != current["rev"]:
                return self.submit(409, store.with_notice(current))
            current["pedidos"] = stored + [request]  # o normalizar tira o que não é um número destes
            before, no_backup = apps.published_before(current), current["ajustes"].get("backup_auto") is False
            for k in apps.USER_FIELDS:
                if k in body:
                    current[k] = body[k]
            if body.get("substituir_historico") and isinstance(body.get("historico"), list):
                current["historico"] = body["historico"]
            d = house.normalize(current)
            d["rev"] = current["rev"] + 1
            if body.get("zerar") is not True:
                hourly_salary.apply(d, date.today(), shared_data.uid)  # O salário pelas horas (a tela já faz o mesmo)
            if body.get("zerar") is True:
                # Começar do zero: a cópia de antes fica em Versões anteriores na hora
                store.store_version("antes-de-apagar", force=True)
                # com o gerencia.json que não abre, o Começar do zero grava assim mesmo (o ruim já tem a cópia ao lado,
                # gerencia.json.ruim-<quando>, do _bad_file)
                store.save(d, version=False, on_top=True)
                backup.reset_extras()
            else:
                store.save(d)
        apps.publish_if_changed(before, d)
        if no_backup and d["ajustes"]["backup_auto"]:  # Ligou o Criar backup sozinho: se falta o da semana, ele sai já
            threading.Thread(target=backup.auto_backup, daemon=True).start()
        return self.submit(200, store.with_notice(d))

    def put_indices(self, body):
        with store.LOCK:
            d = store.load()
            ind = d["indices"]
            changed = False
            for k in ("cdi", "selic", "ipca", "tr"):
                if k in body:
                    v = house.outside_number(body[k], k)
                    if not -50 < v < 200:
                        raise ValueError("Valor fora do esperado.")
                    if v != ind.get(k):
                        ind[k] = v
                        changed = True
            if changed:
                ind["auto"] = False  # valor digitado à mão não é sobrescrito sozinho
            if "auto" in body:
                ind["auto"] = bool(body["auto"])
            if changed:
                ind["fonte"] = "manual"
                ind["atualizado_em"] = settings.now_iso()
                ind["erro"] = None
            store.save(d, version=False)
        return self.submit(200, store.with_notice(d))

    def post_backup(self):
        return self.submit(200, backup.make_backup())

    def restore(self, name):
        if not re.fullmatch(r"gerencia-[\w\-]+\.json", name or ""):
            raise ValueError("Versão inválida.")
        origin = os.path.join(settings.VERSIONS, name)
        if not os.path.isfile(origin):
            raise ValueError("Essa versão não existe mais.")
        with open(origin, encoding="utf-8") as f:
            old = house.normalize(json.load(f))
        with store.LOCK:
            current = store.load()
            before = apps.published_before(current)
            store.store_version("antes-de-restaurar", force=True)
            old["rev"] = current["rev"] + 1
            if before is not None:  # os dados não abriram: ficam os índices da versão
                old["indices"] = current["indices"]
            store.save(old, version=False, on_top=True)
        apps.publish_if_changed(before, old)
        return self.submit(200, store.with_notice(old))


def routine():
    """Atualiza índices (a cada 12 h), grava o ponto do dia e republica os sensores a cada 15 min."""
    while True:
        try:
            d = store.read_correctly()  # Com os dados que não abriram, nada (o clear_photos apagaria as fotos da casa)
            ind = d["indices"]
            needs = ind.get("auto", True) and (
                not ind.get("atualizado_em")
                or ind.get("fonte") == "padrao"
                or datetime.now() - datetime.fromisoformat(ind["atualizado_em"]) > timedelta(hours=12))
            if needs:
                d = central_bank.refresh_indexes()
            if energy.live_energy():  # A conta de luz pelo consumo
                energy.energy_without_error()
            if energy.energy_live_price():  # O preço do kWh, de tempos em tempos
                energy.energy_price_auto()
            if energy._energy_read().get("ligado") is True:  # A bandeira do mês, direto da ANEEL
                energy.ANEEL.flag()
            if energy.energy_live_hour():
                energy.energy_by_hour()
            if energy.tariff_is_due():
                energy.check_tariff()
            if d["ajustes"]["openfinance"] and open_finance.BANKS_OPEN_FINANCE.immediately():  # O extrato dos bancos
                open_finance.banks_without_error()
                d = store.load()
            if work_hours.hours_on_the_spot():  # O salário por hora acompanha o dia útil que passa e o mês que vira
                d = store.load()
            if some := quotes.live_quotes():
                quotes.refresh_quotes(some)
                d = store.load()
            if fund_quotas.is_due():
                fund_quotas.quietly()
                d = store.load()
            today = date.today().isoformat()
            if d.get("investimentos") and not any(h.get("d") == today for h in d.get("historico", [])):
                with store.LOCK:
                    d = store.load()
                    store.save(d, version=False)
            else:
                sensors.publish_sensors_async(d)
            imports.clear_photos(d)
            apps.publish_integration(d)
            apps.publish_to_correria(d)
            savings_tips.tips_state(d)  # confere assinaturas novas e, a partir das 8h, os preços mais velhos que a frequência escolhida
            savings_tips.notify_tips(d)  # uma dica nova vai para o celular de quem foi escolhido
            usage.publish_usage_of_sensor()  # zera na virada do dia e volta depois que o Home Assistant reinicia
            card_limit.record_card_usage(d)  # O uso do limite dos cartões no mês
            quotes.brasilapi_refresh()  # Os feriados e os bancos
            tables.TABLES.refresh()  # Uma vez por dia
        except store.DataError:
            pass  # já está no registro
        except Exception as e:  # noqa: BLE001
            settings.log("Rotina:", e)
        unread_purchases.tidy_quietly()  # À parte, para o prazo dos textos valer sempre; depois da tabela, que pode entender um aviso que esperava
        time.sleep(15 * 60)


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.open_database()
    if os.path.exists(pdf_passwords.PASSWORDS_PATH):  # O de antes foi gravado sem a proteção
        safe_files.only_app_reads(pdf_passwords.PASSWORDS_PATH)
    apps.publish_integration()
    apps.publish_to_correria()
    threading.Thread(target=routine, daemon=True).start()
    threading.Thread(target=sensors.sensors_loop, daemon=True).start()  # Os sensores de volta depois que o Home Assistant reinicia
    threading.Thread(target=ACCESS.loop, daemon=True).start()  # Quem abre, para os outros apps e o menu do Home Assistant
    threading.Thread(target=backup.backup_loop, daemon=True).start()  # O Criar backup sozinho
    threading.Thread(target=investment_offers.oport_routine, daemon=True).start()  # oportunidades: o aviso no horário escolhido
    threading.Thread(target=quotes.brasilapi_refresh, daemon=True).start()  # Os feriados e os bancos logo ao abrir
    # as faturas do e-mail que ficaram esperando a senha e que uma senha já cadastrada abre
    threading.Thread(target=bill_emails.reread_emails_with_password, daemon=True).start()
    if bill_emails.LISTENING:
        bill_emails.LISTENING.begin()  # faturas por e-mail: só conecta com a opção ligada
        card_purchases.SHOPPING_LISTENING.begin()  # Idem, a compra do cartão pelo aviso do banco
    bill_emails.MAILBOXES.begin(bill_emails._email_enabled, bill_emails.email_arrived)
    srv = Server(("0.0.0.0", settings.PORT), Handler)
    settings.log(f"GerencIA {settings.VERSION} ouvindo na porta {settings.PORT} (dados em {settings.DATA_DIR})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
