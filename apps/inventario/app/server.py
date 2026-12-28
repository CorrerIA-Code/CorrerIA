#!/usr/bin/env python3
"""InventarIA: servidor do app de inventário da casa, no Home Assistant ou no site próprio.

Só usa a biblioteca padrão do Python. Os dados ficam em arquivos abertos:
  /data/inventario.json cômodos e itens (JSON legível, dá pra abrir em qualquer editor)
  /data/photos/*.jpg fotos em tamanho cheio
  /data/thumbs/*.jpg miniaturas
  /data/history/*.json cópias automáticas do inventário (para desfazer erros)
A leitura de fotos por IA usa a ação ai_task.generate_data do Home Assistant, então
funciona com a integração de IA que estiver configurada lá (Anthropic, OpenAI,
Google Gemini, Ollama local...). Sem IA, o app funciona normalmente.
"""
import settings
from shared import mudanca

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    mudanca.receber(settings.DATA_DIR, settings.SHARE_DIR, "inventario", settings.log.info)

from shared.http_app import MIME, Pedido, Servidor
from shared import acesso
from shared import administra
import json
import logging
import os
import re
from shared import seguranca
import shutil
import threading
from urllib.parse import parse_qs, unquote, urlparse

from ai import usage
from data import backup, restore, store
from integrations import apps as integrations_apps, home_assistant, resolvia, web_pages
from routes import table
from services import access, attachments as services_attachments, manual_recall, news_batch, recall_alerts, warranty


class Handler(Pedido):
    APP, DEV, ERRO, ACESSO = "InventarIA", settings.DEV, "error", access.ACESSO
    server_version = f"InventarIA/{settings.VERSION}"
    protocol_version = "HTTP/1.1"

    # -- respostas
    def send_bytes(self, status, body: bytes, ctype: str, headers: dict | None = None):
        self.enviar(status, body, ctype, headers)

    def send_json(self, obj, status=200):
        self.enviar(status, obj)

    def send_file(self, path, ctype=None, cache="no-cache"):
        try:
            with open(path, "rb") as f:
                body = f.read()
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError, ValueError):  # ValueError: byte nulo no caminho
            return self.erro(404, "Arquivo não encontrado.")
        return self.guardado(body, ctype or MIME.get(os.path.splitext(path)[1].lower(), "application/octet-stream"), cache)

    def send_disco(self, path, ctype, nome):
        """Um arquivo feito agora no tmp (o backup em zip e o Relatório para o seguro), aos poucos: nunca inteiro na memória."""
        self.send_response(200)
        for k, v in {**seguranca.CABECALHOS, "Content-Type": ctype, "Content-Length": str(os.path.getsize(path)),
                     "Content-Disposition": f'attachment; filename="{nome}"', "Cache-Control": "no-store"}.items():
            self.send_header(k, v)
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile, 256 * 1024)

    # -- entrada
    def user(self):
        return self.quem_usa()[:60] or None

    def content_length(self) -> int:
        n = self.tamanho()
        if n < 0:
            self.close_connection = True
            self._body_read = True
            raise settings.ApiError(400, "Pedido inválido.")
        return n

    def read_raw(self, limit=settings.MAX_BODY) -> bytes:
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            out = bytearray()
            while True:
                line = self.rfile.readline(65537)
                try:
                    size = int(line.split(b";")[0].strip() or b"0", 16)
                except ValueError:
                    size = -1
                if size < 0:
                    self.close_connection = True
                    raise settings.ApiError(400, "Pedido inválido.")
                if size == 0:
                    while self.rfile.readline(65537) not in (b"\r\n", b"\n", b""):
                        pass
                    break
                if len(out) + size > limit:
                    self.close_connection = True
                    raise settings.ApiError(413, "Arquivo grande demais.")
                out += self.rfile.read(size)
                self.rfile.readline(65537)
            self._body_read = True
            return bytes(out)
        length = self.content_length()
        if length > limit:
            self.close_connection = True
            raise settings.ApiError(413, "Arquivo grande demais.")
        raw = self.rfile.read(length) if length else b""
        self._body_read = True
        return raw

    def read_body(self):
        raw = self.read_raw(settings.MAX_BODY)
        if not raw:
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise settings.ApiError(400, "Pedido inválido (JSON).") from None
        if not isinstance(body, dict):
            raise settings.ApiError(400, "Pedido inválido.")
        return body

    def send_error(self, code, message=None, explain=None):
        if getattr(self, "request_version", "") == "HTTP/0.9":
            self.request_version = "HTTP/1.0"  # pedido torto: no Python 3.12 a resposta saía sem a linha de status
        if code != 501:
            return super().send_error(code, message, explain)
        body = json.dumps({"error": "Método não aceito."}, ensure_ascii=False).encode("utf-8")  # PATCH, OPTIONS…: em JSON, como os outros erros
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        return None

    def do_GET(self):
        self.dispatch("GET")

    def parse_request(self):
        """Um GET com corpo fecha a ligação: ninguém lê esse corpo, e ele seria lido como outro pedido, com outra pessoa no nome."""
        ok = super().parse_request()
        if ok and self.command not in ("POST", "PUT", "DELETE") and (self.headers.get("Transfer-Encoding") or (self.headers.get("Content-Length") or "0").strip() != "0"):
            self.close_connection = True
        return ok

    def do_POST(self):
        self.dispatch("POST")

    def do_PUT(self):
        self.dispatch("PUT")

    def do_DELETE(self):
        self.dispatch("DELETE")

    def dispatch(self, method):
        self._body_read = False
        self._erro = "error"
        try:
            url = urlparse(self.path)
            path = unquote(url.path)
            if path == "/api/integracao/ferramentas":
                # o CorrerIA (WhatsApp, Claude e Gemini), com a chave de share/inventario/correria.json; os erros em {"erro"}
                self._erro = "erro"
                if not (integrations_apps.correria_enabled() and integrations_apps.CORRERIA.autorizado(self.headers, marcar=False)):
                    raise settings.ApiError(401, "Chave inválida ou CorrerIA desligado no InventarIA.")
            elif path.startswith("/api/integracao/"):
                # outros apps do Home Assistant (ResolvIA) chegam pela rede interna, com a chave de share/inventario
                if not integrations_apps.CONEXAO.autorizado(self.headers):
                    raise settings.ApiError(401, "Chave inválida.")
                if store.STORE.ruim:  # Um erro, e não uma lista vazia: o outro app fica com o que já tinha lido
                    raise settings.ApiError(503, settings.NAO_ABRIU_FORA)
            elif not settings.DEV and self.client_address[0] not in settings.ALLOWED_IPS:
                raise settings.ApiError(403, "Abra o InventarIA pelo Home Assistant.")
            else:  # A tela pelo ingress diz o endereço dela no navegador (o tela do correria.json)
                # O Home Assistant 2027.12 manda só o X-Forwarded-Prefix, igual; com os dois, o de sempre (um Home Assistant mais velho deixa passar
                # o do navegador)
                integrations_apps.CORRERIA.nota_tela(self.headers.get("X-Ingress-Path") or self.headers.get("X-Forwarded-Prefix"))
                nao = access.ACESSO.barra(self.headers, self.client_address[0])  # Quem abre este app
                if nao:
                    self.drain()
                    if method == "GET" and path in ("", "/", "/index.html"):
                        return self.send_bytes(nao[0], acesso.pagina(self.APP, nao[1]), MIME[".html"])
                    raise settings.ApiError(nao[0], nao[1], codigo="sem_acesso")
                if method == "POST":
                    self.so_quem_administra(path)
            query = parse_qs(url.query)
            for m, rx, fn in table.ROUTES:
                if m == method:
                    match = rx.fullmatch(path)
                    if match:
                        fn(self, *match.groups(), query=query)
                        self.drain()  # corpo que a rota não leu não pode sobrar para o próximo pedido da mesma conexão
                        return None
            if method == "GET":
                return self.static(path)
            raise settings.ApiError(404, "Endereço não encontrado.")
        except settings.ApiError as e:
            self.drain()
            self.send_json({self._erro: e.msg, **e.extra}, e.status)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as e:  # noqa: BLE001
            settings.log.exception("Erro em %s %s", method, self.path)
            self.drain()
            if settings.disco_cheio(e):  # Outro arquivo que não coube (um envio, as pesquisas da IA)
                return self.send_json({self._erro: settings.DISCO_CHEIO}, 507)
            self.send_json({self._erro: "Erro interno. Tente de novo."}, 500)  # a revisão: o detalhe fica no log, não vai à tela

    def so_quem_administra(self, path):
        """Importar (já no começo do envio), restaurar e apagar tudo, só
        quem administra. A recusa vem antes de o app olhar o que chegou. E as chaves da casa (r_integracoes_put)."""
        acao = next((a for rx, a in table.SO_ADM if re.fullmatch(rx, path)), None)
        nao = administra.recusa(home_assistant.ha_ws, self.usuario(), acao, settings.DEV) if acao else None
        if nao:
            raise settings.ApiError(nao[0], nao[1], codigo="so_adm")

    def drain(self):
        if not self._body_read and self.command in ("POST", "PUT", "DELETE"):
            if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
                self.close_connection = True
                self._body_read = True
                return
            try:
                length = self.content_length()
            except settings.ApiError:
                length = 0
            if 0 < length <= settings.MAX_BODY:
                self.rfile.read(length)
            elif length:
                self.close_connection = True
            self._body_read = True

    def static(self, path):
        if path in ("", "/", "/index.html"):
            try:
                with open(os.path.join(settings.WEB_DIR, "index.html"), encoding="utf-8") as f:
                    html = f.read().replace("%%V%%", settings.VERSION)
            except FileNotFoundError:
                raise settings.ApiError(404, "Interface não encontrada.") from None
            return self.guardado(html.encode("utf-8"), MIME[".html"])
        m = re.fullmatch(r"/(photos|thumbs)/([^/]+)", path)
        if m:
            name = m.group(2)
            if not settings.SAFE_FILE.fullmatch(name):
                raise settings.ApiError(404, "Foto não encontrada.")
            p = os.path.join(settings.DATA_DIR, m.group(1), name)
            if not os.path.isfile(p):
                # miniatura no lugar da foto grande (ou o contrário) enquanto a outra não chegou
                p = os.path.join(settings.PHOTOS_DIR if m.group(1) == "thumbs" else settings.THUMBS_DIR, name)
                if not os.path.isfile(p):
                    raise settings.ApiError(404, "Foto não encontrada.")
                return self.send_file(p, cache="no-cache")
            return self.send_file(p, cache="private, max-age=31536000, immutable")
        return self.arquivo(settings.WEB_DIR, path)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    store.STORE.load()
    manual_recall.busca_migrar()  # Sem a chave própria; o recall do mês vira a conferência sozinha
    restore.cleanup_uploads()
    services_attachments.faxina()
    web_pages.web_jobs_cleanup(max_age=0)
    threading.Thread(target=usage.usage_sensor_loop, daemon=True).start()
    threading.Thread(target=news_batch.news_auto_loop, daemon=True).start()
    threading.Thread(target=integrations_apps.conexao_loop, daemon=True).start()
    threading.Thread(target=access.ACESSO.laco, daemon=True).start()  # Quem abre, para os outros apps e o menu do Home Assistant
    threading.Thread(target=recall_alerts.recall_loop, daemon=True).start()  # A cada N dias, no horário
    threading.Thread(target=backup.backup_loop, daemon=True).start()  # Criar backup sozinho
    threading.Thread(target=warranty.garantias_loop, daemon=True).start()  # Avisar a garantia que vence
    threading.Thread(target=resolvia.ligar_loop, daemon=True).start()  # O item das tarefas criadas com o ResolvIA fechado
    threading.Thread(target=services_attachments.faxina_loop, daemon=True).start()  # O que fez 30 dias sai do disco
    srv = Servidor(("0.0.0.0", settings.PORT), Handler)
    settings.log.info("InventarIA %s ouvindo na porta %d%s", settings.VERSION, settings.PORT, " (modo dev)" if settings.DEV else "")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
