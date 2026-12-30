"""A régua da família (tests/screen_ruler.py) no CorrerIA: cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas."""
import json, os, sys, time, unittest
from datetime import datetime
import unittest.mock as mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen_ruler import Regua
from tests.test_screen_states import Base
from tests import test_screen as T
from tests.base import pasta_temp, remover
from tests.fake_telegram import TOKEN
from integrations import telegram_account
from services import telegram_inbox, topic_rules
from services import watch_rules as W

S = T.S
C = "window.CORRERIA_TESTE"


def vai(tela, aba=""):
    return f"() => {{ const C = {C}; if (C.S.add) C.S.add = null; C.S.tela = '{tela}'; if ('{aba}') C.S.aba = '{aba}'; C.render(); scrollTo(0, 0); }}"


# o botão chega com os dados do Relatório; quando a régua derruba o servidor, ele não vem, e fica a tela do erro
ORDEM = """async () => { for (let n = 0; n < 60; n++) { const b = document.querySelector('#app .ordem-fim'); if (b) { b.click(); return; } await new Promise((r) => setTimeout(r, 50)); } }"""
TELAS = [("Conversa", vai("conversa")), ("Agora", vai("agora")), ("Conversas", vai("conversas")), ("Rondas", vai("rondas")), ("Escolher a ronda", vai("ronda-escolha")), ("Quadros", vai("quadros")), ("Páginas vigiadas", lambda pg: (pg.evaluate(vai("paginas")), pg.evaluate("() => fetch('api/paginas').then(r => r.json()).then(r => { const C = window.CORRERIA_TESTE; C.S.pages = r; C.render(); }).catch(() => 0)"))), ("Assuntos acompanhados", lambda pg: (pg.evaluate(vai("assuntos")), pg.evaluate("() => fetch('api/assuntos').then(r => r.json()).then(r => { const C = window.CORRERIA_TESTE; C.S.topics = r; C.render(); }).catch(() => 0)"))), ("Relatório", vai("relatorio")), ("Mais", vai("mais")), ("Rádio", vai("radio")),
         ("Integrações", vai("opcoes", "apps")), ("WhatsApp", vai("opcoes", "whatsapp")), ("MCP", vai("opcoes", "mcp")), ("Dados", vai("opcoes", "dados")), ("Aparência", vai("opcoes", "aparencia")), ("Opções", vai("opcoes", "opcoes")), ("Sobre", vai("sobre")),
         ("Adicionar", lambda pg: (pg.evaluate(vai("agora")), pg.wait_for_timeout(300), pg.evaluate("() => document.querySelector('#app [data-a=\"adicionar\"]').click()"))),
         ("Ordem do Relatório", lambda pg: (pg.evaluate(vai("relatorio")), pg.evaluate(ORDEM)))]


class ReguaDaFamilia(Base):
    def telegram(self):
        """O bot com uma pessoa ligada e outra por ligar; ninguém escuta o Telegram de verdade."""
        account = telegram_account.TelegramAccount(os.path.join(pasta_temp(self), "telegram.json"), lambda: "http://127.0.0.1:9", S.log)
        account._write({"token": TOKEN, "bot": {"id": 1, "username": "casa_de_exemplo_da_ana_e_do_beto_bot", "name": "Casa de Exemplo"}, "people": {"person.ana": {"id": 1, "name": "Ana Exemplo de Oliveira Sobrenome"}}})
        for target, name, value in ((S.context, "TELEGRAM", account), (telegram_inbox.INBOX, "listen", lambda *a: None)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        S.salvar_config({"telegram_on": True})

    def watched(self, pages):
        S.gravar_arquivo(S.PAGES_FILE, {"ligado": True, "recebe": [], "paginas": pages})
        self.addCleanup(S._tirar_dado, S.PAGES_FILE)

    def topics(self):
        """Um assunto de cada jeito: com novidade, o que a IA conectada pediu, o que não deu certo e o pausado."""
        subject = "concursos públicos abertos na região metropolitana de Exemplo"
        base = {**topic_rules.new_topic("", "2026-12-01"), "buscado": time.time(), "proxima": time.time() + 86400, "contou_desde": "2026-12-01", "sites": [{"nome": "prefeitura", "endereco": "prefeitura-de-exemplo.exemplo.com.br", "calado": 3}]}
        S.gravar_arquivo(S.TOPICS_FILE, {"ligado": True, "assuntos": [{**base, "id": f"a{i}", "assunto": f"{subject} {i}", **more} for i, more in enumerate(
            ({"trouxe": 1}, {"espera": "Claude"}, {"falta": "A IA está fora do ar.", "na_mao": True}, {"pausado": True}))],
            "novidades": [{"id": "0000000a", "assunto": "a0", "nome": "Concurso da Prefeitura de Exemplo com oitenta e cinco vagas", "porque": "Abre vaga para quem terminou o ensino médio, com prova na cidade.",
                           "link": "https://prefeitura-de-exemplo.exemplo.com.br/concursos", "quando": "2026-12-20", "em": "2026-12-29T10:00:00", "gosto": "gostei"}]})
        self.addCleanup(S._tirar_dado, S.TOPICS_FILE)

    def radio(self):
        """Duas favoritas de nome comprido, uma tocando na caixa de exemplo."""
        stations = [{"id": f"00000000-0000-4000-8000-00000000000{n}", "name": name, "url": "https://som.exemplo.com/ao-vivo", "country": "BR", "state": "São Paulo", "tags": ["jazz", "bossa nova"], "codec": "MP3", "bitrate": 128, "hls": False}
                    for n, name in enumerate(("Rádio Farol da Praia do Norte de Exemplo e Região 101,9", "Rádio Jacarandá"), 1)]
        S.gravar_arquivo(S.context.RADIO.path, {"favoritas": stations})
        S.context.RADIO.playing["media_player.caixa_da_sala"] = (stations[0], time.time() + 3600)
        self.addCleanup(S.context.RADIO.playing.clear)
        self.addCleanup(S._tirar_dado, S.context.RADIO.path)

    def test_todas_as_telas(self):
        self.publicar_app()
        em = datetime.now().replace(microsecond=0).isoformat()
        # O MCP com um pedido, duas IAs conectadas (a escolha em cada uma) e o Desconectar todas
        # Uma página vigiada em cada grupo, com nomes compridos
        shop = "https://loja.exemplo.com/produto-com-um-nome-bem-comprido-para-caber-no-celular?cor=azul"
        self.watched([W.new_page(f"p{i}", shop, "Prateleira de madeira clara para o quarto do menino da casa", "o preço", 24, em[:10]) | more for i, more in enumerate(
            ({"espera": "Claude"}, {"falta": "O site não deixa programas lerem essa página.", "motivo": "robots", "parou": True}, {"visto": {"marcas": ["a"], "linhas": ["R$ 1.299,90"]}, "lida": time.time()},
             {"mudancas": [{"em": em[:16], "frase": "O preço baixou de R$ 1.299,90 para R$ 1.199,90.", "antes": "R$ 1.299,90", "agora": "R$ 1.199,90"}], "lida": time.time()}))])
        self.topics()
        # A Tela cheia, o Spotify e o Leitor de página ligados: as chaves dela em Opções e os cartões deles, com os passos, em Integrações
        S.salvar_config({"mcp": True, "cheia": True, "spotify_on": True, "reader_on": True, "radio_on": True})
        self.addCleanup(S.salvar_config, {"cheia": False, "spotify_on": False, "reader_on": False, "telegram_on": False, "radio_on": False})
        self.telegram()
        self.radio()
        panel = os.path.join(S.SHARE_DIR, "cronologia", "integracao.json")
        os.makedirs(os.path.dirname(panel), exist_ok=True)
        with open(panel, "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "versao": "1.266.0", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.addCleanup(remover, panel)
        T.Tela.pedido(self)
        with open(S.MCP_ARQ, encoding="utf-8") as f:
            guardado = json.load(f)
        guardado["conexoes"] = {f"k{i}": {"cliente": f"c{i}", "nome": nome, "pessoa": {"id": "person.ana", "nome": "Ana"}, "criado": int(time.time()), "usado": int(time.time()), "acesso": "", "acesso_expira": 0,
                                          "renovar": f"r{i}", "renovar_expira": time.time() + 9e5, "so_ver": i == 1} for i, nome in enumerate(("Claude", "ChatGPT"))}
        with open(S.MCP_ARQ, "w", encoding="utf-8") as f:
            json.dump(guardado, f)
        S._gravar_tela("_", [{"id": f"c{i}", "titulo": t, "criada": em, "atualizada": em, "mensagens": [{"papel": "eu", "texto": t, "em": em}, {"papel": "ia", "texto": "Neste mês foram *R$ 612,30* em Mercado, em 7 compras.", "em": em, "app": "GerencIA"}]}
                             for i, t in enumerate(("Quanto gastei com mercado este mês?", "Qual é o melhor plano de celular para uma família com quatro pessoas?"))])
        erros = Regua(self.url, TELAS, pronto="#app .cab-bts, #lado", fora=["Ana", "Beto", "GerencIA"], aceitos=[
            (r"^toque: .*uso-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px"),
            (r"^cortado: .*sl-nome", "a lista da barra do lado: o nome inteiro está na tela Conversas"),
        ]).medir()
        self.assertEqual(erros, [], "\n" + "\n".join(erros))


if __name__ == "__main__":
    unittest.main()
