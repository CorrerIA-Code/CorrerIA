"""CorrerIA: junta os apps da casa no WhatsApp (a API oficial da Meta), no Telegram, na Conversa e em qualquer IA com MCP. Cada app publica as suas
ferramentas (share/<app>/correria.json), e as mudanças só acontecem depois do «sim» da pessoa.

Dois servidores, só com a biblioteca padrão do Python:
- a tela, pelo painel do Home Assistant (ingress, porta 8099);
- a porta pública (8443, https com o certificado em /ssl): o webhook da Meta (/webhook, com a assinatura conferida) e, com as IAs de fora
ligadas, o MCP (/mcp) e o login (/.well-known/*, /registrar, /autorizar, /token); o resto responde 404."""
import os
import settings
from shared import home_country, moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receive(settings.DATA_DIR, os.path.join(settings.SHARE_DIR, "correria"), "correria", settings.log)

from shared.http_app import Request, Server
from shared import access_control
import base64
from shared import speech_text
import json
import re
import threading
import urllib.request
from datetime import datetime

import context  # primeiro: cria as peças do app depois de carregar todos os módulos
from services import year_correria as year
from integrations import apps
from integrations import phone_share
from ai import answer_care, central
from services import data_panel as backups
from integrations import google_account
from helpers.cut import cut
from shared import nfce
from shared.text_sizes import NAME, TEXT
from reports import report_correria as report
from services import number_options, sold_item
from ai import house_voice
from integrations import whatsapp
from integrations import youtube
from ai import ai_files, answer, mcp_server, memory, page_tool, providers, round_tools, screen_chat
from data import backup, message_log, store, tables
from integrations import (
    alexa_devices, browser_bridge, calendars, home_assistant, notebooks, outside_mcp, receipts, sensors,
    spotify_player, whatsapp_account, youtube_player,
)
from services import (
    access, arrivals, coding, config, from_phone, government_emails, home_alerts,
    house_search, notices, outside_keys, page_watch, parcel_tracking, parcels, public_door, radio, round_steps, state, telegram_inbox, topic_follow,
)
from board import house
from board import nasa
from board import pages
from board import photos
from board import states
from board import now
from board import preview
from board import screen


def whole(value):
    """O número que a tela mandou, ou 0."""
    return min(int(value), 10_000_000) if str(value).isdecimal() else 0


def from_query(path, name):
    return urllib.parse.parse_qs(path.partition("?")[2]).get(name, [""])[0]


class Screen(Request):
    APP = "CorrerIA"

    @property
    def ACCESS(self):  # quem abre este app
        return access.ACCESS
    server_version = "CorrerIA/" + settings.VERSION

    def log_message(self, fmt, *args):
        if settings.DEV and settings.LOG_HTTP:
            settings.log(self.address_string(), fmt % args)

    def full_path(self):
        return urllib.parse.urlparse(self.path).path  # com a barra do fim: /chrome e /chrome/ são diferentes

    def csp(self, body):
        return radio.page_csp(spotify_player.page_csp(body))

    def is_allowed(self):
        # O navegador diz de onde partiu o pedido: o que vem da página de outro site não muda nada aqui, venha de onde vier (um nome em http não traz
        # este cabeçalho: quem fecha a porta ao Chrome virtual é o PERMITIDOS)
        if self.command == "POST" and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site"):
            self.discard(self.dimension())
            self.submit(403, {"erro": "Use o CorrerIA pelo painel do Home Assistant."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.ALLOWED:
            browser_bridge.note_screen(self.headers)
            return self.is_released()
        if self.command == "POST":
            self.discard(self.dimension())
        self.send_error(403, "Use o CorrerIA pelo painel do Home Assistant.")
        return False

    def is_released(self):
        """Quem abre o CorrerIA vê só os apps que abre (apps.fora)."""
        if not super().is_released():
            return False
        login = self.user_id()
        apps.who_asks(login)
        if login and self.full_path().startswith("/api/"):
            apps.without_opening(k for k, _, _ in apps.FAMILY if not access_control.opens(settings.SHARE_DIR, k, login))
        return True

    def handle_one_request(self):
        apps.without_opening(())  # a mesma conexão traz pedidos de gente diferente
        apps.who_asks("")
        super().handle_one_request()

    def from_watch(self, p, c):
        """O aplicativo do relógio, pelo site: (status, resposta)."""
        return context.WATCH.serve(p[len("/api/relogio/"):], self.command, c, screen_chat.screen_person(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or ""))

    def chrome(self):
        """A tela do Chrome virtual (o neko, na própria máquina) pelo ingress do CorrerIA: só com a opção ligada e
        no amd64; o resto, o chrome.Chrome.encaminhar (também o WebSocket)."""
        if not (config.load_config()["chrome_on"] and context.CHROME.is_available()):
            return self.submit(404, {"erro": "não encontrado"})
        if self.full_path() == "/chrome":  # com a barra no fim, os arquivos do neko (relativos) ficam embaixo de /chrome/
            return self.submit(302, b"", "text/plain", {"Location": "chrome/"})
        return context.CHROME.forward(self)

    def central(self):
        """A central (embeddings, buscar, gerar e transcrever) para os outros apps: a chave e o X-App de cada um no lugar do painel."""
        try:
            body = self.json_body()
        except ValueError as e:
            return self.submit(400, {"erro": str(e)})
        status, resp = context.CENTRAL.serve(self.full_path(), self.headers, body, config.load_config())
        extra = {"Retry-After": str(resp["espera"])} if status == 429 and resp.get("espera") else None
        if status >= 500:
            settings.log("Central:", self.headers.get("X-App") or "?", self.full_path(), status, resp.get("erro"))
        return self.submit(status, resp, extra=extra)

    def speech_voice(self):
        """A pergunta por voz que o Home Assistant traz (MCP, pela rede de dentro)."""
        n, c = self.dimension(), config.load_config()
        if not c["voz_on"] or not context.VOICE_PT.checks(self.headers.get("Authorization")):
            self.discard(n)
            return self.submit(401 if c["voz_on"] else 404, {"erro": "Ligue Perguntar por voz no CorrerIA."})
        if not 0 < n <= settings.MAX_MCP:
            self.discard(n)
            return self.submit(413 if n > settings.MAX_MCP else 400, {"erro": "Pedido inválido."})
        body = self.rfile.read(n)
        asked_question, user_id = house_voice.request(body)
        context.VOICE_PT.saw(asked_question)
        status, resp = context.VOICE_MCP.http(body, {"id": house_voice.CON, "pessoa": mcp_server.voice_person(user_id), "cliente": house_voice.CLIENT, "so_ver": not c["voz_muda"]})
        return self.submit(status, b"" if resp is None else resp)

    # o que passa de 1 MB, em MB: os anexos (em base64), o áudio e o .zip do backup
    MAX_MB = {"/api/dados/importar": 42, "/api/central/gerar": 30, "/api/conversa": 80,  # quantas fotos a pessoa mandar juntas: a tela as deixa com 1.600 px
               "/api/central/transcrever": 17, "/api/alexa/audio": 42, "/api/nfce/ler": 4}

    def json_body(self):
        path = self.full_path()
        mb = self.MAX_MB.get(path, 1)
        if path in ("/api/central/gerar", "/api/central/transcrever"):  # em base64, um terço a mais
            mb = max(mb, ai_files.attachments_mb() * 3 // 2)
        return super().json_body(mb * 1024 * 1024, "Pedido grande demais.")

    def central_chrome(self, p):
        """Ponte autenticada (X-App + Authorization) para o InventarIA usar o Chrome virtual no cupom fiscal."""
        try:
            context.CENTRAL._who(self.headers)
        except central.Refusal as r:
            return self.submit(r.status, r.body)
        try:
            if p == "/api/central/chrome/estado":
                return self.submit(200, {**context.CHROME.state(), "tela": browser_bridge.correria_screen()})
            c = self.json_body()
            if p == "/api/central/chrome/ligar":
                return self.submit(200, {**context.CHROME.enable(), "tela": browser_bridge.correria_screen()})
            if p == "/api/central/chrome/tela":
                return self.submit(200, context.CHROME.screen(c.get("largura"), c.get("altura")))
            if p == "/api/central/chrome/abrir":
                return self.submit(200, {**receipts.nfce_open(c, full_screen=True), "tela": browser_bridge.correria_screen()})
            if p == "/api/central/chrome/restaurar":
                return self.submit(200, context.CHROME.restore_window(close_notes=nfce.is_invoice_url))
            if p == "/api/central/chrome/ler":
                read_data = context.CHROME.read_html(preferred_url=str(c.get("url") or "").strip(), choose=nfce.is_invoice_url)
                return self.submit(200, read_data)
            return self.submit(404, {"erro": "Não achei."})
        except (ValueError, LookupError, OSError) as e:
            return self.submit(400, {"erro": str(e)})

    def hub_gerencia(self, p):
        """Ponte autenticada (X-App + Authorization) para o InventarIA ler contas/categorias e lançar o gasto da nota no GerencIA."""
        try:
            context.CENTRAL._who(self.headers)
        except central.Refusal as r:
            return self.submit(r.status, r.body)
        ger = next((a for a in context.APPS.item_list() if a.get("app") == "gerencia" and a.get("ferramentas")), None)
        if p == "/api/central/gerencia/opcoes":
            if not ger:
                return self.submit(200, {"ligado": False, "contas": [], "categorias": []})
            try:
                raw = context.APPS.use(ger, "cadastros", {}, None, "InventarIA", timeout=10)
                d = json.loads(raw or "{}")
            except (apps.AppError, apps.ToolError, ValueError):
                return self.submit(200, {"ligado": False, "contas": [], "categorias": []})
            accounts = [
                {
                    "id": str(c.get("id") or ""),
                    "nome": str(c.get("nome") or ""),
                    "banco": str(c.get("banco") or ""),
                    "cartao": bool(c.get("cartao_de_credito")),
                    "debito": c.get("cartao_de_debito") is not False,
                    **settings.color_ok(c.get("cor")),
                }
                for c in (d.get("contas") or []) if isinstance(c, dict) and c.get("id")
            ]
            categories = [
                {"id": str(c.get("id") or ""), "nome": str(c.get("nome") or ""), **settings.color_ok(c.get("cor"))}
                for c in (d.get("categorias") or []) if isinstance(c, dict) and c.get("id") and (c.get("tipo") or "despesa") == "despesa"
            ]
            return self.submit(200, {"ligado": True, "contas": accounts, "categorias": categories})
        if p == "/api/central/gerencia/lancar":
            if not ger:
                return self.submit(400, {"erro": "O GerencIA não está conectado ao CorrerIA."})
            try:
                c = self.json_body()
                desc = cut(c.get("descricao"), NAME)
                value = round(float(c.get("valor") or 0), 2)
                if not desc or value <= 0:
                    raise ValueError("Informe a descrição e o valor da despesa.")
                args = {"tipo": "despesa", "descricao": desc, "valor": value}
                data = str(c.get("data") or "").strip()
                if re.match(r"^\d{4}-\d{2}-\d{2}$", data):
                    args["data"] = data
                if str(c.get("conta") or "").strip():
                    args["conta"] = cut(c.get("conta"), NAME)
                if str(c.get("categoria") or "").strip():
                    args["categoria"] = cut(c.get("categoria"), NAME)
                if c.get("cartao") is True:
                    args["cartao"] = True
                    parc = int(c.get("parcelas") or 1)
                    if 2 <= parc <= 120:
                        args["parcelas"] = parc
                        args["parcela_atual"] = 1
                        # O total da nota, para as parcelas somarem o total (3 × R$ 33,33 perde um centavo). O GerencIA que não conhece o
                        # valor_total recusaria o lançamento: nele fica o valor de cada uma
                        total = round(float(c.get("valor_total") or 0), 2)
                        if total > 0 and now.tool_accepted(ger, "lancar", "valor_total"):
                            args["valor_total"] = total
                obs = cut(c.get("obs"), TEXT)
                if obs:
                    args["obs"] = obs
                txt = context.APPS.use(ger, "lancar", args, None, "InventarIA", timeout=15)
                return self.submit(200, {"ok": True, "texto": str(txt or "")})
            except (ValueError, TypeError, apps.AppError, apps.ToolError) as e:
                return self.submit(400, {"erro": str(e)})
        return self.submit(404, {"erro": "Não achei."})

    def hub_sale(self, p):
        """O InventarIA vendeu um item: o que era dele nos outros apps, parar o que a pessoa escolheu e voltar (sold_item.py)."""
        try:
            if context.CENTRAL._who(self.headers) != "inventario":
                return self.submit(403, {"erro": "Só o InventarIA usa esta rota."})
        except central.Refusal as r:
            return self.submit(r.status, r.body)
        try:
            return self.submit(200, {"ver": context.SALE.view, "encerrar": context.SALE.terminate, "voltar": context.SALE.go_back}[sold_item.ROUTE_LIST[p]](self.json_body()))
        except ValueError as e:
            return self.submit(400, {"erro": str(e)})

    def hub_note(self, p):
        """O InventarIA procura no Gmail a nota de um item, quando a pessoa toca lá. Só o de quem está em Quem recebe."""
        try:
            if context.CENTRAL._who(self.headers) != "inventario":
                return self.submit(403, {"erro": "Só o InventarIA usa esta rota."})
        except central.Refusal as r:
            return self.submit(r.status, r.body)
        try:
            c = self.json_body()
            who = browser_bridge.who_searches_invoice(c.get("quem"))
            if p == "/api/central/nota/procurar":
                r = {"emails": context.EMAILS.search_invoice(who, str(c.get("nome") or "")[:200], str(c.get("loja") or "")[:80], c.get("dia"))}
            else:
                r = context.EMAILS.grab_invoice(who, str(c.get("email") or ""))
            return self.submit(200, r)
        except google_account.GoogleError as e:
            settings.log("Nota no e-mail:", str(e))
            return self.submit(502, {"erro": str(e)})
        except ValueError as e:
            return self.submit(400, {"erro": str(e)})

    def do_GET(self):
        p = self.full_path()
        if p == house_voice.PATH:  # Sem conversa aberta: cada pergunta é um POST
            return self.submit(405, {"erro": "Use POST."}, extra={"Allow": "POST"})
        if not p.startswith("/api/"):
            return self.read(p)
        try:
            return self.read(p)
        except ConnectionError:  # quem pediu já foi embora
            raise
        except Exception as e:  # noqa: BLE001 - 1.158.0: sem resposta nenhuma, a tela achava que era a rede
            settings.log("Erro", p, repr(e))
            return self.submit(500, {"erro": settings.ERROR_TXT})

    def read(self, p):
        if p == "/api/central/chrome/estado":
            return self.central_chrome(p)
        if p == "/api/central/gerencia/opcoes":
            return self.hub_gerencia(p)
        if not self.is_allowed():
            return None
        if p == "/api/estado":
            return self.submit(200, state.app_state(screen_chat.screen_person(self.headers)[1], whole(from_query(self.path, "registro"))))
        if p == "/api/acesso":
            return self.about_access(lambda: access.ACCESS.state(self.headers.get("X-Remote-User-Id")))
        if p.startswith("/api/relogio/"):
            try:
                return self.submit(*self.from_watch(p, {}))
            except ValueError as e:
                return self.submit(400, {"erro": str(e)})
        if p == "/api/novidades":  # A versão que está rodando e as cinco de antes
            return self.submit(200, {"versoes": settings.NEWS_ITEMS})
        if p == "/api/conversa":
            person, key = screen_chat.screen_person(self.headers)
            return self.submit(200, {**screen_chat.conversation_page(key, from_query(self.path, "id"), whole(from_query(self.path, "desde"))), "pessoa": person["nome"], "ola": screen_chat.screen_hello(self.headers),
                                     "ronda": round_steps.rounds_state(key)})
        if p == "/api/conversa/anteriores":  # ?id=…&ate=…: as mensagens de antes das que a tela já tem
            try:
                return self.submit(200, screen_chat.earlier_messages(screen_chat.screen_person(self.headers)[1], from_query(self.path, "id"), whole(from_query(self.path, "ate"))))
            except ValueError as e:
                return self.submit(400, {"erro": str(e)})
        if p == "/api/dados":  # Os backups da pasta share e as versões anteriores
            return self.submit(200, backup.data_state())
        if p == "/api/dados/exportar":  # o .zip com tudo, para baixar
            try:
                z = backup.export_or_error()
            except backups.DataError as e:
                return self.submit(400, {"erro": str(e)})
            return self.submit(200, z, "application/zip",
                               {"Content-Disposition": f'attachment; filename="{backups.name_of_file()}"'})
        if p == "/api/dados/banco":  # O Banco de dados (SQLite)
            no = access.refuse_data(p, str(self.headers.get("X-Remote-User-Id") or ""))
            if no:
                return self.submit(no[0], {"erro": no[1]})
            try:
                b = store.download_database()
            except (OSError, ValueError) as e:
                return self.submit(400, {"erro": str(e)})
            return self.submit(200, b, "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="correria-{settings.now_iso()[:10]}.db"'})
        if p == "/api/conversa/passo":  # O que a IA está fazendo agora nesta conversa
            return self.submit(200, {"passo": answer.STEPS.get("tela:" + screen_chat.screen_person(self.headers)[1], "")})
        if p == "/api/encomendas":
            return self.submit(200, parcels.parcels_screen())
        if p == "/api/paginas":
            return self.submit(200, page_watch.on_screen())
        if p == "/api/assuntos":
            return self.submit(200, topic_follow.on_screen())
        if p == "/api/celular":
            return self.submit(200, from_phone.phone_screen(str(self.headers.get("X-Remote-User-Id") or "")))
        if p == "/api/celular/blocos":
            try:
                return self.submit(200, {"blocos": from_phone.memoria_blocks()})
            except (apps.AppError, apps.ToolError) as e:
                settings.log(f"{phone_share.TITLE}: o MemorIA não mandou os blocos:", type(e).__name__)
                return self.submit(502, {"erro": "O MemorIA não respondeu. Tente de novo."})
        if p == "/api/encomendas/comodos":
            try:
                return self.submit(200, {"comodos": parcels.comodos_do_inventaria(screen_chat.screen_person(self.headers)[0])})
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/programar":  # Só quem administra
            no = access.refuse_data(p, str(self.headers.get("X-Remote-User-Id") or ""))
            return self.submit(no[0], {"erro": no[1]}) if no else self.submit(200, coding.schedule_screen())
        if p == "/api/alexa":
            try:
                return self.submit(200, alexa_devices.ALEXA.screen())
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/mcps":  # Só quem administra
            no = access.refuse_data("/api/mcps/salvar", str(self.headers.get("X-Remote-User-Id") or ""))
            return self.submit(no[0], {"erro": no[1]}) if no else self.submit(200, outside_mcp.screen())
        if p == "/api/chegadas":
            try:
                return self.submit(200, arrivals.arrivals_screen())
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/despertador":
            try:
                return self.submit(200, home_alerts.wake_alarm_screen())
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/saiu":  # Saiu e esqueceu ligado: o que está ligado agora e quem está sem localização
            try:
                return self.submit(200, home_alerts.screen_left())
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/caixas":  # As caixas da casa que dão recado
            try:
                return self.submit(200, home_alerts.speakers_screen())
            except ValueError as e:
                return self.submit(502, {"erro": str(e)})
        if p == "/api/lembrancas":  # O que a casa pediu para a IA lembrar
            return self.submit(200, {"lembrancas": memory.memories(), "max": memory.MAX_MEMORIES})
        if p == "/api/quadro":  # O que o Quadro da Tela cheia mostra agora
            return self.submit(200, screen.board_pages())
        if p == "/api/fotos":  # As fotos do quadro Fotos; a tela sorteia
            return self.submit(200, photos.listing())
        if p.startswith("/api/fotos/"):  # o código é da própria foto: a cópia nunca muda, e o navegador guarda
            photo, kind = photos.read(p[len("/api/fotos/"):]) or nasa.PHOTO.image(p[len("/api/fotos/"):]) or (None, "")
            return self.submit(200, photo, kind, {"Cache-Control": "private, max-age=31536000, immutable"}) if photo else self.submit(404, {"erro": "não encontrado"})
        if p == "/api/agora":  # A tela Agora (?novo=1 lê de novo)
            new_item = "novo=1" in (urllib.parse.urlparse(self.path).query or "")
            return self.submit(200, now.now_data(screen_chat.screen_person(self.headers)[0], force=new_item))
        if p == "/api/casa/graficos":  # Os gráficos da casa (?novo=1 pergunta de novo aos apps)
            new_item = "novo=1" in (urllib.parse.urlparse(self.path).query or "")
            return self.submit(200, now.home_charts(force=new_item))
        if p == "/api/quadro/sensores":  # os sensores do Home Assistant para escolher (?q= o nome, o id ou a área)
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            est, map_data = states.board_states()
            pot = (q.get("tipo") or [""])[0] == "potencia"  # As prontas da energia escolhem só entre os de potência
            r = {"sensores": pages.sensor_list(est, (q.get("q") or [""])[0][:80], map_data, power=pot)}
            if pot:  # e o que elas usam sem escolha: os aparelhos da Energia do Home Assistant (nenhum: todos os de potência)
                by_id = {x.get("entity_id"): x for x in est}
                r["automatico"] = [{"id": a["id"], "nome": a["nome"], "valor": house.value(by_id[a["id"]]), "area": map_data.get(a["id"], "")}
                                   for a in states.energy_board(est) if a["topo"]]
            return self.submit(200, r)
        if p == "/api/rondas/editor":  # As rondas para editar, as etapas prontas e o modo avançado
            return self.submit(200, round_steps.round_editor())
        if p == "/api/rondas":  # As rondas que dá para fazer agora (os cômodos vêm do InventarIA)
            person, key = screen_chat.screen_person(self.headers)
            return self.submit(200, dict(round_steps.rounds_state(key, person, list_items=True), aviso=home_alerts.people_of_notice(self.headers.get("X-Remote-User-Id") or "")))
        if p in ("/api/relatorio", "/api/relatorio.pdf"):  # Relatório das rondas (JSON e PDF)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            date_range = (qs.get("periodo") or ["30d"])[0]
            round_id = (qs.get("ronda") or [""])[0]
            person = screen_chat.screen_person(self.headers)[0]
            try:
                data_r = round_steps.report_rounds_data(person, date_range=date_range, round_id=round_id, src=(qs.get("de") or [""])[0], until=(qs.get("ate") or [""])[0],
                                                        how_many=whole((qs.get("quantas") or [0])[0]))
            except ValueError as e:  # O Outro sem as duas datas, ou com o De depois do Até; Os dados sem abrir
                return self.submit(400, {"erro": str(e)})
            # Com historico=0 (a chave Mostrar histórico desligada), sem o Histórico
            if (qs.get("historico") or ["1"])[0] == "0":
                data_r = dict(data_r, historico=[])
            if p == "/api/relatorio":
                return self.submit(200, data_r)
            color = (qs.get("cor") or ["#FF5A4F"])[0]
            # Os gráficos da casa, os mesmos da tela (o home_charts dos Gráficos, guardado 10 minutos). Na ordem da tela e sem os
            # escondidos (a Ordem dos cartões do Relatório)
            cfg = config.load_config()
            body = report.generate_pdf(dict(data_r, casa=now.home_charts()["graficos"] if context.APPS.item_list() else []), color=color,
                                        order=cfg["relatorio_ordem"], hidden_items=cfg["relatorio_ocultos"], with_ai=cfg["ia_on"])
            today = datetime.now().strftime("%Y-%m-%d")
            return self.submit(200, body, "application/pdf",
                               {"Content-Disposition": f'attachment; filename="correria-rondas-{today}.pdf"'})
        if p in ("/api/ano", "/api/ano.pdf"):  # O ano da casa (JSON e PDF)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                data_a = round_steps.home_year((qs.get("ano") or [""])[0], (qs.get("dinheiro") or ["0"])[0] == "1")
            except ValueError as e:
                return self.submit(400, {"erro": str(e)})
            if p == "/api/ano":
                return self.submit(200, data_a)
            return self.submit(200, year.generate_pdf(data_a, color=(qs.get("cor") or ["#FF5A4F"])[0], with_ai=config.load_config()["ia_on"]), "application/pdf",
                               {"Content-Disposition": f'attachment; filename="correria-ano-{data_a["ano"]}.pdf"'})
        if p.startswith("/api/notebook/"):  # Os notebooks da conta do Google
            try:
                return self.submit(200, notebooks.notebook_get(p))
            except (ValueError, LookupError) as e:
                return self.submit(400, {"erro": str(e)})
        if p.startswith("/api/google/"):  # Os blocos do MemorIA que dão para virar documento
            try:
                return self.submit(200, calendars.google_get(p))
            except (ValueError, LookupError) as e:
                return self.submit(400, {"erro": str(e)})
        if p == "/chrome" or p.startswith("/chrome/"):  # A tela do Chrome virtual (o neko), pelo ingress daqui
            return self.chrome()
        if p == "/api/chrome":  # O Chrome virtual (a Tela cheia pergunta até ficar pronto)
            st = context.CHROME.state()
            if urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("tocando") == ["1"]:  # Antes de fechar por falta de uso, um vídeo tocando conta como uso
                st["tocando"] = context.CHROME.playing()
            return self.submit(200, st)
        if p == "/api/nfce/destinos":  # Cupom fiscal (estado do Chrome virtual e cômodos do InventarIA)
            person, _ = screen_chat.screen_person(self.headers)
            return self.submit(200, receipts.nfce_destinations(person))
        if p.startswith("/api/youtube"):  # O YouTube da Tela cheia
            try:
                return self.submit(200, youtube_player.youtube_get(p, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))
            except (ValueError, LookupError, youtube.YouTubeError) as e:
                return self.submit(400, {"erro": str(e)})
        if p.startswith("/api/spotify/"):  # O Spotify da Tela cheia
            return self.submit(*spotify_player.answer(self))
        if p == "/api/radio" or p.startswith("/api/radio/"):
            try:
                return self.submit(200, radio.answer_get(p, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))
            except (ValueError, LookupError) as e:
                return self.submit(400, {"erro": str(e)})
        if p == "/api/conversas":  # ?q= procura no nome e nas mensagens
            q = from_query(self.path, "q")
            return self.submit(200, {**screen_chat.conversations_screen(screen_chat.screen_person(self.headers)[1], q, whole(from_query(self.path, "quantas"))), "busca": q.strip()[:80]})
        return self.file(settings.WWW, p)

    def speech(self):
        """POST /api/fala: o microfone da conversa (PCM de 16 kHz, 16 bits, mono, como o Assist) -> {texto}."""
        n = self.dimension()
        if n < 0:
            return self.submit(400, {"erro": "Pedido inválido."})
        if n > speech_text.PCM_MAX:
            self.discard(n)
            return self.submit(413, {"erro": "Fale até 5 minutos de cada vez."})
        audio = self.rfile.read(n) if n > 0 else b""
        try:
            return self.submit(200, {"texto": context.SPEECH.text(audio, "wav", config.load_config()["fala"])})
        except speech_text.SpeechError as e:
            return self.submit(400, {"erro": str(e)})

    def do_POST(self):
        p = self.full_path()
        if p in central.ROUTE_LIST:  # Os outros apps, pela rede interna, com a chave de cada um (não é o painel)
            return self.central()
        if p.startswith("/api/central/chrome/"):  # Chrome virtual para o InventarIA (cupom fiscal)
            return self.central_chrome(p)
        if p.startswith("/api/central/gerencia/"):  # Lançar gasto da nota no GerencIA pelo InventarIA
            return self.hub_gerencia(p)
        if p in sold_item.ROUTE_LIST:
            return self.hub_sale(p)
        if p in ("/api/central/nota/procurar", "/api/central/nota/pegar"):
            return self.hub_note(p)
        if p == house_voice.PATH:  # O Home Assistant, com a chave que ele recebeu deste app
            return self.speech_voice()
        if not self.is_allowed():
            return None
        if p == "/api/fala":
            return self.speech()
        if p == "/chrome" or p.startswith("/chrome/"):  # O login e a API do neko
            return self.chrome()
        no = access.refuse_data(p, str(self.headers.get("X-Remote-User-Id") or ""))
        if no:  # Antes de olhar o que veio
            self.discard(self.dimension())
            return self.submit(no[0], {"erro": no[1]})
        try:
            c = self.json_body()
            if p == "/api/acesso":
                return self.about_access(lambda: access.ACCESS.do_change(self.headers.get("X-Remote-User-Id"), c))
            if p == "/api/chegadas/testar":
                return self.submit(200, arrivals.testar_chegadas(self.headers.get("X-Remote-User-Id") or ""))
            if p.startswith("/api/programar/"):
                r = coding.schedule_post(p, c, *screen_chat.screen_person(self.headers))
                return self.submit(200, r) if r else self.submit(404, {"erro": "Não achei."})
            if p.startswith("/api/alexa/"):
                r = alexa_devices.alexa_post(p, c)
                return self.submit(200, r) if r else self.submit(404, {"erro": "Não achei."})
            if p.startswith("/api/mcps/"):
                r = outside_mcp.mcps_post(p, c)
                return self.submit(200, r) if r else self.submit(404, {"erro": "Não achei."})
            if p.startswith("/api/chegadas/"):
                r = arrivals.arrivals_post(p, c)
                return self.submit(200, r) if r else self.submit(404, {"erro": "Não encontrado."})
            if p.startswith("/api/celular/"):
                r = from_phone.phone_post(p, c, str(self.headers.get("X-Remote-User-Id") or ""))
                return self.submit(200, r) if r else self.submit(404, {"erro": "Não encontrado."})
            if p == "/api/procurar":
                return self.submit(200, house_search.search_home(c, screen_chat.screen_person(self.headers)[0]))
            if p == "/api/config":
                # Com uma chave no meio, o pedido inteiro é de quem administra: nada fica gravado pela metade
                login = str(self.headers.get("X-Remote-User-Id") or "")
                no = access.refuse_data("/api/central/chave", login) if access.touches_key(c) else access.refuse_options(c, login)
                if no:
                    return self.submit(no[0], {"erro": no[1]})
                # Estas mudam só pelo /api/mcp/…, pelo /api/voz/mudar e pelo /api/leitor/casa, que conferem quem administra
                for k in ("acesso_aviso", "mcp_telas", "voz_on", "voz_muda", "voz_fora", "crawl4ai_url", "crawl4ai_token"):
                    c.pop(k, None)
                if isinstance(c.get("quadro_mudar"), dict):
                    photos.check_source(c["quadro_mudar"].get("lista"))
                config.save_config(c)
                return self.submit(200, state.app_state())
            if p == "/api/fotos/pasta":  # A pasta da casa, no quadro Fotos: onde pôr as fotos e quantas há
                return self.submit(200, photos.look_in_folder())
            if p == "/api/services/key":  # A chave de um serviço grátis de fora: confere e guarda (vazia, apaga)
                config.save_config(outside_keys.tested(c))
                return self.submit(200, state.app_state())
            if p == "/api/leitor/casa":  # O Crawl4AI num computador da casa: confere e guarda (sem endereço, apaga)
                config.save_config(page_tool.tested_home(c))
                return self.submit(200, state.app_state())
            if p == "/api/leitor/testar":  # O Testar do Leitor de página, com um link
                return self.submit(200, dict(page_tool.try_page(c.get("link")), estado=state.app_state()))
            if p.startswith("/api/youtube/"):
                return self.submit(200, youtube_player.youtube_post(p, c))
            if p.startswith("/api/spotify/"):
                return self.submit(*spotify_player.answer(self, c))
            if p.startswith("/api/radio/"):
                return self.submit(200, radio.answer_post(p, c))
            if p == "/api/chrome/ligar":  # Liga o Chrome virtual (só com a opção ligada, no amd64)
                return self.submit(200, context.CHROME.enable())
            if p == "/api/chrome/parar":  # A tela fechou o Chrome virtual por falta de uso; desliga na hora
                return self.submit(200, context.CHROME.no_usage())
            if p == "/api/chrome/tela":  # A tela virtual no formato do lugar dela na Tela cheia
                return self.submit(200, context.CHROME.screen(c.get("largura"), c.get("altura")))
            if p == "/api/nfce/abrir":  # Abre a URL/chave da NFC-e no Chrome virtual
                return self.submit(200, receipts.nfce_open(c))
            if p == "/api/nfce/ler":  # Extrai itens da aba aberta no Chrome virtual ou de XML/HTML importado
                return self.submit(200, receipts.nfce_read(c))
            if p == "/api/nfce/enviar":  # Cadastra os itens conferidos no InventarIA (Consumíveis ou Itens)
                person, _ = screen_chat.screen_person(self.headers)
                return self.submit(200, receipts.nfce_send(c, person))
            if p == "/api/central/chave":  # O Salvar e testar das chaves do Gemini e do Claude
                return self.submit(200, providers.hub_key(c))
            if p == "/api/central/modelo":  # O campo Modelo: testa o escolhido e, se ele responde, guarda
                return self.submit(200, providers.hub_model(c))
            if p == "/api/central/vistos":  # A lista de modelos foi aberta
                return self.submit(200, providers.hub_seen(c))
            if p == "/api/modelo/testar":  # O Testar no meu celular do aviso de modelo novo
                return self.submit(200, notices.testar_aviso_modelo(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/despertador/testar":
                return self.submit(200, home_alerts.testar_despertador(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/saiu/testar":
                return self.submit(200, home_alerts.testar_saiu(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/caixas/testar":
                return self.submit(200, {"ok": True, "caixas": home_alerts.SPEAKERS.testar() if settings.TOKEN else round_tools._speaker_names(config.load_config()["falar_onde"])})
            if p.startswith("/api/notebook/"):
                return self.submit(200, notebooks.notebook_post(p, c))
            if p.startswith("/api/google/"):
                return self.submit(200, calendars.google_post(p, c))
            if p.startswith("/api/agendas/"):
                return self.submit(200, calendars.calendars_post(p, c))
            if p.startswith("/api/outlook/"):
                return self.submit(200, calendars.outlook_post(p, c))
            if p == "/api/pessoa":
                whatsapp_account.save_person(c.get("id"), c.get("numero"))
                return self.submit(200, state.app_state())
            if p.startswith("/api/telegram/"):
                r = telegram_inbox.answer_screen(p, c)
                return self.submit(404, {"erro": "Não achei."}) if r is None else self.submit(200, r or state.app_state())
            if p == "/api/conferir":
                whatsapp_account.check_account()
                return self.submit(200, state.app_state())
            if p.startswith("/api/relogio/"):
                return self.submit(*self.from_watch(p, c))
            if p == "/api/conversa":
                person, key = screen_chat.screen_person(self.headers)
                return self.submit(200, dict(screen_chat.talk_once(c, person, key), ronda=round_steps.rounds_state(key)))
            if p == "/api/dados/entendi":  # O aviso de que os dados voltaram a uma versão sai, para a casa toda
                store.forget_return()
                return self.submit(200, state.app_state())
            if p == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.submit(200, tables.refresh_now(config.load_config()["ia_on"]))
            if p.startswith("/api/dados/"):  # Backup, restaurar, importar e começar do zero
                if p == "/api/dados/backup":
                    backup.make_backup()
                elif p == "/api/dados/restaurar":
                    backup.restore_data(str(c.get("origem") or ""), str(c.get("nome") or ""))
                elif p == "/api/dados/importar":
                    try:
                        raw = base64.b64decode(str(c.get("zip") or "").split(",")[-1], validate=True)
                    except ValueError:
                        raise backups.DataError(backups.INCOMPLETE) from None
                    backup.replace_data(raw, "importar")
                elif p == "/api/dados/zerar":
                    if c.get("confirmar") is not True:
                        raise ValueError("Confirme para começar do zero.")
                    backup.start_from_scratch()
                else:
                    return self.submit(404, {"erro": "Não achei."})
                return self.submit(200, backup.data_state())
            if p == "/api/lembrancas":  # {acao: nova, texto} ou {acao: apagar, id}
                if c.get("acao") == "apagar":
                    memory.forget_memory(str(c.get("id") or ""))
                else:
                    memory.remember(c.get("texto"), screen_chat.screen_person(self.headers)[0])
                return self.submit(200, {"lembrancas": memory.memories(), "max": memory.MAX_MEMORIES})
            if p == "/api/rondas/editor":  # Salvar, apagar, voltar ao original, o modo avançado
                return self.submit(200, round_steps.edit_rounds(c))
            if p == "/api/rondas/pular":  # A ronda que vence hoje, sem fazer
                return self.submit(200, round_steps.skip_round(c))
            if p == "/api/quadro/previa":  # A Prévia da janela do quadro (uma lista só, sem gravar)
                return self.submit(200, preview.board_preview(c.get("lista"), screen_chat.screen_person(self.headers)[0]))
            if p == "/api/resumo/testar":  # O resumo de hoje, agora, só para quem está na tela
                return self.submit(200, notices.testar_resumo(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/ronda/testar":  # O Testar no meu celular
                return self.submit(200, notices.testar_aviso_ronda(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/ronda":  # Começar, próxima etapa, voltar ou sair
                person, key = screen_chat.screen_person(self.headers)
                return self.submit(200, screen_chat.round_one_time(c, person, key))
            if p in ("/api/conversa/limpar", "/api/conversa/nova", "/api/conversa/apagar-todas"):
                round_steps.leave_round(screen_chat.screen_person(self.headers)[1])  # A ronda é da conversa em que começou
            if p == "/api/conversa/limpar":  # apaga a conversa aberta (o botão antigo; hoje a lista tem o Apagar de cada uma)
                key = screen_chat.screen_person(self.headers)[1]
                screen_chat._write_screen(key, [])
                answer.store_pending("tela:" + key, None)
                return self.submit(200, {"mensagens": []})
            if p == "/api/conversa/nova":
                return self.submit(200, screen_chat.new_conversation(screen_chat.screen_person(self.headers)[1], whole(c.get("quantas"))))
            if p == "/api/conversa/abrir":
                key = screen_chat.screen_person(self.headers)[1]
                r = screen_chat.open_conversation(key, str(c.get("id") or ""), {1: 1, -1: -1}.get(c.get("passo"), 0), whole(c.get("quantas")))
                if not r.get("fim"):  # sem vizinha, a pessoa continua na mesma conversa, e a ronda também
                    round_steps.leave_round(key)
                return self.submit(200, r)
            if p == "/api/conversa/apagar":
                return self.submit(200, screen_chat.delete_conversation(screen_chat.screen_person(self.headers)[1], str(c.get("id") or ""), whole(c.get("quantas"))))
            if p == "/api/conversa/desfazer-apagar":
                return self.submit(200, screen_chat.undo_delete(screen_chat.screen_person(self.headers)[1], str(c.get("id") or ""), whole(c.get("quantas"))))
            if p == "/api/conversa/apagar-todas":
                return self.submit(200, screen_chat.delete_all(screen_chat.screen_person(self.headers)[1]))
            if p == "/api/conversa/lida":  # {conversa, lidas}: a tela mostrou estas mensagens
                return self.submit(200, screen_chat.read_conversation(screen_chat.screen_person(self.headers)[1], str(c.get("conversa") or ""), c.get("lidas")))
            if p == "/api/mcp/decidir":  # So_ver: a conexão lê e não muda nada
                person, _ = screen_chat.screen_person(self.headers)
                mcp_server.AUT.decide(c.get("id"), c.get("aprovar") is True, person, view_only=c.get("so_ver") is True)
                mcp_server.remove_order_notice()
                return self.submit(200, state.app_state())
            if p == "/api/mcp/escolher":  # {id, so_ver}: Só ver ou Ver e mudar numa IA conectada
                if not isinstance(c.get("so_ver"), bool):
                    raise ValueError("Escolha Ver e mudar ou Só ver.")
                mcp_server.AUT.choose(c.get("id"), c["so_ver"])
                return self.submit(200, state.app_state())
            if p == "/api/mcp/desconectar-todas":  # Só quem administra (refuse_data)
                mcp_server.disconnect_ai()
                mcp_server.remove_order_notice()  # os pedidos em aberto saem junto
                return self.submit(200, state.app_state())
            if p == "/api/mcp/desconectar":
                mcp_server.disconnect_ai(c.get("id"))
                return self.submit(200, state.app_state())
            if p == "/api/mcp/avisar":  # Só quem administra (refuse_data)
                config.save_config({"acesso_aviso": c.get("on")})
                return self.submit(200, state.app_state())
            if p == "/api/mcp/telas":
                config.save_config({"mcp_telas": c.get("on")})
                return self.submit(200, state.app_state())
            if p == "/api/voz/mudar":  # {on, muda, fora}: só quem administra (refuse_data)
                config.save_config({f"voz_{k}": c[k] for k in ("on", "muda", "fora") if k in c})
                return self.submit(200, state.app_state())
            if p == "/api/ia/verificar":  # As IAs do Home Assistant de novo; o erro da última chamada sai
                home_assistant.forget_ais()
                settings.STATE["ia"] = None
                return self.submit(200, state.app_state())
            if p == "/api/fala/verificar":  # O Verificar de novo do Falar: os motores de fala para texto de novo
                context.SPEECH.forget()
                return self.submit(200, state.app_state())
            if p == "/api/registro/limpar":  # Só o do lugar em que a pessoa está (WhatsApp, Telegram ou MCP)
                message_log.clear(c["canal"] if c.get("canal") in ("mcp", "telegram") else "whatsapp")
                return self.submit(200, state.app_state())
            if p == "/api/aprovar/testar":  # O Testar no meu celular do Aprovar no celular
                return self.submit(200, mcp_server.testar_aprovar(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/emails/testar":  # O dos e-mails do governo
                return self.submit(200, government_emails.testar_emails(self.headers.get("X-Remote-User-Id") or ""))
            if p.startswith("/api/emails/"):
                return self.submit(200, government_emails.emails_post(p, c, *screen_chat.screen_person(self.headers)))
            if p.startswith("/api/rastreio/"):
                return self.submit(200, parcel_tracking.answer(p, c, screen_chat.screen_person(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/paginas/"):
                return self.submit(200, page_watch.answer(p, c, screen_chat.screen_person(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/assuntos/"):
                return self.submit(200, topic_follow.answer(p, c, screen_chat.screen_person(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/encomendas/"):
                return self.submit(200, parcels.parcels_post(p, c, screen_chat.screen_person(self.headers)[0]))
            return self.submit(404, {"erro": "não encontrado"})
        except (ValueError, LookupError, whatsapp.WhatsAppError) as e:
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro", p, repr(e))
            return self.submit(500, {"erro": settings.ERROR_TXT})


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.open_datastore()  # O arquivo que estragou volta antes de qualquer gravação
    c = config.load_config()  # cria o token de verificação na primeira vez
    round_steps.back_rounds()  # A ronda que o app deixou no meio, antes de atender (a próxima mensagem do WhatsApp pode ser dela)
    hook = public_door.WebhookServer(("0.0.0.0", settings.WEBHOOK_PORT), public_door.Webhook)
    if settings.TOKEN:
        home_country.use(lambda: home_assistant.ha_get("/config", timeout=5))
    threading.Thread(target=hook.serve_forever, daemon=True).start()
    public_door.start_tunnel(c["tunel"])
    config.migrate_options()  # Uma casa que já usava a Tela cheia ou as Rondas fica como estava
    config.migrate_memories()  # A memória é de todos os apps, na pasta share
    providers.publish_central(c)  # O central.json dos outros apps (o endereço pode ter mudado)
    number_options.publish(c)
    answer_care.use_care(c["capricho"])
    browser_bridge.publish_chrome(c)  # O chrome.json para o InventarIA usar o Chrome virtual no cupom fiscal
    threading.Thread(target=sensors.sensors_loop, daemon=True).start()
    threading.Thread(target=notebooks.notebook_loop, daemon=True).start()
    threading.Thread(target=calendars.spreadsheets_loop, daemon=True).start()
    threading.Thread(target=government_emails.emails_loop, daemon=True).start()
    threading.Thread(target=parcel_tracking.loop, daemon=True).start()
    threading.Thread(target=page_watch.loop, daemon=True).start()
    threading.Thread(target=topic_follow.loop, daemon=True).start()
    threading.Thread(target=calendars.calendars_loop, daemon=True).start()
    threading.Thread(target=mcp_server.voice_loop, daemon=True).start()
    threading.Thread(target=access.ACCESS.loop, daemon=True).start()
    threading.Thread(target=photos.PHOTO_ALBUM.loop, daemon=True).start()
    threading.Thread(target=nasa.PHOTO.loop, daemon=True).start()
    threading.Thread(target=outside_mcp.MCPS.loop, daemon=True).start()
    threading.Thread(target=alexa_devices.ALEXA.loop, daemon=True).start()
    telegram_inbox.INBOX.restart()
    cc = public_door.certificate()
    settings.log(f"CorrerIA {settings.VERSION}: tela na porta {settings.PORT}; webhook e MCP na porta {settings.WEBHOOK_PORT} ({'https, ' + os.path.basename(cc[0]) if cc else 'http, sem certificado em ' + settings.SSL_DIR})")
    view = Server(("0.0.0.0", settings.PORT), Screen)
    view.serve_forever()


if __name__ == "__main__":
    main()
