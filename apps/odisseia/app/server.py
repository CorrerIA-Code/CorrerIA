"""OdisseIA: os filmes, as séries, os livros e os jogos da casa, no Home Assistant ou no site do CorrerIA, só com a biblioteca padrão do Python.

Os dados ficam no /data/odisseia.db (database.py; com rev: cada gravação soma 1, e a tela vê pelo /api/rev), as capas em /data/capas, as
versões automáticas em /data/versoes, e a chave do TMDB e a conta do IGDB em /data/segredos.json (600; para a tela só volta o fim)."""
import settings
from shared import moved_app

if __name__ == "__main__":  # antes de carregar o resto: há módulos que leem os dados ao abrir
    moved_app.receber(settings.DATA_DIR, settings.SHARE_DIR, "odisseia", settings.log)

import base64
import os
import re
import threading
import traceback
from urllib.parse import parse_qs, urlparse

from shared.http_app import MIME, Pedido, Servidor
from shared import access_control
from shared import admin_only
from services import watch_history as AS
from shared import speech_text as FALA_M
from ai import tools_odisseia as ferramentas
from ai import ai_odisseia as IA
from shared import ai_memory
from helpers import spreadsheet
from services import title_rules as R
from reports import report_odisseia as relatorio
from shared import security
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


SO_ADMIN = {"/api/dados/importar": "importar", "/api/dados/restaurar": "restaurar", "/api/dados/zerar": "zerar", "/api/dados/banco": "banco",
            # As chaves da casa (a dos preços vai pelo /api/lojas, com a acao itad); a conta de cada loja de jogos é de quem liga
            **dict.fromkeys(("/api/tmdb", "/api/igdb", "/api/googlebooks", "/api/saidas", "/api/omdb", "/api/lojas:itad"), "chaves")}


def recusa_dados(caminho, user_id):
    """Importar, restaurar e apagar tudo, só quem administra o Home
    Assistant; E mexer nas chaves da casa. None quando a rota é de todos ou a pessoa pode; senão, (status, frase)."""
    acao = SO_ADMIN.get(caminho)
    return admin_only.recusa(lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando), user_id, acao, settings.DEV) if acao else None


# Quem abre este app. Nasce para a casa toda
ACESSO = access_control.Acesso(settings.DATA_DIR, os.path.dirname(settings.SHARE_DIR), os.path.basename(settings.SHARE_DIR), lambda comando: ws_ha.perguntar(settings.HA_WS, settings.TOKEN, comando), dev=settings.DEV)


class Handler(Pedido):
    APP, DEV, MAX_CORPO = "OdisseIA", settings.DEV, settings.MAX_CORPO

    @property
    def ACESSO(self):  # quem abre este app
        return ACESSO
    server_version = "OdisseIA/" + settings.VERSAO

    def csp(self, corpo):
        return security.csp(corpo, img="https:")

    def usuario(self):
        return super().usuario() or ("u-ana" if settings.DEV and not settings.TOKEN else "")

    def permitido(self):
        if self.caminho() == "/api/integracao/ferramentas":
            if correria.correria_ligada() and correria.CORRERIA.autorizado(self.headers, marcar=False):  # quem marca o último uso é a ferramenta
                return True
            self.enviar(401, {"erro": "Chave inválida ou CorrerIA desligado no OdisseIA."})
            return False
        if settings.DEV or self.client_address[0].replace("::ffff:", "") in settings.PERMITIDOS:
            correria.notar_ingress(self.headers)  # O endereço da tela, para o Adicionar do CorrerIA
            return self.liberado()
        self.send_error(403, "Use o OdisseIA pelo painel do Home Assistant.")
        return False

    def do_GET(self):
        if not self.permitido():
            return None
        c = self.caminho()
        q = parse_qs(urlparse(self.path).query)
        try:
            if c == "/api/estado":
                return self.enviar(200, options.estado(self.usuario()))
            if c == "/api/acesso":
                return self.sobre_acesso(lambda: ACESSO.estado(self.headers.get("X-Remote-User-Id")))
            if c == "/api/rev":
                # o hoje também, para a tela aberta de um dia para o outro ver que o dia virou; e as novidades por ler, que não passam pela
                # revisão: lidas em outro aparelho, ou achadas pela conferência sozinha
                d = store.ler()
                return self.enviar(200, {"rev": d["rev"], "hoje": settings.agora_iso()[:10], "novas": news.nov_novas(d), "juntos": together.juntos_tela(d, self.usuario())})
            if c == "/api/juntos":  # O Escolher juntos, de 2 em 2 segundos com a janela dele aberta
                return self.enviar(200, together.juntos_tela(store.ler(), self.usuario()))
            if c == "/api/busca":
                return self.enviar(200, search.buscar_tela((q.get("q") or [""])[0], (q.get("tipo") or [""])[0]))
            if c in ("/api/graficos", "/api/relatorio.pdf") and store.nao_abriram():
                return self.enviar(503, {"erro": store.NAO_ABRIU})
            if c == "/api/graficos":  # Os Gráficos e o Relatório (a mesma conta do PDF)
                return self.enviar(200, stats.graficos(q))
            if c == "/api/relatorio.pdf":  # O Baixar PDF do Relatório
                r, aj = stats.graficos(q), store.ler()["ajustes"]
                return self.enviar(200, relatorio.gerar_pdf(r, (q.get("cor") or [""])[0], (q.get("tinta") or [""])[0], aj["relatorio_ordem"], aj["relatorio_ocultos"]), "application/pdf",
                                   {"Content-Disposition": f'attachment; filename="{relatorio.nome_arquivo(r)}"', "Cache-Control": "no-store"})
            if c == "/api/lista":
                return self.enviar(200, search.lista_pronta((q.get("nome") or [""])[0], (q.get("tipo") or [""])[0], (q.get("pagina") or ["1"])[0]))
            m = re.match(r"^/api/capa/(t[0-9a-f]{8}\.(?:jpg|png))$", c)
            if m:
                try:
                    with open(covers.caminho_capa(m.group(1)), "rb") as f:
                        dado = f.read()
                except OSError:
                    return self.enviar(404, {"erro": "Sem capa."})
                return self.enviar(200, dado, MIME[os.path.splitext(m.group(1))[1]] if m.group(1).endswith(".png") else "image/jpeg",
                                   {"Cache-Control": "private, max-age=604800"})
            m = re.match(r"^/api/img/(w92|w185|w342)(/[A-Za-z0-9_-]{1,80}\.(?:jpg|png))$", c) or re.match(r"^/api/img/(t_cover_big)/([a-z0-9]{2,40})\.jpg$", c) or re.match(r"^/api/img/(ol_M)/(\d{1,12}|gb-[A-Za-z0-9_-]{6,20}|isbn-\d{13})\.jpg$", c)
            if m:
                dado = covers.capa_da_busca(m.group(1), m.group(2))
                if not dado:
                    return self.enviar(404, {"erro": "Sem capa."})
                return self.enviar(200, dado, "image/png" if dado[:4] == b"\x89PNG" else "image/jpeg", {"Cache-Control": "private, max-age=86400"})
            if c == "/api/colecao":
                try:
                    n = int((q.get("id") or [""])[0])
                except ValueError:
                    raise ValueError("Escolha uma coleção da busca.") from None
                return self.enviar(200, {"colecao": search.colecao(n, "jogo" if (q.get("tipo") or [""])[0] == "jogo" else "filme")})
            if c == "/api/ratings":  # As notas do IMDb, do Rotten Tomatoes e do Metacritic, com a ficha aberta
                return self.enviar(200, ratings.for_screen((q.get("id") or [""])[0]))
            if c == "/api/dados":
                return self.enviar(200, {"backups": backup.backups(), "versoes": store.versoes(), "sem_espaco": backup.sem_espaco(), "pages": tables.pages(), "tables": tables.LIMITS.for_screen()})
            if c == "/api/assistidos":
                if "grupo" not in q:
                    return self.enviar(200, watched.assistidos_tela())
                p, de = watched.procura(), (q.get("de") or ["0"])[0]
                if not p or q["grupo"][0] not in AS.GRUPOS or not re.match(r"^\d{1,5}$", de):
                    return self.enviar(404, {"erro": "Essa importação não está mais aberta. Escolha o arquivo de novo."})
                return self.enviar(200, p.pagina(q["grupo"][0], int(de)))
            if c == "/api/dados/planilha":
                return self.enviar(200, backup.exportar_planilha(), spreadsheet.TIPO, {"Content-Disposition": f'attachment; filename="odisseia-lista-{settings.agora_iso()[:10]}.xlsx"'})
            if c == "/api/dados/banco":
                nao = recusa_dados(c, str(self.headers.get("X-Remote-User-Id") or ""))
                if nao:
                    return self.enviar(nao[0], {"erro": nao[1]})
                return self.enviar(200, backup.baixar_banco(), "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="odisseia-{settings.agora_iso()[:10]}.db"'})
            if c == "/api/dados/exportar":
                return self.enviar(200, backup.montar_zip(), "application/zip", {"Content-Disposition": f'attachment; filename="{backup.nome_zip()}"'})
            if c == "/api/integracao/ferramentas":
                if store.nao_abriram():
                    return self.enviar(503, {"erro": store.NAO_ABRIU})
                return self.enviar(200, {"versao": settings.VERSAO, "instrucoes": ferramentas.instrucoes(store.ler()), "ferramentas": ferramentas.lista(store.ler())})
            if c == "/api/ia":
                return self.enviar(200, requests.ia_info((q.get("novo") or [""])[0] == "1"))
            if c == "/api/conversa":
                return self.enviar(200, conversation.ler_conversa())
            if c == "/api/uso":
                return self.enviar(200, requests.USO.resumo())
            if c == "/api/memoria-ia":
                return self.enviar(200, {"lista": ai_memory.ler(requests.MEMORIA_ARQ), "max": ai_memory.MAX_FRASES})
            if c == "/api/novidades/versao":  # O Novidades da versão, no Sobre
                return self.enviar(200, {"versoes": settings.DA_VERSAO})
            if c == "/api/novidades":  # As Novidades dos jogos (Pesquisas da IA e a ficha do jogo)
                news.nov_precisa(store.ler())
                return self.enviar(200, news.nov_estado())
            if c == "/api/lojas":  # As lojas, os preços e o Grátis na Epic
                return self.enviar(200, stores.estado_lojas())
            if c == "/api/kindle":  # Só o de quem está olhando
                return self.enviar(200, stores.KINDLE.estado(home_assistant.eu(self.usuario())))
            if c == "/api/biblioteca":
                return self.enviar(200, stores.biblioteca_estado())
            if c == "/api/precos":
                return self.enviar(200, prices.precos_estado())
            if c == "/api/novidades/pessoas":  # Também o Quem recebe do Menor preço e do Grátis na Epic
                prices.avisos_precisa(store.ler())
                return self.enviar(200, news.nov_pessoas(self.usuario()))
            if c.startswith("/api/"):
                return self.enviar(404, {"erro": "Rota desconhecida."})
            return self.arquivo(settings.WWW, c if "." in c.rsplit("/", 1)[-1] else "/")
        except covers.ERROS as e:
            return self.enviar(502, {"erro": str(e)})
        except IA.ErroIA as e:
            return self.enviar(getattr(e, "status", 502), {"erro": str(e)})
        except (ValueError, R.ErroRegra) as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            return self.erro_interno(c, e)

    def erro_interno(self, c, e):
        """Um erro inesperado (um TypeError, o cartão cheio) responde 500 com o aviso, em vez de a conexão cair; o detalhe fica no Registro
        do app. Quem pediu e já fechou a conexão não tem a quem responder."""
        if isinstance(e, ConnectionError):
            self.close_connection = True
            return None
        settings.log("Erro em", c, "".join(traceback.format_exception(e)).strip())
        return self.enviar(500, {"erro": settings.ERRO_INTERNO})

    def do_POST(self):
        if not self.permitido():
            return None
        c = self.caminho()
        nao = recusa_dados(c, str(self.headers.get("X-Remote-User-Id") or ""))
        if nao:  # antes de olhar o que veio: o arquivo é lido e jogado fora, para quem ainda manda receber a resposta
            self.descartar()
            return self.enviar(nao[0], {"erro": nao[1]})
        try:
            if c == "/api/acesso":
                corpo = self.corpo_json(settings.MAX_CORPO)
                return self.sobre_acesso(lambda: ACESSO.mudar(self.headers.get("X-Remote-User-Id"), corpo))
            if c == "/api/integracao/ferramentas":
                corpo = self.corpo_json(settings.MAX_CORPO)
                try:
                    return self.enviar(200, tools.usar_ferramenta(corpo))
                except KeyError:
                    return self.enviar(404, {"erro": "Ferramenta desconhecida."})
                except ferramentas.ErroFerramenta as e:
                    return self.enviar(400, {"erro": str(e)})
            if c == "/api/fala":  # O microfone da Conversa (PCM de 16 kHz) vira texto
                requests.precisa_ia()
                try:
                    return self.enviar(200, {"texto": requests.FALA.texto(self.corpo(int(FALA_M.PCM_MAX) + 1024), "wav", store.ler()["ajustes"]["fala"])})
                except FALA_M.ErroFala as e:
                    return self.enviar(400, {"erro": str(e)})
            if c == "/api/conversa":
                return self.enviar(200, conversation.conversar_uma_vez(self.corpo_json(requests.MAX_FOTO * 3), self.usuario()))
            if c == "/api/ia/ler":  # O Colar mensagem e o Ler com IA do Adicionar
                return self.enviar(200, conversation.ler_titulos(self.corpo_json(requests.MAX_FOTO * 3)))
            if c == "/api/assistidos":  # O arquivo do histórico; e as escolhas de até 3.000 títulos
                return self.enviar(200, watched.assistidos(self.corpo_json(AS.MAX_ARQUIVO * 4 // 3 + 10000)))
            if c == "/api/dados/importar":
                corpo = self.corpo_json(settings.MAX_IMPORTAR, settings.GRANDE_IMPORTAR)
                try:
                    dado = base64.b64decode(str(corpo.get("arquivo") or ""), validate=True)
                except ValueError as e:
                    raise ValueError("Não consegui ler o arquivo.") from e
                novos, capas = backup.ler_pacote(dado)
                return self.enviar(200, {"rev": backup.trocar_tudo(novos, capas, "antes de importar")["rev"]})
            corpo = self.corpo_json()
            if c == "/api/titulo":
                if corpo.get("acao") == "adicionar":
                    return self.enviar(200, titles.adicionar(corpo, home_assistant.eu(self.usuario())))
                if corpo.get("acao") == "escrever":
                    return self.enviar(200, titles.escrever(corpo, home_assistant.eu(self.usuario())))
                if corpo.get("acao") == "adicionar_colecao":
                    return self.enviar(200, search.adicionar_colecao(corpo, home_assistant.eu(self.usuario())))
                if corpo.get("acao") == "atualizar":
                    return self.enviar(200, {"titulo": titles.atualizar(str(corpo.get("id") or ""))})
                return self.enviar(200, titles.mudar_titulo(corpo))
            if c == "/api/categorias":
                with settings.TRAVA:
                    d = store.ler()
                    R.mudar_categorias(d, corpo)
                    store.salvar_titulos(d)
                return self.enviar(200, {"categorias": d["categorias"], "rev": d["rev"]})
            if c == "/api/ajustes":
                return self.enviar(200, {"ajustes": options.mudar_ajustes(corpo)})
            if c == "/api/tmdb":
                return self.enviar(200, {"tmdb": options.salvar_chave(corpo)})
            if c == "/api/igdb":
                return self.enviar(200, {"igdb": options.salvar_igdb(corpo)})
            if c == "/api/googlebooks":
                return self.enviar(200, {"gb": catalogs.salvar_gb(corpo)})
            if c == "/api/sagas":
                return self.enviar(200, streaming.sagas_mudar(corpo))
            if c == "/api/saidas":
                return self.enviar(200, {"saidas": streaming.salvar_saidas(corpo)})
            if c == "/api/omdb":
                return self.enviar(200, {"omdb": ratings.save_key(corpo)})
            if c == "/api/juntos":
                return self.enviar(200, together.juntos_agir(corpo, self.usuario()))
            if c == "/api/conversa/sim":
                return self.enviar(200, conversation.confirmar_uma_vez(corpo, self.usuario()))
            if c == "/api/conversa/nova":
                return self.enviar(200, conversation.nova_conversa())
            if c == "/api/memoria-ia":
                return self.enviar(200, conversation.memoria_mudar(corpo, self.usuario()))
            if c == "/api/novidades":  # Buscar um jogo, acompanhar, visto, conferir todos e testar o aviso
                acao = corpo.get("acao")
                if acao == "buscar":
                    news.nov_buscar(str(corpo.get("id") or ""), corpo.get("forcar") is not False)
                    return self.enviar(200, news.nov_estado())
                if acao in ("acompanhar", "visto", "apagar"):
                    return self.enviar(200, news.nov_mudar(corpo))
                if acao == "conferir":  # Todos: true é o Todos; sem ele, o Os que faltam
                    return self.enviar(200, news.nov_comecar(corpo.get("todos") is True))
                if acao == "limpar":
                    return self.enviar(200, news.nov_limpar())
                if acao == "testar":
                    return self.enviar(200, news.nov_testar(self.usuario()))
                raise ValueError("acao: buscar, acompanhar, visto, apagar, limpar, conferir ou testar.")
            if c == "/api/lojas":  # Conectar (o que foi colado nunca volta nem vai para o Registro), entrar, desconectar, atualizar
                acao, loja = corpo.get("acao"), str(corpo.get("loja") or "")
                if acao == "conectar":
                    return self.enviar(200, stores.loja_conectar(corpo))
                if acao == "entrar":
                    return self.enviar(200, stores.loja_entrar(loja))
                if acao == "desconectar":
                    return self.enviar(200, stores.loja_desconectar(loja))
                if acao == "atualizar":
                    stores.loja_conferir(loja)
                    stores.loja_atualizar(loja)
                    return self.enviar(200, stores.estado_lojas())
                if acao == "itad":
                    nao = recusa_dados("/api/lojas:itad", str(self.headers.get("X-Remote-User-Id") or ""))
                    if nao:
                        return self.enviar(nao[0], {"erro": nao[1]})
                    return self.enviar(200, {"itad": prices.salvar_itad(corpo)})
                raise ValueError("acao: conectar, entrar, desconectar, atualizar ou itad.")
            if c == "/api/kindle":  # Cada pessoa só mexe no Kindle dela
                acao, pid = corpo.get("acao"), home_assistant.eu(self.usuario())
                if acao == "entrar":
                    return self.enviar(200, stores.KINDLE.entrar(pid, corpo.get("pais")))
                if acao == "conectar":
                    return self.enviar(200, stores.KINDLE.conectar(pid, corpo.get("endereco")))
                if acao == "sair":
                    return self.enviar(200, stores.KINDLE.sair(pid))
                if acao == "atualizar":
                    stores.KINDLE.atualizar(pid)
                    return self.enviar(200, stores.KINDLE.estado(pid))
                raise ValueError("acao: entrar, conectar, sair ou atualizar.")
            if c == "/api/biblioteca":
                if corpo.get("acao") == "mover":
                    return self.enviar(200, stores.bib_mover(corpo, self.usuario()))
                raise ValueError("acao: mover.")
            if c == "/api/precos":
                acao = corpo.get("acao")
                if acao == "conferir":
                    if not R.precos_ligados(store.ler()):
                        raise ValueError("Ligue o Menor preço em Configurações › Integrações.")
                    return self.enviar(200, prices.precos_comecar())
                if acao == "testar":
                    return self.enviar(200, prices.precos_testar("gra" if corpo.get("qual") == "gra" else "pre", self.usuario()))
                raise ValueError("acao: conferir ou testar.")
            if c == "/api/avisos":  # O Testar no meu celular do aviso do que sai
                if corpo.get("acao") == "testar":  # Qual ser, o dos streamings da casa
                    return self.enviar(200, (streaming.entrou_testar if corpo.get("qual") == "ser" else releases.sai_testar)(self.usuario()))
                raise ValueError("acao: testar.")
            if c == "/api/tables/refresh":  # Configurações › Dados › Tabelas › Atualizar agora
                return self.enviar(200, tables.LIMITS.refresh_now())
            if c == "/api/dados/backup":
                return self.enviar(200, {"nome": backup.fazer_backup(), "backups": backup.backups()})
            if c == "/api/dados/restaurar":
                return self.enviar(200, {"rev": backup.restaurar(corpo.get("origem"), corpo.get("nome"))["rev"]})
            if c == "/api/dados/entendi":  # O aviso de que o app voltou a uma versão anterior sai para a casa toda
                store.esquecer_volta()
                return self.enviar(200, {})
            if c == "/api/dados/zerar":
                if corpo.get("confirmar") is not True:
                    raise ValueError("Confirme para apagar.")
                return self.enviar(200, {"rev": backup.zerar()["rev"]})
            return self.enviar(404, {"erro": "Rota desconhecida."})
        except covers.ERROS as e:
            return self.enviar(502, {"erro": str(e)})
        except IA.ErroIA as e:
            return self.enviar(getattr(e, "status", 502), {"erro": str(e)})
        except (ValueError, R.ErroRegra) as e:
            return self.enviar(400, {"erro": str(e)})
        except Exception as e:  # noqa: BLE001
            return self.erro_interno(c, e)


def main():
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    store.abrir_banco()
    correria.publicar_correria()
    threading.Thread(target=titles.laco, daemon=True).start()
    threading.Thread(target=sensors.laco_sensores, daemon=True).start()
    threading.Thread(target=news.laco_novidades, daemon=True).start()
    threading.Thread(target=stores.laco_lojas, daemon=True).start()
    threading.Thread(target=backup.laco_backup, daemon=True).start()
    threading.Thread(target=streaming.laco_streamings, daemon=True).start()
    threading.Thread(target=tables.LIMITS.loop, daemon=True).start()
    threading.Thread(target=ACESSO.laco, daemon=True).start()
    srv = Servidor(("0.0.0.0", settings.PORTA), Handler)
    settings.log(f"OdisseIA {settings.VERSAO} na porta {settings.PORTA}")
    srv.serve_forever()


if __name__ == "__main__":
    main()
