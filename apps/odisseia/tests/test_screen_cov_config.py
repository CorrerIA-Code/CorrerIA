"""As Configurações em cada estado que o servidor pode mandar: as contas com erro, os limites, as lojas, o Uso da IA, O que sai e Quem
abre este app. Cada caso muda o que o /api/estado (ou a rota do cartão) disse e confere o que se lê. Uma casa inventada."""
import unittest

from tests import test_screen as T
from tests.support import S
from tests.screen_states import NO_NETWORK, Screens


def store(j, name, **fields):
    j["ajustes"]["loja_" + name] = True
    next(x for x in j["lojas"]["lojas"] if x["id"] == name).update(dict({"ligada": True, "conectada": True, "conta": "ana_joga", "em": "2026-11-20T10:00", "jogos": 12}, **fields))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Integrations(Screens):
    def home(self):
        self.movie, = self.by(("filme", 101, "quero"),)

    def test_as_contas(self):
        """O TMDB, o Movie of the Night e o Google Books: com erro, funcionando, e o que cada um tem a dizer."""
        exits = {"chave": True, "fim": "••••zzzz", "erro": "", "lida": True}
        gb = {"chave": True, "fim": "••••gggg", "erro": ""}

        def books(quota):
            def f(j):
                j["ajustes"]["tipos"]["livro"] = True
                j["gb"] = dict(gb, cota=quota)
            return f
        cases = [
            (lambda j: j["tmdb"].update(erro="O TMDB não aceitou a chave."), "#tmdb .status.error", "O TMDB não aceitou a chave."),
            (lambda j: j["igdb"].update(erro="A Twitch não aceitou a conta."), "#igdb .status.error", "A Twitch não aceitou a conta."),
            (lambda j: j.update(saidas=dict(exits, erro="A chave venceu.")), "#saidas .status.error", "A chave venceu."),
            (lambda j: j.update(saidas=exits), "#saidas", "Chave ••••zzzz · funcionando Marque os streamings da casa em Opções."),
            (lambda j: (j.update(saidas=dict(exits, lida=False)), j["ajustes"]["servicos"].update(Netflix=True)), "#saidas", "vendo o que sai…"),
            (lambda j: (j.update(saidas=exits), j["ajustes"]["servicos"].update(Netflix=True)), "#saidas", "nada da lista vai sair neste mês"),
            (books({"usadas": 120, "limite": 1000}), "#gb .api-quota:not(.notice):not(.error)", "120 de 1.000 buscas restam 880"),
            (books({"usadas": 750, "limite": 1000, "restam": 250}), "#gb .api-quota.notice", "750 de 1.000 buscas restam 250"),
            (books({"usadas": 1000, "limite": 1000}), "#gb .api-quota.error", "1.000 de 1.000 buscas restam 0"),
        ]
        for i, (change, sel, text) in enumerate(cases):
            with self.subTest(text):
                self.config("integracoes", change)
                self.sees(sel, text)

    def test_as_lojas_e_os_precos(self):
        def price_values(j):
            store(j, "steam", fim="", desejos=0)
            store(j, "epic", erro="A Epic pediu para entrar de novo.")
            store(j, "gog", atualizando=True)
            j["ajustes"]["precos"] = True
        self.swap["precos"] = {"precos": True, "jogos": {}, "alvos": [], "ultima": {"at": "2026-11-23T10:00", "jogos": 3, "promo": 0}, "erro": "", "ativo": False, "fonte": "itad", "gratis": {"itens": []}}
        self.config("integracoes", price_values)
        self.sees("#store-steam", "Conectada como ana_joga 12 jogos, lidos ")
        self.sees("#store-epic .status.error", "A Epic pediu para entrar de novo.")
        self.sees("#store-gog .status.manual", "Lendo a biblioteca da GOG…")
        self.assertTrue(self.pg.is_disabled("#store-gog [data-a=loja-atualizar]"))
        self.sees("#precos", "3 jogos, nenhum em promoção.")

    def follow(self):
        """Segue os pedidos da página, desde o começo do teste: `seen`, as rotas pedidas; `waiting`, o que ainda não foi respondido."""
        self.seen, self.waiting = [], set()

        def asked(r):
            self.seen.append(r.url.split("?")[0].rsplit("/api/", 1)[-1])
            self.waiting.add(r)

        def ends(r):
            self.waiting.discard(r)
        for name, does in (("request", asked), ("requestfinished", ends), ("requestfailed", ends)):
            self.pg.on(name, does)
            self.addCleanup(self.pg.remove_listener, name, does)

    def all_answered(self):
        """O relógio da tela só anda com tudo respondido e tratado: numa máquina cheia ele passaria da resposta, e a espera, que conta a partir dela, sairia outra."""
        self.pg.wait_for_timeout(30)
        for _ in range(500):
            if not self.waiting:
                break
            self.pg.wait_for_timeout(10)
        self.pg.evaluate("() => 0")

    def asks(self, seconds, *routes):
        """{rota: em que segundos do relógio da tela ela foi pedida}."""
        at = {r: [] for r in routes}
        self.seen.clear()
        for second in range(1, seconds + 1):
            self.pg.clock.run_for(1000)
            self.all_answered()
            for r in self.seen:
                if r in at:
                    at[r].append(second)
            self.seen.clear()
        return at

    def asks_less_and_less(self, reading):
        """Sem conexão, as rotas de `reading` (o que o servidor responde enquanto lê) são pedidas cada vez menos; com ela de volta, de 2 em 2 s."""
        pg = self.pg
        pg.clock.pause_at(pg.evaluate("Date.now()") + 50)
        self.all_answered()  # a resposta boa de um pedido de antes diria que a conexão voltou, e a tela tentaria de novo na hora
        self.swap.update(dict.fromkeys(("rev", "precos", *reading), NO_NETWORK))
        for route, seconds in self.asks(95, *reading).items():
            with self.subTest(route):
                pauses = [b - a for a, b in zip(seconds, seconds[1:])]
                self.assertIn(pauses, ([4, 8, 16, 30, 30], [4, 8, 16, 30], [8, 16, 30, 30]), f"o dobro a cada vez, até 30 s (o 1º pedido pode cair antes da conta): {seconds}")
        self.swap.pop("rev")
        self.swap.update(reading)
        for route, seconds in self.asks(45, *reading).items():
            with self.subTest(route):
                self.assertEqual([b - a for a, b in zip(seconds, seconds[1:])][-3:], [2, 2, 2], f"de volta: {seconds}")

    def test_without_connection_a_store_and_the_kindle_are_asked_less_and_less(self):
        """Lendo uma loja e sem conexão, a tela pedia de novo a cada 2 segundos, sem parar."""
        def reading(j):
            store({"ajustes": {}, "lojas": j}, "gog", atualizando=True)

        def home(j):
            reading(j["lojas"])
            j["ajustes"].update(loja_gog=True, precos=True)
            j["ajustes"]["tipos"].update(livro=True, jogo=True)
        kindle = {"conectada": True, "lendo": True, "erro": "", "livros": 0, "endereco": "", "em": "", "conta": ""}
        self.swap.update(kindle=kindle, lojas=reading, precos={"precos": True, "jogos": {}, "alvos": [], "ultima": {"at": "2026-11-23T10:00", "jogos": 3, "promo": 0}, "erro": "", "ativo": False, "fonte": "itad",
                                                              "gratis": {"itens": []}})
        self.follow()
        self.pg.clock.install()
        self.config("integracoes", home)
        self.sees("#store-gog .status.manual", "Lendo a biblioteca da GOG…")
        self.asks_less_and_less({"lojas": reading, "kindle": kindle})

    def test_without_connection_the_game_news_are_asked_less_and_less(self):
        news = {"ligada": True, "jogos": [], "novas": {}, "job": {"ativo": True, "feitos": 0, "total": 3, "com": 0, "erro": "", "fim": ""}, "ultima": None}
        self.swap["novidades"] = news
        self.follow()
        self.pg.clock.install()
        self.open_(lambda j: j["ajustes"].update(ia=True, novidades=True))
        self.go_to("pesquisas")
        self.pg.wait_for_timeout(200)
        self.asks_less_and_less({"novidades": news})

    def test_a_ia_e_o_uso(self):
        """O Uso da IA com o que falhou e o que o limite recusou, um dia de antes e o custo de um uso que esta tela não conhece."""
        days = [{"dia": f"2026-11-{d}", "chamadas": 0, "erros": 0, "cota": 0} for d in range(18, 25)]
        days[3].update(chamadas=6, erros=1, cota=3)
        days[4].update(chamadas=1, erros=0, cota=1)
        everything = {"chamadas": 7, "erros": 1, "cota": 4, "tokens": 12000, "segundos": 9, "tipos": {}, "custo_usd": 0.5}
        self.swap["uso"] = {"hoje": dict(everything, chamadas=0, erros=0, cota=0, tokens=0, custo_usd=0.002), "semana": everything, "mes": dict(everything, cota=1, custo_tipos={"receita": {"usd": 0.4, "tokens": 900}, "conversa": {"usd": 0.1, "tokens": 2100}}), "dias": days,
                             "ultimas": [{"tipo": "conversa", "ia": "correria.claude", "resultado": "ok", "segundos": 2.5, "tokens": 900, "custo_usd": 0.25, "quando": "2026-11-21T09:30:00"},
                                         {"tipo": "receita", "ia": "ai_task.sumiu", "resultado": "cota", "segundos": 1, "tokens": 0, "custo_usd": 0.001, "quando": "2026-11-21T09:00:00"}]}
        pg = self.config()
        self.sees("#uso-ia .usage-tiles", "4 recusados pelo limite", "1 recusado pelo limite", "menos de 1 centavo", "US$ 0,50")
        self.sees("#uso-ia .usage-cost", "OdisseIA: receita US$ 0,40 900 tokens", "OdisseIA: Conversa por chat US$ 0,10 2,1 mil tokens")
        pg.click("#uso-ia .usage-cons summary")
        self.sees("#uso-ia .usage-cons", "Claude pelo CorrerIA", "US$ 0,25", "ai_task.sumiu Recusado pelo limite", "US$ 0,0010")
        pg.click("#uso-ia [data-a=uso-dia][data-v='2026-11-21']")
        self.sees("#uso-ia .usage-cap", "Sáb, 21/11: 6 pedidos, 1 com erro, 3 recusados pelo limite.")
        pg.click("#uso-ia [data-a=uso-dia][data-v='2026-11-22']")
        self.sees("#uso-ia .usage-cap", "Dom, 22/11: 1 pedido, 1 recusado pelo limite.")

    def test_o_que_a_ia_responde(self):
        """O cartão da IA e o do Falar, com e sem a IA pronta."""
        ia = {"ligada": True, "pronta": True, "motivo": "", "entidades": [], "conversa": "", "saiu": "", "fotos": "", "pesquisa": "",
              "fala": {"pronta": True, "nome": "", "automatico": "", "opcoes": [], "escolha_sumiu": True}, "fala_escolha": ""}
        cases = [(dict(ia), {"#ia": "Pronta. Usando a padrão do Home Assistant.", "#falar": "Transcreve com a fala para texto do Home Assistant. O escolhido não foi encontrado: usando o automático."}),
                 (dict(ia, pronta=False), {"#ia": "A IA não está pronta.", "#falar": "Só com a IA pronta."}),
                 (dict(ia, fala={"pronta": False, "motivo": "O Whisper não respondeu.", "opcoes": []}), {"#falar": "Sem fala para texto · O Whisper não respondeu."}),
                 (dict(ia, fala={"pronta": False, "sem_motor": True, "opcoes": []}), {"#falar": "Sem fala para texto · Veja abaixo como ligar."})]
        for response, says in cases:
            with self.subTest(says):
                self.swap["ia"] = response
                self.config()
                for sel, text in says.items():
                    self.sees(sel, text)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class Options(Screens):
    def test_o_que_sai(self):
        outside = [{"tipo": "jogo", "id": 501, "nome": "Saga da Torre"}]

        def turns_on(movie=True, series=True, game=True, **aj):
            def f(j):
                j["ajustes"].update(aj, sagas_fora=outside)
                j["ajustes"]["tipos"].update(filme=movie, serie=series, jogo=game, livro=True)
            return f
        self.config("opcoes", turns_on(sagas=True, sai_aviso=True))
        self.sees("#sai", "dos filmes e jogos que a casa já viu. O celular avisa quando ela ganha data.", "Sem acompanhar", "Saga da Torre")
        self.config("opcoes", turns_on(movie=False, series=False, sagas=True))
        self.sees("#sai", "Um aviso no dia em que sai um jogo da lista.", "a parte nova dos jogos que a casa já jogou.")
        self.does_not_see("#sai", "O celular avisa")
        self.config("opcoes", turns_on(movie=False, series=False, game=False))
        self.sees("#app", "Livros")
        self.assertEqual(self.pg.locator("#sai, #streamings").count(), 0, "só com os livros, nada disto")

    def test_the_phone_shortcut(self):
        """No Home Assistant, o cartão com o caminho e o Copiar, sem https também; fora dele, nenhum cartão."""
        path = "/app/a1b2c3d4_odisseia"
        pg = self.config("opcoes", lambda j: j.update(atalho=path))
        self.sees("#atalho", "Atalho no celular", "Um ícone na tela inicial do celular que abre o OdisseIA direto.", "Gerenciar atalhos", "Caminho", "Copiar")
        self.assertEqual(pg.input_value("#f-shortcut"), path)
        pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
        pg.click("[data-a=copy-shortcut]")
        self.did_notify("Caminho copiado")
        self.assertEqual(pg.evaluate("navigator.clipboard.readText()"), path)
        pg.evaluate("() => { Object.defineProperty(window, 'isSecureContext', { value: false }); document.execCommand = () => false; }")
        pg.click("[data-a=copy-shortcut]")
        self.did_notify("Não consegui copiar. Copie o caminho à mão.")
        self.config("opcoes", lambda j: j.update(atalho=None))
        self.sees("#quem-abre", "Quem abre este módulo")
        self.assertEqual(self.pg.locator("#atalho").count(), 0, "fora do Home Assistant")

    def test_quem_abre_e_quem_recebe(self):
        """O que não chegou diz por quê, no lugar, com o Tentar de novo."""
        S.change_settings({"sai_aviso": True})
        self.swap.update({"acesso": "Não consegui ler os logins.", "novidades/pessoas": "Não consegui ler as pessoas."})
        pg = self.config("opcoes")
        self.sees("#quem-abre", "Não consegui ler os logins.")
        self.sees("#sai", "Não consegui ler as pessoas.")
        self.assertTrue(pg.is_disabled("#sai [data-a=nov-testar]"))
        self.swap["acesso"] = {"administra": True, "todos": False, "logins": [{"id": "a1", "nome": "Ana", "admin": True, "pode": True}, {"id": "b2", "nome": "Beto", "admin": False, "pode": False}]}
        pg.click("#quem-abre [data-a=falta-de-novo]")
        self.sees("#quem-abre", "Quem pode abrir")
        self.assertTrue(pg.is_disabled("#quem-abre [data-v=a1]"), "quem administra sempre abre")
        self.swap["novidades/pessoas"] = {"pessoas": []}
        pg.click("#sai [data-a=falta-de-novo]")
        self.sees("#sai", "Nenhuma pessoa da casa no Home Assistant.")


if __name__ == "__main__":
    unittest.main()
