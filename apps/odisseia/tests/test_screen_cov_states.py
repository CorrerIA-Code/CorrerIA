"""As telas da casa em estados que demoram a aparecer: a importação do que a casa já viu, o Escolher juntos, o sorteio, o Adicionar pela
metade, os limites nos Gráficos e a ficha de cada tipo. O servidor é o de verdade; o caso muda o que ele disse. Tudo inventado."""
import unittest

from tests import test_screen as T
from tests.support import S
from tests.screen_states import Screens

SEARCH = {"id": "p1", "estado": "pronto", "erro": "", "fonte": "netflix", "quem": [], "total": 5, "feitos": 5, "certo": 0, "duvida": 0, "nada": 0,
           "iguais": 0, "fora": 0, "passou": False, "gravados": 0, "gravar": 0}
LAST = {"id": "u1", "fonte": "netflix", "em": "2026-11-20T10:00:00", "novos": 0, "mudados": 0}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class ImportWhatIWatched(Screens):
    def card(self, search=None, last=None):
        self.swap["assistidos"] = {"procura": None if search is None else dict(SEARCH, **search), "ultima": None if last is None else dict(LAST, **last),
                                    "itens": [], "total": 0}
        return self.config("dados")

    def test_a_ultima_importacao(self):
        for last, said, question in (({"novos": 1}, "1 título entrou.", "1 título sai da lista."), ({"novos": 3, "mudados": 1}, "3 títulos entraram e 1 título da lista mudou.", "3 títulos saem da lista."),
                                        ({"mudados": 2}, "2 títulos da lista mudaram.", "O que mudou volta ao que era."), ({}, "Nada mudou.", "O que mudou volta ao que era.")):
            with self.subTest(said):
                pg = self.card(last=last)
                self.sees("#assistidos .watched-last", "Netflix, 20/11/2026: " + said)
                pg.click("#assistidos [data-a=conf]")
                self.sees("#assistidos .watched-last", "Desfazer a importação? " + question)
        self.refusal("#assistidos [data-a=ass-desfazer]", "assistidos")
        self.swap["POST assistidos"] = {"procura": None, "ultima": None, "ficaram": 1}
        pg.click("#assistidos [data-a=conf]")
        pg.click("#assistidos [data-a=ass-desfazer]")
        self.did_notify("Importação desfeita. 1 título que a casa mudou depois ficou como está.")

    def test_a_conferencia(self):
        """O que a janela diz do que achou, com uma aba só, com nada, e quando a lista de um grupo não vem."""
        for change, said in (({"certo": 1, "iguais": 2, "fora": 1}, "2 títulos já estão na lista, sem nada a mudar. 1 título ficou de fora: o tipo está desligado em Opções."),
                            ({"nada": 1, "iguais": 1, "fora": 2, "passou": True}, "1 título já está na lista, sem nada a mudar. 2 títulos ficaram de fora: o tipo está desligado em Opções. O arquivo é grande: li os 5 títulos vistos por último."),
                            ({}, "Nenhum título para importar."), ({"estado": "procurando", "total": 0, "feitos": 0}, "Procurando… 0 de 0")):
            with self.subTest(said):
                pg = self.card(change)
                pg.click("#assistidos [data-a=ass-abrir]")
                self.sees(".page-sheet", said)
        self.assertEqual(pg.get_attribute(".page-sheet [role=progressbar] i", "style"), "width:0%")
        self.refusal(".page-sheet [data-a=ass-ir][data-v=parar]", "assistidos")

    def test_as_duvidas(self):
        pg = self.card({"duvida": 1, "certo": 1})
        options = [{"tipo": "filme", "tmdb": 11, "nome": "Farol Azul", "original": "Blue Light", "ano": 2020, "capa": ""}, {"tipo": "serie", "tmdb": 12, "nome": "Farol Azul", "original": "Farol Azul", "ano": 2021, "capa": ""}]
        self.swap["assistidos"] = "A lista não veio."
        pg.click("#assistidos [data-a=ass-abrir]")
        self.sees(".page-sheet", "A lista não veio.")
        self.swap["assistidos"] = {"itens": [{"k": 7, "nome": "Farol Azul", "dia": "", "eps": 0, "ops": options[:1], "parou": [0, 0, False], "muda": ""}], "total": 1}
        pg.click(".page-sheet [data-a=ass-mais]")
        self.sees(".page-sheet", "Farol Azul Filme · 2020 · sem o dia", "Importar 1 título")
        # desmarcar todos e marcar um só: vai o que a pessoa escolheu
        pg.click(".page-sheet [data-a=ass-todos]")
        self.assertTrue(pg.is_disabled(".page-sheet [data-a=ass-gravar]"))
        pg.click(".page-sheet [data-a=ass-marcar]")
        self.swap["assistidos"] = {"itens": [{"k": 8, "nome": "Farol Azul", "dia": "2026-11-01", "eps": 0, "ops": options, "parou": None, "muda": None}], "total": 1}
        pg.click(".page-sheet [data-a=ass-aba][data-v=duvida]")
        self.sees(".page-sheet .watched-doubt", "Farol Azul · 01/11/2026", "Filme · 2020 · Blue Light", "Série · 2021")
        pg.click(".page-sheet [data-a=ass-opcao] >> nth=1")
        self.refusal(".page-sheet [data-a=ass-gravar]", "assistidos")
        self.assertEqual(self.sent_items[-1], ("assistidos", {"acao": "gravar", "id": "p1", "certos": False, "escolhas": {"7": 0, "8": 1}}))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class TogetherAndDraw(Screens):
    def home(self):
        self.movie, self.series, self.beacon = self.by(("filme", 101, "quero"), ("serie", 202, "quero"), ("filme", 103, "quero"))

    def three_items(self, now=None):
        """A casa com três pessoas que têm login."""
        folks = [("person.ana", "Ana"), ("person.beto", "Beto"), ("person.carla", "Carla")]

        def f(j):
            j["pessoas"] = [{"id": i, "nome": n, "em_casa": True} for i, n in folks]
            j["juntos"] = together_list
            for t in j["titulos"]:
                t["quem"] = []
        together_list = {"pode": [i for i, _ in folks], "agora": now and dict({"id": "j1", "de": "person.ana", "ids": [self.movie, self.series, self.beacon], "meus": {}, "quem": [{"id": i, "n": 0} for i, _ in folks], "achou": None}, **now)}
        self.swap["rev"] = lambda j: j.update(juntos=together_list)
        return f

    def test_o_resultado(self):
        def did_find(t, yeses):
            return {"achou": {"id": t, "todos": False, "sims": yeses}}
        for now, card, dialog in ((did_find(self.movie, 2), "O mais votado é A Grande Viagem.", "O mais votado: 2 de 3 querem ver"), (did_find(self.movie, 1), "O mais votado é A Grande Viagem.", "O mais votado: 1 de 3 quer ver"),
                                      (did_find("", 0), "Ninguém quis ver nenhum deles.", "Ninguém quis ver nenhum deles"), ({"meus": {self.movie: True, self.series: False}}, "Falta 1 título para você.", "3 de 3 Beto: não começou · Carla: não começou")):
            with self.subTest(dialog):
                pg = self.open_(self.three_items(now))
                self.sees("#juntos .lead", card)
                pg.click("#juntos [data-a=juntos]")
                self.sees(".page-sheet .together-says", dialog)
        # a resposta que não gravou: a frase, e o título continua ali
        self.refusal(".page-sheet [data-a=juntos-voto][data-v=sim]", "juntos")
        self.sees(".page-sheet .lucky-name", "Farol Distante")
        # os outros terminaram a escolha: a janela diz sozinha
        self.swap["juntos"] = {"pode": [], "agora": None}
        self.sees(".page-sheet", "A escolha terminou.")

    def test_chamar_os_dois(self):
        pg = self.open_(self.three_items())
        pg.click("#quero [data-a=sorteio]")
        pg.click(".page-sheet [data-a=juntos]")
        self.sees(".page-sheet", "3 títulos do Quero ver, um por vez. Beto e Carla recebem um aviso no celular.")
        pg.click(".page-sheet [data-a=juntos-quem][data-v='person.carla']")
        self.sees(".page-sheet", "Beto recebe um aviso no celular.")
        pg.click(".page-sheet [data-a=juntos-quem][data-v='person.beto']")
        self.sees(".page-sheet", "Escolha com quem você vai escolher.")
        self.assertTrue(pg.is_disabled(".page-sheet [data-a=juntos-comecar]"))

    def test_onde_ver_o_sorteado(self):
        """O sorteado diz onde está: para alugar, no streaming marcado ou em todos os da casa que o têm; a série, quanto dura o episódio."""
        def so(i, **fields):
            def f(j):
                j["pessoas"][0]["em_casa"] = True  # a Ana: o que é só do Beto não entra no sorteio
                for t in j["titulos"]:
                    t.update(dict(fields, quem=[]) if t["id"] == i else {"quem": ["person.beto"]})
                if fields.get("plataforma") or fields["onde"].get("assinatura"):
                    j["ajustes"]["servicos"] = {"Netflix": True, "Prime Video": True}
            return f
        for change, said in ((so(self.movie, onde={"alugar": ["Apple TV", "Google TV"]}), "Para alugar: Apple TV, Google TV"), (so(self.movie, onde={"assinatura": ["Netflix", "Prime Video"]}), "Netflix, Prime Video"),
                            (so(self.movie, plataforma="Prime Video", onde={"assinatura": ["Netflix", "Prime Video"]}), "Prime Video"), (so(self.series, onde={}, ultimo={"temp": 1, "ep": 2, "min": 48, "data": "2026-11-20"}), "Série · 48 min por episódio")):
            with self.subTest(said):
                pg = self.open_(change)
                pg.click("#quero [data-a=sorteio]")
                self.sees(".page-sheet .info", said)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class TheRecordOfEachKind(Screens):
    def home(self):
        S.change_settings({"tipos": {"livro": True}})

    def change(self, i, **fields):
        def f(j):
            next(t for t in j["titulos"] if t["id"] == i).update(fields)
        return f

    def info_card(self, i, state=None, screen="/"):
        pg = self.open_(state, full_path=screen)
        pg.click("#nav [data-v=buscar]")
        pg.click(f"#resultado [data-a=abrir][data-id='{i}']")
        pg.wait_for_selector(".page-sheet .top-heading")
        return pg

    def test_o_livro_no_ritmo(self):
        book = S.write_out({"tipo": "livro", "nome": "O Livro da Ana", "paginas": "100"}, "person.ana")["titulo"]["id"]
        for fields, said in (({"pagina": 99, "terminar": "2026-11-20"}, "O dia passou, e falta 1 página."), ({"pagina": 60, "terminar": "2026-11-20"}, "O dia passou, e faltam 40 páginas."),
                              ({"pagina": 98, "terminar": "2026-11-25"}, "É 1 página por dia."), ({"pagina": 60, "terminar": "2026-11-25"}, "São 20 páginas por dia.")):
            with self.subTest(said):
                self.info_card(book, self.change(book, **fields))
                self.sees(".page-sheet", said)

    def test_o_jogo(self):
        game, = self.by(("jogo", 703, "quero"))
        for already, said in ((540, "Já jogado 9 horas · falta cerca de 1 hora"), (300, "Já jogado 5 horas · faltam cerca de 5 horas"), (900, "Já jogado 15 horas")):
            with self.subTest(said):
                def state(j, already=already):
                    self.change(game, tempo={"h": 600})(j)
                    j["jogado"] = {game: already}
                self.info_card(game, state)
                self.sees(".page-sheet", "Só a história Cerca de 10 horas " + said)

    def test_as_novidades_do_jogo(self):
        S.change_settings({"novidades": True})
        game, = self.by(("jogo", 703, "quero"))

        def nothing_val(j):
            j["jogos"] = [{"id": game, "nome": "Torre do Relógio 3", "acompanhado": True, "res": {"at": "2026-11-20T10:00:00", "novidades": []}}]
        self.swap["novidades"] = nothing_val
        pg = self.info_card(game)
        self.sees(".page-sheet", "Nada novo nos últimos 6 meses.")
        self.refusal(".page-sheet [data-a=nov-buscar]", "novidades")
        self.refusal(".page-sheet [data-a=nov-apagar]", "novidades")
        self.assertEqual(pg.get_attribute(".page-sheet .news-field", "data-resumo"), "nada novo")

    def test_editar_o_que_foi_escrito_a_mao(self):
        """O Editar abre com o que a pessoa escreveu, em cada tipo."""
        for kind, fields in (("serie", {"temporadas": "2", "episodios": "8"}), ("filme", {"duracao": "95"}), ("jogo", {"plataformas": "PC, Console da Ana"})):
            with self.subTest(kind):
                i = S.write_out(dict({"tipo": kind, "nome": "Do Beto " + kind}, **fields), "person.ana")["titulo"]["id"]
                pg = self.info_card(i)
                pg.click(".page-sheet [data-a=mao-editar]")
                self.assertEqual({k: pg.input_value("#mao-" + k) for k in fields}, fields)

    def test_a_nota_no_limite(self):
        game, = self.by(("jogo", 703, "quero"))
        pg = self.info_card(game)
        pg.fill("#f-notas", "a" * 1999)
        self.sees("#f-notes-account", "Cabe mais 1 letra.")
        pg.fill("#f-notas", "a" * 2000)
        self.sees("#f-notes-account", "A nota chegou ao limite de 2.000 letras.")
        self.swap["POST titulo"] = "O servidor está reiniciando. Tente de novo."
        pg.click(".dialog-tt")
        self.sees(".page-sheet .rating-missing", "A nota não foi salva. O servidor está reiniciando.")


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class AddAndCharts(Screens):
    def home(self):
        self.by(("filme", 101, "quero"))

    def test_o_adicionar_pela_metade(self):
        """A lista pronta que veio com um aviso, a página seguinte que falhou e o que a IA leu numa mensagem."""
        item = {"tipo": "filme", "tmdb": 900, "nome": "Farol Azul", "ano": 2020, "capa": "", "ja": None, "situacao": None}
        self.swap["lista"] = {"resultados": [item], "mais": True, "falhas": ["Os jogos não vieram."]}
        pg = self.open_()
        pg.click("#nav .add")
        self.sees(".page-sheet .add-msg", "Os jogos não vieram.")
        self.swap["lista"] = "A página 2 não veio."
        pg.click(".page-sheet [data-a=add-mais]")
        self.sees(".page-sheet .add-msg", "A página 2 não veio.")
        self.assertEqual(pg.locator(".posters .poster").count(), 1, "o que já tinha vindo fica")
        self.assertTrue(pg.is_enabled(".page-sheet [data-a=add-mais]"))
        pg.click(".page-sheet [data-a=add-colar]")
        pg.fill("#add-colar-txt", "Farol Azul, Vale Cinza e Ninguém Conhece")
        self.swap["POST ia/ler"] = "A IA não respondeu."
        pg.click(".page-sheet [data-a=add-colar-ler]")
        self.did_notify("A IA não respondeu.")
        self.swap["POST ia/ler"] = {"resultados": [item, dict(item, tmdb=901, nome="Vale Cinza")], "nao_achei": ["Ninguém Conhece"]}
        pg.click(".page-sheet [data-a=add-colar]")
        self.assertIn("Vale Cinza", pg.input_value("#add-colar-txt"), "o texto fica para tentar de novo")
        pg.click(".page-sheet [data-a=add-colar-ler]")
        self.sees(".page-sheet .add-read", "Achei 2 títulos na mensagem.")
        self.sees(".page-sheet", "Não achei: Ninguém Conhece. Procure pelo nome.")
        self.swap["POST ia/ler"] = {"resultados": [item], "nao_achei": []}
        pg.click(".page-sheet [data-a=add-lidos-x]")
        pg.click(".page-sheet [data-a=add-colar]")
        pg.fill("#add-colar-txt", "Farol Azul")
        pg.click(".page-sheet [data-a=add-colar-ler]")
        self.sees(".page-sheet .add-read", "Achei 1 título na mensagem.")

    def test_as_cotas_nos_graficos(self):
        S.change_settings({"tipos": {"livro": True}})  # sem os Livros, a cota deles não aparece
        self.addCleanup(S.change_settings, {"tipos": {"livro": False}})
        def quota(**c):
            return lambda j: j.update(gb={"chave": True, "fim": "••••gggg", "erro": "", "cota": dict({"limite": 1000}, **c)})
        for change, sel, sentence, remains in ((quota(usadas=100), ".api-quota:not(.notice):not(.error)", "Consumo das integrações com limite diário.", "restam 900"), (quota(usadas=700, restam=300), ".api-quota.notice", "Consumo das integrações com limite diário.", "restam 300"),
                                        (quota(usadas=1000), ".api-quota.error", "Limite diário perto do fim.", "restam 0")):
            with self.subTest(remains):
                self.open_(change)
                self.go_to("graficos")
                self.sees("#g-cotas", sentence)
                self.sees("#g-cotas " + sel, remains)

    def test_o_periodo_sem_os_numeros(self):
        """Os Gráficos que não vieram: o Outro começa no dia 1 deste mês e vai até hoje."""
        self.swap["graficos"] = "Os números não vieram."
        pg = self.open_()
        self.go_to("graficos")
        self.sees("#app", "Os números não vieram.")
        pg.click("[data-a='filtro-set'][data-k='g-periodo'][data-v=outro]")
        self.sees("#g-de", "De 1 de nov")
        self.sees("#g-ate", "Até 24 de nov")

    def test_a_conversa_de_outro_aparelho(self):
        """As fotos que a Ana mandou de outro aparelho: sem as miniaturas, quantas foram."""
        self.swap["conversa"] = {"mensagens": [{"papel": "eu", "texto": "", "foto": True, "fotos": 3}, {"papel": "ia", "texto": "São três pôsteres."}, {"papel": "eu", "texto": "", "foto": True, "fotos": 1}, {"papel": "ia", "texto": "Este é o quarto."}], "pendente": None}
        pg = self.open_()
        pg.click("#app .chat-top")
        self.sees(".page-sheet .msgs", "3 fotos", "São três pôsteres.")
        self.assertEqual(pg.locator(".page-sheet .msg-photo").all_inner_texts(), ["3 fotos", "Foto"])


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class PathBeforeData(Screens):
    def test_abre_onde_a_pessoa_pediu(self):
        """Numa aba nova, o painel diz o caminho antes de a lista chegar: o app abre no título ou na categoria do mesmo jeito (abria no Agora)."""
        movie, _ = self.by(("filme", 101, "quero"), ("filme", 103, "quero"))
        d = S.read()
        d["categorias"]["filme"] = [{"id": "c0000a1", "nome": "Domingo", "cor": "azul"}]
        next(t for t in d["titulos"] if t["id"] == movie)["categoria"] = "c0000a1"
        S.save_titles(d)
        pg = self.pg
        pg.route("**/painel-de-fora", lambda r: r.fulfill(content_type="text/html", body=f'<iframe src="{self.base}/" style="width:390px;height:760px"></iframe>'))
        for full_path, sel, has in (("/titulo/" + movie, ".page-sheet", "A Grande Viagem"), ("/titulo/t0000000", "#toast", "Este título não está mais aqui."), ("/categoria/c0000a1", "#resultado", "A Grande Viagem")):
            with self.subTest(full_path):
                stuck = []

                def holds(r):
                    stuck.append(r)
                pg.route("**/api/estado*", holds)
                pg.goto(self.base + "/painel-de-fora")
                while not stuck:
                    pg.wait_for_timeout(20)
                pg.evaluate("p => frames[0].postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", full_path)
                pg.unroute("**/api/estado*", holds)
                stuck[0].continue_()
                app = pg.frame_locator("iframe")
                app.locator(sel, has_text=has).first.wait_for()
                if sel == "#resultado":
                    self.assertNotIn("Farol Distante", app.locator(sel).inner_text(), "só os da categoria")


if __name__ == "__main__":
    unittest.main()
