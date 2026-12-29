"""Os Gráficos, o Relatório e O ano da casa em cada estado: o placar empatado e o de um ponto só, o tempo sem a máxima, a energia sem nada
ligado, cada desenho dos quadros, os gráficos da casa com pouco e a Ordem dos cartões. Dados inventados."""
import unittest

from tests import test_screen as T
from tests.screen_states import Desenhos, Telas

APPS = "e.apps = [{ app: 'gerencia', nome: 'GerencIA', ferramentas: true }]; "
AGORA = APPS + "S.tela = 'agora'; S.agEm = Date.now(); S.casaG = []; e.quadro.listas = []; S.ag = { apps: [], em_dia: [], paginas: [x] }; "


class NosQuadros(Desenhos):
    def pagina(self, p, **k):
        """O cartão de uma página do quadro nos Gráficos."""
        return self.desenho(AGORA, "#ag-" + p["id"], {"titulo": "Quadro", "linhas": [], **p, **k})

    def html(self, p, seletor):
        self.pagina(p)
        return self.pg.evaluate("s => document.querySelectorAll(s).length", f"#ag-{p['id']} {seletor}")

    def test_o_placar(self):
        def placar(a, b, lider, **k):
            return self.pagina({"id": "placar", "titulo": "Placar", "placar": {"pessoas": [{"nome": a[0], "pontos": a[1]}, {"nome": b[0], "pontos": b[1]}], "lider": lider}, **k})
        self.assertIn("Ana na frente por 1 ponto", placar(("Ana", 5), ("Beto", 4), "Ana"))
        self.assertNotIn("1 pontos", placar(("Ana", 5), ("Beto", 4), "Ana"))
        self.assertIn("Ana na frente por 3 pontos", placar(("Ana", 5), ("Beto", 2), "Ana"))
        self.assertTrue(placar(("Ana", 5), ("Beto", 5), "Ana").endswith("Ana na frente"), "com os mesmos pontos, sem o «por»")
        self.assertIn("Empatados", placar(("Ana", 0), ("Beto", 0), "Empate"))
        self.assertEqual(self.pg.evaluate("document.querySelector('.pl-cabo span').style.width"), "50%", "sem pontos, a corda no meio")
        self.assertIn("Ninguém pontuou", placar(("Ana", 0), ("Beto", 0), "Ninguém"))
        self.assertIn("?", placar((" ", 1), ("Beto", 0), ""), "sem o nome, a interrogação na bolinha")

    def test_o_tempo_e_a_energia(self):
        agora = {"cond": "sunny", "texto": "Sol", "temp": 24}
        dia = {"nome": "Hoje", "curto": "Hoje", "texto": "Sol", "cond": "sunny"}
        t = self.pagina({"id": "tempo", "titulo": "Tempo", "tempo": {"agora": agora, "un": "°C", "dias": [{**dia, "min": 15}]}})
        self.assertIn("24°C Sol 15°", t)
        self.assertNotIn("%", t, "sem chuva nem umidade")
        self.assertIn("Sensação de 27° · Umidade 60% · Vento 9 km/h", self.pagina({"id": "tempo", "titulo": "Tempo", "tempo": {"agora": {**agora, "sensacao": 27, "umidade": 60, "vento": 9}, "un": "°C", "dias": []}}))
        # sem o tempo de agora, o quadro em linhas, com o sol
        self.assertIn("Amanhã 28°", self.pagina({"id": "tempo", "titulo": "Tempo", "linhas": [{"nome": "Amanhã", "valor": "28°"}]}))
        # uma parte só, sem o total: a rosca inteira
        t = self.pagina({"id": "energia", "titulo": "Energia", "energia": {}, "linhas": [{"nome": "Geladeira", "valor": "120 W", "n": 120}]})
        self.assertIn("120W agora", t)
        self.assertIn("Geladeira 120 W 100%", t)
        # o que as linhas não contam vai para Outros
        self.assertIn("Outros 80 W 40%", self.pagina({"id": "energia", "titulo": "Energia", "energia": {"total": 200, "valor": "200"}, "linhas": [{"nome": "Geladeira", "valor": "120 W", "n": 120}]}))
        self.assertIn("Outros 100 W 50%", self.pagina({"id": "energia", "titulo": "Energia", "energia": {"total": 200, "valor": "200 W"}, "linhas": [{"nome": "Geladeira", "valor": "100 W", "n": 100}, {"nome": "Outros", "valor": "40 W", "n": 40}]}))

    def test_as_fotos_e_os_modelos_que_a_tela_nao_conhece(self):
        self.assertEqual(self.html({"id": "fotos", "titulo": "Fotos", "fotos": {}}, "svg.qp-foto"), 1, "sem foto, o desenho de exemplo")
        self.assertEqual(self.html({"id": "fotos", "titulo": "Fotos", "fotos": {"uma": "f1"}}, "img.qp-foto[src$='/api/fotos/f1']"), 1)
        self.assertIn("Sala ligada", self.pagina({"id": "novo_modelo", "titulo": "Novo", "estilo": "proprio", "vis": "desenho_novo", "linhas": [{"nome": "Sala", "valor": "ligada"}]}), "o desenho que esta tela não tem: em linhas")
        # a escala da linha: metade de 100, e não o maior do quadro
        self.pagina({"id": "bat", "linhas": [{"nome": "Celular", "valor": "50%", "n": 50, "de": 100}]})
        self.assertEqual(self.pg.evaluate("document.querySelector('#ag-bat .ag-bar i').style.width"), "50%")

    def test_cada_desenho(self):
        def vis(qual, *linhas, **k):
            return self.pagina({"id": "v", "estilo": "proprio", "vis": qual, "linhas": list(linhas), **k})
        self.assertIn("Total 22° Sala 21° 55%", vis("numeros", {"nome": "Total", "valor": "22°", "destaque": True, "tom": "hoje"}, {"nome": "Sala", "partes": [{"texto": "21°"}, {"texto": "55%"}]}))
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-n')].map(x => [x.className.trim(), !!x.style.getPropertyValue('--k')])"), [["vis-n hero hoje", True], ["vis-n", False]])
        self.assertIn("Vazio", vis("numeros", {"nome": "Vazio"}))
        self.assertIn("Copa 3 kW De ontem", vis("barras", {"nome": "Copa", "valor": "3 kW · de ontem", "n": 3, "ref": 4}, {"nome": "Quarto"}, {"nome": "Sala", "valor": "1 kW", "n": 1, "tom": "atrasado"}))
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-b-t u')].map(x => x.style.left)"), ["100%"], "a marca de ontem na escala")
        self.assertEqual(vis("barras", {"nome": "Quarto"}), "Quadro Quarto", "sem número, sem barra")
        # o estado: o alerta pelas palavras, o seguro em verde, o resto na cor do app
        vis("estado", {"nome": "Portão", "valor": "aberto"}, {"nome": "Porta", "valor": "trancada"}, {"nome": "Sala", "valor": ""}, {"nome": "Resumo", "valor": "1 aberta", "destaque": True})
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#ag-v .vis-est li')].map(x => x.className)"), ["alerta", "ok", ""])
        self.assertEqual(self.pg.evaluate("document.querySelector('#ag-v .vis-hero').className"), "vis-hero alerta")
        for valor, classe in (("Nenhuma aberta", "vis-hero so"), ("2 abertas", "vis-hero so alerta")):
            vis("estado", {"nome": "Portas", "valor": valor, "destaque": True})
            self.assertEqual(self.pg.evaluate("document.querySelector('#ag-v .vis-hero').className"), classe, valor)
        self.assertIn("8h30 Dentista Rua das Flores", vis("agenda", {"nome": "Dentista", "valor": "às 8h30 · Rua das Flores", "tom": "hoje"}, {"nome": "Aniversário"}))
        self.assertIn("IPVA vence amanhã R$ 830,00", vis("lista", {"nome": "IPVA", "valor": "R$ 830,00 · vence amanhã"}, {"nome": "Seguro", "valor": "em 3 dias"}))
        self.assertEqual(vis("capas", {"nome": "A Viagem Longa", "valor": "ontem", "tom": "hoje"}, {"nome": "O Jogo", "cartao": {"ic": "nenhum"}}), "Quadro VL A Viagem Longa ontem J O Jogo", "as iniciais, sem o artigo do começo")

    def test_os_voos(self):
        def voo(*linhas):
            return self.pagina({"id": "voo", "estilo": "proprio", "vis": "voo", "titulo": "Voo", "linhas": list(linhas)})
        self.assertIn("Nenhum voo acompanhado", voo())
        self.assertIn("Sem a integração", voo({"nome": "Sem a integração"}))
        t = voo({"nome": "v", "tom": "atrasado", "voo": {"codigo": "XX 1234", "nota": "Ana", "situacao": "Atrasado", "falta": "2 h", "origem": "AAA", "origem_nome": "Cidade A", "destino": "BBB", "destino_nome": "Cidade B",
                                                      "hora": "10:20", "chegada": "12:00", "data": "28/12", "terminal": "2", "portao": "14"}},
                {"nome": "w", "tom": "hoje", "voo": {"codigo": "XX 9", "nota": "Beto", "origem": "BBB", "destino": "AAA", "destino_nome": "Cidade A", "falta": "5 dias"}}, {"nome": "z", "voo": {"codigo": "XX 10", "data": "31/12", "falta": "8 dias"}}, {"nome": "k", "voo": {"codigo": "XX 11", "falta": "9 dias"}})
        for x in ("XX 1234 Ana Atrasado Embarque 2 h", "AAA Cidade A 10:20", "BBB Cidade B 12:00", "Portão 14", "XX 9 · Beto BBB → AAA (Cidade A) 5 dias", "XX 10 31/12 8 dias", "XX 11 9 dias"):
            self.assertIn(x, t)
        self.assertIn("Programado Embarque hoje — BBB", voo({"nome": "v", "tom": "hoje", "voo": {"codigo": "XX 1", "falta": "hoje", "destino": "BBB"}}))
        self.assertIn("AAA —", voo({"nome": "v", "voo": {"codigo": "XX 1", "falta": "hoje", "origem": "AAA"}}))
        self.assertIn("Voo em 31/12 · atualiza na véspera", voo({"nome": "v", "voo": {"codigo": "XX 1", "falta": "4 dias", "data": "31/12"}}))
        self.assertIn("Aguardando dados do voo", voo({"nome": "v", "voo": {"codigo": "XX 1", "falta": "–"}}))


class DaCasa(Desenhos):
    arrastar = T.Tela.arrastar

    def casa(self, g, extra=""):
        return self.desenho(APPS + "S.tela = 'agora'; S.agEm = Date.now(); e.quadro.listas = []; S.ag = { apps: [], em_dia: [], paginas: [{ id: 'p', titulo: 'P', linhas: [{ nome: 'x', valor: '1' }] }] }; S.casaG = [x]; " + extra, "#cg-" + g["id"], {"titulo": "Gráfico", **g})

    def test_os_graficos_da_casa_com_pouco(self):
        feitas = lambda n: [{"id": "feitas_30_dias", "valor": n}]  # noqa: E731
        self.assertEqual(self.casa({"id": "carga_por_pessoa", "pessoas": [{"nome": "Ana", "numeros": feitas(0), "atrasadas": 2}, {"nome": "Beto", "numeros": [], "texto": "nada feito"}]}), "Gráfico Ana Beto nada feito")
        self.assertEqual(self.pg.evaluate("[document.querySelectorAll('.cg-pessoas li.ruim').length, document.querySelectorAll('.cg-pessoas .cg-bar').length]"), [1, 0], "ninguém fez nada: sem barra")
        self.assertIn("Uma coisa piorou. Contas GerencIA 2 → 5", self.casa({"id": "o_que_piorou", "frase": "Uma coisa piorou.", "linhas": [{"titulo": "Contas", "nome": "GerencIA", "antes": 2, "agora": 5}]}))
        self.assertEqual(self.casa({"id": "o_que_piorou", "linhas": []}), "Gráfico")
        self.assertIn("R$ 0 de R$ 0 · EconomIA: R$ 90", self.casa({"id": "orcamento_realizado", "linhas": [{"titulo": "Mercado", "realizado": 0, "orcamento": 0, "texto_realizado": "R$ 0", "texto_orcamento": "R$ 0", "outros": [{"nome": "EconomIA", "valor": "R$ 90"}]}]}))
        self.assertEqual(self.casa({"id": "acaba_14_dias", "linhas": []}), "Gráfico")
        self.assertIn("50 de 100 GerencIA tudo bem MemorIA 1 de 4 pede atenção ResolvIA 2 de 4 pedem atenção", self.casa({"id": "saude_da_casa", "nota": 50, "linhas": [], "apps": [{"nome": "GerencIA", "total": 0, "ruins": 0}, {"nome": "MemorIA", "total": 4, "ruins": 1}, {"nome": "ResolvIA", "total": 4, "ruins": 2}]}))
        self.assertEqual(self.casa({"id": "um_novo", "frase": "O desenho que esta tela ainda não tem."}), "Gráfico O desenho que esta tela ainda não tem.")
        self.assertIn("Atualize o InventarIA", self.casa({"id": "um_novo", "vazio": ["Atualize o InventarIA para ver os números dele."]}))

    def test_o_uso_da_ia(self):
        custo = APPS + "S.tela = 'agora'; S.ag = { apps: [], em_dia: [], paginas: [] }; S.casaG = []; e.custo_ia = { mes: 1, hoje: 0, semana: 0, tipos: x };"
        t = self.desenho(custo, "#cg-uso-ia", [{"tipo": "conversa", "ia": "claude", "usd": 1, "entrada": 900, "chamadas": 1}, {"tipo": "conversa", "ia": "gemini"}])
        self.assertIn("Tokens do mês 900 1 pedido", t)
        self.assertIn("Claude API · US$ 1,00 (100%)", t)
        t = self.desenho(custo, "#cg-uso-ia", [{"tipo": "conversa", "ia": "gemini", "saida": 2500000, "chamadas": 7}])
        self.assertIn("2,5 mi 7 pedidos", t)
        self.assertIsNone(self.desenho(custo.replace("tipos: x", ""), "#cg-uso-ia"), "sem os tipos, sem o cartão")

    def test_a_ordem_dos_cartoes(self):
        # abrindo, e com um cartão só (sem a alça de arrastar)
        self.assertIn("Abrindo…", self.desenho("S.tela = 'agora'; S.ag = null; S.janela = 'gr-ordem'; e.graficos = undefined; e.apps = [];", "#janela"))
        self.assertIn("Abrindo…", self.desenho("S.tela = 'relatorio'; S.rel.dados = null; S.janela = 'rel-ordem'; e.relatorio = undefined;", "#janela"))
        self.desenho(APPS + "S.tela = 'agora'; S.casaG = []; e.quadro.listas = []; S.ag = { apps: [], em_dia: [], sem_resposta: 'O GerencIA não respondeu.', paginas: [] }; S.janela = 'gr-ordem';", "#janela")
        self.assertEqual(self.pg.evaluate("[document.querySelectorAll('#janela .gr-linha').length, document.querySelectorAll('#janela .grip').length]"), [1, 0])
        self.desenho("S.tela = ''; S.janela = null;")

    def test_arrastar_guarda_tambem_quem_nao_esta_na_janela(self):
        """O cartão sem dado agora (a:primeiro da ordem guardada) continua no lugar dele."""
        mandou = self.mandados("**/api/config", {})
        self.desenho("""S.tela = 'agora'; e.apps = [{ app: 'gerencia', nome: 'GerencIA' }]; e.graficos = { ordem: ['casa:saude_da_casa', 'cotas', 'q:apagado', 'q:b', 'q:a'], ocultos: [] };
            e.quadro.listas = [{ id: 'a', nome: 'Um', ligada: true, sensores: [] }, { id: 'b', nome: 'Dois', ligada: true, sensores: [] }]; S.casaG = []; S.agEm = Date.now();
            S.ag = { apps: [], em_dia: [], paginas: [] }; S.janela = 'gr-ordem';""", "#janela")
        self.assertEqual(self.pg.evaluate("[...document.querySelectorAll('#janela .gr-linha')].map(l => l.dataset.cartao)"), ["q:b", "q:a"])
        self.arrastar('#janela .gr-linha[data-cartao="q:a"] .grip', '#janela .gr-linha[data-cartao="q:b"]')
        self.quando(lambda: mandou)
        self.assertEqual(mandou, [{"graficos_ordem": ["casa:saude_da_casa", "cotas", "q:a", "q:b"]}])


class RelatorioEAno(Telas):
    REL = """S.tela = 'relatorio'; e.apps = []; S.casaG = x.casa || []; S.rel.dados = { opcoes: [], ronda: '', periodo: { texto: 'os últimos 30 dias', de: '2026-11-28', ate: '2026-12-27' }, historico_total: 1,
        resumo: { feitas: 1, atrasadas: 0, com_prazo: 0, em_dia: 0, comodos: 0, perguntas: 1 }, atrasadas: [], por_ronda: [], por_comodo: [], por_pessoa: [], historico: [], ...x }; S.rel.lendo = false;
        """

    def test_o_relatorio(self):
        self.abrir()
        resumo = {"feitas": 3, "com_prazo": 4, "em_dia": 2, "comodos": 1, "perguntas": 9}
        for atrasadas, frase in ((0, "0 tudo em dia"), (1, "1 precisa de atenção"), (2, "2 precisam de atenção")):
            self.assertIn(f"Atrasadas {frase}", self.desenho(self.REL, "#rel-resumo", {"resumo": {**resumo, "atrasadas": atrasadas}}))
        t = self.desenho(self.REL, "#app", {"resumo": {**resumo, "feitas": 1, "atrasadas": 0, "com_prazo": 0, "perguntas": 1}})
        for x in ("1 ronda feita", "1 etapa", "nenhum prazo vencido", "nenhuma com prazo"):
            self.assertIn(x, t)
        t = self.desenho(self.REL, "#rel-atras", {"atrasadas": [{"nome": "Ronda da casa", "onde": "Sala", "prazo": 1, "dias": 3}, {"nome": "Compras", "prazo": 7, "dias": None}]})
        self.assertEqual(t, "Rondas atrasadas Ronda da casa — Sala Prazo: 1 dia há 3 dias Compras Prazo: 7 dias nunca feita")

    def test_o_historico_no_singular(self):
        """A ronda de uma etapa dizia «1 etapas»."""
        self.pagina_com_historico()
        linhas = [{"nome": "Ronda da casa", "onde": "Sala", "pessoa": "Ana", "perguntas": n, "quando": "27/12 às 10:00"} for n in (1, 2, 0)]
        t = self.desenho(self.REL, "#rel-hist", {"historico": linhas, "historico_total": 3})
        self.assertIn("Ana · 1 etapa 27/12", t)
        self.assertIn("Ana · 2 etapas 27/12", t)
        self.assertIn("Ana 27/12", t)

    def pagina_com_historico(self):
        self.abrir()
        self.desenho(self.REL, "#app", {})
        if self.pg.get_attribute("#rel-filtros", "aria-expanded") == "false":
            self.pg.click("#rel-filtros")
        self.pg.click('[data-a="rel-hist"]')

    def test_os_graficos_da_casa_que_nao_vieram(self):
        """No Relatório, o porquê fica depois dos cartões, com o Tentar de novo."""
        self.publicar_app()
        self.abrir(antes=lambda pg: self.falhar("**/api/casa/graficos**", "A casa não respondeu.", pg=pg))
        self.pg.click('.cab-bts [data-a="mais"]')
        self.pg.click('.mais-menu [data-a="tela-relatorio"]')
        self.ve("#app", "Não consegui ler os gráficos da casa. A casa não respondeu.", "Tentar de novo")

    def test_o_ano_da_casa(self):
        self.publicar_app()
        self.abrir(antes=lambda pg: self.responder("**/api/ano?**", {"ano": 2026, "antes": True, "apps": [], "vazios": [], "faltam": []}, pg))
        cartao = {"app": "gerencia", "nome": "GerencIA", "n": 1200, "unidade": "lançamentos", "meses": [0] * 12, "mais": [], "dinheiro": [], "pessoas": []}
        antes = "S.tela = 'ano'; S.ano.lendo = false; S.ano.dados = { ano: 2026, apps: [], vazios: [], faltam: [], ...x };"
        self.assertEqual(self.desenho(antes, '[data-app="gerencia"]', {"apps": [cartao]}), "GerencIA 1.200 lançamentos", "sem mais nada: só o número")
        t = self.desenho(antes, '[data-app="gerencia"]', {"apps": [{**cartao, "campeao": ["março", 300], "meses": [1, 5] + [0] * 10, "pessoas": [["Ana", 700], ["Beto", 500]], "desde": "2026-03-10", "dinheiro": ["R$ 100 de sobra"]}]})
        for x in ("O mês campeão foi março, com 300.", "Ana 700 · Beto 500", "Contado desde 10/03", "R$ 100 de sobra"):
            self.assertIn(x, t)
        self.assertIsNone(self.desenho(antes, "#ano-falta", {"apps": [cartao]}))
        self.assertEqual(self.desenho(antes, "#ano-falta", {"faltam": ["Atualize o MemorIA."]}), "Atualize o MemorIA.")
        self.assertEqual(self.desenho(antes, "#ano-falta", {"vazios": ["OdisseIA", "MemorIA"]}), "Nada registrado em 2026: OdisseIA, MemorIA.")
        # voltar à tela em menos de 10 minutos não lê de novo
        pedidos = []
        self.pg.on("request", lambda r: pedidos.append(r.url) if "/api/ano?" in r.url else None)
        self.pg.reload()
        self.pg.click('.cab-bts [data-a="mais"]')
        self.pg.click('[data-a="tela-ano"]')
        self.pg.wait_for_function("window.CORRERIA_TESTE.S.ano.dados && !window.CORRERIA_TESTE.S.ano.lendo")
        self.pg.click('.cab-tela [data-a="voltar"]')
        self.pg.click('.mais-menu [data-a="tela-ano"]')
        self.pg.wait_for_selector(".rel-cab")
        self.assertEqual(len(pedidos), 1)


if __name__ == "__main__":
    unittest.main()
