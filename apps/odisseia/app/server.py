"""OdisseIA: os filmes, as séries, os livros e os jogos da casa, no Home Assistant ou no site do CorrerIA, só com a biblioteca padrão do Python.

Os dados ficam no /data/odisseia.db (database.py; com rev: cada gravação soma 1, e a tela vê pelo /api/rev), as capas em /data/capas, as
versões automáticas em /data/versoes, e a chave do TMDB e a conta do IGDB em /data/segredos.json (600; para a tela só volta o fim)."""
import settings
from shared import home_country, moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receive(settings.DATA_DIR, settings.SHARE_DIR, "odisseia", settings.log)

import base64
import os
import re
import threading
import traceback
from urllib.parse import parse_qs, urlparse

from shared.http_app import MIME, Request, Server
from shared import access_control
from shared import admin_only
from services import watch_history as AS
from shared import speech_text as FALA_M
from ai import tools_odisseia as tool_list
from ai import ai_odisseia as IA
from shared import ai_memory
from helpers import spreadsheet
from services import title_rules as R
from reports import report_odisseia as report
from shared import security, upload_parts
from shared import ws_ha
from ai import conversation
from ai import requests_odisseia as requests
from ai import tools
from data import backup
from data import store, tables
from integrations import catalogs
from integrations import correria_odisseia as correria
from integrations import home_assistant
from integrations import sensors
from services import covers
from services import news
from services import options
from services import prices
from services import ratings
from services import releases
from services import search
from services import stats
from services import stores
from services import streaming
from services import titles
from services import together
from services import watched


ADMIN_ONLY = {**dict.fromkeys(("/api/dados/importar", *(f"/api/dados/importar/{x}" for x in ("comecar", "parte", "fim", "desistir"))), "importar"), "/api/dados/restaurar": "restaurar", "/api/dados/zerar": "zerar", "/api/dados/banco": "banco",
            # As chaves da casa (a dos preços vai pelo /api/lojas, com a acao itad); a conta de cada loja de jogos é de quem liga
            **dict.fromkeys(("/api/tmdb", "/api/igdb", "/api/googlebooks", "/api/saidas", "/api/omdb", "/api/lojas:itad"), "chaves")}


def refuse_data(full_path, user_id):
    """Importar, restaurar e apagar tudo, só quem administra o Home
    Assistant; E mexer nas chaves da casa. None quando a rota é de todos ou a pessoa pode; senão, (status, frase)."""
    action = ADMIN_ONLY.get(full_path)
    return admin_only.refusal(lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command), user_id, action, settings.DEV) if action else None


# Quem abre este app. Nasce para a casa toda
ACCESS = access_control.Access(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR), os.path.basename(settings.SHARE_DIR), lambda command: ws_ha.ask(settings.HA_WS, settings.TOKEN, command), dev=settings.DEV)


class Handler(Request):
    APP, DEV, MAX_BODY = "OdisseIA", settings.DEV, settings.MAX_BODY

    @property
    def ACCESS(self):  # quem abre este app
        return ACCESS
    server_version = "OdisseIA/" + settings.VERSION

    def csp(self, body):
        return security.csp(body, img="https:")

    def user_id(self):
        return super().user_id() or ("u-ana" if settings.DEV and not settings.TOKEN else "")

    def is_allowed(self):
        if self.full_path() == "/api/integracao/ferramentas":
            if correria.correria_is_enabled() and correria.CORRERIA.authorized(self.headers, mark=False):  # quem marca o último uso é a ferramenta
                return True
            self.submit(401, {"erro": "Chave inválida ou CorrerIA desligado no OdisseIA."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.ALLOWED:
            correria.note_ingress(self.headers)  # O endereço da tela, para o Adicionar do CorrerIA
            return self.is_released()
        self.send_error(403, "Use o OdisseIA pelo painel do Home Assistant.")
        return False

    def do_GET(self):
        if not self.is_allowed():
            return None
        c = self.full_path()
        q = parse_qs(urlparse(self.path).query)
        try:
            if c == "/api/estado":
                return self.submit(200, options.options_state(self.user_id()))
            if c == "/api/acesso":
                return self.about_access(lambda: ACCESS.state(self.headers.get("X-Remote-User-Id")))
            if c == "/api/rev":
                # o hoje também, para a tela aberta de um dia para o outro ver que o dia virou; e as novidades por ler, que não passam pela
                # revisão: lidas em outro aparelho, ou achadas pela conferência sozinha
                d = store.glance()
                return self.submit(200, {"rev": d["rev"], "hoje": settings.now_iso()[:10], "novas": news.news_unread(d), "juntos": together.together_screen(d, self.user_id())})
            if c == "/api/juntos":  # O Escolher juntos, de 2 em 2 segundos com a janela dele aberta
                return self.submit(200, together.together_screen(store.glance(), self.user_id()))
            if c == "/api/busca":
                return self.submit(200, search.search_screen((q.get("q") or [""])[0], (q.get("tipo") or [""])[0]))
            if c in ("/api/graficos", "/api/relatorio.pdf") and store.did_not_open_list(house := store.read()):
                return self.submit(503, {"erro": store.DID_NOT_OPEN})
            if c == "/api/graficos":  # Os Gráficos e o Relatório (a mesma conta do PDF)
                return self.submit(200, stats.charts(q, house))
            if c == "/api/relatorio.pdf":  # O Baixar PDF do Relatório
                r, aj = stats.charts(q, house), store.read()["ajustes"]
                return self.submit(200, report.generate_pdf(r, (q.get("cor") or [""])[0], (q.get("tinta") or [""])[0], aj["relatorio_ordem"], aj["relatorio_ocultos"]), "application/pdf",
                                   {"Content-Disposition": f'attachment; filename="{report.file_name(r)}"', "Cache-Control": "no-store"})
            if c == "/api/lista":
                return self.submit(200, search.ready_list((q.get("nome") or [""])[0], (q.get("tipo") or [""])[0], (q.get("pagina") or ["1"])[0]))
            m = re.match(r"^/api/capa/(t[0-9a-f]{8}\.(?:jpg|png))$", c)
            if m:
                try:
                    with open(covers.cover_path(m.group(1)), "rb") as f:
                        datum = f.read()
                except OSError:
                    return self.submit(404, {"erro": "Sem capa."})
                return self.submit(200, datum, MIME[os.path.splitext(m.group(1))[1]] if m.group(1).endswith(".png") else "image/jpeg",
                                   {"Cache-Control": "private, max-age=604800"})
            m = re.match(r"^/api/img/(w92|w185|w342)(/[A-Za-z0-9_-]{1,80}\.(?:jpg|png))$", c) or re.match(r"^/api/img/(t_cover_big)/([a-z0-9]{2,40})\.jpg$", c) or re.match(r"^/api/img/(ol_M)/(\d{1,12}|gb-[A-Za-z0-9_-]{6,20}|isbn-\d{13})\.jpg$", c)
            if m:
                datum = covers.search_cover(m.group(1), m.group(2))
                if not datum:
                    return self.submit(404, {"erro": "Sem capa."})
                return self.submit(200, datum, "image/png" if datum[:4] == b"\x89PNG" else "image/jpeg", {"Cache-Control": "private, max-age=86400"})
            if c == "/api/colecao":
                try:
                    n = int((q.get("id") or [""])[0])
                except ValueError:
                    raise ValueError("Escolha uma coleção da busca.") from None
                return self.submit(200, {"colecao": search.collection(n, "jogo" if (q.get("tipo") or [""])[0] == "jogo" else "filme")})
            if c == "/api/ratings":  # As notas do IMDb, do Rotten Tomatoes e do Metacritic, com a ficha aberta
                return self.submit(200, ratings.for_screen((q.get("id") or [""])[0]))
            if c == "/api/dados":
                return self.submit(200, {"backups": backup.backups(), "versoes": store.versions(), "sem_espaco": backup.without_space(), "pages": tables.pages(), "tables": tables.for_screen(store.read()["ajustes"]["tipos"])})
            if c == "/api/assistidos":
                if "grupo" not in q:
                    return self.submit(200, watched.watched_screen())
                p, src = watched.query(), (q.get("de") or ["0"])[0]
                if not p or q["grupo"][0] not in AS.GROUPS or not re.match(r"^\d{1,5}$", src):
                    return self.submit(404, {"erro": "Essa importação não está mais aberta. Escolha o arquivo de novo."})
                return self.submit(200, p.page(q["grupo"][0], int(src)))
            if c == "/api/dados/planilha":
                return self.submit(200, backup.export_spreadsheet(), spreadsheet.KIND, {"Content-Disposition": f'attachment; filename="odisseia-lista-{settings.now_iso()[:10]}.xlsx"'})
            if c == "/api/dados/banco":
                no = refuse_data(c, str(self.headers.get("X-Remote-User-Id") or ""))
                if no:
                    return self.submit(no[0], {"erro": no[1]})
                return self.submit(200, backup.download_database(), "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="odisseia-{settings.now_iso()[:10]}.db"'})
            if c == "/api/dados/exportar":
                return self.submit(200, backup.build_zip(), "application/zip", {"Content-Disposition": f'attachment; filename="{backup.zip_name()}"'})
            if c == "/api/integracao/ferramentas":
                if store.did_not_open_list():
                    return self.submit(503, {"erro": store.DID_NOT_OPEN})
                return self.submit(200, {"versao": settings.VERSION, "instrucoes": tool_list.instructions(store.read()), "ferramentas": tool_list.item_list(store.read())})
            if c == "/api/ia":
                return self.submit(200, requests.ia_info((q.get("novo") or [""])[0] == "1"))
            if c == "/api/conversa":
                upto = (q.get("ate") or [""])[0]
                return self.submit(200, conversation.for_screen(conversation.read_conversation(), int(upto) if upto.isascii() and upto.isdigit() else None))
            if c == "/api/uso":
                return self.submit(200, requests.USAGE.summary())
            if c == "/api/memoria-ia":
                return self.submit(200, {"lista": ai_memory.read(requests.MEMORY_FILE), "max": ai_memory.MAX_SENTENCES})
            if c == "/api/novidades/versao":  # O Novidades da versão, no Sobre
                return self.submit(200, {"versoes": settings.OF_VERSION})
            if c == "/api/novidades":  # As Novidades dos jogos (Pesquisas da IA e a ficha do jogo)
                news.news_needs(store.read())
                return self.submit(200, news.news_state())
            if c == "/api/lojas":  # As lojas, os preços e o Grátis na Epic
                return self.submit(200, stores.stores_state())
            if c == "/api/kindle":  # Só o de quem está olhando
                return self.submit(200, stores.KINDLE.state(home_assistant.me(self.user_id())))
            if c == "/api/biblioteca":
                return self.submit(200, stores.library_state())
            if c == "/api/precos":
                return self.submit(200, prices.prices_state())
            if c == "/api/novidades/pessoas":  # Também o Quem recebe do Menor preço e do Grátis na Epic
                prices.notices_needed(store.read())
                return self.submit(200, news.news_people(self.user_id()))
            if c.startswith("/api/"):
                return self.submit(404, {"erro": "Rota desconhecida."})
            return self.file(settings.WWW, c if "." in c.rsplit("/", 1)[-1] else "/")
        except covers.ERRORS as e:
            return self.submit(502, {"erro": str(e)})
        except IA.AiError as e:
            return self.submit(getattr(e, "status", 502), {"erro": str(e)})
        except (ValueError, R.RuleError) as e:
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            return self.internal_error(c, e)

    def internal_error(self, c, e):
        """Um erro inesperado (um TypeError, o cartão cheio) responde 500 com o aviso, em vez de a conexão cair; o detalhe fica no Registro
        do app. Quem pediu e já fechou a conexão não tem a quem responder."""
        if isinstance(e, ConnectionError):
            self.close_connection = True
            return None
        settings.log("Erro em", c, "".join(traceback.format_exception(e)).strip())
        return self.submit(500, {"erro": settings.INTERNAL_ERROR})

    def do_POST(self):
        if not self.is_allowed():
            return None
        c = self.full_path()
        no = refuse_data(c, str(self.headers.get("X-Remote-User-Id") or ""))
        if no:  # antes de olhar o que veio: o arquivo é lido e jogado fora, para quem ainda manda receber a resposta
            self.discard()
            return self.submit(no[0], {"erro": no[1]})
        try:
            if c == "/api/acesso":
                body = self.json_body(settings.MAX_BODY)
                return self.about_access(lambda: ACCESS.do_change(self.headers.get("X-Remote-User-Id"), body))
            if c == "/api/integracao/ferramentas":
                body = self.json_body(settings.MAX_BODY)
                try:
                    return self.submit(200, tools.use_tool(body))
                except KeyError:
                    return self.submit(404, {"erro": "Ferramenta desconhecida."})
                except tool_list.ToolError as e:
                    return self.submit(400, {"erro": str(e)})
            if c == "/api/fala":  # O microfone da Conversa (PCM de 16 kHz) vira texto
                requests.needs_ai()
                try:
                    return self.submit(200, {"texto": requests.SPEECH.text(self.body(int(FALA_M.PCM_MAX) + 1024), "wav", store.read()["ajustes"]["fala"])})
                except FALA_M.SpeechError as e:
                    return self.submit(400, {"erro": str(e)})
            if c == "/api/conversa":
                return self.submit(200, conversation.for_screen(conversation.talk_once(self.json_body(requests.MAX_PHOTO * 3), self.user_id())))
            if c == "/api/ia/ler":  # O Colar mensagem e o Ler com IA do Adicionar
                return self.submit(200, conversation.read_titles(self.json_body(requests.MAX_PHOTO * 3)))
            if c == "/api/assistidos":  # O arquivo do histórico; e as escolhas de até 3.000 títulos
                return self.submit(200, watched.watched(self.json_body(AS.MAX_FILE * 4 // 3 + 10000)))
            if c == "/api/dados/importar":
                body = self.json_body(settings.MAX_IMPORT, settings.BIG_IMPORT)
                try:
                    datum = base64.b64decode(str(body.get("arquivo") or ""), validate=True)
                except ValueError as e:
                    raise ValueError("Não consegui ler o arquivo.") from e
                return self.submit(200, {"rev": backup.replace_all(*backup.read_package(datum), "antes de importar")["rev"]})
            if c == "/api/dados/importar/parte":  # os bytes no corpo, e de quem são no endereço
                q = parse_qs(urlparse(self.path).query)
                where = {k: q.get(k, [""])[0] for k in ("id", "de")}
                return self.submit(200, backup.in_parts("parte", {**where, "de": int(where["de"]) if re.fullmatch(r"\d{1,15}", where["de"]) else -1}, self.body(2 * upload_parts.PART)))
            if c.startswith("/api/dados/importar/"):
                action = c.rsplit("/", 1)[1]
                if action in ("comecar", "fim", "desistir"):
                    return self.submit(200, backup.in_parts(action, self.json_body()))
            body = self.json_body()
            if c == "/api/titulo":
                if body.get("acao") == "adicionar":
                    return self.submit(200, titles.add(body, home_assistant.me(self.user_id())))
                if body.get("acao") == "escrever":
                    return self.submit(200, titles.write_out(body, home_assistant.me(self.user_id())))
                if body.get("acao") == "adicionar_colecao":
                    return self.submit(200, search.add_collection(body, home_assistant.me(self.user_id())))
                if body.get("acao") == "atualizar":
                    return self.submit(200, {"titulo": titles.refresh_titles(str(body.get("id") or ""))})
                return self.submit(200, titles.change_title(body))
            if c == "/api/categorias":
                with settings.LOCK:
                    d = store.read()
                    R.change_categories(d, body)
                    store.save_titles(d)
                return self.submit(200, {"categorias": d["categorias"], "rev": d["rev"]})
            if c == "/api/ajustes":
                return self.submit(200, {"ajustes": options.change_settings(body)})
            if c == "/api/tmdb":
                return self.submit(200, {"tmdb": options.save_key(body)})
            if c == "/api/igdb":
                return self.submit(200, {"igdb": options.save_igdb(body)})
            if c == "/api/googlebooks":
                return self.submit(200, {"gb": catalogs.save_gb(body)})
            if c == "/api/sagas":
                return self.submit(200, streaming.sagas_change(body))
            if c == "/api/saidas":
                return self.submit(200, {"saidas": streaming.save_outputs(body)})
            if c == "/api/omdb":
                return self.submit(200, {"omdb": ratings.save_key(body)})
            if c == "/api/juntos":
                return self.submit(200, together.together_act(body, self.user_id()))
            if c == "/api/conversa/sim":
                return self.submit(200, conversation.for_screen(conversation.confirm_once(body, self.user_id())))
            if c == "/api/conversa/nova":
                return self.submit(200, conversation.for_screen(conversation.new_conversation()))
            if c == "/api/memoria-ia":
                return self.submit(200, conversation.memory_change(body, self.user_id()))
            if c == "/api/novidades":  # Buscar um jogo, acompanhar, visto, conferir todos e testar o aviso
                action = body.get("acao")
                if action == "buscar":
                    news.news_fetch(str(body.get("id") or ""), body.get("forcar") is not False)
                    return self.submit(200, news.news_state())
                if action in ("acompanhar", "visto", "apagar"):
                    return self.submit(200, news.news_change(body))
                if action == "conferir":  # Todos: true é o Todos; sem ele, o Os que faltam
                    return self.submit(200, news.news_start(body.get("todos") is True))
                if action == "limpar":
                    return self.submit(200, news.news_clear_all())
                if action == "testar":
                    return self.submit(200, news.news_test(self.user_id()))
                raise ValueError("acao: buscar, acompanhar, visto, apagar, limpar, conferir ou testar.")
            if c == "/api/lojas":  # Conectar (o que foi colado nunca volta nem vai para o Registro), entrar, desconectar, atualizar
                action, shop = body.get("acao"), str(body.get("loja") or "")
                if action == "conectar":
                    return self.submit(200, stores.store_connect(body))
                if action == "entrar":
                    return self.submit(200, stores.store_login(shop))
                if action == "desconectar":
                    return self.submit(200, stores.store_disconnect(shop))
                if action == "atualizar":
                    stores.store_check(shop)
                    stores.store_refresh(shop)
                    return self.submit(200, stores.stores_state())
                if action == "itad":
                    no = refuse_data("/api/lojas:itad", str(self.headers.get("X-Remote-User-Id") or ""))
                    if no:
                        return self.submit(no[0], {"erro": no[1]})
                    return self.submit(200, {"itad": prices.save_itad(body)})
                raise ValueError("acao: conectar, entrar, desconectar, atualizar ou itad.")
            if c == "/api/kindle":  # Cada pessoa só mexe no Kindle dela
                action, pid = body.get("acao"), home_assistant.me(self.user_id())
                if action == "entrar":
                    return self.submit(200, stores.KINDLE.enter(pid, body.get("pais")))
                if action == "conectar":
                    return self.submit(200, stores.KINDLE.connect(pid, body.get("endereco")))
                if action == "sair":
                    return self.submit(200, stores.KINDLE.leave(pid))
                if action == "atualizar":
                    stores.KINDLE.refresh(pid)
                    return self.submit(200, stores.KINDLE.state(pid))
                raise ValueError("acao: entrar, conectar, sair ou atualizar.")
            if c == "/api/biblioteca":
                if body.get("acao") == "mover":
                    return self.submit(200, stores.library_move(body, self.user_id()))
                raise ValueError("acao: mover.")
            if c == "/api/precos":
                action = body.get("acao")
                if action == "conferir":
                    if not R.prices_enabled(store.read()):
                        raise ValueError("Ligue o Menor preço em Configurações › Integrações.")
                    return self.submit(200, prices.prices_start())
                if action == "testar":
                    return self.submit(200, prices.prices_test("gra" if body.get("qual") == "gra" else "pre", self.user_id()))
                raise ValueError("acao: conferir ou testar.")
            if c == "/api/avisos":  # O Testar no meu celular do aviso do que sai
                if body.get("acao") == "testar":  # Qual ser, o dos streamings da casa
                    return self.submit(200, (streaming.entered_test if body.get("qual") == "ser" else releases.leave_test)(self.user_id()))
                raise ValueError("acao: testar.")
            if c == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.submit(200, tables.refresh_now(store.read()["ajustes"]["tipos"]))
            if c == "/api/dados/backup":
                return self.submit(200, {"nome": backup.make_backup(), "backups": backup.backups()})
            if c == "/api/dados/restaurar":
                return self.submit(200, {"rev": backup.restore(body.get("origem"), body.get("nome"))["rev"]})
            if c == "/api/dados/entendi":  # O aviso de que o app voltou a uma versão anterior sai para a casa toda
                store.forget_return()
                return self.submit(200, {})
            if c == "/api/dados/zerar":
                if body.get("confirmar") is not True:
                    raise ValueError("Confirme para apagar.")
                return self.submit(200, {"rev": backup.reset()["rev"]})
            return self.submit(404, {"erro": "Rota desconhecida."})
        except covers.ERRORS as e:
            return self.submit(502, {"erro": str(e)})
        except IA.AiError as e:
            return self.submit(getattr(e, "status", 502), {"erro": str(e)})
        except (ValueError, R.RuleError) as e:
            return self.submit(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            return self.internal_error(c, e)


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.open_database()
    correria.publish_to_correria()
    if settings.TOKEN:
        home_country.use(lambda: home_assistant.ha_get("/config", timeout=5))
    threading.Thread(target=titles.loop, daemon=True).start()
    threading.Thread(target=sensors.sensors_loop, daemon=True).start()
    threading.Thread(target=news.news_loop, daemon=True).start()
    threading.Thread(target=stores.stores_loop, daemon=True).start()
    threading.Thread(target=backup.backup_loop, daemon=True).start()
    threading.Thread(target=streaming.streamings_loop, daemon=True).start()
    threading.Thread(target=tables.LIMITS.loop, daemon=True).start()
    threading.Thread(target=ACCESS.loop, daemon=True).start()
    srv = Server(("0.0.0.0", settings.PORT), Handler)
    settings.log(f"OdisseIA {settings.VERSION} na porta {settings.PORT}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
