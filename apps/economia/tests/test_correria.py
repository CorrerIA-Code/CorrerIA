"""CorrerIA (o WhatsApp, o Claude e o Gemini) usando o EconomIA pelas ferramentas: o arquivo share/economia/correria.json, a rota
/api/integracao/ferramentas (chave, desligado, 404, 400), cada ferramenta (lista, preço, ofertas, cupons, pôr e tirar da lista, compra e, 1.46.1,
a Reposição) com as regras da tela (histórico, nomes parecidos), o diário que junta a gravação da página com revisão velha, o aviso "pela
CorrerIA" e as lojas desligadas em Online (o marketplace fora da busca e os mercados da região), que não entram nas ofertas."""
import json
import os
import stat
import time
import unittest.mock

from support import Scenario, category, spoils, read_screen
from test_api_flows import Server

TODAY = "2026-11-02"

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [
    category("mercados", [("sol", "Mercado Sol", 1.0), ("lua", "Mercado Lua", 1.5)],
              offers=[{"id": "g1", "rede": "sol", "produto": "Picanha kg", "preco_normal": 89.9, "preco_oferta": 59.9},
                       {"id": "g2", "rede": "sol", "produto": "Café Pilão 500 g", "preco_normal": 22.9, "preco_oferta": 19.9},
                       {"id": "a1", "rede": "lua", "produto": "Cerveja lata", "preco_normal": 4.0, "preco_oferta": 2.0, "tipo": "clube",
                        "valido_ate": "2026-11-10"},
                       {"id": "a2", "rede": "lua", "produto": "Oferta escondida", "preco_normal": 10.0, "preco_oferta": 1.0}],
              coupons=[{"rede": "sol", "codigo": "VALE10", "beneficio": "R$ 10 de desconto", "condicao": "acima de R$ 150",
                       "valido_ate": "2026-11-30", "status": "confirmado"},
                      {"rede": "sol", "codigo": "VELHO", "beneficio": "Cupom vencido", "valido_ate": "2026-10-01", "status": "confirmado"}]),
    category("online", [("ml", "Mercado Livre", None), ("amazon", "Amazon", None), ("mar", "Mercado Mar", None, {"regional": True})],
              offers=[{"id": "m1", "rede": "ml", "produto": "Detergente Finish 1 kg", "preco_normal": 98.99, "preco_oferta": 48.86, "frete": 15.9},
                       {"id": "z1", "rede": "amazon", "produto": "Café Melitta 500 g", "preco_normal": 25.0, "preco_oferta": 20.0, "frete": 0},
                       {"id": "b1", "rede": "mar", "produto": "Arroz 5 kg", "preco_normal": 30.0, "preco_oferta": 24.9}])],
    "lista": [{"produto": "Café Pilão 500 g", "precos": {"sol": 19.9, "lua": 21.5}}, {"produto": "Leite integral", "precos": {}}]}


def list_cfg():
    return [{"produto": "Café Pilão 500 g", "compras": ["2026-10-05", "2026-10-19"]}, {"produto": "Leite integral", "compras": []},
            {"produto": "Leite desnatado", "compras": []}]


class Tools(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY
        self.prepares()

    def prepares(self, **kw):
        cfg = dict(categorias=["mercados", "online"], raio_km=2, lista=list_cfg(), ocultas=["a2"], correria=True,
                   historico=[{"produto": "Sabonete Dove", "compras": ["2026-09-01", "2026-10-01"], "saiu": "2026-10-02", "ean": "7891150037356"}],
                   cupons_meus=[{"id": "m1", "rede": "sol", "beneficio": "20% em Colgate", "valido_ate": "2026-12-01"}],
                   online={"marketplaces": ["mercadolivre"], "mercados_entrega": False})
        cfg.update(kw)
        self.config(**cfg)
        self.offers(OFFERS)

    def uses(self, _name, **a):
        return self.S.use_tool(_name, a, "Claude")

    def test_ler_arquivo_a_foto_da_conversa_lida_como_lista(self):
        """A foto que a pessoa mandou no CorrerIA, lida pela IA daqui (o Ler com IA da lista); nada entra na lista."""
        import base64
        S = self.S
        f = next(x for x in S.CORRERIA_TOOLS if x["nome"] == "ler_arquivo")
        self.assertEqual((f["grava"], f["apaga"], f["anexo"]), (False, False, ["image/jpeg", "image/png", "image/webp"]))
        photo = {"tipo": "image/jpeg", "nome": "lista.jpg", "b64": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8" + b"x" * 50).decode()}
        before = json.dumps(S.load_config().get("lista"), sort_keys=True)
        self.ha.ai_answers("foto ou mensagem", {"itens": [{"produto": "leite integral", "quantidade": "2"}, {"produto": "Sabão em pó", "obs": "o grande"}]})
        txt = S.use_tool("ler_arquivo", {"dica": "a lista da geladeira"}, "CorrerIA", attachment=photo)
        self.assertEqual(txt, "Na foto (lida pela IA do EconomIA) há 2 itens:\n- Leite integral (2) [já está na lista]\n- Sabão em pó (o grande)\n"
                              "Nada foi posto na lista. Mostre à pessoa e use economia_por_na_lista com os que ela quiser.")
        self.assertEqual(json.dumps(S.load_config().get("lista"), sort_keys=True), before, "a lista não muda")
        self.assertFalse([k for k in S.READINGS if k.startswith("correria-")], "a leitura não fica guardada")
        with unittest.mock.patch.object(S, "call_ai_task", return_value={"itens": []}):
            self.assertIn("não achou nenhum item de compra", S.use_tool("ler_arquivo", {}, "CorrerIA", attachment=photo))
        with unittest.mock.patch.object(S, "call_ai_task", side_effect=S.SearchError("A IA está desligada.")):
            with self.assertRaises(S.ToolError) as cm:
                S.use_tool("ler_arquivo", {}, "CorrerIA", attachment=photo)
        self.assertIn("não conseguiu ler a foto: A IA está desligada. Diga isso à pessoa, sem inventar", str(cm.exception))
        for attachment, part in ((None, "Falta a foto"), (dict(photo, tipo="application/pdf"), "PDF, não"), (dict(photo, b64="data:image/jpeg;base64,"), "Falta a foto"),
                             (dict(photo, b64=base64.b64encode(b"x" * (6 * 1024 * 1024 + 1)).decode()), "grande demais")):
            with self.assertRaises(S.ToolError) as cm:
                S.use_tool("ler_arquivo", {}, "CorrerIA", attachment=attachment)
            self.assertIn(part, str(cm.exception))

    def test_1_90_ler_arquivo_com_varias_fotos(self):
        """Todas as fotos da mensagem vão juntas para a IA, a lista e a nota; o PDF fica de fora."""
        import base64
        S = self.S
        photo = {"tipo": "image/jpeg", "nome": "a.jpg", "b64": base64.b64encode(b"\xff\xd8" + b"x" * 50).decode()}
        pdf = {"tipo": "application/pdf", "nome": "b.pdf", "b64": base64.b64encode(b"%PDF").decode()}
        attachments = [photo, pdf, dict(photo, tipo="image/png"), dict(photo, b64="")]
        with unittest.mock.patch.object(S, "call_ai_task", return_value={"itens": [{"produto": "Arroz"}]}) as ia:
            txt = S.use_tool("ler_arquivo", {}, "CorrerIA", attachment=photo, attachments=attachments)
        self.assertEqual(len(ia.call_args.kwargs["files"]), 2, "as duas fotos, sem o PDF (1.119.0: pelo caminho único)")
        self.assertTrue(txt.startswith("Nas 2 fotos (lidas pela IA do EconomIA) há 1 item:"), txt)
        with unittest.mock.patch.object(S, "call_ai_task", return_value={"itens": [{"produto": "Arroz", "preco": 10}]}) as ia:
            S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo, attachments=[photo] * 8)
        self.assertEqual(len(ia.call_args.kwargs["files"]), 8, "todas")
        self.assertEqual(ia.call_args.kwargs["prefix"], "nota")
        self.assertIn("As 8 imagens em anexo são partes de uma nota", ia.call_args[0][1])
        folder = os.path.join(S.MEDIA, "economia")
        self.assertFalse(os.path.isdir(folder) and [f for f in os.listdir(folder) if f.startswith("nota-")], "as fotos saem da pasta de mídia")
        for attachments, part in (([pdf, pdf], "PDF, não"), ([photo, dict(photo, b64=base64.b64encode(b"x" * (6 * 1024 * 1024 + 1)).decode())], "Uma das fotos")):
            with self.assertRaises(S.ToolError) as cm:
                S.use_tool("ler_arquivo", {}, "CorrerIA", attachment=photo, attachments=attachments)
            self.assertIn(part, str(cm.exception))

    def test_ler_arquivo_a_nota_de_compra(self):
        """A foto de uma nota de compra: a loja, o dia, o total e o preço de cada item, com os que estão na lista."""
        import base64
        S = self.S
        photo = {"tipo": "image/png", "nome": "nota.png", "b64": base64.b64encode(b"\x89PNG" + b"x" * 50).decode()}
        self.ha.ai_answers("nota ou o cupom fiscal", {"loja": "Mercado Bom", "data": TODAY, "total": 61.4, "cpf": "000", "itens": [
            {"produto": "Café Pilão 500 g", "quantidade": 2, "preco": 43}, {"produto": "Biscoito", "quantidade": 1, "preco": 18.4},
            {"produto": "", "preco": 3}, {"produto": "Sacola", "preco": 0}, "lixo"]})
        txt = S.use_tool("ler_arquivo", {"nota": True, "dica": "a nota do mercado"}, "CorrerIA", attachment=photo)
        rows = txt.split("\n")
        self.assertEqual(rows[:3], [f"Nota de compra (lida pela IA do EconomIA; loja: Mercado Bom; data: {TODAY}; total: R$ 61,40), 2 itens:",
                                      "- Café Pilão 500 g (2): R$ 43,00 [na lista: «Café Pilão 500 g»]", "- Biscoito: R$ 18,40"])
        self.assertIn("economia_comprei", rows[3])
        self.assertNotIn("000", txt)
        request = self.ha.all_that_arrived()
        self.assertIn("A pessoa disse: a nota do mercado", request)
        self.assertFalse([f for f in os.listdir(os.path.join(S.MEDIA, "economia")) if f.startswith("nota-")], "a foto sai da pasta de mídia")
        with unittest.mock.patch.object(S, "call_ai_task", return_value={"data": "2999-01-01", "itens": [{"produto": "Arroz", "preco": 10}, {"produto": "Feijão", "preco": 5}]}):
            self.assertIn("(lida pela IA do EconomIA; total: R$ 15,00), 2 itens", S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo))
        with unittest.mock.patch.object(S, "call_ai_task", return_value={"itens": [{"produto": "Arroz", "preco": 10}]}):
            self.assertIn("1 item:", S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo))
        with unittest.mock.patch.object(S, "call_ai_task", return_value=None):
            self.assertIn("não achou uma nota de compra", S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo))
        with unittest.mock.patch.object(S, "call_ai_task", side_effect=S.SearchError("A IA está desligada.")):
            with self.assertRaisesRegex(S.ToolError, "não conseguiu ler a foto: A IA está desligada"):
                S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo)
        with unittest.mock.patch.object(S.os, "makedirs", side_effect=OSError("cheio")):
            with self.assertRaisesRegex(S.ToolError, "Não consegui preparar o arquivo para a IA"):
                S.use_tool("ler_arquivo", {"nota": True}, "CorrerIA", attachment=photo)

    def test_o_catalogo(self):
        S = self.S
        names = [f["nome"] for f in S.CORRERIA_TOOLS]
        self.assertEqual(names, ["lista", "indicadores", "cotas", "agora", "preco", "escolher_marca", "avaliar_produto", "historico_precos", "preco_bom", "cep", "combustivel", "carrinho", "ofertas", "promocoes", "roteiro", "cupons", "por_na_lista", "por_acabando", "tirar_da_lista", "comprei", "reposicao", "repor", "repor_dias", "reposto", "ler_arquivo",
                                 "mudar_item", "nova_lista", "guardar_cupom", "lojas", "mudar_loja", "buscar_agora", "como_usar",
                                 "opcoes", "mudar_opcoes", "esconder_oferta", "nunca_mostrar", "clube", "desconto_loja", "escolher_loja", "apagar_cupom",
                                 "tirar_da_reposicao", "editar_lista", "fazer_backup", "reclame_aqui", "site_da_loja"])
        self.assertEqual(set(names), set(S.TOOL_IMPL))
        for f in S.CORRERIA_TOOLS:
            self.assertRegex(f["nome"], r"^[a-z0-9_]{1,40}$")
            self.assertEqual(f["entrada"]["type"], "object")
            self.assertEqual(set(f) - {"anexo"}, {"nome", "titulo", "descricao", "entrada", "grava", "apaga"})  # A que recebe a foto leva `anexo`
        self.assertEqual([f["nome"] for f in S.CORRERIA_TOOLS if f["grava"]], ["por_na_lista", "por_acabando", "tirar_da_lista", "comprei", "repor", "repor_dias", "reposto", "mudar_item", "nova_lista", "guardar_cupom", "mudar_loja", "buscar_agora",
                                                                                 "mudar_opcoes", "esconder_oferta", "nunca_mostrar", "clube", "desconto_loja", "escolher_loja", "apagar_cupom",
                                                                                 "tirar_da_reposicao", "editar_lista", "fazer_backup"])
        self.assertIn("economia_lista", S.CORRERIA_INSTRUCTIONS)
        self.assertIn("economia_reposicao", S.CORRERIA_INSTRUCTIONS)

    def test_1_133_0_sem_a_lista_dita_a_ia_usa_a_padrao(self):
        all_lists = [{"id": "l1", "nome": "Semanal"}, {"id": "l2", "nome": "Mensal", "padrao": True}]
        with_ = self.S.correria_instructions({"opcoes": {"listas": True}, "listas": all_lists})
        self.assertIn("use a lista padrão, «Mensal»", with_)
        self.assertIn("não pergunte em qual lista", with_)
        self.assertIn("«Semanal»", self.S.correria_instructions({"opcoes": {"listas": True}, "listas": all_lists[:1]}), "sem marcada, a primeira")
        self.assertNotIn("lista padrão", self.S.correria_instructions({"opcoes": {"listas": False}, "listas": all_lists}), "listas prontas desligadas")
        self.assertNotIn("lista padrão", self.S.correria_instructions({"opcoes": {"listas": True}, "listas": []}), "nenhuma lista")
        desc = next(f for f in self.S.CORRERIA_TOOLS if f["nome"] == "por_na_lista")["descricao"]
        self.assertIn("entra na lista padrão: não pergunte qual", desc)

    def test_lista(self):
        t = self.uses("lista")
        self.assertTrue(t.startswith("Lista de compras (3 itens). Preços da última busca, de 01/11/2026."), t)
        self.assertIn("- Café Pilão 500 g: mais barato no Mercado Sol, R$ 19,90 (Mercado Lua R$ 21,50); comprado 2 vezes, a última em 19/10/2026, "
                      "a cada 14 dias; deve acabar hoje", t)
        self.assertIn("- Leite integral: sem preço na última busca", t)
        self.config(lista=[], categorias=["mercados"], correria=True)
        self.assertEqual(self.uses("lista"), "A lista de compras está vazia.")

    def test_the_itinerary_of_many_stores(self):
        """Parava na 15ª loja sem dizer; a Conversa, na 10ª."""
        ids = [f"s{i:02d}" for i in range(18)]
        self.offers({"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [category("mercados", [(i, f"Mercado {i[1:]}", 1.0) for i in ids])],
                     "lista": [{"produto": "Café Pilão 500 g", "precos": {i: 10 + n for n, i in enumerate(ids)}}]})
        t = self.uses("roteiro")
        self.assertEqual(sum(t.count(f"\n- Mercado {i[1:]}: 1 item") for i in ids), 18)
        ctx = self.S.chat_context("lista")
        self.assertIn("- Mercado 09: 1 item, R$ 19,00", ctx)
        self.assertNotIn("- Mercado 10: 1 item", ctx)
        self.assertIn("E mais 8 lojas, com o total no Roteiro.", ctx)

    def test_roteiro(self):
        """As lojas acompanhadas e o total da lista em cada loja física (a conta da melhor loja e do Roteiro)."""
        t = self.uses("roteiro")
        self.assertIn("Lojas acompanhadas: ", t)
        self.assertIn("Mercado Sol (1,0 km)", t)
        self.assertIn("Total da lista em cada loja física (de 3 itens;", t)
        self.assertIn("- Mercado Sol: 1 item, R$ 19,90 (2 sem preço nela)", t)
        self.assertIn("- Mercado Lua: 1 item, R$ 21,50", t)
        self.assertLess(t.index("Mercado Sol:"), t.index("Mercado Lua:"), "a de menor total primeiro")
        self.assertNotIn("Mercado Livre:", t, "só as lojas físicas no total")
        self.config(lista=["Sabão em pó"], categorias=["mercados"], correria=True)
        self.assertTrue(self.uses("roteiro").endswith("\nNenhum item da lista tem preço nas lojas físicas. Para buscar os preços, use economia_buscar_agora."))
        self.config(lista=[], categorias=["mercados"], correria=True)
        self.assertTrue(self.uses("roteiro").endswith("\nA lista de compras está vazia."))
        self.offers({"categorias": [], "lista": []})
        self.assertEqual(self.uses("roteiro"), "Nenhuma loja acompanhada. Veja as lojas em economia_lojas.")

    def test_1_153_0_o_roteiro_sem_o_que_ja_foi_comprado(self):
        """O que já foi comprado hoje não entra no total, como no Roteiro da tela: antes, a resposta somava a lista toda depois de
        metade dela estar em casa. Numa lista pronta, vale o que está marcado nela. O sensor da melhor loja segue com a lista toda."""
        S = self.S
        of = dict(OFFERS, lista=[OFFERS["lista"][0], {"produto": "Leite integral", "precos": {"sol": 5.0}}])

        def home(coffee, **kw):
            lc = list_cfg()
            lc[0].update(coffee)
            self.prepares(**dict({"lista": lc}, **kw))
            self.offers(of)
            return self.uses("roteiro")
        today = {"compras": ["2026-10-19", TODAY]}
        t = home({})
        self.assertIn("Total da lista em cada loja física (de 3 itens; com a quantidade;", t)
        self.assertIn("- Mercado Sol: 2 itens, R$ 24,90 (1 sem preço nela)", t)
        t = home(today)
        self.assertIn("Total do que falta comprar em cada loja física (de 2 itens; 1 já comprado fora da conta; com a quantidade;", t)
        self.assertIn("- Mercado Sol: 1 item, R$ 5,00 (1 sem preço nela)", t)
        self.assertNotIn("Mercado Lua: ", t, "só o café tinha preço lá")
        self.assertIn("Total do que falta comprar em cada loja física (os itens com preço nela, de 2;", S.chat_context("roteiro"), "a Conversa diz o mesmo")
        a = S.list_states()["sensor.economia_melhor_loja"]["attributes"]
        self.assertEqual((a["itens"], a["total"]), (2, 24.9), "o sensor, a lista toda")
        # a compra anotada pelo CorrerIA sai da conta na resposta seguinte, até não faltar nada
        self.uses("comprei", produto="Leite integral", outros=["Leite desnatado"])
        t = self.uses("roteiro")
        self.assertTrue(t.endswith("\nTudo comprado."), t)
        self.assertNotIn("Total", t)
        # as listas prontas: conta enquanto falta em alguma das dele, mesmo comprado hoje (o Começar de novo pede tudo outra vez)
        coffee = S.norm("Café Pilão 500 g")
        for marked, items in ((("sem", "men"), 2), (("sem",), 3), ((), 3)):
            all_lists = [{"id": x, "nome": f"Compra {x}", "comprados": [coffee] if x in marked else []} for x in ("sem", "men")]
            t = home(dict(today, listas=["sem", "men"]), opcoes={"listas": True}, listas=all_lists)
            self.assertIn(f"em cada loja física (de {items} itens;", t, marked)
        t = home(dict(today, listas=["apagada"]), opcoes={"listas": True}, listas=all_lists)
        self.assertIn("(de 2 itens; 1 já comprado", t, "a lista dele não existe mais: vale a compra de hoje")
        t = home(dict(today, listas=["sem"]), opcoes={"listas": False}, listas=all_lists)
        self.assertIn("(de 2 itens; 1 já comprado", t, "com as listas desligadas, também")
        self.assertIn("(o que já foi comprado hoje não conta)", next(x for x in S.CORRERIA_TOOLS if x["nome"] == "roteiro")["descricao"])

    def test_1_70_desconto_e_combustivel(self):
        """O desconto vale no total da lista e no mais barato. O carro do Roteiro (o combustível da ida e volta) saiu no 1.109.0."""
        S = self.S
        self.assertEqual(self.uses("desconto_loja", loja="sol", pct=10, como="Cartão da loja"), "Desconto fixo de 10% em Mercado Sol (Cartão da loja): vale no mais barato e no roteiro.")
        self.assertEqual(S.load_config()["descontos"], {"sol": {"pct": 10.0, "como": "Cartão da loja"}})
        t = self.uses("roteiro")
        self.assertIn("com o desconto fixo de Mercado Sol 10%", t)
        self.assertIn("- Mercado Sol: 1 item, R$ 17,91", t)
        items, _ = S.list_data()
        mb = [i["mais_barato"] for i in items if i["mais_barato"] and i["mais_barato"]["loja"] == "Mercado Sol"][0]
        self.assertEqual((mb["preco"], mb["desconto"]), (17.91, 10.0))
        stale = {}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual(stale["descontos"], {"sol": {"pct": 10.0, "como": "Cartão da loja"}}, "a página com a revisão velha refaz")
        self.assertEqual(json.loads(self.uses("opcoes"))["descontos"], {"Mercado Sol": {"pct": 10.0, "como": "Cartão da loja"}})
        self.assertEqual(self.uses("desconto_loja", loja="sol", tirar=True), "Sem desconto fixo: Mercado Sol.")
        self.assertEqual(self.uses("desconto_loja", loja="sol", tirar=True), "Mercado Sol não tinha desconto fixo.")
        for args, error in ((dict(loja="sol"), "pct: o desconto"), (dict(loja="sol", pct=80), "de 0,5 a 50"), (dict(loja="!!!", pct=5), "Loja não encontrada")):
            with self.assertRaisesRegex(S.ToolError, error):
                self.uses("desconto_loja", **args)
        # A que a busca não trouxe, pelo nome
        self.assertEqual(self.uses("desconto_loja", loja="Loja Exemplo Online", pct=4), "Desconto fixo de 4% em Loja Exemplo Online: vale no mais barato e no roteiro.")
        self.uses("desconto_loja", loja="Loja Exemplo Online", tirar=True)
        # O carro guardado não entra mais na conta
        self.prepares(roteiro={"carro": {"ligado": True, "km_l": 10, "combustivel": "etanol", "litro": 6}})
        t = self.uses("roteiro")
        self.assertIn("- Mercado Sol: 1 item, R$ 19,90", t)
        self.assertNotIn("combustível", t)

    def test_historico_precos(self):
        """O menor preço de cada item da lista, um por dia (gravado junto com as ofertas), e o de hoje contra a média."""
        S = self.S
        k = S.norm("Café Pilão 500 g")
        self.assertEqual(S.read_json(S.DAY_PRICES, {})[k]["dias"], {TODAY: [19.9, "Mercado Sol", 20.7]}, "gravar as ofertas anota o preço do dia (1.112.0: e a média das lojas)")
        self.assertIn("Nenhum item da lista tem 2 dias de preço guardado.", self.uses("historico_precos"))
        self.assertIn('Não há preço guardado de "abacaxi"', self.uses("historico_precos", produto="abacaxi"))
        self.assertFalse(S.note_prices(), "o mesmo preço no mesmo dia não regrava")
        self.assertTrue(S.note_prices(today="2026-10-20"))
        h = S.read_json(S.DAY_PRICES, {})
        h[k]["dias"].update({"2026-10-10": [25.9, "Mercado Lua"], "2026-10-20": [23.9, "Mercado Sol"], "ruim": [1], "2026-10-16": "x"})
        S.write_json(S.DAY_PRICES, h)
        t = self.uses("historico_precos", produto="café pilão")
        self.assertEqual(t.splitlines()[0], "Café Pilão 500 g: R$ 19,90 (Mercado Sol) em 02/11/2026, 14% abaixo da média.")
        self.assertIn("3 dias com preço guardado, desde 10/10/2026: o menor foi R$ 19,90 em 02/11/2026 (Mercado Sol), o maior R$ 25,90 em 10/10/2026 (Mercado Lua), a média R$ 23,23.".replace(" (Mercado Lua), a", ", a"), t)
        self.assertIn("São poucos dias para dizer se é promoção de verdade.", t)
        self.assertIn("Os últimos: 10/10 R$ 25,90; 20/10 R$ 23,90; 02/11 R$ 19,90.", t)
        t = self.uses("historico_precos")
        self.assertEqual(t.splitlines()[0], "1 item da lista com histórico de preços; 1 abaixo da média hoje:")
        self.assertIn("- Café Pilão 500 g: R$ 19,90 (Mercado Sol), 14% abaixo da média de 3 dias (R$ 23,23); o menor foi R$ 19,90.", t)
        # o produto certo: a palavra inteira, e nunca um escolhido à toa entre dois
        week = {"2026-10-01": [9.0], "2026-10-08": [8.0]}
        S.write_json(S.DAY_PRICES, dict(h, **{S.norm(n): {"nome": n, "dias": week} for n in ("Salame italiano", "Café Serra", "Queijo prato", "Queijo minas")}))
        self.assertIn('Não há preço guardado de "sal"', self.uses("historico_precos", produto="sal"), "o sal não é o salame")
        self.assertTrue(self.uses("historico_precos", produto="café").startswith("Café Pilão 500 g:"), "o que está na lista")
        with self.assertRaisesRegex(S.ToolError, '"queijo" bate com mais de um item com preço guardado: Queijo minas; Queijo prato.'):
            S.use_tool("historico_precos", {"produto": "queijo"}, "Claude")
        self.assertTrue(self.uses("historico_precos", produto="queijos pratos").startswith("Queijo prato:"))
        S.write_json(S.DAY_PRICES, h)
        self.assertEqual(S._contra_media(10, 10), "na média")
        self.assertEqual(S._contra_media(11, 10), "10% acima da média")
        self.assertIn("precos_dia.json", S.BACKUP_FILE)
        # Para o gráfico da tela, os itens da lista com dois dias ou mais
        self.assertEqual(S.screen_prices(), {k: [["2026-10-10", 25.9, "Mercado Lua"], ["2026-10-20", 23.9, "Mercado Sol"], ["2026-11-02", 19.9, "Mercado Sol"]]})
        self.assertEqual(S.screen_prices(days=1)[k], [["2026-11-02", 19.9, "Mercado Sol"]])
        spoils(S, S.DAY_PRICES)
        self.assertTrue(S.note_prices(), "um histórico estragado recomeça")
        # um item só com dias estragados não tem histórico; o do que não é procurado há anos continua
        h = S.read_json(S.DAY_PRICES, {})
        h["velho"] = {"nome": "Velho", "dias": {"2020-01-01": [1.0, "Loja"]}}
        h["ruim"] = {"nome": "Ruim", "dias": {"x": [1]}}
        S.write_json(S.DAY_PRICES, h)
        self.assertIsNone(S._prices_summary(h["ruim"]))
        h[k]["dias"].pop(TODAY, None)
        S.write_json(S.DAY_PRICES, {kk: v for kk, v in h.items() if kk != "ruim"} | {f"outro {i}": {"nome": f"Outro {i}", "dias": {"2026-01-01": [2.0, ""]}} for i in range(1000)})
        self.assertTrue(S.note_prices())
        kept = S.read_json(S.DAY_PRICES, {})
        self.assertEqual((len(kept), kept["velho"]["dias"]), (1002, {"2020-01-01": [1.0, "Loja"]}))
        # o histórico nunca atrapalha a gravação das ofertas
        from unittest import mock
        with mock.patch.object(S, "note_prices", side_effect=RuntimeError("quebrou")):
            S.write_json(S.OFFERS, S.read_json(S.OFFERS, {}))

    def test_comprei_com_o_preco_pago(self):
        """O preço pago e a loja de uma compra (da nota), guardados à parte e ditos no histórico de preços."""
        S = self.S
        t = self.uses("comprei", produto="café pilão", preco_pago=21.5, loja=" Mercado Sol  Centro ")
        self.assertIn(" Pago: R$ 21,50 (Mercado Sol Centro).", t)
        k = S.norm("Café Pilão 500 g")
        self.assertEqual(S.read_json(S.PAID_ALL, {})[k], [[TODAY, 21.5, "Mercado Sol Centro"]])
        self.assertEqual(self.uses("comprei", produto="café pilão", preco_pago=20), f"A compra de Café Pilão 500 g em {S.br_date(TODAY)} já estava anotada. Pago: R$ 20,00.")
        self.assertEqual(S.paid_for("Café Pilão 500 g"), [[TODAY, 20.0, ""]], "o preço do mesmo dia troca o de antes")
        self.uses("comprei", produto="café pilão", data="2026-10-20", preco_pago=23.9, loja="Mercado Lua")
        h = S.read_json(S.DAY_PRICES, {})
        h[k]["dias"]["2026-10-10"] = [25.9, "Mercado Lua"]
        S.write_json(S.DAY_PRICES, h)
        self.assertIn("Você pagou: R$ 23,90 em 20/10/2026 (Mercado Lua); R$ 20,00 em 02/11/2026.", self.uses("historico_precos", produto="café pilão"))
        for v in (0, -1, "caro", 1000000, [12]):
            with self.assertRaisesRegex(S.ToolError, "preco_pago"):
                self.uses("comprei", produto="café pilão", preco_pago=v)
        # a revisão: "12,50" (como a pessoa escreve) passava no numero e quebrava no 0 < "12,50"; a conexão fechava sem resposta
        self.assertEqual(self.uses("comprei", produto="café pilão", data="2026-10-20", preco_pago="12,50"),
                         "A compra de Café Pilão 500 g em 20/10/2026 já estava anotada. Pago: R$ 12,50.")
        self.assertIn(["2026-10-20", 12.5, ""], S.paid_for("Café Pilão 500 g"))
        self.assertIn("pagos.json", S.BACKUP_FILE)
        self.assertEqual(S.paid_for("nada"), [])
        for i in range(60):
            S.note_paid("Pão francês", f"2025-{1 + i // 28:02d}-{1 + i % 28:02d}", 5 + i / 100)
        self.assertEqual(len(S.paid_for("Pão francês")), 60, "toda compra com o preço pago fica guardada")

    def test_lojas_e_mudar_loja(self):
        """Mais › Lojas pelo CorrerIA: ver, deixar de acompanhar e acompanhar de novo."""
        S = self.S
        t = self.uses("lojas")
        self.assertEqual(t.splitlines()[:4], ["Acompanhadas (3):", "- Mercado Sol (Mercado, 1,0 km)", "- Mercado Lua (Mercado, 1,5 km)", "- Mercado Livre (Online)"])
        self.assertIn("Inativas (2):\n- Amazon (Online)", t)
        self.assertEqual(self.uses("mudar_loja", loja="lua", acompanhar=False), "Mercado Lua: inativa; as ofertas e os preços dela saem.")
        self.assertEqual(S.load_config()["lojas"], {"ignorar": ["lua"], "manter": []})
        self.assertEqual(self.uses("lojas", categoria="mercados").splitlines(), ["Acompanhadas (1):", "- Mercado Sol (Mercado, 1,0 km)", "Inativas (1):", "- Mercado Lua (Mercado, 1,5 km)"])
        self.assertEqual(S.JOURNAL[-1]["tipo"], "loja")
        stale = {"lojas": {"ignorar": [], "manter": []}}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual(stale["lojas"]["ignorar"], ["lua"], "a página aberta com a revisão velha junta a mudança")
        self.assertEqual(self.uses("mudar_loja", loja="Mercado Lua", acompanhar=True), "Mercado Lua: acompanhada de novo; as ofertas e os preços dela voltam.")
        self.assertEqual(S.load_config()["lojas"], {"ignorar": [], "manter": ["lua"]})
        self.assertEqual(self.uses("mudar_loja", loja="sol", acompanhar=True), "Mercado Sol já é acompanhada.")
        self.assertEqual(self.uses("lojas", categoria="farmacias"), "Nenhuma loja desse tipo na última busca.")
        for args, error in ((dict(loja="nada", acompanhar=True), "Não achei a loja"), (dict(loja="sol"), 'Falta "acompanhar"'), (dict(loja=" ", acompanhar=True), 'Falta "loja"'), (dict(loja="a", acompanhar=False), "Mais de uma loja"),
                           (dict(loja="mar", acompanhar=True), "não volta por aqui")):
            with self.assertRaisesRegex(S.ToolError, error):
                self.uses("mudar_loja", **args)
        self.offers({"categorias": []})
        self.assertEqual(self.uses("lojas"), "Nenhuma loja: a primeira busca do EconomIA é que acha as lojas perto do CEP. Comece uma com economia_buscar_agora.")

    def test_a_loja_online_sai_e_volta_para_as_marcadas(self):
        """Deixada pelo CorrerIA, a loja online ficava marcada em Mais › Lojas › Online, e a busca seguia nela."""
        S, neighborhood = self.S, OFFERS["categorias"][0]
        self.offers({"categorias": [neighborhood, category("online", [("onli-mercado-livre", "Mercado Livre", None), ("onli-amazon", "Amazon", None)])]})
        marked_list = lambda: S.load_config()["online"]["marketplaces"]  # noqa: E731
        self.assertEqual(self.uses("mudar_loja", loja="amazon", acompanhar=True), "Amazon: acompanhada de novo; as ofertas e os preços dela voltam.")
        self.assertEqual((marked_list(), S.load_config()["lojas"]), (["mercadolivre", "amazon"], {"ignorar": [], "manter": []}))
        self.uses("mudar_loja", loja="amazon", acompanhar=False)
        self.uses("mudar_loja", loja="mercado livre", acompanhar=False)
        self.assertEqual((marked_list(), S.online_mkts(S.load_config())), ([], []))
        stale = {"online": {"marketplaces": ["mercadolivre", "amazon"], "assinaturas": ["prime"]}}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual(stale["online"], {"marketplaces": ["amazon"], "assinaturas": ["prime"]}, "a página aberta com a revisão velha junta a mudança")
        # nenhuma marcada: as Lojas dizem o porquê; a última busca não trouxe nenhuma, e ela volta pelo nome
        self.assertEqual(self.uses("lojas").splitlines()[-1], S.NO_ONLINE_STORE)
        self.assertNotIn(S.NO_ONLINE_STORE, self.uses("lojas", categoria="mercados"))
        self.offers({"categorias": [neighborhood]})
        self.assertEqual(self.uses("lojas", categoria="online"), S.NO_ONLINE_STORE)
        self.assertEqual(self.uses("mudar_loja", loja="Amazon", acompanhar=False), "Amazon já está inativa.")
        self.assertEqual(self.uses("mudar_loja", loja="Amazon", acompanhar=True), "Amazon: acompanhada de novo; os preços dela vêm na próxima busca.")
        self.assertEqual((marked_list(), S.load_config()["lojas"]["ignorar"]), (["amazon"], ["onli-mercado-livre"]))
        # a mesma loja com o outro nome sai junto das escondidas; o mercado dentro do iFood, não
        self.prepares(online={"marketplaces": []}, lojas={"ignorar": ["onli-magazine-luiza", "onli-ifood-mercado-lume", "lua"]})
        self.uses("mudar_loja", loja="Magalu", acompanhar=True)
        self.uses("mudar_loja", loja="iFood", acompanhar=True)
        self.assertEqual((marked_list(), S.load_config()["lojas"]["ignorar"]), (["magalu", "ifood"], ["onli-ifood-mercado-lume", "lua"]))
        self.prepares(categorias=["mercados"])
        self.offers({"categorias": [neighborhood]})
        with self.assertRaisesRegex(S.ToolError, 'Não achei a loja "Amazon"'):
            self.uses("mudar_loja", loja="Amazon", acompanhar=True)  # com o Online desligado, só as do bairro

    def test_1_64_o_que_so_a_tela_fazia(self):
        """A auditoria da tela contra as ferramentas: opções, esconder, nunca mostrar, clube, escolher a loja, apagar cupom, tirar da Reposição, as
        listas prontas e o backup; cada uma entra no diário e a página com a revisão velha refaz."""
        S = self.S
        o = json.loads(self.uses("opcoes"))
        self.assertEqual((o["raio_km"], o["tipos"], o["listas_prontas"], o["nunca_mostrar"]), (2, ["mercados", "online"], False, []))
        t = self.uses("mudar_opcoes", cep="01000000", raio_km=5, adultos=2, gatos=1, listas_prontas=True, sensores=True)
        # A BrasilAPI confere o CEP novo (a falsa não conhece este, e diz); Nem o número nem o endereço voltam
        self.assertEqual(t, "Opções mudadas: CEP da casa trocado (a BrasilAPI não conhece esse CEP: confira os números); raio de 5 km; adultos 2; gatos 1; listas prontas ligado; sensores ligados. Para os preços da região nova, economia_buscar_agora.")
        c = S.load_config()
        self.assertEqual((c["cep"], c["raio_km"], c["perfil"]["adultos"], c["perfil"]["pets"]["gato"], c["opcoes"]["listas"], c["sensores"]), ("01000-000", 5, 2, 1, True, True))
        stale = {"perfil": {}}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual((stale["cep"], stale["perfil"]["adultos"]), ("01000-000", 2), "a página com a revisão velha refaz")
        for args, error in ((dict(cep="123"), "8 números"), (dict(raio_km=101), "de 1 a 100"), (dict(tipos=["bares"]), "pelo menos um"), (dict(bebes=-1), "de 0 a 20"),
                           (dict(encartes="sim"), "true ou false"), (dict(remedios_do_cronologia=1), "true ou false"), (dict(sensores="x"), "true ou false"), ({}, "Nada a mudar")):
            with self.assertRaisesRegex(S.ToolError, error):
                self.uses("mudar_opcoes", **args)
        with unittest.mock.patch.object(S, "publish_integration") as pub:
            self.uses("mudar_opcoes", consumiveis_do_inventario=True, receitas_do_memoria=True, tipos=["mercados"], itens_sem_preco=False, lojas_diretas=True)
            pub.assert_called_once()
        self.assertTrue(json.loads(self.uses("opcoes"))["receitas_do_memoria"])
        self.uses("mudar_opcoes", consumiveis_do_inventario=False, receitas_do_memoria=False)
        # O Criar backup sozinho, ligado de início; só o desligado fica guardado
        self.assertTrue(o["backup_sozinho"])
        self.assertIn("backup sozinho desligado", self.uses("mudar_opcoes", backup_sozinho=False))
        self.assertIs(S.load_config()["opcoes"]["backup_auto"], False)
        self.assertFalse(json.loads(self.uses("opcoes"))["backup_sozinho"])
        self.assertIn("backup sozinho ligado", self.uses("mudar_opcoes", backup_sozinho=True))
        self.assertNotIn("backup_auto", S.load_config()["opcoes"])
        with self.assertRaisesRegex(S.ToolError, "backup_sozinho: true ou false"):
            self.uses("mudar_opcoes", backup_sozinho="sim")
        self.uses("mudar_opcoes", tipos=["mercados", "online"])
        # Os mercados que entregam (a chave e a distância do Onde), que são lidos de novo, como na tela
        self.assertEqual((o["mercados_que_entregam"], o["distancia_entrega_km"]), (False, 15), "a casa do teste tem a chave desligada; a distância é a de sempre")
        with unittest.mock.patch.object(S, "refresh_region", side_effect=RuntimeError("fora do ar")) as reg:
            self.assertEqual(self.uses("mudar_opcoes", mercados_que_entregam=True, distancia_entrega_km=22.5),
                             "Opções mudadas: mercados da região que entregam ligados; mercados que entregam até 22,5 km.")
            for _ in range(100):
                if reg.called:
                    break
                time.sleep(0.02)
            reg.assert_called_once_with({})
            self.assertEqual({k: S.load_config()["online"][k] for k in ("mercados_entrega", "entrega_km")}, {"mercados_entrega": True, "entrega_km": 22.5})
            self.assertIn("que entregam desligados", self.uses("mudar_opcoes", mercados_que_entregam=False))
            n = json.loads(self.uses("opcoes"))
            self.assertEqual((n["mercados_que_entregam"], n["distancia_entrega_km"]), (False, 22.5), "desligados, a distância fica")
            stale = {"online": {"marketplaces": ["amazon"]}}
            S.apply_daily(stale, S.JOURNAL[-1])
            self.assertEqual(stale["online"], {"marketplaces": ["amazon"], "mercados_entrega": False}, "a página com a revisão velha refaz")
            for args, error in ((dict(mercados_que_entregam="sim"), "true ou false"), (dict(distancia_entrega_km=5), "mais que os 5 km das lojas de perto, até 200"),
                               (dict(distancia_entrega_km=201), "até 200"), (dict(distancia_entrega_km=True), "até 200")):
                with self.assertRaisesRegex(S.ToolError, error):
                    self.uses("mudar_opcoes", **args)
        # esconder e mostrar uma oferta
        self.assertEqual(self.uses("esconder_oferta", produto="picanha"), "Oferta escondida: Picanha kg, no Mercado Sol (fica em Escondidas).")
        self.assertIn("g1", S.load_config()["ocultas"])
        self.assertNotIn("Picanha", self.uses("ofertas"))
        stale = {"ocultas": []}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual(stale["ocultas"], ["g1"])
        self.assertEqual(self.uses("esconder_oferta", produto="g1", mostrar=True), "Volta a aparecer: g1.")
        self.assertIn("Picanha", self.uses("ofertas"))
        with self.assertRaisesRegex(S.ToolError, "Nenhuma oferta à vista"):
            self.uses("esconder_oferta", produto="café", loja="lua")
        with self.assertRaisesRegex(S.ToolError, "Nenhuma oferta à vista"):
            self.uses("esconder_oferta", produto="abacaxi")
        with self.assertRaisesRegex(S.ToolError, "Nenhuma oferta escondida"):
            self.uses("esconder_oferta", produto="abacaxi", mostrar=True)
        # a revisão: mostrar de novo várias de uma vez; a página com a revisão velha refaz todas (antes, só a primeira)
        cfg = S.load_config()
        cfg["ocultas"] = ["a2", "sol|Café Pilão 500 g", "amazon|Café Melitta 500 g"]
        S.write_config(cfg)
        self.assertEqual(self.uses("esconder_oferta", produto="café", mostrar=True), "Voltam a aparecer 2 ofertas: café.")
        stale = {"ocultas": ["a2", "sol|Café Pilão 500 g", "amazon|Café Melitta 500 g"]}
        S.apply_daily(stale, S.JOURNAL[-1])
        self.assertEqual(stale["ocultas"], ["a2"])
        # nunca mostrar
        self.assertEqual(self.uses("nunca_mostrar", palavra="cerveja"), "Nenhuma oferta com «cerveja» aparece mais.")
        self.assertEqual(self.uses("nunca_mostrar", palavra="Cerveja"), "Cerveja já está em Nunca mostrar.")
        self.assertEqual(self.uses("nunca_mostrar"), "Nunca mostrar: cerveja.")
        self.assertEqual(self.uses("nunca_mostrar", palavra="cerveja", tirar=True), "Volta a aparecer: cerveja.")
        with self.assertRaisesRegex(S.ToolError, "não está em Nunca mostrar"):
            self.uses("nunca_mostrar", palavra="vinho", tirar=True)
        self.assertEqual(self.uses("nunca_mostrar"), "Nenhuma palavra em Nunca mostrar.")
        # a revisão: o mesmo tamanho da tela (o campo e o normaliza da página); antes, a página cortava ao gravar, e o tirar com a palavra inteira não achava mais
        long = "Ração úmida para gatos filhotes sabor salmão ao molho"
        self.uses("nunca_mostrar", palavra=long)
        self.assertEqual(S.load_config()["perfil"]["nunca_produtos"], [long])
        self.assertEqual(self.uses("nunca_mostrar", palavra=long, tirar=True), f"Volta a aparecer: {long}.")
        page = read_screen()
        self.assertIn("nunca_produtos:arr(p.nunca_produtos).map(function(t){ return cuts(String(t).trim(), NAME); })", page)
        self.assertIn(f'id="never-prod-in" placeholder="Ex.: energético" maxlength="{S.NAME}"', page)
        # clube e a loja escolhida
        self.assertEqual(self.uses("clube", loja="lua", ligado=True), "Preço de clube ligado: Mercado Lua.")
        self.assertEqual(S.load_config()["clubes"], ["lua"])
        self.assertIn("já estava ligado", self.uses("clube", loja="Mercado Lua", ligado=True))
        stale = {}
        S.apply_daily(stale, {"tipo": "refaz", "nome": "clube", "args": {"_rede": "lua", "ligado": True}})
        self.assertEqual(stale["clubes"], ["lua"])
        self.assertEqual(self.uses("clube", loja="lua", ligado=False), "Preço de clube desligado: Mercado Lua.")
        with self.assertRaisesRegex(S.ToolError, "ligado: true"):
            self.uses("clube", loja="lua")
        with self.assertRaisesRegex(S.ToolError, "Loja não encontrada: nada"):
            self.uses("clube", loja="nada", ligado=True)
        self.assertEqual(self.uses("escolher_loja", produto="café pilão 500 g", loja="lua"), "Escolhido: Mercado Lua para Café Pilão 500 g.")
        self.assertEqual(S.load_config()["lista"][0]["escolha"], {"rede": "lua", "q": None, "obs": ""})
        self.assertEqual(self.uses("escolher_loja", produto="café pilão", automatico=True), "Café Pilão 500 g: volta ao mais barato.")
        self.assertIn("já estava no mais barato", self.uses("escolher_loja", produto="café pilão", automatico=True))
        with self.assertRaisesRegex(S.ToolError, "Diga a loja"):
            self.uses("escolher_loja", produto="café pilão")
        # cupom, Reposição e listas prontas
        with self.assertRaisesRegex(S.ToolError, "Cupom não encontrado. Os guardados: 20% em Colgate"):
            self.uses("apagar_cupom", cupom="nada")
        self.assertEqual(self.uses("apagar_cupom", cupom="colgate", loja="sol"), "Cupom apagado: 20% em Colgate.")
        self.assertEqual(S.load_config()["cupons_meus"], [])
        self.uses("repor", item="Filtro de água", a_cada=6, unidade="mes")
        self.assertEqual(self.uses("tirar_da_reposicao", item="filtro"), "Tirado da Reposição: Filtro de água.")
        self.assertEqual(S.load_config().get("reposicao"), [])
        self.uses("nova_lista", nome="Churrasco")
        self.uses("por_na_lista", produto="Carvão", lista="Churrasco")
        self.assertEqual(self.uses("editar_lista", lista="churras", novo_nome="Festa", recomecar=True), "Lista Festa: agora se chama Festa, pronta para a próxima compra.")
        with self.assertRaisesRegex(S.ToolError, "Diga o que muda"):
            self.uses("editar_lista", lista="Festa")
        with self.assertRaisesRegex(S.ToolError, "Lista não encontrada. As listas prontas: Festa"):
            self.uses("editar_lista", lista="Feira", apagar=True)
        self.assertEqual(self.uses("editar_lista", lista="festa", apagar=True), "Lista Festa apagada (os itens continuam na lista de compras).")
        c = S.load_config()
        self.assertEqual((c["listas"], [i for i in c["lista"] if i.get("produto") == "Carvão"][0].get("listas")), ([], None))
        # com mais de uma lista de nome parecido, pergunta qual: apagava a primeira
        for name in ("Feira da semana", "Feira orgânica"):
            self.uses("nova_lista", nome=name)
        for tool, args in (("editar_lista", {"apagar": True}), ("por_na_lista", {"produto": "Alface"})):
            with self.assertRaisesRegex(S.ToolError, '"feira" bate com mais de uma lista: Feira da semana; Feira orgânica. Pergunte qual e use o nome inteiro.'):
                self.uses(tool, lista="feira", **args)
        self.assertEqual(self.uses("editar_lista", lista="orgânica", apagar=True), "Lista Feira orgânica apagada (os itens continuam na lista de compras).")
        self.uses("nova_lista", nome="Feira")
        self.assertEqual(self.uses("editar_lista", lista="feira", apagar=True), "Lista Feira apagada (os itens continuam na lista de compras).", "o nome igual")
        self.assertEqual([x["nome"] for x in S.load_config()["listas"]], ["Feira da semana"])
        # backup
        with unittest.mock.patch.object(S, "create_backup"), unittest.mock.patch.object(S, "list_backups", return_value=[{"nome": "economia-20261102-090000.zip"}]):
            self.assertEqual(self.uses("fazer_backup"), "Backup salvo em share/economia/economia-20261102-090000.zip.")
        with unittest.mock.patch.object(S, "create_backup", side_effect=S.SearchError(S.NO_SHARE)):
            with self.assertRaisesRegex(S.ToolError, "pasta do Home Assistant onde ficam os backups"):
                self.uses("fazer_backup")
        # um diário de ferramenta que não vale mais na página (o item saiu) não atrapalha
        S.apply_daily({"lista": []}, {"tipo": "refaz", "nome": "escolher_loja", "args": {"produto": "Nada", "_rede": "sol"}})

    def test_buscar_agora(self):
        """O Buscar da tela pelo CorrerIA: começa em segundo plano; uma busca rodando não começa outra."""
        import threading
        S = self.S
        done_list, is_ready = [], threading.Event()
        S.fetch = lambda: (done_list.append("tudo"), is_ready.set())
        S.search_items = lambda items: (done_list.append(items), is_ready.set())
        self.addCleanup(lambda: S.SEARCH.update(rodando=False, etapa=None))
        self.assertTrue(next(f for f in S.CORRERIA_TOOLS if f["nome"] == "buscar_agora")["grava"])
        with self.assertRaisesRegex(S.ToolError, "Nenhum desses itens"):
            self.uses("buscar_agora", itens=["abacaxi"])
        self.assertTrue(self.uses("buscar_agora").startswith("Comecei a busca de ofertas e de preços."))
        self.assertTrue(is_ready.wait(5) and S.SEARCH["rodando"])
        S.SEARCH["etapa"] = "mercados"
        # A mesma fila da tela: com outra rodando, espera a vez (nunca recusa)
        self.assertEqual(self.uses("buscar_agora"), "Pus a busca de ofertas e de preços na fila: começa quando a busca de agora terminar. "
                                                   "O resultado vem em economia_lista e economia_preco.")
        S.SEARCH.update(rodando=False, etapa=None)
        S.QUEUE.clear()
        is_ready.clear()
        self.assertEqual(self.uses("buscar_agora", itens=["café pilão 500 g", "nada"]).split(".")[0], "Comecei a busca de Café Pilão 500 g")
        self.assertTrue(is_ready.wait(5))
        self.assertEqual(done_list, ["tudo", ["Café Pilão 500 g"]])
        S.SEARCH["rodando"] = False
        # 8 por vez: o resto é dito, e não some
        self.config(lista=[{"produto": f"Item {i}"} for i in range(10)], correria=True)
        self.assertTrue(self.uses("buscar_agora", itens=[f"Item {i}" for i in range(10)]).endswith(
            " Ficaram de fora 2, porque são até 8 por vez: Item 8, Item 9. Peça estes depois."))
        S.SEARCH["rodando"] = False
        self.config(lista=list_cfg(), correria=True, cep="")
        with self.assertRaisesRegex(S.ToolError, "Falta o CEP"):
            self.uses("buscar_agora")

    def test_preco(self):
        t = self.uses("preco", produto="café pilão")
        self.assertIn("Café Pilão 500 g (na lista), da busca de 01/11/2026: Mercado Sol R$ 19,90; Mercado Lua R$ 21,50.", t)
        self.assertIn("Ofertas que batem (da busca de 01/11/2026):\n- Café Pilão 500 g, no Mercado Sol: R$ 19,90 (era R$ 22,90, 13% menos), "
                      "500 g (R$ 39,80 por kg) [Mercados]", t)
        self.assertIn("Leite integral está na lista, mas ficou sem preço na última busca.", self.uses("preco", produto="Leite integral"))
        self.assertEqual(self.uses("preco", produto="Abacaxi"),
                         'Não achei preço de "Abacaxi" na última busca. Com economia_por_na_lista, o preço vem na próxima busca do EconomIA.')
        self.assertIn("Ofertas que batem (da busca de 01/11/2026):\n- Picanha kg", self.uses("preco", produto="picanha"), "fora da lista, só as ofertas")
        with self.assertRaisesRegex(self.S.ToolError, 'Falta "produto"'):
            self.uses("preco")

    def test_ofertas_sem_as_palavras_de_nunca_mostrar(self):
        """Uma palavra em Mais › Casa › Nunca mostrar ("cerveja") tira a oferta de qualquer loja, também das ferramentas; só no começo de uma palavra
        do nome, sem acento e maiúscula ou minúscula."""
        self.prepares(perfil={"nunca_produtos": ["CERVEJA", "", 7, "pão"]})
        t = self.uses("ofertas")
        self.assertNotIn("Cerveja", t)
        self.assertIn("Picanha", t, "o resto continua")
        S = self.S
        self.assertTrue(S.never_product({"perfil": {"nunca_produtos": ["energético"]}}, "Energético Lata 473 ml"))
        self.assertTrue(S.never_product({"perfil": {"nunca_produtos": ["Energetico"]}}, "Bebida ENERGÉTICA? não: Kit ENERGÉTICO 2 un"))
        self.assertFalse(S.never_product({"perfil": {"nunca_produtos": ["getico"]}}, "Energético Lata"), "no começo de uma palavra")
        self.assertFalse(S.never_product({"perfil": {}}, "Energético"))
        self.assertFalse(S.never_product(None, "Energético"))

    def test_ofertas_e_filtros(self):
        S = self.S
        t = self.uses("ofertas")
        self.assertTrue(t.startswith("Ofertas (4 de 4, as de maior desconto primeiro; da busca de 01/11/2026):"), t)
        rows = t.splitlines()[1:]
        self.assertTrue(rows[0].startswith("- Detergente Finish 1 kg, no Mercado Livre: R$ 48,86 (era R$ 98,99, 51% menos), 1 kg, frete R$ 15,90 [Online]"), rows)
        self.assertIn("- Cerveja lata, no Mercado Lua: R$ 2,00 (era R$ 4,00, 50% menos), com o clube da loja, até 10/11/2026 [Mercados]", rows)
        self.assertNotIn("escondida", t, "a escondida pela pessoa não vai")
        self.assertNotIn("Amazon", t, "o marketplace fora da busca não vai")
        self.assertNotIn("Mercado Mar", t, "os mercados da região com a opção desligada não vão")
        self.assertIn("Picanha", self.uses("ofertas", categoria="mercados", loja="so"))
        self.assertNotIn("Detergente", self.uses("ofertas", categoria="mercados"))
        self.assertEqual(self.uses("ofertas", busca="café", limite=1).splitlines()[0], "Ofertas (1 de 1, as de maior desconto primeiro; da busca de 01/11/2026):")
        self.assertEqual(len(self.uses("ofertas", limite=2).splitlines()), 3)
        self.assertEqual(self.uses("ofertas", busca="abacaxi"), "Nenhuma oferta com esse filtro nas lojas acompanhadas.")
        with self.assertRaisesRegex(S.ToolError, "categoria vale: farmacias, mercados, petshops, online"):
            self.uses("ofertas", categoria="padarias")
        with self.assertRaisesRegex(S.ToolError, "limite é um número"):
            self.uses("ofertas", limite="muitos")
        self.prepares(online={"marketplaces": ["mercadolivre", "amazon"], "mercados_entrega": True})
        t = self.uses("ofertas")
        self.assertIn("Amazon", t)
        self.assertIn("Mercado Mar", t)
        self.assertIn("frete grátis", t)
        self.prepares(categorias=["mercados"])
        self.assertNotIn("[Online]", self.uses("ofertas"), "categoria desligada não vai")

    def test_1_76_promocoes(self):
        """Os itens da lista em oferta agora, em JSON, para o quadro Promoções: as ofertas do aviso de oferta da lista (o ofertas_da_lista), o maior
        desconto primeiro, até 12."""
        self.assertEqual(json.loads(self.uses("promocoes")), {"itens": [{"produto": "Café Pilão 500 g", "loja": "Mercado Sol", "preco": 19.9, "preco_normal": 22.9}]})
        self.prepares(lista=[{"produto": p} for p in ("Café", "Café Pilão", "Cerveja lata", "Picanha", "Detergente Finish", "Oferta escondida", "Arroz 5 kg")])
        # a escondida, a do marketplace fora da busca (Café Melitta) e a dos mercados da região desligados (Arroz) não vão;
        # a oferta que bate com dois itens (Café e Café Pilão) vai uma vez
        self.assertEqual(json.loads(self.uses("promocoes"))["itens"], [
            {"produto": "Detergente Finish 1 kg", "loja": "Mercado Livre", "preco": 48.86, "preco_normal": 98.99},
            {"produto": "Cerveja lata", "loja": "Mercado Lua", "preco": 2.0, "preco_normal": 4.0, "ate": "2026-11-10"},
            {"produto": "Picanha kg", "loja": "Mercado Sol", "preco": 59.9, "preco_normal": 89.9},
            {"produto": "Café Pilão 500 g", "loja": "Mercado Sol", "preco": 19.9, "preco_normal": 22.9}])
        self.assertEqual(self.S.list_states()["binary_sensor.economia_oferta"]["attributes"]["itens"], 5, "o aviso de oferta da lista é a mesma conta")
        many_list = [{"id": f"x{i}", "rede": "sol", "produto": f"Bolacha sabor {i}", "preco_oferta": 3 + i} for i in range(14)]
        self.offers({"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [category("mercados", [("sol", "Mercado Sol", 1.0)], offers=many_list)]})
        self.config(categorias=["mercados"], lista=[{"produto": "Bolacha"}], correria=True)
        r = json.loads(self.uses("promocoes"))["itens"]
        self.assertEqual((len(r), r[0]), (12, {"produto": "Bolacha sabor 0", "loja": "Mercado Sol", "preco": 3}), "sem o preço de antes: o mais barato primeiro")
        self.config(categorias=["mercados"], lista=[], correria=True)
        self.assertEqual(json.loads(self.uses("promocoes")), {"itens": []})

    def test_cupons(self):
        t = self.uses("cupons")
        self.assertEqual(t, "Cupons válidos:\n- Mercado Sol: R$ 10 de desconto (código VALE10) (acima de R$ 150) até 30/11/2026\n"
                            "- Mercado Sol: 20% em Colgate até 01/12/2026, guardado pela pessoa")
        # com muitos cupons das lojas, o que a pessoa guardou continua na resposta, e ela diz quantos ficaram de fora
        many = json.loads(json.dumps(OFFERS))
        many["categorias"][0]["cupons"] = [{"rede": "sol", "status": "confirmado", "beneficio": f"Desconto {i}", "codigo": f"COD{i}"} for i in range(25)]
        self.offers(many)
        t = self.uses("cupons").split("\n")
        self.assertEqual((len(t), t[-2], t[-1]), (22, "- Mercado Sol: 20% em Colgate até 01/12/2026, guardado pela pessoa", "E mais 6, na tela Ofertas do EconomIA."))
        self.config(categorias=["mercados"], correria=True)
        self.offers({"categorias": []})
        self.assertEqual(self.uses("cupons"), "Nenhum cupom válido nas lojas acompanhadas.")

    def test_por_na_lista(self):
        S = self.S
        rev = S.load_config()["rev"]
        self.assertEqual(self.uses("por_na_lista", produto="  Pão   de forma "), "Pus Pão de forma na lista. O preço vem na próxima busca do EconomIA.")
        cfg = S.load_config()
        self.assertEqual(cfg["lista"][-1], {"produto": "Pão de forma", "compras": []})
        self.assertEqual((cfg["rev"], cfg["mudou_por"]), (rev + 1, "CorrerIA"))
        self.assertEqual(S.JOURNAL[-1], {"tipo": "novo", "produto": "Pão de forma", "item": {"produto": "Pão de forma", "compras": []}, "rev": rev + 1})
        self.assertEqual(self.uses("por_na_lista", produto="sabonete dove"),
                         "Pus Sabonete Dove na lista, de volta do histórico com 2 compra(s). O preço vem na próxima busca do EconomIA.")
        cfg = S.load_config()
        self.assertEqual(cfg["lista"][-1], {"produto": "Sabonete Dove", "compras": ["2026-09-01", "2026-10-01"], "ean": "7891150037356"})
        self.assertEqual(cfg["historico"], [], "sai do histórico")
        self.assertEqual(self.uses("por_na_lista", produto="LEITE INTEGRAL"), "Leite integral já está na lista.")
        self.assertEqual(S.load_config()["rev"], rev + 2, "nada mudou: nem grava")
        with self.assertRaisesRegex(S.ToolError, 'Falta "produto"'):
            self.uses("por_na_lista", produto="x")
        self.assertTrue(os.listdir(os.path.join(S.DATA, "versoes")), "guarda a versão anterior antes de gravar")

    def test_por_na_lista_com_listas_prontas(self):
        """Com as listas prontas ligadas, todo item fica numa lista: a dita, ou a única."""
        S = self.S
        lc = list_cfg()
        lc[0]["listas"] = ["sem"]
        self.prepares(opcoes={"listas": True}, listas=[], lista=lc)
        with self.assertRaisesRegex(S.ToolError, "não há nenhuma: crie uma com economia_nova_lista, ou no EconomIA em Agora › Nova lista"):
            self.uses("por_na_lista", produto="Pão de forma")
        self.prepares(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Compra semanal"}], lista=lc)
        self.assertEqual(self.uses("por_na_lista", produto="Pão de forma"), "Pus Pão de forma na lista Compra semanal. O preço vem na próxima busca do EconomIA.")
        self.assertEqual(S.load_config()["lista"][-1], {"produto": "Pão de forma", "compras": [], "listas": ["sem"]}, "a única lista")
        self.prepares(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Compra semanal"}, {"id": "men", "nome": "Compra mensal"}], lista=lc)
        # Sem dizer qual lista, entra automaticamente na lista padrão (primeira quando nenhuma marcada)
        self.assertEqual(self.uses("por_na_lista", produto="Leite em pó"), "Pus Leite em pó na lista Compra semanal. O preço vem na próxima busca do EconomIA.")
        self.assertEqual(S.load_config()["lista"][-1], {"produto": "Leite em pó", "compras": [], "listas": ["sem"]})
        # marcando outra como padrão, sem dizer qual lista vai para ela
        self.prepares(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Compra semanal"}, {"id": "men", "nome": "Compra mensal", "padrao": True}], lista=lc)
        self.assertEqual(self.uses("por_na_lista", produto="Manteiga"), "Pus Manteiga na lista Compra mensal. O preço vem na próxima busca do EconomIA.")
        self.assertEqual(S.load_config()["lista"][-1], {"produto": "Manteiga", "compras": [], "listas": ["men"]})
        self.prepares(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Compra semanal"}, {"id": "men", "nome": "Compra mensal"}], lista=lc)
        with self.assertRaisesRegex(S.ToolError, r"lista vale: Compra semanal, Compra mensal\."):
            self.uses("por_na_lista", produto="Pão de forma", lista="Feira")
        self.assertEqual(self.uses("por_na_lista", produto="Pão de forma", lista="mensal"), "Pus Pão de forma na lista Compra mensal. O preço vem na próxima busca do EconomIA.")
        # já na lista, noutra lista pronta: entra também nesta (e a página que estava aberta junta)
        page = json.loads(json.dumps(S.load_config()))
        self.assertEqual(self.uses("por_na_lista", produto="café pilão 500 g", lista="Compra mensal"), "Pus Café Pilão 500 g na lista Compra mensal.")
        self.assertEqual(S.load_config()["lista"][0]["listas"], ["sem", "men"])
        self.assertEqual(S.JOURNAL[-1], {"tipo": "lista", "produto": "Café Pilão 500 g", "lista": "men", "rev": S.load_config()["rev"]})
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual(page["lista"][0]["listas"], ["sem", "men"])
        self.assertEqual(self.uses("por_na_lista", produto="Café Pilão 500 g", lista="Compra semanal"), "Café Pilão 500 g já está na lista Compra semanal.")
        # economia_lista diz em qual lista está cada item e qual é a padrão
        t = self.uses("lista")
        self.assertIn("Listas prontas: Compra semanal (padrão), Compra mensal.", t)
        self.assertIn("- Café Pilão 500 g: em Compra semanal e Compra mensal; mais barato no Mercado Sol", t)
        self.assertIn("- Leite integral: sem lista; sem preço na última busca", t)
        self.prepares(opcoes={"listas": True}, listas=[], lista=lc)
        self.assertIn("Listas prontas: nenhuma. Crie uma com economia_nova_lista.", self.uses("lista"))
        self.prepares(opcoes={"listas": False}, listas=[{"id": "sem", "nome": "Compra semanal"}], lista=lc)
        self.assertEqual(self.uses("por_na_lista", produto="Pão de forma"), "Pus Pão de forma na lista. O preço vem na próxima busca do EconomIA.", "desligadas: como antes")
        self.assertNotIn("Listas prontas", self.uses("lista"))

    def test_tirar_da_lista(self):
        S = self.S
        self.assertEqual(self.uses("tirar_da_lista", produto="cafe pilao"), "Tirei Café Pilão 500 g da lista. Ficou no histórico, com as compras.")
        cfg = S.load_config()
        self.assertEqual([i["produto"] for i in cfg["lista"]], ["Leite integral", "Leite desnatado"])
        self.assertEqual(cfg["historico"][-1], {"produto": "Café Pilão 500 g", "compras": ["2026-10-05", "2026-10-19"], "saiu": TODAY})
        self.assertEqual(S.JOURNAL[-1]["tipo"], "saiu")
        with self.assertRaisesRegex(S.AmbiguousError, '"leite" bate com mais de um item da lista: Leite integral; Leite desnatado. Pergunte qual e use o nome inteiro.'):
            self.uses("tirar_da_lista", produto="leite")
        with self.assertRaisesRegex(S.ToolError, '"Abacaxi" não está na lista'):
            self.uses("tirar_da_lista", produto="Abacaxi")
        self.uses("por_na_lista", produto="Café Pilão 500 g")
        self.uses("comprei", produto="Café Pilão 500 g")
        self.uses("tirar_da_lista", produto="Café Pilão 500 g")
        h = [x for x in S.load_config()["historico"] if x["produto"] == "Café Pilão 500 g"]
        self.assertEqual((len(h), h[0]["compras"]), (1, ["2026-10-05", "2026-10-19", TODAY]), "de novo no histórico: junta as compras")
        # Os similares ligados vão e voltam com o item
        cfg = S.load_config()
        cfg["lista"][0]["similares"] = True
        cfg["lista"][0]["setor"] = "farmacias"
        S.write_config(cfg)
        name = cfg["lista"][0]["produto"]
        self.uses("tirar_da_lista", produto=name)
        self.assertTrue(next(x for x in S.load_config()["historico"] if x["produto"] == name).get("similares"))
        self.uses("por_na_lista", produto=name)
        self.assertIs(next(x for x in S.load_config()["lista"] if x["produto"] == name).get("similares"), True)
        self.assertEqual(next(x for x in S.load_config()["lista"] if x["produto"] == name).get("setor"), "farmacias", "e o setor que a casa escolheu")
        self.uses("tirar_da_lista", produto=name)
        cfg = S.load_config()
        next(x for x in cfg["historico"] if x["produto"] == name)["similares"] = True
        cfg["lista"].append({"produto": name, "compras": []})
        S.write_config(cfg)
        self.uses("tirar_da_lista", produto=name)
        self.assertNotIn("similares", next(x for x in S.load_config()["historico"] if x["produto"] == name), "saiu sem similares: o histórico também")
        self.assertNotIn("setor", next(x for x in S.load_config()["historico"] if x["produto"] == name), "e no setor Automático")

    def test_comprei(self):
        S = self.S
        self.assertEqual(self.uses("comprei", produto="Café Pilão 500 g"), "Anotei a compra de Café Pilão 500 g em 02/11/2026; deve acabar em 14 dia(s).")
        self.assertEqual(S.load_config()["lista"][0]["compras"], ["2026-10-05", "2026-10-19", TODAY])
        self.assertEqual(self.uses("comprei", produto="Café Pilão 500 g"), "A compra de Café Pilão 500 g em 02/11/2026 já estava anotada.")
        self.assertEqual(self.uses("comprei", produto="leite integral", data="2026-10-30"), "Anotei a compra de Leite integral em 30/10/2026.")
        for bad in ("2026-11-03", "ontem", "2026-13-01"):
            with self.assertRaisesRegex(S.ToolError, "data vale AAAA-MM-DD, até hoje"):
                self.uses("comprei", produto="Leite integral", data=bad)
        self.config(lista=["Pão francês"], correria=True)
        self.uses("comprei", produto="pão francês")
        self.assertEqual(S.load_config()["lista"], [{"produto": "Pão francês", "compras": [TODAY]}], "item antigo em texto vira item")

    def test_1_152_0_comprei_marca_nas_listas_prontas(self):
        """A compra de hoje pelo CorrerIA marca o item nas listas prontas em que ele está, como o Comprei hoje da tela: ele continuava
        para comprar na lista e no Roteiro."""
        S = self.S
        lc, coffee, today = list_cfg(), S.norm("Café Pilão 500 g"), S.today_br()
        lc[0]["listas"], lc[1]["listas"] = ["sem", "men"], ["sem"]
        home = lambda **kw: self.prepares(**dict({"opcoes": {"listas": True}, "lista": json.loads(json.dumps(lc)),  # noqa: E731
                                                 "listas": [{"id": "sem", "nome": "Compra semanal"}, {"id": "men", "nome": "Compra mensal", "comprados": ["sabao"]}]}, **kw))
        marked_items = lambda c: {x["id"]: x.get("comprados") or [] for x in c["listas"]}  # noqa: E731
        home()
        page = json.loads(json.dumps(S.load_config()))
        self.uses("comprei", produto="café pilão 500 g")
        self.assertEqual(marked_items(S.load_config()), {"sem": [coffee], "men": ["sabao", coffee]}, "em todas as dele")
        self.assertNotIn(coffee, S.names_to_buy(S.load_config()))
        S.apply_daily(page, S.JOURNAL[-1])
        self.assertEqual(marked_items(page), {"sem": [coffee], "men": ["sabao", coffee]}, "a página com a revisão velha junta")
        # desmarcado na tela e comprado outra vez no mesmo dia: a data já está, a marca volta
        c = S.load_config()
        c["listas"][0]["comprados"] = []
        S.write_config(c)
        self.assertIn("já estava anotada", self.uses("comprei", produto="Café Pilão 500 g"))
        self.assertEqual((marked_items(S.load_config())["sem"], S.load_config()["lista"][0]["compras"].count(today)), ([coffee], 1))
        rev = S.load_config()["rev"]
        self.uses("comprei", produto="Café Pilão 500 g")
        self.assertEqual(S.load_config()["rev"], rev, "nada mudou, nada gravado")
        # vários itens da mesma compra
        home()
        self.uses("comprei", produto="Café Pilão 500 g", outros=[lc[1]["produto"]])
        self.assertEqual(marked_items(S.load_config()), {"sem": [coffee, S.norm(lc[1]["produto"])], "men": ["sabao", coffee]})
        # a compra de outro dia só anota a data; com as listas desligadas, também
        for kw, data in (({}, "2026-10-30"), ({"opcoes": {"listas": False}}, today)):
            home(**kw)
            self.uses("comprei", produto="Café Pilão 500 g", data=data)
            self.assertEqual(marked_items(S.load_config()), {"sem": [], "men": ["sabao"]}, (kw, data))
            self.assertIn(data, S.load_config()["lista"][0]["compras"])

    def test_1_166_0_desfaz_a_compra_de_hoje(self):
        """O toque errado na tela do CorrerIA: a compra de hoje sai, e a Reposição volta a contar de antes."""
        S = self.S
        S.BOUGHT_BEFORE.clear()
        coffee = S.norm("Café Pilão 500 g")
        lc = list_cfg()
        lc[0]["listas"] = ["sem"]
        self.prepares(opcoes={"listas": True}, lista=lc, listas=[{"id": "sem", "nome": "Compra semanal"}],
                     reposicao=[{"nome": "Café Pilão 500 g", "cada": 30, "unidade": "dia", "desde": "2026-10-19"}])
        before = S.load_config()["lista"][0]["compras"][:]
        row = lambda: next(x for x in self.uses("lista").splitlines() if x.startswith("- Café Pilão 500 g"))  # noqa: E731
        self.assertNotIn("já comprado", row())
        self.assertIn("volta em", self.uses("comprei", produto="Café Pilão 500 g"))
        self.assertIn("já comprado", row())
        self.assertEqual((S.load_config()["reposicao"][0]["desde"], S.load_config()["listas"][0]["comprados"]), (TODAY, [coffee]))
        self.uses("comprei", produto="Café Pilão 500 g")  # outro toque não perde o de antes
        self.assertEqual(self.uses("comprei", produto="café pilão 500 g", desfazer=True), "Desfeita a compra de Café Pilão 500 g: volta a faltar.")
        c = S.load_config()
        self.assertEqual((c["lista"][0]["compras"], c["reposicao"][0]["desde"], c["listas"][0]["comprados"]), (before, "2026-10-19", []))
        self.assertEqual(S.JOURNAL[-1]["tipo"], "reabriu")
        self.assertNotIn("já comprado", row())
        rev = c["rev"]
        self.assertEqual(self.uses("comprei", produto="Café Pilão 500 g", desfazer=True), "Café Pilão 500 g não tem compra de hoje.")
        self.assertEqual(S.load_config()["rev"], rev, "nada mudou, nada gravado")
        # o app reabriu no meio: a compra sai, e a Reposição segue contando de hoje
        self.uses("comprei", produto="Café Pilão 500 g")
        S.BOUGHT_BEFORE.clear()
        self.uses("comprei", produto="Café Pilão 500 g", desfazer=True)
        self.assertEqual((S.load_config()["lista"][0]["compras"], S.load_config()["reposicao"][0]["desde"]), (before, TODAY))
        for in_excess in ({"data": "2026-10-30"}, {"preco_pago": 10}, {"outros": ["Leite integral"]}):
            with self.assertRaisesRegex(S.ToolError, "desfazer vai só com o produto"):
                self.uses("comprei", produto="Café Pilão 500 g", desfazer=True, **in_excess)

    def test_diario_junta_a_gravacao_da_pagina(self):
        """A página abriu antes: a gravação dela (revisão velha) não perde o que o CorrerIA fez."""
        S = self.S
        page = json.loads(json.dumps(S.load_config()))
        self.uses("por_na_lista", produto="Sabonete Dove")
        self.uses("tirar_da_lista", produto="Leite desnatado")
        self.uses("comprei", produto="Leite integral")
        for d in [x for x in S.JOURNAL if x["rev"] > page["rev"]]:
            S.apply_daily(page, d)
        self.assertEqual([i["produto"] for i in page["lista"]], ["Café Pilão 500 g", "Leite integral", "Sabonete Dove"])
        self.assertEqual(page["lista"][1]["compras"], [TODAY])
        self.assertEqual([h["produto"] for h in page["historico"]], ["Leite desnatado"], "o Sabonete sai e o Leite desnatado entra")

    def test_mudar_item_nova_lista_e_cupom(self):
        """A quantidade e o setor, a lista pronta nova e o cupom guardado, com o diário."""
        S = self.S
        page = json.loads(json.dumps(S.load_config()))
        self.assertEqual(self.uses("mudar_item", produto="leite integral", quantidade=3, setor="farmacia"), "Leite integral: 3 unidades, comprar na farmácia.")
        it = S.load_config()["lista"][1]
        self.assertEqual((it["qtd"], it["setor"]), (3, "farmacias"))
        self.uses("mudar_item", produto="Leite integral", quantidade=1)
        self.assertNotIn("qtd", S.load_config()["lista"][1], "1 é o padrão: sai")
        for args, error in (({"produto": "Leite integral"}, "quantidade, setor ou lista"), ({"produto": "Leite integral", "quantidade": 0}, "de 1 a 99"),
                           ({"produto": "Leite integral", "setor": "padaria"}, "mercado, farmacia, petshop ou automatico"),
                           ({"produto": "Leite integral", "lista": "Semanal"}, "listas prontas estão desligadas"), ({"produto": "Leite"}, "mais de um item")):
            with self.assertRaisesRegex(S.ToolError, error):
                self.uses("mudar_item", **args)
        with self.assertRaisesRegex(S.ToolError, "listas prontas estão desligadas"):
            self.uses("nova_lista", nome="Churrasco")
        self.prepares(opcoes={"listas": True}, listas=[{"id": "sem", "nome": "Compra semanal"}])
        page = json.loads(json.dumps(S.load_config()))
        self.assertTrue(self.uses("nova_lista", nome="Churrasco").startswith("Lista pronta criada: Churrasco."))
        self.assertEqual([x["nome"] for x in S.load_config()["listas"]], ["Compra semanal", "Churrasco"])
        with self.assertRaisesRegex(S.ToolError, "Já tem uma lista"):
            self.uses("nova_lista", nome="churrasco")
        self.assertEqual(self.uses("por_na_lista", produto="Picanha", lista="Churrasco"), "Pus Picanha na lista Churrasco. O preço vem na próxima busca do EconomIA.")
        t = self.uses("guardar_cupom", loja="sol", beneficio="15% em carnes", codigo="CARNE15", valido_ate="2026-11-20")
        self.assertEqual(t, "Cupom guardado: Mercado Sol, 15% em carnes (código CARNE15), até 20/11/2026.")
        self.assertIn("15% em carnes", self.uses("cupons"))
        with self.assertRaisesRegex(S.ToolError, "já está guardado"):
            self.uses("guardar_cupom", loja="Mercado Sol", beneficio="15% em carnes", codigo="CARNE15")
        with self.assertRaisesRegex(S.ToolError, "Loja não encontrada: Padaria. As lojas acompanhadas: "):
            self.uses("guardar_cupom", loja="Padaria", beneficio="x")
        for day in ("amanhã", "2027-02-31"):  # Um dia que não existe passava
            with self.assertRaisesRegex(S.ToolError, "valido_ate"):
                self.uses("guardar_cupom", loja="Mercado Sol", beneficio="y", valido_ate=day)
        with self.assertRaisesRegex(S.ToolError, "^Falta a loja. As lojas acompanhadas: "):
            self.uses("guardar_cupom", beneficio="y")
        self.uses("mudar_item", produto="Café Pilão 500 g", setor="mercado", quantidade=2)
        # O Mover para a lista e o Automático do Selecionar
        self.assertEqual(self.uses("mudar_item", produto="Picanha", lista="Compra semanal"), "Picanha: na lista Compra semanal.")
        self.assertEqual(next(i for i in S.load_config()["lista"] if i["produto"] == "Picanha")["listas"], ["sem"], "sai das outras")
        with self.assertRaisesRegex(S.ToolError, "lista vale: Compra semanal, Churrasco"):
            self.uses("mudar_item", produto="Picanha", lista="Feira")
        self.uses("mudar_item", produto="Leite integral", setor="farmacia")
        self.assertEqual(self.uses("mudar_item", produto="Leite integral", setor="automatico"), "Leite integral: onde comprar automático.")
        self.assertNotIn("setor", next(i for i in S.load_config()["lista"] if i["produto"] == "Leite integral"))
        # a página que estava aberta junta tudo ao gravar
        for d in [x for x in S.JOURNAL if x["rev"] > page["rev"]]:
            S.apply_daily(page, d)
        self.assertEqual([x["nome"] for x in page["listas"]], ["Compra semanal", "Churrasco"])
        self.assertEqual(page["cupons_meus"][-1]["beneficio"], "15% em carnes")
        coffee = next(i for i in page["lista"] if i["produto"] == "Café Pilão 500 g")
        self.assertEqual((coffee["qtd"], coffee["setor"]), (2, "mercados"))
        self.assertEqual(next(i for i in page["lista"] if i["produto"] == "Picanha")["listas"], ["sem"])
        self.assertNotIn("setor", next(i for i in page["lista"] if i["produto"] == "Leite integral"))

    # ----- A Reposição (HOJE é 2026-11-02) -----
    RESTOCK = [{"id": "aaaa1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-04-30"},
             {"id": "bbbb2", "nome": "Ração 15 kg", "cada": 30, "unidade": "dia", "desde": "2026-10-20"},
             {"id": "cccc3", "nome": "Vitamina D", "cada": 2, "unidade": "semana", "desde": "2026-10-19", "origem": "cronologia"},
             {"id": "dddd4", "nome": "Pilhas AA", "cada": "muitas", "unidade": "ano", "desde": "2026-11-01", "origem": "inventario"},
             {"nome": "", "cada": 1}, {"id": "eeee5", "nome": "Sem data", "cada": 1}, "torto"]

    def test_reposicao(self):
        self.assertEqual(self.uses("reposicao"), "A Reposição está vazia.")
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)))
        self.assertEqual(self.uses("reposicao").split("\n"), [
            "Reposição (4 itens; 2 para repor).",
            "- Filtro de água: a cada 6 meses; na hora de repor, desde 30/10/2026",
            "- Vitamina D (remédio do CronologIA): a cada 2 semanas; na hora de repor",
            "- Ração 15 kg: a cada 30 dias; volta em 19/11/2026",
            "- Pilhas AA (consumível do InventarIA): a cada 30 dias; volta em 01/12/2026"])
        self.assertEqual(self.S.load_config()["reposicao"], self.RESTOCK, "ler não grava nada")

    def test_1_144_0_a_reposicao_diz_o_mesmo_que_o_agora(self):
        """Dizia «1 na hora de repor», e o Pôr todos do Agora (economia_por_acabando) punha seis: os que vencem em até 7 dias e os que acabam no
        InventarIA não apareciam."""
        rep = [{"id": "r1", "nome": "Café", "cada": 2, "unidade": "semana", "desde": "2026-10-19"},  # hoje
               {"id": "r2", "nome": "Detergente", "cada": 30, "unidade": "dia", "desde": "2026-10-10"},  # 09/11: daqui a 7 dias
               {"id": "r3", "nome": "Arroz", "cada": 1, "unidade": "mes", "desde": "2026-08-15"},  # venceu, e já está na lista
               {"id": "r4", "nome": "Sabonete", "cada": 30, "unidade": "dia", "desde": "2026-10-11"}]  # 10/11: daqui a 8 dias
        self.prepares(reposicao=rep, lista=[{"produto": "Fio dental"}, {"produto": "Arroz"}], repor={"inventario": True})
        with self._cons():
            t = self.uses("reposicao").split("\n")
            rows = [x for x in json.loads(self.uses("agora"))["linhas"] if x["tipo"] != "compras"]
            text = self.uses("por_acabando")
        self.assertEqual(t, [
            "Reposição (4 itens; 2 para repor).",
            "- Arroz: a cada 1 mês; na hora de repor, desde 15/09/2026; já está na lista",
            "- Café: a cada 2 semanas; na hora de repor",
            "- Detergente: a cada 30 dias; volta em 09/11/2026, já no Para repor",
            "- Sabonete: a cada 30 dias; volta em 10/11/2026",
            "Acabando no InventarIA (4): Vitamina D (acabou em 01/10), Pilhas AA (acabou em 25/10), Pasta de polir (acaba hoje), Esponja (acaba em 09/11)."])
        self.assertEqual(len(rows), 6, "o Agora mostra os mesmos 2 + 4")
        self.assertTrue(text.startswith("Pus 6 itens na lista: Café, Detergente, Vitamina D, Pilhas AA, Pasta de polir, Esponja."), text)
        self.prepares(reposicao=[], lista=[], repor={"inventario": True})
        with self._cons([{"nome": "Esponja", "dura_ate": "2026-11-09"}]):
            self.assertEqual(self.uses("reposicao"), "A Reposição está vazia.\nAcabando no InventarIA (1): Esponja (acaba em 09/11).")

    def test_1_144_0_argumento_que_a_ferramenta_nao_tem(self):
        """FA-L02: a IA mandava a quantidade no por_na_lista, o app respondia «Pus …» e a quantidade se perdia. A frase do
        InventarIA e do OdisseIA, com o que vale: a IA corrige na hora."""
        S = self.S
        before = S.load_config()
        for name, a, msg in (("por_na_lista", {"produto": "Leite", "quantidade": 3}, "Argumento desconhecido: quantidade. Valem: produto, lista."),
                             ("lista", {"cor": "azul", "agora": 1}, "Argumento desconhecido: agora, cor. Valem: nenhum."),
                             ("ler_arquivo", {"foto": "x"}, "Argumento desconhecido: foto. Valem: dica, nota."),
                             ("fazer_backup", {"nome": "x"}, "Argumento desconhecido: nome. Valem: nenhum.")):
            with self.subTest(nome=name), self.assertRaises(S.ToolError) as e:
                S.use_tool(name, a, "Claude")
            self.assertEqual(str(e.exception), msg)
        self.assertEqual(S.load_config(), before, "nada foi gravado")
        self.assertIn("lista", self.uses("por_na_lista", produto="Pão de queijo"))

    def test_1_65_agora(self):
        """O agora do Agora do CorrerIA: o que está na hora de repor (e não está na lista) e, 1.97.0, cada item da lista, com quantas unidades e o
        mais barato."""
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)))
        r = json.loads(self.uses("agora"))
        self.assertEqual(r["linhas"], [{"texto": "Filtro de água", "detalhe": "venceu em 30/10", "tom": "hoje", "tipo": "repor"},
                                       {"texto": "Vitamina D", "detalhe": "hora de repor", "tom": "hoje", "tipo": "repor"},
                                       {"texto": "Café Pilão 500 g", "detalhe": "R$ 19,90 · Mercado Sol", "tipo": "compras"},
                                       {"texto": "Leite integral", "tipo": "compras"},
                                       {"texto": "Leite desnatado", "tipo": "compras"}])
        self.assertEqual(r["total"], 5)
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), lista=[{"produto": "Vitamina D"}])
        self.assertEqual(json.loads(self.uses("agora"))["linhas"], [{"texto": "Filtro de água", "detalhe": "venceu em 30/10", "tom": "hoje", "tipo": "repor"},
                                                                    {"texto": "Vitamina D", "tipo": "compras"}], "o que já está na lista sai do Para repor")
        self.prepares(lista=[{"produto": "Leite integral", "qtd": 3}, {"produto": "leite integral"}, {"produto": "Café Pilão 500 g", "qtd": 2}])
        self.assertEqual(json.loads(self.uses("agora")), {"linhas": [{"texto": "Leite integral", "detalhe": "3 unidades", "tipo": "compras"},
                                                                    {"texto": "Café Pilão 500 g", "detalhe": "2 unidades · R$ 39,80 ao todo · Mercado Sol", "tipo": "compras"}],
                                                         "total": 2}, "o mesmo item uma vez só; as unidades e o preço juntos")
        self.prepares(lista=[{"produto": f"Item {k}"} for k in range(45)])
        r = json.loads(self.uses("agora"))
        self.assertEqual((len(r["linhas"]), r["total"], r["linhas"][-1]["texto"]), (40, 45, "Item 39"), "até 40 linhas; o total conta todos")
        self.prepares(lista=[])
        self.assertEqual(json.loads(self.uses("agora")), {"linhas": [], "total": 0})

    # ----- -----
    CONS = [{"nome": "Pilhas AA", "detalhe": "Casa", "dura_ate": "2026-10-25"}, {"nome": "Pasta de polir", "dura_ate": "2026-11-02"},
            {"nome": "Fio dental", "dura_ate": "2026-11-03"}, {"nome": "Esponja", "dura_ate": "2026-11-09"}, {"nome": "Sabão em pó", "dura_ate": "2026-11-10"},
            {"nome": "Sem data"}, {"nome": "Data torta", "dura_ate": "amanhã"}, {"nome": "Vitamina D", "dura_ate": "2026-10-01"}, "torto"]

    def _cons(self, items=None):
        self.S._STORED_CONS.update(t=0.0, itens=None)
        return unittest.mock.patch.object(self.S, "consumiveis_inventaria", return_value={"itens": self.CONS if items is None else items, "aviso": ""})

    def test_1_133_0_o_agora_com_o_que_acaba_no_inventaria(self):
        S = self.S
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), lista=[{"produto": "Fio dental"}], repor={"inventario": True})
        with self._cons() as read:
            r = json.loads(self.uses("agora"))
            self.uses("agora")
        self.assertEqual(read.call_count, 1, "o CorrerIA relê o agora a cada minuto: o InventarIA, de 60 em 60 s")
        self.assertEqual([x for x in r["linhas"] if x["tipo"] != "compras"], [
            {"texto": "Filtro de água", "detalhe": "venceu em 30/10", "tom": "hoje", "tipo": "repor"},
            {"texto": "Vitamina D", "detalhe": "hora de repor", "tom": "hoje", "tipo": "repor"},
            {"texto": "Pilhas AA", "detalhe": "acabou em 25/10 no InventarIA", "tom": "hoje", "tipo": "inventario"},
            {"texto": "Pasta de polir", "detalhe": "acaba hoje no InventarIA", "tom": "hoje", "tipo": "inventario"},
            {"texto": "Esponja", "detalhe": "acaba em 09/11 no InventarIA", "tipo": "inventario"}],
            "a Vitamina D na hora de repor uma vez só; o Fio dental já está na lista; o Sabão em pó acaba daqui a 8 dias")
        self.assertEqual(S._runs_out_txt("2026-11-03", TODAY), "acaba amanhã")
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), lista=[])
        with self._cons() as read:
            self.assertEqual([x["tipo"] for x in json.loads(self.uses("agora"))["linhas"]], ["repor", "repor"], "sem Consumíveis do InventarIA, nada de lá")
        self.assertFalse(read.called)

    def test_1_134_0_o_para_repor_vai_7_dias_antes(self):
        """O agora e o por_acabando levam o vencido, o do dia e o que vence em até 7 dias, o mais atrasado primeiro; nunca antes de um dia da
        contagem."""
        S = self.S
        rep = [{"id": "r1", "nome": "Sabonete", "cada": 30, "unidade": "dia", "desde": "2026-10-11"},  # 10/11: daqui a 8 dias
               {"id": "r2", "nome": "Detergente", "cada": 30, "unidade": "dia", "desde": "2026-10-10"},  # 09/11: daqui a 7 dias
               {"id": "r3", "nome": "Amaciante", "cada": 1, "unidade": "mes", "desde": "2026-10-03"},  # 03/11: amanhã
               {"id": "r4", "nome": "Café", "cada": 2, "unidade": "semana", "desde": "2026-10-19"},  # hoje
               {"id": "r5", "nome": "Arroz", "cada": 1, "unidade": "mes", "desde": "2026-08-15"},  # venceu em 15/09
               {"id": "r6", "nome": "Pão", "cada": 1, "unidade": "semana", "desde": TODAY},  # recomeçou hoje: só daqui a 1 dia
               {"id": "r7", "nome": "Leite", "cada": 1, "unidade": "semana", "desde": "2026-11-01"},  # 08/11, 6 dias antes
               {"id": "r8", "nome": "Banana", "cada": 2, "unidade": "dia", "desde": "2026-11-01"}]  # 03/11: um dia antes
        self.prepares(reposicao=rep, lista=[])
        self.assertEqual(json.loads(self.uses("agora"))["linhas"], [
            {"texto": "Arroz", "detalhe": "venceu em 15/09", "tom": "hoje", "tipo": "repor"},
            {"texto": "Café", "detalhe": "hora de repor", "tom": "hoje", "tipo": "repor"},
            {"texto": "Amaciante", "detalhe": "repor amanhã", "tipo": "repor"},
            {"texto": "Banana", "detalhe": "repor amanhã", "tipo": "repor"},
            {"texto": "Leite", "detalhe": "repor em 08/11", "tipo": "repor"},
            {"texto": "Detergente", "detalhe": "repor em 09/11", "tipo": "repor"}],
            "o Sabonete (8 dias) fica de fora; o Pão, que recomeçou hoje, também")
        self.assertEqual([S.restock_in_now(dict(rep[5], desde=d), TODAY) for d in ("2026-11-01", "2026-10-27", "2026-10-26")], [True, True, True])
        self.assertEqual([S.restock_in_now({"nome": "x", "cada": 1, "unidade": "dia", "desde": d}, TODAY) for d in (TODAY, "2026-11-01", "2026-10-01")],
                         [False, True, True], "o de 1 dia só no dia (ou vencido)")
        self.assertEqual(S.restock_time_state(S.load_config(), TODAY)["state"], 2, "o sensor conta só o que já venceu")
        txt = self.uses("por_acabando", de="reposicao")
        self.assertEqual(txt, "Pus 6 itens na lista: Arroz, Café, Amaciante, Banana, Leite, Detergente. O preço vem na próxima busca do EconomIA.")
        self.assertEqual({r["nome"]: r["desde"] for r in S.load_config()["reposicao"]}["Sabonete"], "2026-10-11", "fora dos 7 dias, a contagem fica")

    def test_1_133_0_com_listas_prontas_o_agora_olha_a_padrao(self):
        """O «já está na lista» do agora é o da lista em que a IA põe: a padrão (como o Agora da tela, com a lista aberta)."""
        all_lists = [{"id": "sem", "nome": "Semanal", "padrao": True}, {"id": "mes", "nome": "Mensal"}]
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), opcoes={"listas": True}, listas=all_lists,
                     lista=[{"produto": "Vitamina D", "listas": ["mes"]}, {"produto": "Filtro de água", "listas": ["sem"]}])
        r = json.loads(self.uses("agora"))
        self.assertEqual([x["texto"] for x in r["linhas"] if x["tipo"] == "repor"], ["Vitamina D"], "na Mensal não é na Semanal, a padrão")
        self.assertEqual(r["linhas"][0]["detalhe"], "hora de repor · já em outra lista")
        self.assertNotIn("precisam_de_atencao", r, "1.144.0: os dois já estão em alguma lista: nada a fazer")

    def test_1_144_0_o_numero_do_agora(self):
        """O número vermelho do Agora: as linhas do Para repor e do Acabando no InventarIA fora de toda lista de compras."""
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), lista=[{"produto": "Fio dental"}], repor={"inventario": True})
        with self._cons():
            r = json.loads(self.uses("agora"))
        self.assertEqual(r["precisam_de_atencao"], 5, "2 para repor e 3 acabando; o Fio dental já está na lista")
        all_lists = [{"id": "sem", "nome": "Semanal", "padrao": True, "comprados": ["filtro de agua"]}, {"id": "mes", "nome": "Mensal"}]
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), opcoes={"listas": True}, listas=all_lists,
                     lista=[{"produto": "Vitamina D", "listas": ["mes"]}, {"produto": "Filtro de água", "listas": ["sem"]}])
        r = json.loads(self.uses("agora"))
        self.assertEqual((r["precisam_de_atencao"], [x["texto"] for x in r["linhas"] if x["tipo"] == "repor"]), (1, ["Filtro de água", "Vitamina D"]),
                         "o comprado nesta rodada, de novo na hora de repor, falta; o da Mensal, não")
        before = json.loads(json.dumps(self.S.load_config()))
        self.assertTrue(self.uses("por_acabando", de="reposicao").startswith("Pus 2 itens na lista Semanal: Filtro de água, Vitamina D."))
        cfg = self.S.load_config()
        self.assertEqual(cfg["listas"][0].get("comprados"), [], "volta a faltar na Semanal, como no Pôr na lista da tela")
        self.assertNotIn("precisam_de_atencao", json.loads(self.uses("agora")))
        self.S.apply_daily(before, {"tipo": "lista", "produto": "Filtro de água", "lista": "sem"})
        self.assertEqual((before["listas"][0]["comprados"], before["lista"][1]["listas"]), ([], ["sem"]), "e na página que gravou com a revisão de antes")

    def test_1_133_0_por_acabando(self):
        S = self.S
        all_lists = [{"id": "sem", "nome": "Semanal", "padrao": True}, {"id": "mes", "nome": "Mensal"}]
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), opcoes={"listas": True}, listas=all_lists, repor={"inventario": True},
                     lista=[{"produto": "Fio dental", "listas": ["sem"]}, {"produto": "Esponja", "listas": ["mes"]}],
                     historico=[{"produto": "Pilhas AA", "compras": ["2026-05-01"], "saiu": "2026-06-01"}])
        page = json.loads(json.dumps(S.load_config()))
        with self._cons():
            txt = self.uses("por_acabando")
        self.assertEqual(txt, "Pus 5 itens na lista Semanal: Filtro de água, Vitamina D, Pilhas AA, Pasta de polir, Esponja. O preço vem na próxima busca do EconomIA.")
        cfg = S.load_config()
        na = {i["produto"]: i.get("listas") for i in cfg["lista"]}
        self.assertEqual((na["Esponja"], na["Fio dental"], na["Pilhas AA"]), (["mes", "sem"], ["sem"], ["sem"]), "a Esponja da Mensal entra também na Semanal")
        self.assertEqual(next(i for i in cfg["lista"] if i["produto"] == "Pilhas AA")["compras"], ["2026-05-01"], "volta do histórico com as compras")
        self.assertEqual({r["nome"]: r["desde"] for r in cfg["reposicao"] if isinstance(r, dict) and r.get("id") in ("aaaa1", "cccc3", "bbbb2")},
                         {"Filtro de água": TODAY, "Vitamina D": TODAY, "Ração 15 kg": "2026-10-20"}, "a contagem recomeça só do que entrou")
        with self._cons():
            self.assertEqual(self.uses("por_acabando"), "Nada para repor nem acabando no InventarIA fora da lista Semanal.")
            self.assertEqual(self.uses("por_acabando", de="reposicao", lista="mensal"), "Nada para repor fora da lista Mensal.", "a contagem já recomeçou")
            self.assertEqual(self.uses("por_acabando", de="inventario", lista="Mensal"), "Pus 4 itens na lista Mensal: Vitamina D, Pilhas AA, Pasta de polir, Fio dental. O preço vem na próxima busca do EconomIA.")
            self.assertEqual(self.uses("por_acabando", de="inventario", lista="Mensal"), "Nada acabando no InventarIA fora da lista Mensal.")
            with self.assertRaisesRegex(S.ToolError, "de vale tudo, reposicao ou inventario"):
                self.uses("por_acabando", de="geladeira")
        # a página com a revisão de antes: o diário refaz com os nomes, sem ler o InventarIA de novo
        page["lista"] = [i for i in page["lista"] if i["produto"] != "Esponja"]  # enquanto isso, a pessoa tirou a esponja na tela
        with self._cons() as read:
            for d in [x for x in S.JOURNAL if x["rev"] > page["rev"]]:
                S.apply_daily(page, d)
        self.assertFalse(read.called)
        self.assertEqual(sorted(i["produto"] for i in page["lista"] if "sem" in (i.get("listas") or [])),
                         ["Esponja", "Filtro de água", "Fio dental", "Pasta de polir", "Pilhas AA", "Vitamina D"])
        self.assertEqual(next(r for r in page["reposicao"] if isinstance(r, dict) and r.get("id") == "aaaa1")["desde"], TODAY)

    def test_1_133_0_por_acabando_sem_listas_prontas_e_sem_o_inventaria(self):
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), lista=[{"produto": "Vitamina D"}])
        with self._cons() as read:
            self.assertEqual(self.uses("por_acabando"), "Pus 1 item na lista: Filtro de água. O preço vem na próxima busca do EconomIA.")
            self.assertEqual(self.uses("por_acabando", de="inventario"), "Nada acabando no InventarIA fora da lista.")
        self.assertFalse(read.called, "sem Consumíveis do InventarIA, o InventarIA nem é lido")

    def test_reposicao_os_meses_pelo_calendario(self):
        nxt = lambda since, n, unit="mes": self.S.restock_next({"desde": since, "cada": n, "unidade": unit})
        self.assertEqual([nxt("2026-01-31", 1), nxt("2026-08-31", 6), nxt("2026-11-15", 2), nxt("2026-12-31", 12), nxt("2024-01-31", 1)],
                         ["2026-02-28", "2027-02-28", "2027-01-15", "2027-12-31", "2024-02-29"])
        self.assertEqual([nxt("2026-12-25", 1, "semana"), nxt("2026-12-25", 10, "dia")], ["2027-01-01", "2027-01-04"])

    def test_repor(self):
        S = self.S
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)))
        rev = S.load_config()["rev"]
        self.assertEqual(self.uses("repor", item="Sabão em pó", a_cada=3, unidade="semanas"), "Pus Sabão em pó na Reposição, a cada 3 semanas: volta em 23/11/2026.")
        c = S.load_config()
        new_item = c["reposicao"][-1]
        self.assertEqual((c["rev"], c["mudou_por"], {k: v for k, v in new_item.items() if k != "id"}),
                         (rev + 1, "CorrerIA", {"nome": "Sabão em pó", "cada": 3, "unidade": "semana", "desde": TODAY}))
        self.assertRegex(new_item["id"], r"^r[0-9a-f]{8}$")
        self.assertEqual(len(c["reposicao"]), 5, "o que não valia (sem nome, sem data) sai ao gravar")
        # o mesmo item com outro intervalo: muda, e o tempo continua de onde estava
        self.assertEqual(self.uses("repor", item="ração 15 KG", a_cada=1, unidade="meses"), "Ração 15 kg agora volta a cada 1 mês: a próxima em 20/11/2026.")
        r = next(x for x in S.load_config()["reposicao"] if x["id"] == "bbbb2")
        self.assertEqual((r["cada"], r["unidade"], r["desde"]), (1, "mes", "2026-10-20"))
        self.assertEqual(self.uses("repor", item="Ração 15 kg", a_cada=1, unidade="mês"), "Ração 15 kg já está na Reposição, a cada 1 mês.")
        self.assertEqual(self.uses("repor", item="Fio dental", a_cada=45), "Pus Fio dental na Reposição, a cada 45 dias: volta em 17/12/2026.", "sem a unidade, dias")
        self.assertEqual(S.load_config()["rev"], rev + 3, "o que não mudou não grava")
        for bad in ({"item": "Fio", "a_cada": 0}, {"item": "Fio", "a_cada": 366}, {"item": "Fio", "a_cada": "x"}, {"item": "Fio", "a_cada": True},
                     {"item": "Fio", "a_cada": 2, "unidade": "anos"}, {"item": "Fio"}):
            with self.assertRaises(S.ToolError) as e:
                self.uses("repor", **bad)
            self.assertEqual(str(e.exception), "a_cada vale de 1 a 365, e unidade, dias, semanas ou meses.", bad)
        with self.assertRaises(S.ToolError):
            self.uses("repor", item="", a_cada=2)
        self.prepares(reposicao=[{"id": f"r{i:04d}", "nome": f"Item {i}", "cada": 1, "unidade": "dia", "desde": TODAY} for i in range(200)])
        with self.assertRaises(S.ToolError) as e:
            self.uses("repor", item="Mais um", a_cada=2)
        self.assertEqual(str(e.exception), "A Reposição chegou a 200 itens.")

    def test_repor_dias(self):
        """O − e o + da linha da Reposição, pelo CorrerIA: o intervalo em dias, de 1 a 365, o tempo de onde estava."""
        S = self.S
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)))
        rev = S.load_config()["rev"]
        self.assertEqual(self.uses("repor_dias", item="Ração 15 kg", dias=3), "Ração 15 kg agora volta a cada 33 dias: a próxima em 22/11/2026.")
        self.assertEqual(self.uses("repor_dias", item="ração 15 KG", dias=-2), "Ração 15 kg agora volta a cada 31 dias: a próxima em 20/11/2026.")
        r = next(x for x in S.load_config()["reposicao"] if x["id"] == "bbbb2")
        self.assertEqual((r["cada"], r["unidade"], r["desde"]), (31, "dia", "2026-10-20"))
        # os meses e as semanas viram dias: 6 meses de 30/04 vão até 30/10 (183 dias)
        self.assertEqual(self.uses("repor_dias", item="Filtro de água", dias=1), "Filtro de água agora volta a cada 184 dias: a próxima em 31/10/2026.")
        self.assertEqual(self.uses("repor_dias", item="Vitamina D", dias=-1), "Vitamina D agora volta a cada 13 dias: a próxima em 01/11/2026.")
        self.assertEqual(next(x for x in S.load_config()["reposicao"] if x["id"] == "cccc3")["origem"], "cronologia", "o de outro app continua dele")
        self.assertEqual(self.uses("repor_dias", item="Vitamina D", dias=-40), "Vitamina D agora volta a cada 1 dia: a próxima em 20/10/2026.", "nunca abaixo de 1")
        self.assertEqual(self.uses("repor_dias", item="Vitamina D", dias=-1), "Vitamina D já volta a cada 1 dia: não fica abaixo disso.")
        self.assertEqual(S.load_config()["rev"], rev + 5, "o que não mudou não grava")
        with self.assertRaises(S.ToolError) as e:
            self.uses("repor_dias", item="Filtro de água", dias=200)
        self.assertIn("vai até 365", str(e.exception))
        for bad in (0, "2", True, 366, -366, None):
            with self.assertRaises(S.ToolError) as e:
                self.uses("repor_dias", item="Ração 15 kg", dias=bad)
            self.assertEqual(str(e.exception), "dias vale de -365 a 365 (sem o zero): os dias a mais, ou a menos com o sinal de menos.", bad)
        with self.assertRaises(S.ToolError) as e:
            self.uses("repor_dias", item="Arroz", dias=1)
        self.assertEqual(str(e.exception), '"Arroz" não está na Reposição. Veja os nomes em economia_reposicao.')

    def test_reposto(self):
        S = self.S
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK)), sync={"ativo": True, "entidade": "todo.compras"})
        self.assertEqual(self.uses("reposto", item="filtro"), "Filtro de água: a contagem recomeçou hoje; volta em 02/05/2027.")
        self.assertEqual(next(x for x in S.load_config()["reposicao"] if x["id"] == "aaaa1")["desde"], TODAY)
        self.assertEqual(self.uses("reposto", item="Filtro de água"), "A contagem de Filtro de água já começou hoje: volta em 02/05/2027.")
        self.assertIn("; 1 para repor)", self.uses("reposicao"))
        for name, msg in (("Arroz", '"Arroz" não está na Reposição. Veja os nomes em economia_reposicao.'),
                          ("a", 'Falta "item": o nome do produto, como "Café Pilão 500 g".')):
            with self.assertRaises(S.ToolError) as e:
                self.uses("reposto", item=name)
            self.assertEqual(str(e.exception), msg)
        self.prepares(reposicao=[dict(self.RESTOCK[0]), dict(self.RESTOCK[0], id="ffff6", nome="Filtro do ar")])
        with self.assertRaises(S.ToolError) as e:
            self.uses("reposto", item="filtro")
        self.assertEqual(str(e.exception), '"filtro" bate com mais de um item: Filtro de água, Filtro do ar. Veja os nomes em economia_reposicao.')

    def test_reposicao_o_diario_junta_a_gravacao_da_pagina(self):
        """A página abriu antes: a gravação dela (revisão velha) não perde o que o CorrerIA fez na Reposição."""
        S = self.S
        self.prepares(reposicao=json.loads(json.dumps(self.RESTOCK[:3])))
        page = json.loads(json.dumps(S.load_config()))
        self.uses("repor", item="Sabão em pó", a_cada=3, unidade="semanas")
        self.uses("reposto", item="Vitamina D")
        self.uses("repor", item="Ração 15 kg", a_cada=45)
        page["reposicao"] = [r for r in page["reposicao"] if r["id"] != "aaaa1"]  # enquanto isso, a pessoa apagou o filtro na tela
        for d in [x for x in S.JOURNAL if x["rev"] > page["rev"]]:
            S.apply_daily(page, d)
        self.assertEqual(sorted((r["nome"], r["cada"], r["unidade"], r["desde"], r.get("origem")) for r in page["reposicao"]),
                         [("Ração 15 kg", 45, "dia", "2026-10-20", None), ("Sabão em pó", 3, "semana", TODAY, None), ("Vitamina D", 2, "semana", TODAY, "cronologia")])
        without = {"lista": []}
        S.apply_daily(without, next(x for x in S.JOURNAL if x["tipo"] == "repor"))
        self.assertEqual([r["nome"] for r in without["reposicao"]], ["Sabão em pó"], "numa configuração sem a Reposição")

    def test_arquivo_para_o_correria(self):
        S = self.S
        S.publish_to_correria()
        with open(S.CORRERIA_FILE, encoding="utf-8") as f:
            a = json.load(f)
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(S.CORRERIA_FILE).st_mode), 0o600)
        self.assertEqual({k: a[k] for k in ("app", "nome", "ferramentas")}, {"app": "economia", "nome": "EconomIA", "ferramentas": "/api/integracao/ferramentas"})
        self.assertEqual(a["versao"], S.Panel.server_version.split("/")[1])
        self.assertTrue(a["url"].startswith("http://") and a["url"].endswith(f":{S.PORT}"), a["url"])
        self.assertGreaterEqual(len(a["chave"]), 32)
        self.assertNotIn("rota", a, "sem conversa pela IA daqui: só as ferramentas")
        key = a["chave"]
        S.publish_to_correria()
        with open(S.CORRERIA_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["chave"], key, "a chave fica guardada")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(S.CORRERIA_KEY).st_mode), 0o600)
        os.environ["OFERTAS_URL_INTERNA"] = "http://economia.local:8099/"
        try:
            self.assertEqual(S.own_address("OFERTAS_URL_INTERNA", S.PORT), ("http://economia.local:8099", None))
        finally:
            os.environ.pop("OFERTAS_URL_INTERNA")
        self.config(correria=False)
        S.publish_to_correria()
        self.assertFalse(os.path.exists(S.CORRERIA_FILE), "desligado: o arquivo some")
        S.publish_to_correria()  # desligado e sem arquivo: nada
        S.SHARE = S.CORRERIA_FILE = "/proc/nao-pode/correria.json"
        self.config(correria=True)
        S.publish_to_correria()
        self.assertTrue(any("CorrerIA: não consegui gravar" in m for m in self.log))

    def file(self):
        with open(self.S.CORRERIA_FILE, encoding="utf-8") as f:
            return json.load(f)

    def test_1_79_novos_e_tela(self):
        """O correria.json diz o que dá para criar aqui (`novos`) e o endereço da tela
        (`tela`, o X-Ingress-Path), e é gravado de novo quando um dos dois muda."""
        S = self.S
        ITEM, REP = {"tipo": "item", "nome": "Item", "ic": "shopping-cart"}, {"tipo": "reposicao", "nome": "Reposição", "ic": "repeat"}
        a = self.file()
        self.assertEqual(a["novos"], [ITEM, REP], "o item da lista de compras e a Nova reposição, na ordem da tela")
        self.assertNotIn("tela", a, "o app nunca aberto desde que instalou: sem a chave")
        self.assertIsNone(S.read_screen())
        # as listas prontas ligadas sem lista nenhuma: sem lista aberta, nada entra; o arquivo muda sozinho ao gravar
        self.config(correria=True, opcoes={"listas": True}, listas=[])
        self.assertEqual(self.file()["novos"], [REP])
        self.config(correria=True, opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Compra semanal"}])
        self.assertEqual(self.file()["novos"], [ITEM, REP])
        # gravar sem mudar o que dá para criar não grava o arquivo de novo
        wrote = []
        with unittest.mock.patch.object(S, "publish_to_correria", side_effect=lambda cfg=None: wrote.append(cfg)):
            self.config(correria=True, opcoes={"listas": True}, listas=[{"id": "l1", "nome": "Compra semanal"}, {"id": "l2", "nome": "Mensal"}])
            self.assertEqual(wrote, [], "os mesmos novos: o arquivo fica")
            self.config(opcoes={"listas": False}, correria=False)
            self.assertEqual(len(wrote), 1, "desligado: o arquivo some")
        # o endereço da tela: só o do ingress, sem a barra do fim, guardado com 600 e no arquivo
        self.config(correria=True)
        for bad in (None, "", "/api/hassio_ingress/curto", "/outra/coisa/abcdefghij", "/api/hassio_ingress/abc def ghi1"):
            S.note_screen(bad)
        self.assertIsNone(S.SCREEN["caminho"])
        self.assertFalse(os.path.exists(S.SCREEN_PATH))
        S.note_screen("/api/hassio_ingress/Tok3n_de-Teste/")
        self.assertEqual(self.file()["tela"], "/api/hassio_ingress/Tok3n_de-Teste")
        with open(S.SCREEN_PATH, encoding="utf-8") as f:
            self.assertEqual(f.read(), "/api/hassio_ingress/Tok3n_de-Teste")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(S.SCREEN_PATH).st_mode), 0o600)
        self.assertEqual(S.read_screen(), "/api/hassio_ingress/Tok3n_de-Teste", "depois de reiniciar, o mesmo endereço")
        with unittest.mock.patch.object(S, "publish_to_correria") as pub:
            S.note_screen("/api/hassio_ingress/Tok3n_de-Teste")
            pub.assert_not_called()
            S.note_screen("/api/hassio_ingress/OutroToken99")
            pub.assert_called_once_with()
        self.assertEqual(S.read_screen(), "/api/hassio_ingress/OutroToken99", "o token novo (uma instalação nova) fica guardado")
        # um tela.txt mexido à mão: fica de fora
        with open(S.SCREEN_PATH, "w", encoding="utf-8") as f:
            f.write("https://fora.exemplo/x")
        self.assertIsNone(S.read_screen())
        # sem poder guardar o tela.txt: o endereço vai assim mesmo para o correria.json, e o log diz
        S.SCREEN_PATH = os.path.join(S.CORRERIA_FILE, "tela.txt")  # dentro de um arquivo: não dá para gravar
        S.note_screen("/api/hassio_ingress/TerceiroToken")
        self.assertEqual(self.file()["tela"], "/api/hassio_ingress/TerceiroToken")
        self.assertTrue(any("não consegui guardar o endereço da tela" in m for m in self.log))

    def test_1_133_0_bordas_das_ferramentas(self):
        """A cobertura (o CI pede 97% das linhas): os cantos das ferramentas que os outros testes não passam."""
        S = self.S
        # o item da lista guardado só como texto (de uma versão antiga): o tirar e o mudar viram o formato de hoje
        cfg = {"lista": ["Arroz de Exemplo", {"produto": "Feijão de Exemplo"}], "historico": []}
        text, mud = S._tool_remove({"produto": "Arroz de Exemplo"}, cfg, {})
        self.assertTrue(text.startswith("Tirei Arroz de Exemplo da lista.") and mud["tipo"] == "saiu")
        self.assertEqual([h["produto"] for h in cfg["historico"]], ["Arroz de Exemplo"])
        cfg = {"lista": ["Arroz de Exemplo"]}
        S._tool_change({"produto": "Arroz de Exemplo", "quantidade": 2}, cfg, {})
        self.assertEqual((cfg["lista"][0]["produto"], cfg["lista"][0].get("qtd")), ("Arroz de Exemplo", 2))
        # a lista nova: sem nome, recusa; a padrão nova tira o selo da de antes
        cfg = {"opcoes": {"listas": True}, "listas": [{"id": "semanal", "nome": "Semanal", "padrao": True}, "torta"]}
        with self.assertRaisesRegex(S.ToolError, "Falta o nome da lista"):
            S._tool_new_list({"nome": "  "}, cfg, {})
        S._tool_new_list({"nome": "Churrasco", "padrao": True}, cfg, {})
        self.assertEqual([x.get("padrao") for x in cfg["listas"] if isinstance(x, dict)], [None, True])
        # o cupom sem o benefício
        with self.assertRaisesRegex(S.ToolError, "Falta o beneficio"):
            self.uses("guardar_cupom", loja="Mercado Sol", beneficio="  ")
        # as cotas: o SerpApi com e sem a conta do mês
        with unittest.mock.patch.object(S, "serpapi_key", return_value="chave-de-exemplo"), \
                unittest.mock.patch.object(S, "serpapi_account", autospec=True, return_value={"mes": 250, "usadas": 10, "restam": 240}):
            self.assertEqual(json.loads(S._tool_quotas({}, {}, {}))["apis"][0], {"nome": "SerpApi", "periodo": "mes", "usadas": 10, "limite": 250, "restam": 240, "real": True})
        with unittest.mock.patch.object(S, "serpapi_key", return_value="chave-de-exemplo"), unittest.mock.patch.object(S, "serpapi_account", autospec=True, return_value=None):
            self.assertIsNone(json.loads(S._tool_quotas({}, {}, {}))["apis"][0]["limite"])
        # o que vem torto do arquivo das ofertas fica de fora
        self.assertEqual(S._similar_on_list("  ", [(0, "Arroz")]), [])
        crooked = {"categorias": ["torta", {"id": "online", "lojas": [{"rede": "ml"}]}]}
        self.assertEqual(S._stores_with_place({}, crooked), {})
        self.assertEqual(S._live_offers({}, crooked)[0], [])
        # o tipo da foto pelos primeiros bytes
        self.assertEqual((S._photo_bytes_type(b"\x89PNG\r\n\x1a\n"), S._photo_bytes_type(b"GIF89a....")), ("image/png", "image/gif"))


class ToolsViaAPI(Server):
    def key(self):
        with open(os.path.join(self.folder, "share", "correria.json"), encoding="utf-8") as f:
            return json.load(f)["chave"]

    def tool_def(self, method="GET", body=None, key=None):
        hdr = {"Authorization": "Bearer " + (key if key is not None else self.key()), "X-App": "CorrerIA"}
        return self.asks(method, "/api/integracao/ferramentas", body, hdr=hdr)

    def test_rota(self):
        st, d = self.asks("GET", "/api/integracao/ferramentas")
        self.assertEqual((st, d["erro"]), (401, "Chave inválida ou CorrerIA desligado no EconomIA."))
        self.config(lista=[{"produto": "Café Pilão 500 g", "compras": []}], correria=True)
        self.assertTrue(os.path.exists(os.path.join(self.folder, "share", "correria.json")), "ligar grava o arquivo")
        self.assertEqual(self.tool_def(key="errada")[0], 401)
        self.assertEqual(self.asks("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Basic x"})[0], 401)
        st, d = self.tool_def()
        self.assertEqual(st, 200)
        # A rota do cartão Combustível (sem CEP na cidade guardada, só diz o que falta ou o que há)
        self.S.fuel_city = lambda cfg=None: ("Exemplópolis", "ES")
        st, c = self.asks("GET", "/api/combustivel")
        self.assertEqual((st, c["cidade"], c["produtos"], c["buscando"]), (200, "Exemplópolis", [], False))
        # 40, com o economia_preco_bom (o Esse preço está bom? vai pela IA de pesquisar: com o Usar IA, sem depender do Gemini do CorrerIA)
        self.assertEqual(len(d["ferramentas"]), 42)  # Sem as duas das listas prontas, que começam desligadas; Com a como_usar; Com a por_acabando; Com a promocoes; Com o carrinho; Com a repor_dias; Com a cep; Com a escolher_marca; Com a avaliar_produto; Com a indicadores; com a cotas
        self.assertIn("economia_lista", d["instrucoes"])
        st, d = self.tool_def("POST", {"nome": "por_na_lista", "argumentos": {"produto": "Pão de forma"}, "pessoa": {"id": "p1", "nome": "Ana"}, "cliente": "Claude"})
        self.assertEqual((st, d), (200, {"texto": "Pus Pão de forma na lista. O preço vem na próxima busca do EconomIA."}))
        st, est = self.asks("GET", "/api/estado")
        self.assertEqual([i["produto"] for i in est["config"]["lista"]], ["Café Pilão 500 g", "Pão de forma"])
        self.assertEqual(est["config"]["mudou_por"], "CorrerIA")
        self.assertEqual((est["correria"]["ligada"], est["correria"]["ultimo"]["app"], est["correria"]["ultimo"]["nome"]), (True, "Claude", "por_na_lista"))
        # O agora (o Agora do CorrerIA pede a cada minuto) não conta como uso
        st, d = self.tool_def("POST", {"nome": "agora", "cliente": "CorrerIA"})
        # Cada item da lista, no lugar do «Lista de compras · 2 itens»
        self.assertEqual((st, json.loads(d["texto"])["linhas"]), (200, [{"texto": "Café Pilão 500 g", "tipo": "compras"}, {"texto": "Pão de forma", "tipo": "compras"}]))
        self.assertEqual(self.asks("GET", "/api/estado")[1]["correria"]["ultimo"]["nome"], "por_na_lista")
        st, d = self.tool_def("POST", {"nome": "lista"})
        self.assertIn("- Pão de forma: sem preço na última busca", d["texto"])
        self.assertEqual(self.tool_def("POST", {"nome": "apagar_tudo"})[0], 404)
        st, d = self.tool_def("POST", {"nome": "tirar_da_lista", "argumentos": {"produto": "Abacaxi"}})
        self.assertEqual(st, 400)
        self.assertIn("não está na lista", d["erro"])
        self.assertEqual(self.tool_def("POST", [1, 2])[0], 400)
        # a página gravou com a revisão de antes: junta o que o CorrerIA fez
        old_rev = est["config"]["rev"] - 1
        st, d = self.asks("PUT", "/api/config", dict(est["config"], rev=old_rev, lista=[{"produto": "Café Pilão 500 g", "compras": []}], mudou_por=None))
        self.assertEqual((st, d["mesclado"]), (200, True))
        self.assertIn("Pão de forma", [i["produto"] for i in d["config"]["lista"]])
        # A Reposição pela rota, e a página com a revisão de antes junta também
        before = d["config"]
        st, d = self.tool_def("POST", {"nome": "repor", "argumentos": {"item": "Filtro de água", "a_cada": 6, "unidade": "meses"}, "cliente": "WhatsApp"})
        self.assertEqual(st, 200)
        self.assertIn("Pus Filtro de água na Reposição, a cada 6 meses", d["texto"])
        st, d = self.tool_def("POST", {"nome": "repor", "argumentos": {"item": "Filtro de água", "a_cada": 900}})
        self.assertEqual((st, d["erro"]), (400, "a_cada vale de 1 a 365, e unidade, dias, semanas ou meses."))
        self.assertIn("- Filtro de água: a cada 6 meses; volta em", self.tool_def("POST", {"nome": "reposicao"})[1]["texto"])
        st, d = self.asks("PUT", "/api/config", dict(before, mudou_por=None))
        self.assertEqual((st, d["mesclado"], [r["nome"] for r in d["config"]["reposicao"]]), (200, True, ["Filtro de água"]))
        self.assertNotIn("mudou_por", d["config"], "gravado pela página: o aviso some")
        # Um pedido da tela pelo ingress (o cabeçalho X-Ingress-Path) põe o endereço dela no correria.json e no tela.txt
        self.assertEqual(self.asks("GET", "/api/estado", hdr={"X-Ingress-Path": "/api/hassio_ingress/TokenDaTela1"})[0], 200)
        with open(os.path.join(self.folder, "share", "correria.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["tela"], "/api/hassio_ingress/TokenDaTela1")
        with open(os.path.join(self.folder, "tela.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "/api/hassio_ingress/TokenDaTela1")
        # O cabeçalho novo do Home Assistant vale quando o de sempre não vem
        for hdr, is_valid in (({"X-Ingress-Path": "/api/hassio_ingress/TokenDaTela1", "X-Forwarded-Prefix": "/api/hassio_ingress/Outro"}, "TokenDaTela1"),
                          ({"X-Forwarded-Prefix": "/api/hassio_ingress/TokenDaTela2"}, "TokenDaTela2")):
            self.assertEqual(self.asks("GET", "/api/estado", hdr=hdr)[0], 200)
            with open(os.path.join(self.folder, "tela.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "/api/hassio_ingress/" + is_valid)
        # desligar: o arquivo some e a rota fecha
        self.config(correria=False)
        self.assertFalse(os.path.exists(os.path.join(self.folder, "share", "correria.json")))
        self.assertEqual(self.asks("GET", "/api/integracao/ferramentas", hdr={"Authorization": "Bearer x"})[0], 401)
