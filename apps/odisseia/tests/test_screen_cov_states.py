"""As telas da casa em estados que demoram a aparecer: a importação do que a casa já viu, o Escolher juntos, o sorteio, o Adicionar pela
metade, os limites nos Gráficos e a ficha de cada tipo. O servidor é o de verdade; o caso muda o que ele disse. Tudo inventado."""
import unittest

from tests import test_screen as T
from tests.support import S
from tests.screen_states import Telas

PROCURA = {"id": "p1", "estado": "pronto", "erro": "", "fonte": "netflix", "quem": [], "total": 5, "feitos": 5, "certo": 0, "duvida": 0, "nada": 0,
           "iguais": 0, "fora": 0, "passou": False, "gravados": 0, "gravar": 0}
ULTIMA = {"id": "u1", "fonte": "netflix", "em": "2026-11-20T10:00:00", "novos": 0, "mudados": 0}


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class ImportarOQueJaVi(Telas):
    def cartao(self, procura=None, ultima=None):
        self.troca["assistidos"] = {"procura": None if procura is None else dict(PROCURA, **procura), "ultima": None if ultima is None else dict(ULTIMA, **ultima),
                                    "itens": [], "total": 0}
        return self.config("dados")

    def test_a_ultima_importacao(self):
        for ultima, disse, pergunta in (({"novos": 1}, "1 título entrou.", "1 título sai da lista."), ({"novos": 3, "mudados": 1}, "3 títulos entraram e 1 título da lista mudou.", "3 títulos saem da lista."),
                                        ({"mudados": 2}, "2 títulos da lista mudaram.", "O que mudou volta ao que era."), ({}, "Nada mudou.", "O que mudou volta ao que era.")):
            with self.subTest(disse):
                pg = self.cartao(ultima=ultima)
                self.ve("#assistidos .ass-ultima", "Netflix, 20/11/2026: " + disse)
                pg.click("#assistidos [data-a=conf]")
                self.ve("#assistidos .ass-ultima", "Desfazer a importação? " + pergunta)
        self.recusa("#assistidos [data-a=ass-desfazer]", "assistidos")
        self.troca["POST assistidos"] = {"procura": None, "ultima": None, "ficaram": 1}
        pg.click("#assistidos [data-a=conf]")
        pg.click("#assistidos [data-a=ass-desfazer]")
        self.avisou("Importação desfeita. 1 título que a casa mudou depois ficou como está.")

    def test_a_conferencia(self):
        """O que a janela diz do que achou, com uma aba só, com nada, e quando a lista de um grupo não vem."""
        for muda, disse in (({"certo": 1, "iguais": 2, "fora": 1}, "2 títulos já estão na lista, sem nada a mudar. 1 título ficou de fora: o tipo está desligado em Opções."),
                            ({"nada": 1, "iguais": 1, "fora": 2, "passou": True}, "1 título já está na lista, sem nada a mudar. 2 títulos ficaram de fora: o tipo está desligado em Opções. O arquivo é grande: li os 5 títulos vistos por último."),
                            ({}, "Nenhum título para importar."), ({"estado": "procurando", "total": 0, "feitos": 0}, "Procurando… 0 de 0")):
            with self.subTest(disse):
                pg = self.cartao(muda)
                pg.click("#assistidos [data-a=ass-abrir]")
                self.ve(".folha", disse)
        self.assertEqual(pg.get_attribute(".folha [role=progressbar] i", "style"), "width:0%")
        self.recusa(".folha [data-a=ass-ir][data-v=parar]", "assistidos")

    def test_as_duvidas(self):
        pg = self.cartao({"duvida": 1, "certo": 1})
        opcoes = [{"tipo": "filme", "tmdb": 11, "nome": "Farol Azul", "original": "Blue Light", "ano": 2020, "capa": ""}, {"tipo": "serie", "tmdb": 12, "nome": "Farol Azul", "original": "Farol Azul", "ano": 2021, "capa": ""}]
        self.troca["assistidos"] = "A lista não veio."
        pg.click("#assistidos [data-a=ass-abrir]")
        self.ve(".folha", "A lista não veio.")
        self.troca["assistidos"] = {"itens": [{"k": 7, "nome": "Farol Azul", "dia": "", "eps": 0, "ops": opcoes[:1], "parou": [0, 0, False], "muda": ""}], "total": 1}
        pg.click(".folha [data-a=ass-mais]")
        self.ve(".folha", "Farol Azul Filme · 2020 · sem o dia", "Importar 1 título")
        # desmarcar todos e marcar um só: vai o que a pessoa escolheu
        pg.click(".folha [data-a=ass-todos]")
        self.assertTrue(pg.is_disabled(".folha [data-a=ass-gravar]"))
        pg.click(".folha [data-a=ass-marcar]")
        self.troca["assistidos"] = {"itens": [{"k": 8, "nome": "Farol Azul", "dia": "2026-11-01", "eps": 0, "ops": opcoes, "parou": None, "muda": None}], "total": 1}
        pg.click(".folha [data-a=ass-aba][data-v=duvida]")
        self.ve(".folha .ass-duvida", "Farol Azul · 01/11/2026", "Filme · 2020 · Blue Light", "Série · 2021")
        pg.click(".folha [data-a=ass-opcao] >> nth=1")
        self.recusa(".folha [data-a=ass-gravar]", "assistidos")
        self.assertEqual(self.mandados[-1], ("assistidos", {"acao": "gravar", "id": "p1", "certos": False, "escolhas": {"7": 0, "8": 1}}))


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class JuntosESorteio(Telas):
    def casa(self):
        self.filme, self.serie, self.farol = self.por(("filme", 101, "quero"), ("serie", 202, "quero"), ("filme", 103, "quero"))

    def tres(self, agora=None):
        """A casa com três pessoas que têm login."""
        gente = [("person.ana", "Ana"), ("person.beto", "Beto"), ("person.carla", "Carla")]

        def f(j):
            j["pessoas"] = [{"id": i, "nome": n, "em_casa": True} for i, n in gente]
            j["juntos"] = juntos
            for t in j["titulos"]:
                t["quem"] = []
        juntos = {"pode": [i for i, _ in gente], "agora": agora and dict({"id": "j1", "de": "person.ana", "ids": [self.filme, self.serie, self.farol], "meus": {}, "quem": [{"id": i, "n": 0} for i, _ in gente], "achou": None}, **agora)}
        self.troca["rev"] = lambda j: j.update(juntos=juntos)
        return f

    def test_o_resultado(self):
        def achou(t, sims):
            return {"achou": {"id": t, "todos": False, "sims": sims}}
        for agora, cartao, janela in ((achou(self.filme, 2), "O mais votado é A Grande Viagem.", "O mais votado: 2 de 3 querem ver"), (achou(self.filme, 1), "O mais votado é A Grande Viagem.", "O mais votado: 1 de 3 quer ver"),
                                      (achou("", 0), "Ninguém quis ver nenhum deles.", "Ninguém quis ver nenhum deles"), ({"meus": {self.filme: True, self.serie: False}}, "Falta 1 título para você.", "3 de 3 Beto: não começou · Carla: não começou")):
            with self.subTest(janela):
                pg = self.abrir(self.tres(agora))
                self.ve("#juntos .lead", cartao)
                pg.click("#juntos [data-a=juntos]")
                self.ve(".folha .juntos-diz", janela)
        # a resposta que não gravou: a frase, e o título continua ali
        self.recusa(".folha [data-a=juntos-voto][data-v=sim]", "juntos")
        self.ve(".folha .sorte-nome", "Farol Distante")
        # os outros terminaram a escolha: a janela diz sozinha
        self.troca["juntos"] = {"pode": [], "agora": None}
        self.ve(".folha", "A escolha terminou.")

    def test_chamar_os_dois(self):
        pg = self.abrir(self.tres())
        pg.click("#quero [data-a=sorteio]")
        pg.click(".folha [data-a=juntos]")
        self.ve(".folha", "3 títulos do Quero ver, um por vez. Beto e Carla recebem um aviso no celular.")
        pg.click(".folha [data-a=juntos-quem][data-v='person.carla']")
        self.ve(".folha", "Beto recebe um aviso no celular.")
        pg.click(".folha [data-a=juntos-quem][data-v='person.beto']")
        self.ve(".folha", "Escolha com quem você vai escolher.")
        self.assertTrue(pg.is_disabled(".folha [data-a=juntos-comecar]"))

    def test_onde_ver_o_sorteado(self):
        """O sorteado diz onde está: para alugar, no streaming marcado ou em todos os da casa que o têm; a série, quanto dura o episódio."""
        def so(i, **campos):
            def f(j):
                j["pessoas"][0]["em_casa"] = True  # a Ana: o que é só do Beto não entra no sorteio
                for t in j["titulos"]:
                    t.update(dict(campos, quem=[]) if t["id"] == i else {"quem": ["person.beto"]})
                if campos.get("plataforma") or campos["onde"].get("assinatura"):
                    j["ajustes"]["servicos"] = {"Netflix": True, "Prime Video": True}
            return f
        for muda, disse in ((so(self.filme, onde={"alugar": ["Apple TV", "Google TV"]}), "Para alugar: Apple TV, Google TV"), (so(self.filme, onde={"assinatura": ["Netflix", "Prime Video"]}), "Netflix, Prime Video"),
                            (so(self.filme, plataforma="Prime Video", onde={"assinatura": ["Netflix", "Prime Video"]}), "Prime Video"), (so(self.serie, onde={}, ultimo={"temp": 1, "ep": 2, "min": 48, "data": "2026-11-20"}), "Série · 48 min por episódio")):
            with self.subTest(disse):
                pg = self.abrir(muda)
                pg.click("#quero [data-a=sorteio]")
                self.ve(".folha .info", disse)


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class AFichaDeCadaTipo(Telas):
    def casa(self):
        S.mudar_ajustes({"tipos": {"livro": True}})

    def muda(self, i, **campos):
        def f(j):
            next(t for t in j["titulos"] if t["id"] == i).update(campos)
        return f

    def ficha(self, i, estado=None, tela="/"):
        pg = self.abrir(estado, caminho=tela)
        pg.click("#nav [data-v=buscar]")
        pg.click(f"#resultado [data-a=abrir][data-id='{i}']")
        pg.wait_for_selector(".folha .topo-tit")
        return pg

    def test_o_livro_no_ritmo(self):
        livro = S.escrever({"tipo": "livro", "nome": "O Livro da Ana", "paginas": "100"}, "person.ana")["titulo"]["id"]
        for campos, disse in (({"pagina": 99, "terminar": "2026-11-20"}, "O dia passou, e falta 1 página."), ({"pagina": 60, "terminar": "2026-11-20"}, "O dia passou, e faltam 40 páginas."),
                              ({"pagina": 98, "terminar": "2026-11-25"}, "É 1 página por dia."), ({"pagina": 60, "terminar": "2026-11-25"}, "São 20 páginas por dia.")):
            with self.subTest(disse):
                self.ficha(livro, self.muda(livro, **campos))
                self.ve(".folha", disse)

    def test_o_jogo(self):
        jogo, = self.por(("jogo", 703, "quero"))
        for ja, disse in ((540, "Já jogado 9 horas · falta cerca de 1 hora"), (300, "Já jogado 5 horas · faltam cerca de 5 horas"), (900, "Já jogado 15 horas")):
            with self.subTest(disse):
                def estado(j, ja=ja):
                    self.muda(jogo, tempo={"h": 600})(j)
                    j["jogado"] = {jogo: ja}
                self.ficha(jogo, estado)
                self.ve(".folha", "Só a história Cerca de 10 horas " + disse)

    def test_as_novidades_do_jogo(self):
        S.mudar_ajustes({"novidades": True})
        jogo, = self.por(("jogo", 703, "quero"))

        def nada(j):
            j["jogos"] = [{"id": jogo, "nome": "Torre do Relógio 3", "acompanhado": True, "res": {"at": "2026-11-20T10:00:00", "novidades": []}}]
        self.troca["novidades"] = nada
        pg = self.ficha(jogo)
        self.ve(".folha", "Nada novo nos últimos 6 meses.")
        self.recusa(".folha [data-a=nov-buscar]", "novidades")
        self.recusa(".folha [data-a=nov-apagar]", "novidades")
        self.assertEqual(pg.get_attribute(".folha .nov-campo", "data-resumo"), "nada novo")

    def test_editar_o_que_foi_escrito_a_mao(self):
        """O Editar abre com o que a pessoa escreveu, em cada tipo."""
        for tipo, campos in (("serie", {"temporadas": "2", "episodios": "8"}), ("filme", {"duracao": "95"}), ("jogo", {"plataformas": "PC, Console da Ana"})):
            with self.subTest(tipo):
                i = S.escrever(dict({"tipo": tipo, "nome": "Do Beto " + tipo}, **campos), "person.ana")["titulo"]["id"]
                pg = self.ficha(i)
                pg.click(".folha [data-a=mao-editar]")
                self.assertEqual({k: pg.input_value("#mao-" + k) for k in campos}, campos)

    def test_a_nota_no_limite(self):
        jogo, = self.por(("jogo", 703, "quero"))
        pg = self.ficha(jogo)
        pg.fill("#f-notas", "a" * 1999)
        self.ve("#f-notas-conta", "Cabe mais 1 letra.")
        pg.fill("#f-notas", "a" * 2000)
        self.ve("#f-notas-conta", "A nota chegou ao limite de 2.000 letras.")
        self.troca["POST titulo"] = "O servidor está reiniciando. Tente de novo."
        pg.click(".folha-tt")
        self.ve(".folha .nota-falta", "A nota não foi salva. O servidor está reiniciando.")


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class AdicionarEGraficos(Telas):
    def casa(self):
        self.por(("filme", 101, "quero"))

    def test_o_adicionar_pela_metade(self):
        """A lista pronta que veio com um aviso, a página seguinte que falhou e o que a IA leu numa mensagem."""
        item = {"tipo": "filme", "tmdb": 900, "nome": "Farol Azul", "ano": 2020, "capa": "", "ja": None, "situacao": None}
        self.troca["lista"] = {"resultados": [item], "mais": True, "falhas": ["Os jogos não vieram."]}
        pg = self.abrir()
        pg.click("#nav .add")
        self.ve(".folha .add-msg", "Os jogos não vieram.")
        self.troca["lista"] = "A página 2 não veio."
        pg.click(".folha [data-a=add-mais]")
        self.ve(".folha .add-msg", "A página 2 não veio.")
        self.assertEqual(pg.locator(".cartazes .cz").count(), 1, "o que já tinha vindo fica")
        self.assertTrue(pg.is_enabled(".folha [data-a=add-mais]"))
        pg.click(".folha [data-a=add-colar]")
        pg.fill("#add-colar-txt", "Farol Azul, Vale Cinza e Ninguém Conhece")
        self.troca["POST ia/ler"] = "A IA não respondeu."
        pg.click(".folha [data-a=add-colar-ler]")
        self.avisou("A IA não respondeu.")
        self.troca["POST ia/ler"] = {"resultados": [item, dict(item, tmdb=901, nome="Vale Cinza")], "nao_achei": ["Ninguém Conhece"]}
        pg.click(".folha [data-a=add-colar]")
        self.assertIn("Vale Cinza", pg.input_value("#add-colar-txt"), "o texto fica para tentar de novo")
        pg.click(".folha [data-a=add-colar-ler]")
        self.ve(".folha .add-lidos", "Achei 2 títulos na mensagem.")
        self.ve(".folha", "Não achei: Ninguém Conhece. Procure pelo nome.")
        self.troca["POST ia/ler"] = {"resultados": [item], "nao_achei": []}
        pg.click(".folha [data-a=add-lidos-x]")
        pg.click(".folha [data-a=add-colar]")
        pg.fill("#add-colar-txt", "Farol Azul")
        pg.click(".folha [data-a=add-colar-ler]")
        self.ve(".folha .add-lidos", "Achei 1 título na mensagem.")

    def test_as_cotas_nos_graficos(self):
        def cota(**c):
            return lambda j: j.update(gb={"chave": True, "fim": "••••gggg", "erro": "", "cota": dict({"limite": 1000}, **c)})
        for muda, sel, frase, resta in ((cota(usadas=100), ".api-cota:not(.aviso):not(.erro)", "Consumo das integrações com limite diário.", "restam 900"), (cota(usadas=700, restam=300), ".api-cota.aviso", "Consumo das integrações com limite diário.", "restam 300"),
                                        (cota(usadas=1000), ".api-cota.erro", "Limite diário perto do fim.", "restam 0")):
            with self.subTest(resta):
                self.abrir(muda)
                self.ir("graficos")
                self.ve("#g-cotas", frase)
                self.ve("#g-cotas " + sel, resta)

    def test_o_periodo_sem_os_numeros(self):
        """Os Gráficos que não vieram: o Outro começa no dia 1 deste mês e vai até hoje."""
        self.troca["graficos"] = "Os números não vieram."
        pg = self.abrir()
        self.ir("graficos")
        self.ve("#app", "Os números não vieram.")
        pg.click("[data-a='filtro-set'][data-k='g-periodo'][data-v=outro]")
        self.ve("#g-de", "De 1 de nov")
        self.ve("#g-ate", "Até 24 de nov")

    def test_a_conversa_de_outro_aparelho(self):
        """As fotos que a Ana mandou de outro aparelho: sem as miniaturas, quantas foram."""
        self.troca["conversa"] = {"mensagens": [{"papel": "eu", "texto": "", "foto": True, "fotos": 3}, {"papel": "ia", "texto": "São três pôsteres."}, {"papel": "eu", "texto": "", "foto": True, "fotos": 1}, {"papel": "ia", "texto": "Este é o quarto."}], "pendente": None}
        pg = self.abrir()
        pg.click("#app .chat-top")
        self.ve(".folha .msgs", "3 fotos", "São três pôsteres.")
        self.assertEqual(pg.locator(".folha .msg-foto").all_inner_texts(), ["3 fotos", "Foto"])


@unittest.skipIf(T.sync_playwright is None, "sem o playwright")
class OCaminhoAntesDosDados(Telas):
    def test_abre_onde_a_pessoa_pediu(self):
        """Numa aba nova, o painel diz o caminho antes de a lista chegar: o app abre no título ou na categoria do mesmo jeito (abria no Agora)."""
        filme, _ = self.por(("filme", 101, "quero"), ("filme", 103, "quero"))
        d = S.ler()
        d["categorias"]["filme"] = [{"id": "c0000a1", "nome": "Domingo", "cor": "azul"}]
        next(t for t in d["titulos"] if t["id"] == filme)["categoria"] = "c0000a1"
        S.salvar_titulos(d)
        pg = self.pg
        pg.route("**/painel-de-fora", lambda r: r.fulfill(content_type="text/html", body=f'<iframe src="{self.base}/" style="width:390px;height:760px"></iframe>'))
        for caminho, sel, tem in (("/titulo/" + filme, ".folha", "A Grande Viagem"), ("/titulo/t0000000", "#toast", "Este título não está mais aqui."), ("/categoria/c0000a1", "#resultado", "A Grande Viagem")):
            with self.subTest(caminho):
                presos = []

                def segura(r):
                    presos.append(r)
                pg.route("**/api/estado*", segura)
                pg.goto(self.base + "/painel-de-fora")
                while not presos:
                    pg.wait_for_timeout(20)
                pg.evaluate("p => frames[0].postMessage({ type: 'home-assistant/properties', route: { path: p } }, '*')", caminho)
                pg.unroute("**/api/estado*", segura)
                presos[0].continue_()
                app = pg.frame_locator("iframe")
                app.locator(sel, has_text=tem).first.wait_for()
                if sel == "#resultado":
                    self.assertNotIn("Farol Distante", app.locator(sel).inner_text(), "só os da categoria")


if __name__ == "__main__":
    unittest.main()
