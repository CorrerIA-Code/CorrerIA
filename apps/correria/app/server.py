"""CorrerIA: junta os apps da casa no WhatsApp (a API oficial da Meta), no Telegram, na Conversa e em qualquer IA com MCP. Cada app publica as suas
ferramentas (share/<app>/correria.json), e as mudanças só acontecem depois do «sim» da pessoa.

Dois servidores, só com a biblioteca padrão do Python:
- a tela, pelo painel do Home Assistant (ingress, porta 8099);
- a porta pública (8443, https com o certificado em /ssl): o webhook da Meta (/webhook, com a assinatura conferida) e, com as IAs de fora
ligadas, o MCP (/mcp) e o login (/.well-known/*, /registrar, /autorizar, /token); o resto responde 404."""
import os
import settings
from shared import moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receber(settings.DATA_DIR, os.path.join(settings.SHARE_DIR, "correria"), "correria", settings.log)

from shared.http_app import Pedido, Servidor
from shared import access_control
import base64
from shared import speech_text
import json
import re
import threading
import urllib.request
from datetime import datetime

import context  # primeiro: cria as peças do app depois de carregar todos os módulos
from services import year_correria as ano
from integrations import apps
from integrations import phone_share
from ai import central
from services import data_panel as copias
from integrations import google_account
from shared import nfce
from reports import report_correria as relatorio
from services import sold_item
from ai import house_voice
from integrations import whatsapp
from integrations import youtube
from ai import answer, mcp_server, memory, page_tool, providers, round_tools, screen_chat
from data import backup, store, tables
from integrations import (
    alexa_devices, browser_bridge, calendars, home_assistant, notebooks, outside_mcp, receipts, sensors,
    spotify_player, whatsapp_account, youtube_player,
)
from services import (
    access, arrivals, coding, config, from_phone, government_emails, home_alerts,
    house_search, messages, notices, outside_keys, page_watch, parcel_tracking, parcels, public_door, radio, round_steps, state, telegram_inbox, topic_follow,
)
from board import house
from board import nasa
from board import pages
from board import photos
from board import states
from board import now
from board import preview
from board import screen


class Tela(Pedido):
    APP = "CorrerIA"

    @property
    def ACESSO(self):  # quem abre este app
        return access.ACESSO
    server_version = "CorrerIA/" + settings.VERSAO

    def log_message(self, fmt, *args):
        if settings.DEV and settings.LOG_HTTP:
            settings.log(self.address_string(), fmt % args)

    def caminho(self):
        return urllib.parse.urlparse(self.path).path  # com a barra do fim: /chrome e /chrome/ são diferentes

    def csp(self, corpo):
        return radio.page_csp(spotify_player.page_csp(corpo))

    def permitido(self):
        # O navegador diz de onde partiu o pedido: o que vem da página de outro site não muda nada aqui, venha de onde vier (um nome em http não traz
        # este cabeçalho: quem fecha a porta ao Chrome virtual é o PERMITIDOS)
        if self.command == "POST" and (self.headers.get("Sec-Fetch-Site") or "").strip().lower() in ("cross-site", "same-site"):
            self.descartar(self.tamanho())
            self.enviar(403, {"erro": "Use o CorrerIA pelo painel do Home Assistant."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.PERMITIDOS:
            browser_bridge.notar_tela(self.headers)
            return self.liberado()
        if self.command == "POST":
            self.descartar(self.tamanho())
        self.send_error(403, "Use o CorrerIA pelo painel do Home Assistant.")
        return False

    def liberado(self):
        """Quem abre o CorrerIA vê só os apps que abre (apps.fora)."""
        if not super().liberado():
            return False
        login = self.usuario()
        apps.quem_pede(login)
        if login and self.caminho().startswith("/api/"):
            apps.sem_abrir(k for k, _, _ in apps.FAMILIA if not access_control.abre(settings.SHARE_DIR, k, login))
        return True

    def handle_one_request(self):
        apps.sem_abrir(())  # a mesma conexão traz pedidos de gente diferente
        apps.quem_pede("")
        super().handle_one_request()

    def do_relogio(self, p, c):
        """O aplicativo do relógio, pelo site: (status, resposta)."""
        return context.RELOGIO.atender(p[len("/api/relogio/"):], self.command, c, screen_chat.pessoa_da_tela(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or ""))

    def chrome(self):
        """A tela do Chrome virtual (o neko, na própria máquina) pelo ingress do CorrerIA: só com a opção ligada e
        no amd64; o resto, o chrome.Chrome.encaminhar (também o WebSocket)."""
        if not (config.ler_config()["chrome_on"] and context.CHROME.disponivel()):
            return self.enviar(404, {"erro": "não encontrado"})
        if self.caminho() == "/chrome":  # com a barra no fim, os arquivos do neko (relativos) ficam embaixo de /chrome/
            return self.enviar(302, b"", "text/plain", {"Location": "chrome/"})
        return context.CHROME.encaminhar(self)

    def central(self):
        """A central (embeddings, buscar, gerar e transcrever) para os outros apps: a chave e o X-App de cada um no lugar do painel."""
        try:
            corpo = self.corpo_json()
        except ValueError as e:
            return self.enviar(400, {"erro": str(e)})
        status, resp = context.CENTRAL.atender(self.caminho(), self.headers, corpo, config.ler_config())
        extra = {"Retry-After": str(resp["espera"])} if status == 429 and resp.get("espera") else None
        if status >= 500:
            settings.log("Central:", self.headers.get("X-App") or "?", self.caminho(), status, resp.get("erro"))
        return self.enviar(status, resp, extra=extra)

    def voz(self):
        """A pergunta por voz que o Home Assistant traz (MCP, pela rede de dentro)."""
        n, c = self.tamanho(), config.ler_config()
        if not c["voz_on"] or not context.VOZ.confere(self.headers.get("Authorization")):
            self.descartar(n)
            return self.enviar(401 if c["voz_on"] else 404, {"erro": "Ligue Perguntar por voz no CorrerIA."})
        if not 0 < n <= settings.MAX_MCP:
            self.descartar(n)
            return self.enviar(413 if n > settings.MAX_MCP else 400, {"erro": "Pedido inválido."})
        corpo = self.rfile.read(n)
        perguntou, usuario = house_voice.pedido(corpo)
        context.VOZ.viu(perguntou)
        status, resp = context.VOZ_MCP.http(corpo, {"id": house_voice.CON, "pessoa": mcp_server.pessoa_da_voz(usuario), "cliente": house_voice.CLIENTE, "so_ver": not c["voz_muda"]})
        return self.enviar(status, b"" if resp is None else resp)

    # o que passa de 1 MB, em MB: os anexos (em base64), o áudio e o .zip do backup
    MAX_MB = {"/api/dados/importar": 42, "/api/central/gerar": 30, "/api/conversa": 22, "/api/central/transcrever": 17, "/api/alexa/audio": 6, "/api/nfce/ler": 4}

    def corpo_json(self):
        return super().corpo_json(self.MAX_MB.get(self.caminho(), 1) * 1024 * 1024, "Pedido grande demais.")

    def central_chrome(self, p):
        """Ponte autenticada (X-App + Authorization) para o InventarIA usar o Chrome virtual no cupom fiscal."""
        try:
            context.CENTRAL._quem(self.headers)
        except central.Recusa as r:
            return self.enviar(r.status, r.corpo)
        try:
            if p == "/api/central/chrome/estado":
                return self.enviar(200, {**context.CHROME.estado(), "tela": browser_bridge.tela_correria()})
            c = self.corpo_json()
            if p == "/api/central/chrome/ligar":
                return self.enviar(200, {**context.CHROME.ligar(), "tela": browser_bridge.tela_correria()})
            if p == "/api/central/chrome/tela":
                return self.enviar(200, context.CHROME.tela(c.get("largura"), c.get("altura")))
            if p == "/api/central/chrome/abrir":
                return self.enviar(200, {**receipts.nfce_abrir(c, tela_cheia=True), "tela": browser_bridge.tela_correria()})
            if p == "/api/central/chrome/restaurar":
                return self.enviar(200, context.CHROME.restaurar_janela(fechar_notas=nfce.eh_url_nota))
            if p == "/api/central/chrome/ler":
                lido = context.CHROME.ler_html(url_preferida=str(c.get("url") or "").strip(), escolher=nfce.eh_url_nota)
                return self.enviar(200, lido)
            return self.enviar(404, {"erro": "Não achei."})
        except (ValueError, LookupError, OSError) as e:
            return self.enviar(400, {"erro": str(e)})

    def central_gerencia(self, p):
        """Ponte autenticada (X-App + Authorization) para o InventarIA ler contas/categorias e lançar o gasto da nota no GerencIA."""
        try:
            context.CENTRAL._quem(self.headers)
        except central.Recusa as r:
            return self.enviar(r.status, r.corpo)
        ger = next((a for a in context.APPS.lista() if a.get("app") == "gerencia" and a.get("ferramentas")), None)
        if p == "/api/central/gerencia/opcoes":
            if not ger:
                return self.enviar(200, {"ligado": False, "contas": [], "categorias": []})
            try:
                bruto = context.APPS.usar(ger, "cadastros", {}, None, "InventarIA", timeout=10)
                d = json.loads(bruto or "{}")
            except (apps.ErroApp, apps.ErroFerramenta, ValueError):
                return self.enviar(200, {"ligado": False, "contas": [], "categorias": []})
            contas = [
                {
                    "id": str(c.get("id") or ""),
                    "nome": str(c.get("nome") or ""),
                    "banco": str(c.get("banco") or ""),
                    "cartao": bool(c.get("cartao_de_credito")),
                    "debito": c.get("cartao_de_debito") is not False,
                    **settings.cor_ok(c.get("cor")),
                }
                for c in (d.get("contas") or []) if isinstance(c, dict) and c.get("id")
            ]
            categorias = [
                {"id": str(c.get("id") or ""), "nome": str(c.get("nome") or ""), **settings.cor_ok(c.get("cor"))}
                for c in (d.get("categorias") or []) if isinstance(c, dict) and c.get("id") and (c.get("tipo") or "despesa") == "despesa"
            ]
            return self.enviar(200, {"ligado": True, "contas": contas, "categorias": categorias})
        if p == "/api/central/gerencia/lancar":
            if not ger:
                return self.enviar(400, {"erro": "O GerencIA não está conectado ao CorrerIA."})
            try:
                c = self.corpo_json()
                desc = " ".join(str(c.get("descricao") or "").split())[:120]
                valor = round(float(c.get("valor") or 0), 2)
                if not desc or valor <= 0:
                    raise ValueError("Informe a descrição e o valor da despesa.")
                args = {"tipo": "despesa", "descricao": desc, "valor": valor}
                data = str(c.get("data") or "").strip()
                if re.match(r"^\d{4}-\d{2}-\d{2}$", data):
                    args["data"] = data
                if str(c.get("conta") or "").strip():
                    args["conta"] = str(c.get("conta")).strip()[:80]
                if str(c.get("categoria") or "").strip():
                    args["categoria"] = str(c.get("categoria")).strip()[:80]
                if c.get("cartao") is True:
                    args["cartao"] = True
                    parc = int(c.get("parcelas") or 1)
                    if 2 <= parc <= 120:
                        args["parcelas"] = parc
                        args["parcela_atual"] = 1
                        # O total da nota, para as parcelas somarem o total (3 × R$ 33,33 perde um centavo). O GerencIA que não conhece o
                        # valor_total recusaria o lançamento: nele fica o valor de cada uma
                        total = round(float(c.get("valor_total") or 0), 2)
                        if total > 0 and now.ferramenta_aceita(ger, "lancar", "valor_total"):
                            args["valor_total"] = total
                obs = " ".join(str(c.get("obs") or "").split())[:240]
                if obs:
                    args["obs"] = obs
                txt = context.APPS.usar(ger, "lancar", args, None, "InventarIA", timeout=15)
                return self.enviar(200, {"ok": True, "texto": str(txt or "")})
            except (ValueError, TypeError, apps.ErroApp, apps.ErroFerramenta) as e:
                return self.enviar(400, {"erro": str(e)})
        return self.enviar(404, {"erro": "Não achei."})

    def central_venda(self, p):
        """O InventarIA vendeu um item: o que era dele nos outros apps, parar o que a pessoa escolheu e voltar (sold_item.py)."""
        try:
            if context.CENTRAL._quem(self.headers) != "inventario":
                return self.enviar(403, {"erro": "Só o InventarIA usa esta rota."})
        except central.Recusa as r:
            return self.enviar(r.status, r.corpo)
        try:
            return self.enviar(200, getattr(context.VENDA, sold_item.ROTAS[p])(self.corpo_json()))
        except ValueError as e:
            return self.enviar(400, {"erro": str(e)})

    def central_nota(self, p):
        """O InventarIA procura no Gmail a nota de um item, quando a pessoa toca lá. Só o de quem está em Quem recebe."""
        try:
            if context.CENTRAL._quem(self.headers) != "inventario":
                return self.enviar(403, {"erro": "Só o InventarIA usa esta rota."})
        except central.Recusa as r:
            return self.enviar(r.status, r.corpo)
        try:
            c = self.corpo_json()
            quem = browser_bridge.quem_procura_nota(c.get("quem"))
            if p == "/api/central/nota/procurar":
                r = {"emails": context.EMAILS.procurar_nota(quem, str(c.get("nome") or "")[:200], str(c.get("loja") or "")[:80], c.get("dia"))}
            else:
                r = context.EMAILS.pegar_nota(quem, str(c.get("email") or ""))
            return self.enviar(200, r)
        except google_account.ErroGoogle as e:
            settings.log("Nota no e-mail:", str(e))
            return self.enviar(502, {"erro": str(e)})
        except ValueError as e:
            return self.enviar(400, {"erro": str(e)})

    def do_GET(self):
        p = self.caminho()
        if p == house_voice.CAMINHO:  # Sem conversa aberta: cada pergunta é um POST
            return self.enviar(405, {"erro": "Use POST."}, extra={"Allow": "POST"})
        if not p.startswith("/api/"):
            return self.ler(p)
        try:
            return self.ler(p)
        except ConnectionError:  # quem pediu já foi embora
            raise
        except Exception as e:  # noqa: BLE001 - 1.158.0: sem resposta nenhuma, a tela achava que era a rede
            settings.log("Erro", p, repr(e))
            return self.enviar(500, {"erro": settings.ERRO_TXT})

    def ler(self, p):
        if p == "/api/central/chrome/estado":
            return self.central_chrome(p)
        if p == "/api/central/gerencia/opcoes":
            return self.central_gerencia(p)
        if not self.permitido():
            return None
        if p == "/api/estado":
            return self.enviar(200, state.estado(screen_chat.pessoa_da_tela(self.headers)[1]))
        if p == "/api/acesso":
            return self.sobre_acesso(lambda: access.ACESSO.estado(self.headers.get("X-Remote-User-Id")))
        if p.startswith("/api/relogio/"):
            try:
                return self.enviar(*self.do_relogio(p, {}))
            except ValueError as e:
                return self.enviar(400, {"erro": str(e)})
        if p == "/api/novidades":  # A versão que está rodando e as cinco de antes
            return self.enviar(200, {"versoes": settings.NOVIDADES})
        if p == "/api/conversa":
            pessoa, chave = screen_chat.pessoa_da_tela(self.headers)
            return self.enviar(200, {"mensagens": screen_chat.conversa_tela(chave), "pessoa": pessoa["nome"], "ola": screen_chat.ola_da_tela(self.headers),
                                     "conversa": screen_chat.conversa_aberta(chave), "ronda": round_steps.rondas_estado(chave)})
        if p == "/api/dados":  # Os backups da pasta share e as versões anteriores
            return self.enviar(200, backup.dados_estado())
        if p == "/api/dados/exportar":  # o .zip com tudo, para baixar
            try:
                z = backup.exportar_ou_erro()
            except copias.ErroDados as e:
                return self.enviar(400, {"erro": str(e)})
            return self.enviar(200, z, "application/zip",
                               {"Content-Disposition": f'attachment; filename="{copias.nome_do_arquivo()}"'})
        if p == "/api/dados/banco":  # O Banco de dados (SQLite)
            nao = access.recusa_dados(p, str(self.headers.get("X-Remote-User-Id") or ""))
            if nao:
                return self.enviar(nao[0], {"erro": nao[1]})
            try:
                b = store.baixar_banco()
            except (OSError, ValueError) as e:
                return self.enviar(400, {"erro": str(e)})
            return self.enviar(200, b, "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="correria-{settings.agora_iso()[:10]}.db"'})
        if p == "/api/conversa/passo":  # O que a IA está fazendo agora nesta conversa
            return self.enviar(200, {"passo": answer.PASSOS.get("tela:" + screen_chat.pessoa_da_tela(self.headers)[1], "")})
        if p == "/api/encomendas":
            return self.enviar(200, parcels.encomendas_tela())
        if p == "/api/paginas":
            return self.enviar(200, page_watch.on_screen())
        if p == "/api/assuntos":
            return self.enviar(200, topic_follow.on_screen())
        if p == "/api/celular":
            return self.enviar(200, from_phone.celular_tela(str(self.headers.get("X-Remote-User-Id") or "")))
        if p == "/api/celular/blocos":
            try:
                return self.enviar(200, {"blocos": from_phone.blocos_do_memoria()})
            except (apps.ErroApp, apps.ErroFerramenta) as e:
                settings.log(f"{phone_share.TITULO}: o MemorIA não mandou os blocos:", type(e).__name__)
                return self.enviar(502, {"erro": "O MemorIA não respondeu. Tente de novo."})
        if p == "/api/encomendas/comodos":
            try:
                return self.enviar(200, {"comodos": parcels.comodos_do_inventaria(screen_chat.pessoa_da_tela(self.headers)[0])})
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/programar":  # Só quem administra
            nao = access.recusa_dados(p, str(self.headers.get("X-Remote-User-Id") or ""))
            return self.enviar(nao[0], {"erro": nao[1]}) if nao else self.enviar(200, coding.programar_tela())
        if p == "/api/alexa":
            try:
                return self.enviar(200, alexa_devices.ALEXA.tela())
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/mcps":  # Só quem administra
            nao = access.recusa_dados("/api/mcps/salvar", str(self.headers.get("X-Remote-User-Id") or ""))
            return self.enviar(nao[0], {"erro": nao[1]}) if nao else self.enviar(200, outside_mcp.screen())
        if p == "/api/chegadas":
            try:
                return self.enviar(200, arrivals.chegadas_tela())
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/despertador":
            try:
                return self.enviar(200, home_alerts.despertador_tela())
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/saiu":  # Saiu e esqueceu ligado: o que está ligado agora e quem está sem localização
            try:
                return self.enviar(200, home_alerts.saiu_tela())
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/caixas":  # As caixas da casa que dão recado
            try:
                return self.enviar(200, home_alerts.caixas_tela())
            except ValueError as e:
                return self.enviar(502, {"erro": str(e)})
        if p == "/api/lembrancas":  # O que a casa pediu para a IA lembrar
            return self.enviar(200, {"lembrancas": memory.lembrancas(), "max": memory.MAX_LEMBRANCAS})
        if p == "/api/quadro":  # O que o Quadro da Tela cheia mostra agora
            return self.enviar(200, screen.quadro_paginas())
        if p == "/api/fotos":  # As fotos do quadro Fotos; a tela sorteia
            return self.enviar(200, photos.listing())
        if p.startswith("/api/fotos/"):  # o código é da própria foto: a cópia nunca muda, e o navegador guarda
            foto, kind = photos.read(p[len("/api/fotos/"):]) or nasa.PHOTO.image(p[len("/api/fotos/"):]) or (None, "")
            return self.enviar(200, foto, kind, {"Cache-Control": "private, max-age=31536000, immutable"}) if foto else self.enviar(404, {"erro": "não encontrado"})
        if p == "/api/agora":  # A tela Agora (?novo=1 lê de novo)
            novo = "novo=1" in (urllib.parse.urlparse(self.path).query or "")
            return self.enviar(200, now.agora_dados(screen_chat.pessoa_da_tela(self.headers)[0], forcar=novo))
        if p == "/api/casa/graficos":  # Os gráficos da casa (?novo=1 pergunta de novo aos apps)
            novo = "novo=1" in (urllib.parse.urlparse(self.path).query or "")
            return self.enviar(200, now.casa_graficos(forcar=novo))
        if p == "/api/quadro/sensores":  # os sensores do Home Assistant para escolher (?q= o nome, o id ou a área)
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            est, mapa = states.quadro_estados()
            pot = (q.get("tipo") or [""])[0] == "potencia"  # As prontas da energia escolhem só entre os de potência
            r = {"sensores": pages.sensores(est, (q.get("q") or [""])[0][:80], mapa, potencia=pot)}
            if pot:  # e o que elas usam sem escolha: os aparelhos da Energia do Home Assistant (nenhum: todos os de potência)
                por_id = {x.get("entity_id"): x for x in est}
                r["automatico"] = [{"id": a["id"], "nome": a["nome"], "valor": house.valor(por_id[a["id"]]), "area": mapa.get(a["id"], "")}
                                   for a in states.quadro_energia(est) if a["topo"]]
            return self.enviar(200, r)
        if p == "/api/rondas/editor":  # As rondas para editar, as etapas prontas e o modo avançado
            return self.enviar(200, round_steps.editor_rondas())
        if p == "/api/rondas":  # As rondas que dá para fazer agora (os cômodos vêm do InventarIA)
            pessoa, chave = screen_chat.pessoa_da_tela(self.headers)
            return self.enviar(200, dict(round_steps.rondas_estado(chave, pessoa, listar=True), aviso=home_alerts.pessoas_do_aviso(self.headers.get("X-Remote-User-Id") or "")))
        if p in ("/api/relatorio", "/api/relatorio.pdf"):  # Relatório das rondas (JSON e PDF)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            periodo = (qs.get("periodo") or ["30d"])[0]
            ronda_id = (qs.get("ronda") or [""])[0]
            pessoa = screen_chat.pessoa_da_tela(self.headers)[0]
            try:
                dados_r = round_steps.relatorio_rondas_dados(pessoa, periodo=periodo, ronda_id=ronda_id, de=(qs.get("de") or [""])[0], ate=(qs.get("ate") or [""])[0])
            except ValueError as e:  # O Outro sem as duas datas, ou com o De depois do Até; Os dados sem abrir
                return self.enviar(400, {"erro": str(e)})
            # Com historico=0 (a chave Mostrar histórico desligada), sem o Histórico
            if (qs.get("historico") or ["1"])[0] == "0":
                dados_r = dict(dados_r, historico=[])
            if p == "/api/relatorio":
                return self.enviar(200, dados_r)
            cor = (qs.get("cor") or ["#FF5A4F"])[0]
            # Os gráficos da casa, os mesmos da tela (o casa_graficos dos Gráficos, guardado 10 minutos). Na ordem da tela e sem os
            # escondidos (a Ordem dos cartões do Relatório)
            cfg = config.ler_config()
            corpo = relatorio.gerar_pdf(dict(dados_r, casa=now.casa_graficos()["graficos"] if context.APPS.lista() else []), cor=cor,
                                        ordem=cfg["relatorio_ordem"], ocultos=cfg["relatorio_ocultos"])
            hoje = datetime.now().strftime("%Y-%m-%d")
            return self.enviar(200, corpo, "application/pdf",
                               {"Content-Disposition": f'attachment; filename="correria-rondas-{hoje}.pdf"'})
        if p in ("/api/ano", "/api/ano.pdf"):  # O ano da casa (JSON e PDF)
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            try:
                dados_a = round_steps.ano_da_casa((qs.get("ano") or [""])[0], (qs.get("dinheiro") or ["0"])[0] == "1")
            except ValueError as e:
                return self.enviar(400, {"erro": str(e)})
            if p == "/api/ano":
                return self.enviar(200, dados_a)
            return self.enviar(200, ano.gerar_pdf(dados_a, cor=(qs.get("cor") or ["#FF5A4F"])[0]), "application/pdf",
                               {"Content-Disposition": f'attachment; filename="correria-ano-{dados_a["ano"]}.pdf"'})
        if p.startswith("/api/notebook/"):  # Os notebooks da conta do Google
            try:
                return self.enviar(200, notebooks.notebook_get(p))
            except (ValueError, LookupError) as e:
                return self.enviar(400, {"erro": str(e)})
        if p.startswith("/api/google/"):  # Os blocos do MemorIA que dão para virar documento
            try:
                return self.enviar(200, calendars.google_get(p))
            except (ValueError, LookupError) as e:
                return self.enviar(400, {"erro": str(e)})
        if p == "/chrome" or p.startswith("/chrome/"):  # A tela do Chrome virtual (o neko), pelo ingress daqui
            return self.chrome()
        if p == "/api/chrome":  # O Chrome virtual (a Tela cheia pergunta até ficar pronto)
            st = context.CHROME.estado()
            if urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("tocando") == ["1"]:  # Antes de fechar por falta de uso, um vídeo tocando conta como uso
                st["tocando"] = context.CHROME.tocando()
            return self.enviar(200, st)
        if p == "/api/nfce/destinos":  # Cupom fiscal (estado do Chrome virtual e cômodos do InventarIA)
            pessoa, _ = screen_chat.pessoa_da_tela(self.headers)
            return self.enviar(200, receipts.nfce_destinos(pessoa))
        if p.startswith("/api/youtube"):  # O YouTube da Tela cheia
            try:
                return self.enviar(200, youtube_player.youtube_get(p, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))
            except (ValueError, LookupError, youtube.ErroYouTube) as e:
                return self.enviar(400, {"erro": str(e)})
        if p.startswith("/api/spotify/"):  # O Spotify da Tela cheia
            return self.enviar(*spotify_player.answer(self))
        if p == "/api/radio" or p.startswith("/api/radio/"):
            try:
                return self.enviar(200, radio.answer_get(p, urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)))
            except (ValueError, LookupError) as e:
                return self.enviar(400, {"erro": str(e)})
        if p == "/api/conversas":  # ?q= procura no nome e nas mensagens
            q = (urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("q") or [""])[0]
            return self.enviar(200, {"conversas": screen_chat.conversas_tela(screen_chat.pessoa_da_tela(self.headers)[1], q), "busca": q.strip()[:80]})
        return self.arquivo(settings.WWW, p)

    def fala(self):
        """POST /api/fala: o microfone da conversa (PCM de 16 kHz, 16 bits, mono, como o Assist) -> {texto}."""
        n = self.tamanho()
        if n < 0:
            return self.enviar(400, {"erro": "Pedido inválido."})
        if n > speech_text.PCM_MAX:
            self.descartar(n)
            return self.enviar(413, {"erro": "Fale até 2 minutos de cada vez."})
        audio = self.rfile.read(n) if n > 0 else b""
        try:
            return self.enviar(200, {"texto": context.FALA.texto(audio, "wav", config.ler_config()["fala"])})
        except speech_text.ErroFala as e:
            return self.enviar(400, {"erro": str(e)})

    def do_POST(self):
        p = self.caminho()
        if p in central.ROTAS:  # Os outros apps, pela rede interna, com a chave de cada um (não é o painel)
            return self.central()
        if p.startswith("/api/central/chrome/"):  # Chrome virtual para o InventarIA (cupom fiscal)
            return self.central_chrome(p)
        if p.startswith("/api/central/gerencia/"):  # Lançar gasto da nota no GerencIA pelo InventarIA
            return self.central_gerencia(p)
        if p in sold_item.ROTAS:
            return self.central_venda(p)
        if p in ("/api/central/nota/procurar", "/api/central/nota/pegar"):
            return self.central_nota(p)
        if p == house_voice.CAMINHO:  # O Home Assistant, com a chave que ele recebeu deste app
            return self.voz()
        if not self.permitido():
            return None
        if p == "/api/fala":
            return self.fala()
        if p == "/chrome" or p.startswith("/chrome/"):  # O login e a API do neko
            return self.chrome()
        nao = access.recusa_dados(p, str(self.headers.get("X-Remote-User-Id") or ""))
        if nao:  # Antes de olhar o que veio
            self.descartar(self.tamanho())
            return self.enviar(nao[0], {"erro": nao[1]})
        try:
            c = self.corpo_json()
            if p == "/api/acesso":
                return self.sobre_acesso(lambda: access.ACESSO.mudar(self.headers.get("X-Remote-User-Id"), c))
            if p == "/api/chegadas/testar":
                return self.enviar(200, arrivals.testar_chegadas(self.headers.get("X-Remote-User-Id") or ""))
            if p.startswith("/api/programar/"):
                r = coding.programar_post(p, c, *screen_chat.pessoa_da_tela(self.headers))
                return self.enviar(200, r) if r else self.enviar(404, {"erro": "Não achei."})
            if p.startswith("/api/alexa/"):
                r = alexa_devices.alexa_post(p, c)
                return self.enviar(200, r) if r else self.enviar(404, {"erro": "Não achei."})
            if p.startswith("/api/mcps/"):
                r = outside_mcp.mcps_post(p, c)
                return self.enviar(200, r) if r else self.enviar(404, {"erro": "Não achei."})
            if p.startswith("/api/chegadas/"):
                r = arrivals.chegadas_post(p, c)
                return self.enviar(200, r) if r else self.enviar(404, {"erro": "Não encontrado."})
            if p.startswith("/api/celular/"):
                r = from_phone.celular_post(p, c, str(self.headers.get("X-Remote-User-Id") or ""))
                return self.enviar(200, r) if r else self.enviar(404, {"erro": "Não encontrado."})
            if p == "/api/procurar":
                return self.enviar(200, house_search.procurar_na_casa(c, screen_chat.pessoa_da_tela(self.headers)[0]))
            if p == "/api/config":
                # Com uma chave no meio, o pedido inteiro é de quem administra: nada fica gravado pela metade
                nao = access.recusa_dados("/api/central/chave", str(self.headers.get("X-Remote-User-Id") or "")) if access.mexe_em_chave(c) else None
                if nao:
                    return self.enviar(nao[0], {"erro": nao[1]})
                # Estas mudam só pelo /api/mcp/…, pelo /api/voz/mudar e pelo /api/leitor/casa, que conferem quem administra
                for k in ("acesso_aviso", "mcp_telas", "voz_on", "voz_muda", "voz_fora", "crawl4ai_url", "crawl4ai_token"):
                    c.pop(k, None)
                if isinstance(c.get("quadro_mudar"), dict):
                    photos.check_source(c["quadro_mudar"].get("lista"))
                config.salvar_config(c)
                return self.enviar(200, state.estado())
            if p == "/api/fotos/pasta":  # A pasta da casa, no quadro Fotos: onde pôr as fotos e quantas há
                return self.enviar(200, photos.look_in_folder())
            if p == "/api/services/key":  # A chave de um serviço grátis de fora: confere e guarda (vazia, apaga)
                config.salvar_config(outside_keys.tested(c))
                return self.enviar(200, state.estado())
            if p == "/api/leitor/casa":  # O Crawl4AI num computador da casa: confere e guarda (sem endereço, apaga)
                config.salvar_config(page_tool.tested_home(c))
                return self.enviar(200, state.estado())
            if p == "/api/leitor/testar":  # O Testar do Leitor de página, com um link
                return self.enviar(200, dict(page_tool.try_page(c.get("link")), estado=state.estado()))
            if p.startswith("/api/youtube/"):
                return self.enviar(200, youtube_player.youtube_post(p, c))
            if p.startswith("/api/spotify/"):
                return self.enviar(*spotify_player.answer(self, c))
            if p.startswith("/api/radio/"):
                return self.enviar(200, radio.answer_post(p, c))
            if p == "/api/chrome/ligar":  # Liga o Chrome virtual (só com a opção ligada, no amd64)
                return self.enviar(200, context.CHROME.ligar())
            if p == "/api/chrome/parar":  # A tela fechou o Chrome virtual por falta de uso; desliga na hora
                return self.enviar(200, context.CHROME.sem_uso())
            if p == "/api/chrome/tela":  # A tela virtual no formato do lugar dela na Tela cheia
                return self.enviar(200, context.CHROME.tela(c.get("largura"), c.get("altura")))
            if p == "/api/nfce/abrir":  # Abre a URL/chave da NFC-e no Chrome virtual
                return self.enviar(200, receipts.nfce_abrir(c))
            if p == "/api/nfce/ler":  # Extrai itens da aba aberta no Chrome virtual ou de XML/HTML importado
                return self.enviar(200, receipts.nfce_ler(c))
            if p == "/api/nfce/enviar":  # Cadastra os itens conferidos no InventarIA (Consumíveis ou Itens)
                pessoa, _ = screen_chat.pessoa_da_tela(self.headers)
                return self.enviar(200, receipts.nfce_enviar(c, pessoa))
            if p == "/api/central/chave":  # O Salvar e testar das chaves do Gemini e do Claude
                return self.enviar(200, providers.central_chave(c))
            if p == "/api/central/modelo":  # O campo Modelo: testa o escolhido e, se ele responde, guarda
                return self.enviar(200, providers.central_modelo(c))
            if p == "/api/central/vistos":  # A lista de modelos foi aberta
                return self.enviar(200, providers.central_vistos(c))
            if p == "/api/modelo/testar":  # O Testar no meu celular do aviso de modelo novo
                return self.enviar(200, notices.testar_aviso_modelo(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/despertador/testar":
                return self.enviar(200, home_alerts.testar_despertador(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/saiu/testar":
                return self.enviar(200, home_alerts.testar_saiu(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/caixas/testar":
                return self.enviar(200, {"ok": True, "caixas": home_alerts.CAIXAS.testar() if settings.TOKEN else round_tools._nomes_das_caixas(config.ler_config()["falar_onde"])})
            if p.startswith("/api/notebook/"):
                return self.enviar(200, notebooks.notebook_post(p, c))
            if p.startswith("/api/google/"):
                return self.enviar(200, calendars.google_post(p, c))
            if p.startswith("/api/agendas/"):
                return self.enviar(200, calendars.agendas_post(p, c))
            if p.startswith("/api/outlook/"):
                return self.enviar(200, calendars.outlook_post(p, c))
            if p == "/api/pessoa":
                whatsapp_account.salvar_pessoa(c.get("id"), c.get("numero"))
                return self.enviar(200, state.estado())
            if p.startswith("/api/telegram/"):
                r = telegram_inbox.answer_screen(p, c)
                return self.enviar(404, {"erro": "Não achei."}) if r is None else self.enviar(200, r or state.estado())
            if p == "/api/conferir":
                whatsapp_account.conferir_conta()
                return self.enviar(200, state.estado())
            if p.startswith("/api/relogio/"):
                return self.enviar(*self.do_relogio(p, c))
            if p == "/api/conversa":
                pessoa, chave = screen_chat.pessoa_da_tela(self.headers)
                return self.enviar(200, dict(screen_chat.conversar_uma_vez(c, pessoa, chave), ronda=round_steps.rondas_estado(chave)))
            if p == "/api/dados/entendi":  # O aviso de que os dados voltaram a uma versão sai, para a casa toda
                store.esquecer_volta()
                return self.enviar(200, state.estado())
            if p == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.enviar(200, tables.refresh_now())
            if p.startswith("/api/dados/"):  # Backup, restaurar, importar e começar do zero
                if p == "/api/dados/backup":
                    backup.fazer_backup()
                elif p == "/api/dados/restaurar":
                    backup.restaurar_dados(str(c.get("origem") or ""), str(c.get("nome") or ""))
                elif p == "/api/dados/importar":
                    try:
                        bruto = base64.b64decode(str(c.get("zip") or "").split(",")[-1], validate=True)
                    except ValueError:
                        raise copias.ErroDados(copias.INCOMPLETO) from None
                    backup.trocar_dados(bruto, "importar")
                elif p == "/api/dados/zerar":
                    if c.get("confirmar") is not True:
                        raise ValueError("Confirme para começar do zero.")
                    backup.comecar_do_zero()
                else:
                    return self.enviar(404, {"erro": "Não achei."})
                return self.enviar(200, backup.dados_estado())
            if p == "/api/lembrancas":  # {acao: nova, texto} ou {acao: apagar, id}
                if c.get("acao") == "apagar":
                    memory.esquecer(str(c.get("id") or ""))
                else:
                    memory.lembrar(c.get("texto"), screen_chat.pessoa_da_tela(self.headers)[0])
                return self.enviar(200, {"lembrancas": memory.lembrancas(), "max": memory.MAX_LEMBRANCAS})
            if p == "/api/rondas/editor":  # Salvar, apagar, voltar ao original, o modo avançado
                return self.enviar(200, round_steps.editar_rondas(c))
            if p == "/api/rondas/pular":  # A ronda que vence hoje, sem fazer
                return self.enviar(200, round_steps.pular_ronda(c))
            if p == "/api/quadro/previa":  # A Prévia da janela do quadro (uma lista só, sem gravar)
                return self.enviar(200, preview.quadro_previa(c.get("lista"), screen_chat.pessoa_da_tela(self.headers)[0]))
            if p == "/api/resumo/testar":  # O resumo de hoje, agora, só para quem está na tela
                return self.enviar(200, notices.testar_resumo(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/ronda/testar":  # O Testar no meu celular
                return self.enviar(200, notices.testar_aviso_ronda(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/ronda":  # Começar, próxima etapa, voltar ou sair
                pessoa, chave = screen_chat.pessoa_da_tela(self.headers)
                return self.enviar(200, screen_chat.ronda_uma_vez(c, pessoa, chave))
            if p in ("/api/conversa/limpar", "/api/conversa/nova", "/api/conversa/abrir", "/api/conversa/apagar-todas"):
                round_steps.sair_da_ronda(screen_chat.pessoa_da_tela(self.headers)[1])  # A ronda é da conversa em que começou
            if p == "/api/conversa/limpar":  # apaga a conversa aberta (o botão antigo; hoje a lista tem o Apagar de cada uma)
                chave = screen_chat.pessoa_da_tela(self.headers)[1]
                screen_chat._gravar_tela(chave, [])
                answer.guardar_pendente("tela:" + chave, None)
                return self.enviar(200, {"mensagens": []})
            if p == "/api/conversa/nova":
                return self.enviar(200, screen_chat.nova_conversa(screen_chat.pessoa_da_tela(self.headers)[1]))
            if p == "/api/conversa/abrir":
                return self.enviar(200, screen_chat.abrir_conversa(screen_chat.pessoa_da_tela(self.headers)[1], str(c.get("id") or "")))
            if p == "/api/conversa/apagar":
                return self.enviar(200, screen_chat.apagar_conversa(screen_chat.pessoa_da_tela(self.headers)[1], str(c.get("id") or "")))
            if p == "/api/conversa/desfazer-apagar":
                return self.enviar(200, screen_chat.desfazer_apagar(screen_chat.pessoa_da_tela(self.headers)[1], str(c.get("id") or "")))
            if p == "/api/conversa/apagar-todas":
                return self.enviar(200, screen_chat.apagar_todas(screen_chat.pessoa_da_tela(self.headers)[1]))
            if p == "/api/conversa/lida":  # {conversa, lidas}: a tela mostrou estas mensagens
                return self.enviar(200, screen_chat.conversa_lida(screen_chat.pessoa_da_tela(self.headers)[1], str(c.get("conversa") or ""), c.get("lidas")))
            if p == "/api/mcp/decidir":  # So_ver: a conexão lê e não muda nada
                pessoa, _ = screen_chat.pessoa_da_tela(self.headers)
                mcp_server.AUT.decidir(c.get("id"), c.get("aprovar") is True, pessoa, so_ver=c.get("so_ver") is True)
                mcp_server.tirar_aviso_pedido()
                return self.enviar(200, state.estado())
            if p == "/api/mcp/escolher":  # {id, so_ver}: Só ver ou Ver e mudar numa IA conectada
                if not isinstance(c.get("so_ver"), bool):
                    raise ValueError("Escolha Ver e mudar ou Só ver.")
                mcp_server.AUT.escolher(c.get("id"), c["so_ver"])
                return self.enviar(200, state.estado())
            if p == "/api/mcp/desconectar-todas":  # Só quem administra (recusa_dados)
                mcp_server.desconectar_ia()
                mcp_server.tirar_aviso_pedido()  # os pedidos em aberto saem junto
                return self.enviar(200, state.estado())
            if p == "/api/mcp/desconectar":
                mcp_server.desconectar_ia(c.get("id"))
                return self.enviar(200, state.estado())
            if p == "/api/mcp/avisar":  # Só quem administra (recusa_dados)
                config.salvar_config({"acesso_aviso": c.get("on")})
                return self.enviar(200, state.estado())
            if p == "/api/mcp/telas":
                config.salvar_config({"mcp_telas": c.get("on")})
                return self.enviar(200, state.estado())
            if p == "/api/voz/mudar":  # {on, muda, fora}: só quem administra (recusa_dados)
                config.salvar_config({f"voz_{k}": c[k] for k in ("on", "muda", "fora") if k in c})
                return self.enviar(200, state.estado())
            if p == "/api/ia/verificar":  # As IAs do Home Assistant de novo; o erro da última chamada sai
                home_assistant._ias_cache.update(t=0.0, v=None)
                settings.ESTADO["ia"] = None
                return self.enviar(200, state.estado())
            if p == "/api/fala/verificar":  # O Verificar de novo do Falar: os motores de fala para texto de novo
                context.FALA.cache.clear()
                return self.enviar(200, state.estado())
            if p == "/api/registro/limpar":  # Só o do lugar em que a pessoa está (WhatsApp, Telegram ou MCP)
                canal = c["canal"] if c.get("canal") in ("mcp", "telegram") else "whatsapp"
                with settings.TRAVA:
                    cv = messages.ler_conversas()
                    cv["registro"] = [r for r in cv["registro"] if messages.canal_de(r) != canal]
                    messages._gravar_conversas(cv)
                return self.enviar(200, state.estado())
            if p == "/api/aprovar/testar":  # O Testar no meu celular do Aprovar no celular
                return self.enviar(200, mcp_server.testar_aprovar(self.headers.get("X-Remote-User-Id") or ""))
            if p == "/api/emails/testar":  # O dos e-mails do governo
                return self.enviar(200, government_emails.testar_emails(self.headers.get("X-Remote-User-Id") or ""))
            if p.startswith("/api/emails/"):
                return self.enviar(200, government_emails.emails_post(p, c, *screen_chat.pessoa_da_tela(self.headers)))
            if p.startswith("/api/rastreio/"):
                return self.enviar(200, parcel_tracking.answer(p, c, screen_chat.pessoa_da_tela(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/paginas/"):
                return self.enviar(200, page_watch.answer(p, c, screen_chat.pessoa_da_tela(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/assuntos/"):
                return self.enviar(200, topic_follow.answer(p, c, screen_chat.pessoa_da_tela(self.headers)[0], str(self.headers.get("X-Remote-User-Id") or "")))
            if p.startswith("/api/encomendas/"):
                return self.enviar(200, parcels.encomendas_post(p, c, screen_chat.pessoa_da_tela(self.headers)[0]))
            return self.enviar(404, {"erro": "não encontrado"})
        except (ValueError, LookupError, whatsapp.ErroWhatsApp) as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            settings.log("Erro", p, repr(e))
            return self.enviar(500, {"erro": settings.ERRO_TXT})


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.abrir_dados()  # O arquivo que estragou volta antes de qualquer gravação
    c = config.ler_config()  # cria o token de verificação na primeira vez
    round_steps.voltar_rondas()  # A ronda que o app deixou no meio, antes de atender (a próxima mensagem do WhatsApp pode ser dela)
    hook = public_door.ServidorWebhook(("0.0.0.0", settings.PORTA_WEBHOOK), public_door.Webhook)
    threading.Thread(target=hook.serve_forever, daemon=True).start()
    public_door.ligar_tunel(c["tunel"])
    config.migrar_opcoes()  # Uma casa que já usava a Tela cheia ou as Rondas fica como estava
    config.migrar_lembrancas()  # A memória é de todos os apps, na pasta share
    providers.publicar_central(c)  # O central.json dos outros apps (o endereço pode ter mudado)
    browser_bridge.publicar_chrome(c)  # O chrome.json para o InventarIA usar o Chrome virtual no cupom fiscal
    threading.Thread(target=sensors.laco_sensores, daemon=True).start()
    threading.Thread(target=notebooks.laco_notebook, daemon=True).start()
    threading.Thread(target=calendars.laco_planilhas, daemon=True).start()
    threading.Thread(target=government_emails.laco_emails, daemon=True).start()
    threading.Thread(target=parcel_tracking.loop, daemon=True).start()
    threading.Thread(target=page_watch.loop, daemon=True).start()
    threading.Thread(target=topic_follow.loop, daemon=True).start()
    threading.Thread(target=calendars.laco_agendas, daemon=True).start()
    threading.Thread(target=mcp_server.laco_voz, daemon=True).start()
    threading.Thread(target=access.ACESSO.laco, daemon=True).start()
    threading.Thread(target=photos.ALBUM_FOTOS.laco, daemon=True).start()
    threading.Thread(target=nasa.PHOTO.loop, daemon=True).start()
    threading.Thread(target=outside_mcp.MCPS.laco, daemon=True).start()
    threading.Thread(target=alexa_devices.ALEXA.laco, daemon=True).start()
    telegram_inbox.INBOX.restart()
    cc = public_door.certificado()
    settings.log(f"CorrerIA {settings.VERSAO}: tela na porta {settings.PORTA}; webhook e MCP na porta {settings.PORTA_WEBHOOK} ({'https, ' + os.path.basename(cc[0]) if cc else 'http, sem certificado em ' + settings.SSL_DIR})")
    tela = Servidor(("0.0.0.0", settings.PORTA), Tela)
    tela.serve_forever()


if __name__ == "__main__":
    main()
