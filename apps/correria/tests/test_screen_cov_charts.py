"""Os Gráficos, o Relatório e O ano da casa em cada estado: o placar empatado e o de um ponto só, o tempo sem a máxima, a energia sem nada
ligado, cada desenho dos quadros, os gráficos da casa com pouco e a Ordem dos cartões. Dados inventados."""
import unittest

from tests import test_screen as T
from tests.screen_states import Drawings, Screens

APPS = "e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }]; "
NOW = APPS + "S.tela = 'agora'; S.agEm = Date.now(); S.casaG = []; e.quadro.listas = []; S.ag = { apps: [], em_dia: [], paginas: [x] }; "


class OnBoards(Drawings):
    def page(self, p, **k):
        """O cartão de uma página do quadro nos Gráficos."""
        return self.drawing(NOW, "#ag-" + p["id"], {"titulo": "Quadro", "linhas": [], **p, **k})

    def html(self, p, selector):
        self.page(p)
        return self.pg.evaluate("s => document.querySelectorAll(s).length", f"#ag-{p['id']} {selector}")

    def test_o_placar(self):
        def scoreboard(a, b, leader, **k):
            return self.page({"id": "placar", "titulo": "Placar", "placar": {"pessoas": [{"nome": a[0], "pontos": a[1]}, {"nome": b[0], "pontos": b[1]}], "lider": leader}, **k})
        self.assertIn("Ana na frente por 1 ponto", scoreboard(("Ana", 5), ("Beto", 4), "Ana"))
        self.assertNotIn("1 pontos", scoreboard(("Ana", 5), ("Beto", 4), "Ana"))
        self.assertIn("Ana na frente por 3 pontos", scoreboard(("Ana", 5), ("Beto", 2), "Ana"))
        self.assertTrue(scoreboard(("Ana", 5), ("Beto", 5), "Ana").endswith("Ana na frente"), "com os mesmos pontos, sem o «por»")
        self.assertIn("Empatados", scoreboard(("Ana", 0), ("Beto", 0), "Empate"))
        self.assertEqual(self.pg.evaluate("document.querySelector('.score-stem span').style.width"), "50%", "sem pontos, a corda no meio")
        self.assertIn("Ninguém pontuou", scoreboard(("Ana", 0), ("Beto", 0), "Ninguém"))
        self.assertIn("?", scoreboard((" ", 1), ("Beto", 0), ""), "sem o nome, a interrogação na bolinha")

    def test_o_tempo_e_a_energia(self):
        now = {"cond": "sunny", "texto": "Sol", "temp": 24}
        day = {"nome": "Hoje", "curto": "Hoje", "texto": "Sol", "cond": "sunny"}
        t = self.page({"id": "tempo", "titulo": "Tempo", "tempo": {"agora": now, "un": "°C", "dias": [{**day, "min": 15}]}})
        self.assertIn("24°C Sol 15°", t)
        self.assertNotIn("%", t, "sem chuva nem umidade")
        self.assertIn("Sensação de 27° · Umidade 60% · Vento 9 km/h", self.page({"id": "tempo", "titulo": "Tempo", "tempo": {"agora": {**now, "sensacao": 27, "umidade": 60, "vento": 9}, "un": "°C", "dias": []}}))
        # sem o tempo de agora, o quadro em linhas, com o sol
        self.assertIn("Amanhã 28°", self.page({"id": "tempo", "titulo": "Tempo", "linhas": [{"nome": "Amanhã", "valor": "28°"}]}))
        # uma parte só, sem o total: a rosca inteira
        t = self.page({"id": "energia", "titulo": "Energia", "energia": {}, "linhas": [{"nome": "Geladeira", "valor": "120 W", "n": 120}]})
        self.assertIn("120W agora", t)
        self.assertIn("Geladeira 120 W 100%", t)
        # o que as linhas não contam vai para Outros
        self.assertIn("Outros 80 W 40%", self.page({"id": "energia", "titulo": "Energia", "energia": {"total": 200, "valor": "200"}, "linhas": [{"nome": "Geladeira", "valor": "120 W", "n": 120}]}))
        self.assertIn("Outros 100 W 50%", self.page({"id": "energia", "titulo": "Energia", "energia": {"total": 200, "valor": "200 W"}, "linhas": [{"nome": "Geladeira", "valor": "100 W", "n": 100}, {"nome": "Outros", "valor": "40 W", "n": 40}]}))

    def test_as_fotos_e_os_modelos_que_a_tela_nao_conhece(self):
        self.assertEqual(self.html({"id": "fotos", "titulo": "Fotos", "fotos": {}}, "svg.board-preview-photo"), 1, "sem foto, o desenho de exemplo")
        self.assertEqual(self.html({"id": "fotos", "titulo": "Fotos", "fotos": {"uma": "f1"}}, "img.board-preview-photo[src$='/api/fotos/f1']"), 1)
        self.assertIn("Sala ligada", self.page({"id": "novo_modelo", "titulo": "Novo", "estilo": "proprio", "vis": "desenho_novo", "linhas": [{"nome": "Sala", "valor": "ligada"}]}), "o desenho que esta tela não tem: em linhas")
        # a escala da linha: metade de 100, e não o maior do quadro
        self.page({"id": "bat", "linhas": [{"nome": "Celular", "valor": "50%", "n": 50, "de": 100}]})
        self.assertEqual(self.pg.evaluate("document.querySelector('#ag-bat .now-bar i').style.width"), "50%")

    def test_cada_desenho(self):
        def vis(which, *rows, **k):
            return self.page({"id": "v", "estilo": "proprio", "vis": which, "linhas": list(rows), **k})
        self.assertIn("Total 22° Sala 21° 55%", vis("numeros", {"nome": "Total", "valor": "22°", "destaque": True, "tom": "hoje"}, {"nome": "Sala", "partes": [{"texto": "21°"}, {"texto": "55%"}]}))
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-n')].map(x => [x.className.trim(), !!x.style.getPropertyValue('--k')])"), [["vis-n hero hoje", True], ["vis-n", False]])
        self.assertIn("Vazio", vis("numeros", {"nome": "Vazio"}))
        self.assertIn("Copa 3 kW De ontem", vis("barras", {"nome": "Copa", "valor": "3 kW · de ontem", "n": 3, "ref": 4}, {"nome": "Quarto"}, {"nome": "Sala", "valor": "1 kW", "n": 1, "tom": "atrasado"}))
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-b-t u')].map(x => x.style.left)"), ["100%"], "a marca de ontem na escala")
        self.assertEqual(vis("barras", {"nome": "Quarto"}), "Quadro Quarto", "sem número, sem barra")
        # o estado: o alerta pelas palavras, o seguro em verde, o resto na cor do app
        vis("estado", {"nome": "Portão", "valor": "aberto"}, {"nome": "Porta", "valor": "trancada"}, {"nome": "Sala", "valor": ""}, {"nome": "Resumo", "valor": "1 aberta", "destaque": True})
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-estimate li')].map(x => x.className)"), ["warning", "ok", ""])
        self.assertEqual(self.pg.evaluate("document.querySelector('#ag-v .vis-hero').className"), "vis-hero warning")
        for value, class_name in (("Nenhuma aberta", "vis-hero only"), ("2 abertas", "vis-hero only warning")):
            vis("estado", {"nome": "Portas", "valor": value, "destaque": True})
            self.assertEqual(self.pg.evaluate("document.querySelector('#ag-v .vis-hero').className"), class_name, value)
        self.assertIn("8h30 Dentista Rua das Flores", vis("agenda", {"nome": "Dentista", "valor": "às 8h30 · Rua das Flores", "tom": "hoje"}, {"nome": "Aniversário"}))
        self.assertIn("IPVA vence amanhã R$ 830,00", vis("lista", {"nome": "IPVA", "valor": "R$ 830,00 · vence amanhã"}, {"nome": "Seguro", "valor": "em 3 dias"}))
        self.assertEqual(vis("capas", {"nome": "A Viagem Longa", "valor": "ontem", "tom": "hoje"}, {"nome": "O Jogo", "cartao": {"ic": "nenhum"}}), "Quadro VL A Viagem Longa ontem J O Jogo", "as iniciais, sem o artigo do começo")

    def test_os_voos(self):
        def flight(*rows):
            return self.page({"id": "voo", "estilo": "proprio", "vis": "voo", "titulo": "Voo", "linhas": list(rows)})
        self.assertIn("Nenhum voo acompanhado", flight())
        self.assertIn("Sem a integração", flight({"nome": "Sem a integração"}))
        t = flight({"nome": "v", "tom": "atrasado", "voo": {"codigo": "XX 1234", "nota": "Ana", "situacao": "Atrasado", "falta": "2 h", "origem": "AAA", "origem_nome": "Cidade A", "destino": "BBB", "destino_nome": "Cidade B",
                                                      "hora": "10:20", "chegada": "12:00", "data": "28/12", "terminal": "2", "portao": "14"}},
                {"nome": "w", "tom": "hoje", "voo": {"codigo": "XX 9", "nota": "Beto", "origem": "BBB", "destino": "AAA", "destino_nome": "Cidade A", "falta": "5 dias"}}, {"nome": "z", "voo": {"codigo": "XX 10", "data": "31/12", "falta": "8 dias"}}, {"nome": "k", "voo": {"codigo": "XX 11", "falta": "9 dias"}})
        for x in ("XX 1234 Ana Atrasado Embarque 2 h", "AAA Cidade A 10:20", "BBB Cidade B 12:00", "Portão 14", "XX 9 · Beto BBB → AAA (Cidade A) 5 dias", "XX 10 31/12 8 dias", "XX 11 9 dias"):
            self.assertIn(x, t)
        self.assertIn("Programado Embarque hoje — BBB", flight({"nome": "v", "tom": "hoje", "voo": {"codigo": "XX 1", "falta": "hoje", "destino": "BBB"}}))
        self.assertIn("AAA —", flight({"nome": "v", "voo": {"codigo": "XX 1", "falta": "hoje", "origem": "AAA"}}))
        self.assertIn("Voo em 31/12 · atualiza na véspera", flight({"nome": "v", "voo": {"codigo": "XX 1", "falta": "4 dias", "data": "31/12"}}))
        self.assertIn("Aguardando dados do voo", flight({"nome": "v", "voo": {"codigo": "XX 1", "falta": "–"}}))

    def test_o_voo_se_le_nos_dois_temas(self):
        flight = {"codigo": "XX 1", "nota": "Ana", "situacao": "Programado", "falta": "2 dias", "origem": "AAA", "destino": "BBB", "hora": "10:20", "chegada": "12:00", "data": "28/12", "portao": "14"}
        self.page({"id": "voo", "estilo": "proprio", "vis": "voo", "titulo": "Voo", "linhas": [{"nome": "v", "voo": flight}, {"nome": "w", "voo": {"codigo": "XX 9", "origem": "BBB", "destino": "AAA", "falta": "5 dias"}}]})
        self.contrast(*(f"#ag-voo .vis-{x}" for x in ("flight-note", "flight-st", "flight-time b", "flight-pt small", "flight-meta .dest b", "vp-f")))


class OfHome(Drawings):
    drag = T.Screen.drag

    def home(self, g, extra=""):
        return self.drawing(APPS + "S.tela = 'agora'; S.agEm = Date.now(); e.quadro.listas = []; S.ag = { apps: [], em_dia: [], paginas: [{ id: 'p', titulo: 'P', linhas: [{ nome: 'x', valor: '1' }] }] }; S.casaG = [x]; " + extra, "#cg-" + g["id"], {"titulo": "Gráfico", **g})

    def test_os_graficos_da_casa_com_pouco(self):
        done_list = lambda n: [{"id": "feitas_30_dias", "valor": n}]  # noqa: E731
        self.assertEqual(self.home({"id": "carga_por_pessoa", "pessoas": [{"nome": "Ana", "numeros": done_list(0), "atrasadas": 2}, {"nome": "Beto", "numeros": [], "texto": "nada feito"}]}), "Gráfico Ana Beto nada feito")
        self.assertEqual(self.pg.evaluate("[document.querySelectorAll('.chart-people li.ruim').length, document.querySelectorAll('.chart-people .chart-bar').length]"), [1, 0], "ninguém fez nada: sem barra")
        self.assertIn("Uma coisa piorou. Contas GerencIA 2 → 5", self.home({"id": "o_que_piorou", "frase": "Uma coisa piorou.", "linhas": [{"titulo": "Contas", "nome": "GerencIA", "antes": 2, "agora": 5}]}))
        self.assertEqual(self.home({"id": "o_que_piorou", "linhas": []}), "Gráfico")
        self.assertIn("R$ 0 de R$ 0 · EconomIA: R$ 90", self.home({"id": "orcamento_realizado", "linhas": [{"titulo": "Mercado", "realizado": 0, "orcamento": 0, "texto_realizado": "R$ 0", "texto_orcamento": "R$ 0", "outros": [{"nome": "EconomIA", "valor": "R$ 90"}]}]}))
        self.assertEqual(self.home({"id": "acaba_14_dias", "linhas": []}), "Gráfico")
        self.assertIn("50 de 100 GerencIA tudo bem MemorIA 1 de 4 pede atenção ResolvIA 2 de 4 pedem atenção", self.home({"id": "saude_da_casa", "nota": 50, "linhas": [], "apps": [{"nome": "GerencIA", "total": 0, "ruins": 0}, {"nome": "MemorIA", "total": 4, "ruins": 1}, {"nome": "ResolvIA", "total": 4, "ruins": 2}]}))
        self.assertEqual(self.home({"id": "um_novo", "frase": "O desenho que esta tela ainda não tem."}), "Gráfico O desenho que esta tela ainda não tem.")
        self.assertIn("Atualize o InventarIA", self.home({"id": "um_novo", "vazio": ["Atualize o InventarIA para ver os números dele."]}))

    def test_o_uso_da_ia(self):
        cost = APPS + "S.tela = 'agora'; S.ag = { apps: [], em_dia: [], paginas: [] }; S.casaG = []; e.custo_ia = { mes: 1, hoje: 0, semana: 0, tipos: x };"
        t = self.drawing(cost, "#cg-uso-ia", [{"tipo": "conversa", "ia": "claude", "usd": 1, "entrada": 900, "chamadas": 1}, {"tipo": "conversa", "ia": "gemini"}])
        self.assertIn("Tokens do mês 900 1 pedido", t)
        self.assertIn("Claude API · US$ 1,00 (100%)", t)
        t = self.drawing(cost, "#cg-uso-ia", [{"tipo": "conversa", "ia": "gemini", "saida": 2500000, "chamadas": 7}])
        self.assertIn("2,5 mi 7 pedidos", t)
        self.assertIsNone(self.drawing(cost.replace("tipos: x", ""), "#cg-uso-ia"), "sem os tipos, sem o cartão")

    def test_a_ordem_dos_cartoes(self):
        # abrindo, e com um cartão só (sem a alça de arrastar)
        self.assertIn("Abrindo…", self.drawing("S.tela = 'agora'; S.ag = null; S.janela = 'gr-ordem'; e.graficos = undefined; e.apps = [];", "#window"))
        self.assertIn("Abrindo…", self.drawing("S.tela = 'relatorio'; S.rel.dados = null; S.janela = 'rel-ordem'; e.relatorio = undefined;", "#window"))
        self.drawing(APPS + "S.tela = 'agora'; S.casaG = []; e.quadro.listas = []; S.ag = { apps: [], em_dia: [], sem_resposta: 'O GerencIA não respondeu.', paginas: [] }; S.janela = 'gr-ordem';", "#window")
        self.assertEqual(self.pg.evaluate("[document.querySelectorAll('#window .charts-line').length, document.querySelectorAll('#window .grip').length]"), [1, 0])
        self.drawing("S.tela = ''; S.janela = null;")

    def test_arrastar_guarda_tambem_quem_nao_esta_na_janela(self):
        """O cartão sem dado agora (a:primeiro da ordem guardada) continua no lugar dele."""
        did_send = self.sent_items("**/api/config", {})
        self.drawing("""S.tela = 'agora'; e.apps = [{ app: 'gerencia', nome: 'GerencIA' }]; e.graficos = { ordem: ['casa:saude_da_casa', 'cotas', 'q:apagado', 'q:b', 'q:a'], ocultos: [] };
            e.quadro.listas = [{ id: 'a', nome: 'Um', ligada: true, sensores: [] }, { id: 'b', nome: 'Dois', ligada: true, sensores: [] }]; S.casaG = []; S.agEm = Date.now();
            S.ag = { apps: [], em_dia: [], paginas: [] }; S.janela = 'gr-ordem';""", "#window")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#window .charts-line')].map(l => l.dataset.cartao)"), ["q:b", "q:a"])
        self.drag('#window .charts-line[data-cartao="q:a"] .grip', '#window .charts-line[data-cartao="q:b"]')
        self.when(lambda: did_send)
        self.assertEqual(did_send, [{"graficos_ordem": ["casa:saude_da_casa", "cotas", "q:a", "q:b"]}])


class ReportAndYear(Screens):
    REL = """S.tela = 'relatorio'; e.apps = []; S.casaG = x.casa || []; S.rel.dados = { opcoes: [], ronda: '', periodo: { texto: 'os últimos 30 dias', de: '2026-11-28', ate: '2026-12-27' }, historico_total: 1,
        resumo: { feitas: 1, atrasadas: 0, com_prazo: 0, em_dia: 0, comodos: 0, perguntas: 1 }, atrasadas: [], por_ronda: [], por_comodo: [], por_pessoa: [], historico: [], ...x }; S.rel.lendo = false;
        """

    def test_o_relatorio(self):
        self.open_()
        summary = {"feitas": 3, "com_prazo": 4, "em_dia": 2, "comodos": 1, "perguntas": 9}
        for late, sentence in ((0, "0 tudo em dia"), (1, "1 precisa de atenção"), (2, "2 precisam de atenção")):
            self.assertIn(f"Atrasadas {sentence}", self.drawing(self.REL, "#rel-resumo", {"resumo": {**summary, "atrasadas": late}}))
        t = self.drawing(self.REL, "#app", {"resumo": {**summary, "feitas": 1, "atrasadas": 0, "com_prazo": 0, "perguntas": 1}})
        for x in ("1 ronda feita", "1 etapa", "nenhum prazo vencido", "nenhuma com prazo"):
            self.assertIn(x, t)
        t = self.drawing(self.REL, "#rel-atras", {"atrasadas": [{"nome": "Ronda da casa", "onde": "Sala", "prazo": 1, "dias": 3}, {"nome": "Compras", "prazo": 7, "dias": None}]})
        self.assertEqual(t, "Rondas atrasadas Ronda da casa — Sala Prazo: 1 dia há 3 dias Compras Prazo: 7 dias nunca feita")

    def test_o_historico_no_singular(self):
        """A ronda de uma etapa dizia «1 etapas»."""
        self.page_with_history()
        rows = [{"nome": "Ronda da casa", "onde": "Sala", "pessoa": "Ana", "perguntas": n, "quando": "27/12 às 10:00"} for n in (1, 2, 0)]
        t = self.drawing(self.REL, "#rel-hist", {"historico": rows, "historico_total": 3})
        self.assertIn("Ana · 1 etapa 27/12", t)
        self.assertIn("Ana · 2 etapas 27/12", t)
        self.assertIn("Ana 27/12", t)

    def page_with_history(self):
        self.open_()
        self.drawing(self.REL, "#app", {})
        if self.pg.get_attribute("#rel-filtros", "aria-expanded") == "false":
            self.pg.click("#rel-filtros")
        self.pg.click('[data-a="rel-hist"]')

    def test_os_graficos_da_casa_que_nao_vieram(self):
        """No Relatório, o porquê fica depois dos cartões, com o Tentar de novo."""
        self.publish_app()
        self.open_(before=lambda pg: self.fail_now("**/api/casa/graficos**", "A casa não respondeu.", pg=pg))
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('.more-list [data-a="tela-relatorio"]')
        self.sees("#app", "Não consegui ler os gráficos da casa. A casa não respondeu.", "Tentar de novo")

    def test_o_ano_da_casa(self):
        self.publish_app()
        self.open_(before=lambda pg: self.answer("**/api/ano?**", {"ano": 2026, "antes": True, "apps": [], "vazios": [], "faltam": []}, pg))
        card = {"app": "gerencia", "nome": "GerencIA", "n": 1200, "unidade": "lançamentos", "meses": [0] * 12, "mais": [], "dinheiro": [], "pessoas": []}
        before = "S.tela = 'ano'; S.ano.lendo = false; S.ano.dados = { ano: 2026, apps: [], vazios: [], faltam: [], ...x };"
        self.assertEqual(self.drawing(before, '[data-app="gerencia"]', {"apps": [card]}), "GerencIA 1.200 lançamentos", "sem mais nada: só o número")
        t = self.drawing(before, '[data-app="gerencia"]', {"apps": [{**card, "campeao": ["março", 300], "meses": [1, 5] + [0] * 10, "pessoas": [["Ana", 700], ["Beto", 500]], "desde": "2026-03-10", "dinheiro": ["R$ 100 de sobra"]}]})
        for x in ("O mês campeão foi março, com 300.", "Ana 700 · Beto 500", "Contado desde 10/03", "R$ 100 de sobra"):
            self.assertIn(x, t)
        self.assertIsNone(self.drawing(before, "#ano-falta", {"apps": [card]}))
        self.assertEqual(self.drawing(before, "#ano-falta", {"faltam": ["Atualize o MemorIA."]}), "Atualize o MemorIA.")
        self.assertEqual(self.drawing(before, "#ano-falta", {"vazios": ["OdisseIA", "MemorIA"]}), "Nada registrado em 2026: OdisseIA, MemorIA.")
        # voltar à tela em menos de 10 minutos não lê de novo
        requests = []
        self.pg.on("request", lambda r: requests.append(r.url) if "/api/ano?" in r.url else None)
        self.pg.reload()
        self.pg.click('.header-bts [data-a="mais"]')
        self.pg.click('[data-a="tela-ano"]')
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.ano.dados && !window.CORRERIA_TESTE.S.ano.lendo")
        self.pg.click('.header-screen [data-a="voltar"]')
        self.pg.click('.more-list [data-a="tela-ano"]')
        self.pg.wait_for_selector(".report-header")
        self.assertEqual(len(requests), 1)


if __name__ == "__main__":
    unittest.main()
