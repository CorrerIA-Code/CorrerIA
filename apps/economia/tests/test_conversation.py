"""Conversa com a IA (o balão ao lado do microfone): só tarefa de IA (nunca um assistente de conversa, que mexe na casa),
o que vai para a IA (data, tela, casa, lista com preços, histórico, ofertas e cupons das lojas acompanhadas), a resposta
em JSON ou em texto solto, as ações sugeridas conferidas com a lista, IA desligada, erros, o uso contado como Conversa
e a rota POST /api/chat."""
import json

from support import CEP, Scenario, category
from fake_ha import Err
from test_api_flows import Server

TODAY = "2026-11-02"  # segunda-feira

OFFERS = {"versao": 2, "gerado_em": "2026-11-01T09:00:00-03:00", "categorias": [
    category("mercados", [("sol", "Mercado Sol", 1.0), ("lua", "Mercado Lua", 1.5), ("longe", "Mercado Longe", 9.0)],
              offers=[{"id": "g1", "rede": "sol", "produto": "Picanha kg", "preco_normal": 89.9, "preco_oferta": 59.9, "tipo": "promo"},
                       {"id": "g2", "rede": "sol", "produto": "Arroz 5 kg", "preco_normal": 30.0, "preco_oferta": 27.0, "tipo": "promo"},
                       {"id": "a1", "rede": "lua", "produto": "Cerveja lata", "preco_normal": 4.0, "preco_oferta": 2.0, "tipo": "clube"},
                       {"id": "a2", "rede": "lua", "produto": "Oferta escondida", "preco_normal": 10.0, "preco_oferta": 1.0},
                       {"id": "l1", "rede": "longe", "produto": "Oferta de longe", "preco_normal": 10.0, "preco_oferta": 1.0}],
              coupons=[{"rede": "sol", "codigo": "VALE10", "beneficio": "R$ 10 de desconto", "condicao": "acima de R$ 150",
                       "valido_ate": "2026-11-30", "status": "confirmado"},
                      {"rede": "sol", "codigo": "VELHO", "beneficio": "Cupom vencido", "valido_ate": "2026-10-01", "status": "confirmado"},
                      {"rede": "lua", "codigo": "TALVEZ", "beneficio": "Cupom sem confirmar", "status": "pendente"}])],
    "lista": [{"produto": "Café Pilão 500 g", "precos": {"sol": 19.9, "lua": 21.5}},
              {"produto": "Leite integral", "precos": {}}]}


def list_cfg():
    return [{"produto": "Café Pilão 500 g", "compras": ["2026-10-05", "2026-10-19"]}, {"produto": "Leite integral"},
            {"produto": "Detergente Ypê 500 ml"}]


class Conversation(Scenario):
    def setUp(self):
        super().setUp()
        self.S.today_br = lambda: TODAY

    def prepares(self, **kw):
        cfg = dict(categorias=["mercados"], raio_km=2, lista=list_cfg(), clubes=["lua"], ocultas=["a2"],
                   perfil={"adultos": 2, "criancas": 1, "bebes": 0, "pets": {"gato": 1}, "restricoes": ["lactose"]},
                   historico=[{"produto": "Papel higiênico 12 rolos", "compras": ["2026-09-01", "2026-10-01"], "saiu": "2026-10-02"},
                              {"produto": "Sabonete", "compras": ["2026-08-01"], "saiu": "2026-08-02"},
                              {"produto": "Nunca comprado", "compras": [], "saiu": "2026-08-02"}],
                   cupons_meus=[{"id": "m1", "rede": "sol", "beneficio": "20% em Colgate", "valido_ate": "2026-12-01"}])
        cfg.update(kw)
        self.config(**cfg)
        self.offers(OFFERS)

    def conversation(self, *texts, screen="lista"):
        msgs = [{"de": "ia" if i % 2 else "eu", "texto": t} for i, t in enumerate(texts)]
        return self.S.talk({"mensagens": msgs, "tela": screen})

    def test_a_resposta_comprida_sai_inteira(self):
        """A lista de cem itens parava no meio de uma palavra, sem dizer que havia mais."""
        whole = "\n".join(f"- Produto de exemplo número {i}: o mais barato está no mercado do bairro, até domingo" for i in range(1, 101))
        self.ha.task_ai("ai_task.fotos", "Fotos")
        self.ha.ai_answers("Conversa", {"resposta": whole, "acoes": []})
        self.prepares()
        self.assertEqual(self.conversation("liste todos os preços")["resposta"], whole)

    # ----- qual IA -----
    def test_so_tarefa_de_ia_nunca_assistente_de_conversa(self):
        S, ha = self.S, self.ha
        ha.task_ai("ai_task.fotos", "Fotos")
        ha.task_ai("ai_task.busca", "Busca")
        ha.task_ai("ai_task.velha", "Velha")
        ha.agent("conversation.gemini", "Gemini")
        ha.ai_answers("Conversa", {"resposta": "Oi!", "acoes": []})
        self.prepares()
        self.assertEqual(S.conversation_ai(), "", "sem escolha: a tarefa de IA preferida do HA")
        self.conversation("oi")
        self.assertNotIn("entity_id", ha.ai_calls[-1])
        # A IA Para conversar; a de fotos e a de pesquisar ficam com o que é delas
        self.prepares(ia={"fotos": "ai_task.fotos", "busca": "ai_task.busca"})
        self.assertEqual(S.conversation_ai(), "", "a de fotos e a de pesquisar não conversam: a preferida do HA")
        self.prepares(ia={"conversa": "ai_task.velha", "fotos": "ai_task.fotos", "busca": "ai_task.busca"})
        self.assertEqual((S.conversation_ai(), S.chosen_ai("fotos"), S.chosen_ai("busca")), ("ai_task.velha", "ai_task.fotos", "ai_task.busca"))
        self.prepares(ia={"conversa": "ai_task.velha"})
        self.assertEqual((S.chosen_ai("fotos"), S.chosen_ai("busca")), ("ai_task.velha", "ai_task.velha"), "vazias: a de conversar")
        self.prepares(ia={"conversa": "conversation.gemini", "fotos": "", "busca": "conversation.gemini"})
        self.assertEqual(S.conversation_ai(), "", "só assistentes de conversa: nenhum deles")
        self.assertEqual((S.chosen_ai("busca"), S.chosen_ai("fotos")), ("conversation.gemini", ""), "o assistente só pesquisa")
        self.assertEqual(self.conversation("oi")["resposta"], "Oi!")
        self.assertEqual(ha.requests_of("/services/conversation/process"), [], "a conversa nunca vai para um assistente que mexe na casa")
        self.assertEqual(ha.ai_calls[-1]["task_name"], "EconomIA: Conversa por chat")

    # ----- o que vai para a IA -----
    def test_a_quantidade_de_cada_item(self):
        """O item com mais de uma unidade vai com a quantidade, na conversa e nas ferramentas do CorrerIA."""
        S = self.S
        self.prepares()
        cfg = S.load_config()
        cfg["lista"][0]["qtd"] = 3
        S.write_config(cfg)
        name = S.name_of_item(cfg["lista"][0])
        self.assertIn(f"- 3 × {name}; ", S.chat_context("lista"))
        self.assertIn(f"- 3 × {name}: ", S._tool_list({}, S.load_config(), S.read_json(S.OFFERS, {})))

    def test_o_contexto_da_tela_e_dos_dados(self):
        S = self.S
        self.prepares()
        t = S.chat_context("lista")
        self.assertIn("Hoje é segunda, 02/11/2026.", t)
        self.assertIn("Tela aberta no EconomIA: Agora.", t)
        self.assertIn("Preços da última busca, de 01/11/2026.", t)
        self.assertIn("Casa: 2 adulto(s); 1 criança(s) e 0 bebê(s); pets: 1 gato; ninguém da casa come: lactose.", t)
        self.assertIn("Participa dos clubes de desconto: Mercado Lua.", t)
        self.assertIn("Lista de compras (3 itens):", t)
        self.assertNotIn("Reposição", t, "sem nada na Reposição, nada sobre ela")
        # A Reposição (HOJE é 02/11/2026): o que está na hora primeiro
        cfg = S.load_config()
        cfg["reposicao"] = [{"id": "aaaa1", "nome": "Ração 15 kg", "cada": 30, "unidade": "dia", "desde": "2026-10-20"},
                            {"id": "bbbb2", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2026-04-30"}]
        r = S.chat_context("lista", cfg)
        self.assertIn("Reposição, o que a casa compra de tempos em tempos (1 para repor):\n- Filtro de água: a cada 6 meses; na hora de repor, desde 30/10/2026\n- Ração 15 kg: a cada 30 dias; volta em 19/11/2026", r)
        self.assertIn("- Café Pilão 500 g; mais barato no Mercado Sol por R$ 19,90 (também Mercado Lua R$ 21,50); comprado 2 vezes, "
                      "a última em 19/10/2026, costuma comprar a cada 14 dias", t)
        self.assertIn("- Leite integral; sem preço na última busca", t)
        self.assertIn("Já comprou e não está na lista: Papel higiênico 12 rolos (2x, a última em 01/10/2026); Sabonete (1x, a última em 01/08/2026).", t)
        self.assertNotIn("Nunca comprado", t, "do histórico, só o que já foi comprado")
        offers = t[t.index("Ofertas das lojas"):t.index("Cupons válidos")]
        self.assertIn("(3; as de maior desconto)", offers)
        self.assertLess(offers.index("Cerveja lata"), offers.index("Picanha kg"), "a de maior desconto primeiro")
        self.assertIn("- Cerveja lata, no Mercado Lua: R$ 2,00 (era R$ 4,00, 50% menos) com o clube da loja", offers)
        self.assertIn("- Arroz 5 kg, no Mercado Sol: R$ 27,00 (era R$ 30,00, 10% menos)", offers)
        self.assertNotIn("escondida", t, "a oferta que a pessoa escondeu não vai")
        self.assertNotIn("de longe", t, "nem a de loja longe")
        self.assertIn("- Mercado Sol: R$ 10 de desconto (código VALE10) (acima de R$ 150) até 30/11/2026", t)
        self.assertIn("- Mercado Sol: 20% em Colgate até 01/12/2026, guardado pela pessoa", t)
        self.assertNotIn("vencido", t)
        self.assertNotIn("sem confirmar", t)
        self.assertIn("Tela aberta no EconomIA: Ofertas.", S.chat_context("ofertas"))
        self.assertIn("Tela aberta no EconomIA: Agora.", S.chat_context("outra"), "tela desconhecida: a lista")

    def test_quantas_ofertas_e_itens_vao(self):
        S = self.S
        many_list = [{"id": f"o{i}", "rede": "sol", "produto": f"Produto {i:02d}", "preco_normal": 100.0, "preco_oferta": 100.0 - i}
                  for i in range(1, 51)]
        of = json.loads(json.dumps(OFFERS))
        of["categorias"][0]["ofertas"] = many_list
        self.config(categorias=["mercados"], lista=[{"produto": f"Item {i}"} for i in range(90)])
        self.offers(of)
        item_list = S.chat_context("lista")
        self.assertEqual(item_list.count("- Produto "), 15, "fora da tela Ofertas, as 15 de maior desconto")
        self.assertIn("- Produto 50,", item_list)
        self.assertEqual(S.chat_context("ofertas").count("- Produto "), 40, "na tela Ofertas, 40")
        self.assertEqual(item_list.count("- Item "), 80)
        self.assertIn("- e mais 10 itens", item_list)
        self.config(categorias=["mercados"], lista=[])
        self.offers({"categorias": []})
        empty = S.chat_context("lista")
        self.assertIn("A lista de compras está vazia.", empty)
        self.assertNotIn("Ofertas das lojas", empty)
        self.assertNotIn("Preços da última busca", empty)

    def test_lojas_totais_mais_precos_e_listas_prontas(self):
        """A Conversa vê as lojas acompanhadas (com a distância), o total da lista em cada loja física (o Roteiro), até 6 preços por item e, com as
        listas prontas ligadas, em qual lista está cada item."""
        S = self.S
        self.prepares(listas=[{"id": "sem", "nome": "Compra semanal"}], opcoes={"listas": True},
                     lista=[{"produto": "Café Pilão 500 g", "listas": ["sem"]}, {"produto": "Leite integral"}])
        t = S.chat_context("lista")
        self.assertIn("Lojas acompanhadas: Mercado Sol (mercado, 1,0 km); Mercado Lua (mercado, 1,5 km).", t)
        self.assertIn("Total da lista em cada loja física (os itens com preço nela, de 2;", t)
        self.assertIn("- Mercado Sol: 1 item, R$ 19,90, R$ 0,80 a menos que a média", t)
        self.assertIn("Listas prontas: Compra semanal.", t)
        self.assertIn("- Café Pilão 500 g; em Compra semanal; mais barato no Mercado Sol", t)
        self.assertIn("- Leite integral; sem lista;", t)
        self.assertNotIn("Mercado Longe", t, "só as acompanhadas (a de longe fica fora do raio)")

    def test_a_ia_nao_ve_as_ofertas_que_a_tela_esconde(self):
        """As ofertas que a tela põe em Escondidas (bebê sem crianças, pet sem pets ou de outro bicho, uma etiqueta de Nunca mostrar, uma restrição)
        também ficam fora da Conversa e das ferramentas do CorrerIA."""
        S = self.S
        of = json.loads(json.dumps(OFFERS))
        of["categorias"][0]["ofertas"] = [
            {"id": "b1", "rede": "sol", "produto": "Fralda P", "preco_normal": 80.0, "preco_oferta": 40.0, "tags": ["bebe"]},
            {"id": "c1", "rede": "sol", "produto": "Ração de cachorro", "preco_normal": 80.0, "preco_oferta": 40.0, "tags": ["pet", "cachorro"]},
            {"id": "c2", "rede": "sol", "produto": "Areia de gato", "preco_normal": 30.0, "preco_oferta": 20.0, "tags": ["pet", "gato"]},
            {"id": "q1", "rede": "sol", "produto": "Queijo prato", "preco_normal": 50.0, "preco_oferta": 30.0, "tags": ["lactose"]},
            {"id": "v1", "rede": "sol", "produto": "Vinho tinto", "preco_normal": 50.0, "preco_oferta": 30.0, "tags": ["alcool"]},
            {"id": "e1", "rede": "sol", "produto": "Energético 473 ml", "preco_normal": 10.0, "preco_oferta": 5.0},
            {"id": "g2", "rede": "sol", "produto": "Arroz 5 kg", "preco_normal": 30.0, "preco_oferta": 27.0}]
        self.config(categorias=["mercados"], lista=[], perfil={"adultos": 2, "criancas": 0, "bebes": 0, "pets": {"gato": 1},
                    "restricoes": ["lactose"], "nunca": ["alcool"], "nunca_produtos": ["energético"]})
        self.offers(of)
        t = S.chat_context("ofertas")
        self.assertIn("Ofertas das lojas acompanhadas (2;", t)
        self.assertIn("Areia de gato", t)
        self.assertIn("Arroz 5 kg", t)
        for outside in ("Fralda", "Ração de cachorro", "Queijo", "Vinho", "Energético"):
            self.assertNotIn(outside, t)
        alive, _ = S._live_offers(S.load_config(), S.read_json(S.OFFERS, {}))
        self.assertEqual(sorted(o["id"] for o in alive), ["c2", "g2"], "as ferramentas do CorrerIA também")
        # com um bebê na casa e um cachorro, aparecem
        self.config(categorias=["mercados"], lista=[], perfil={"adultos": 2, "criancas": 0, "bebes": 1, "pets": ["cachorro"]})
        t = S.chat_context("ofertas")
        self.assertIn("Fralda P", t)
        self.assertIn("Ração de cachorro", t)
        self.assertNotIn("Areia de gato", t, "só um cachorro: a de gato não")

    def test_a_oferta_vencida_nao_vai_e_o_cupom_guardado_sempre_vai(self):
        import copy
        of = copy.deepcopy(OFFERS)
        cat = of["categorias"][0]
        cat["ofertas"] += [dict(cat["ofertas"][0], id="v1", produto="Biscoito Vencido 200 g", valido_ate="2026-11-01"),
                           dict(cat["ofertas"][0], id="v2", produto="Biscoito de Hoje 200 g", valido_ate=TODAY)]
        cat["cupons"] = [{"rede": "sol", "status": "confirmado", "beneficio": f"Desconto {i}", "codigo": f"COD{i}"} for i in range(15)]
        self.prepares()
        self.offers(of)
        t = self.S.chat_context("ofertas")
        self.assertNotIn("Biscoito Vencido", t, "a oferta que já acabou ia para a IA como se valesse, sem a data")
        self.assertIn("Biscoito de Hoje", t)
        self.assertIn("20% em Colgate", t, "com muitos cupons das lojas, o que a pessoa guardou ficava de fora")
        self.assertIn("Cupons válidos (16):", t)

    def test_o_cupom_vale_ate_o_ultimo_dia(self):
        """O da loja e o que a pessoa guardou: o que vence hoje ainda vale; o de ontem, não."""
        import copy
        of = copy.deepcopy(OFFERS)
        of["categorias"][0]["cupons"] = [{"rede": "sol", "status": "confirmado", "beneficio": f"Da loja {d}", "valido_ate": d} for d in ("2026-11-01", TODAY)]
        self.config(categorias=["mercados"], lista=[], cupons_meus=[{"id": d, "rede": "sol", "beneficio": f"Guardado {d}", "valido_ate": d} for d in ("2026-11-01", TODAY)])
        self.offers(of)
        self.assertEqual([k["beneficio"] for k in self.S._live_offers(self.S.load_config(), of)[1]], [f"Da loja {TODAY}", f"Guardado {TODAY}"])

    def test_cupons_e_historico_cortados_dizem_quantos(self):
        S = self.S
        hist = [{"produto": f"Coisa {i:02d}", "compras": ["2026-10-01"], "saiu": "2026-10-02"} for i in range(20)]
        coupons = [{"id": f"m{i}", "rede": "sol", "beneficio": f"Cupom {i}", "valido_ate": "2026-12-01"} for i in range(12)]
        self.config(categorias=["mercados"], lista=[], historico=hist, cupons_meus=coupons)
        self.offers(OFFERS)
        t = S.chat_context("lista")
        self.assertIn("; e mais 5.", t)
        self.assertIn("Cupons válidos (13):", t)

    def test_clipe_foto_ou_pdf_vai_junto(self):
        """Tirar foto, Escolher fotos ou Escolher arquivo: o arquivo vai junto para a IA (a de fotos), e só o nome fica na conversa; a pasta de mídia
        fica vazia depois."""
        import base64, os
        S, ha = self.S, self.ha
        ha.task_ai("ai_task.fotos", "Fotos")
        ha.task_ai("ai_task.busca", "Busca")
        ha.ai_answers("Conversa", {"resposta": "É uma nota de R$ 45,00.", "acoes": [{"tipo": "por_na_lista", "produto": "Detergente 500 ml"}]})
        self.prepares(ia={"fotos": "ai_task.fotos", "busca": "ai_task.busca"})
        jpg = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xe0" + b"\1" * 60).decode()
        r = S.talk({"mensagens": [{"de": "eu", "texto": "quanto deu?"}], "tela": "lista", "anexos": [{"nome": "nota.jpg", "b64": jpg}]})
        self.assertEqual(r["resposta"], "É uma nota de R$ 45,00.")
        c = ha.ai_calls[-1]
        self.assertEqual((c.get("entity_id"), len(c.get("attachments") or []), c["attachments"][0]["media_content_type"]), ("ai_task.fotos", 1, "image/jpeg"))
        self.assertIn("a pessoa mandou 1 arquivo (foto ou PDF)", c["instructions"])
        self.assertTrue(c["instructions"].endswith("Pessoa: [mandou nota.jpg] quanto deu?"))
        # Com a IA Para conversar escolhida, o arquivo continua indo para a de ler fotos e PDFs; sem ela, para a de conversar
        self.prepares(ia={"conversa": "ai_task.busca", "fotos": "ai_task.fotos"})
        S.talk({"mensagens": [{"de": "eu", "texto": "e esta?"}], "tela": "lista", "anexos": [{"nome": "nota.jpg", "b64": jpg}]})
        self.assertEqual(ha.ai_calls[-1]["entity_id"], "ai_task.fotos")
        S.talk({"mensagens": [{"de": "eu", "texto": "e sem foto?"}], "tela": "lista"})
        self.assertEqual(ha.ai_calls[-1]["entity_id"], "ai_task.busca", "sem arquivo: a de conversar")
        self.prepares(ia={"conversa": "ai_task.busca"})
        S.talk({"mensagens": [{"de": "eu", "texto": "e esta?"}], "tela": "lista", "anexos": [{"nome": "nota.jpg", "b64": jpg}]})
        self.assertEqual(ha.ai_calls[-1]["entity_id"], "ai_task.busca", "a de fotos vazia: a de conversar")
        self.assertEqual(os.listdir(os.path.join(S.MEDIA, "economia")), [], "o arquivo sai da pasta de mídia")
        # só o PDF, sem texto; a próxima pergunta vai sem o arquivo, com o nome na conversa
        pdf = "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4 encarte").decode()
        S.talk({"mensagens": [{"de": "eu", "texto": "", "anexos": ["encarte.pdf"]}], "anexos": [{"nome": "encarte.pdf", "b64": pdf}]})
        self.assertEqual(ha.ai_calls[-1]["attachments"][0]["media_content_type"], "application/pdf")
        self.assertTrue(ha.ai_calls[-1]["instructions"].endswith("Pessoa: [mandou encarte.pdf]"))
        S.talk({"mensagens": [{"de": "eu", "texto": "o que é isto?", "anexos": ["nota.jpg"]}, {"de": "ia", "texto": "Uma nota."}, {"de": "eu", "texto": "e agora?"}]})
        self.assertNotIn("attachments", ha.ai_calls[-1])
        self.assertIn("Pessoa: [mandou nota.jpg] o que é isto?\nEconomIA: Uma nota.\nPessoa: e agora?", ha.ai_calls[-1]["instructions"])
        # os PDFs junto com as fotos, quantos quiser; o que não serve
        self.assertEqual(len(S.chat_files({"anexos": [{"b64": jpg}] * 9 + [{"b64": pdf}] * 2})), 11)
        for attachments, msg in (([{"b64": "data:text/plain;base64,eA=="}], "não abriu"),):
            with self.subTest(msg=msg), self.assertRaisesRegex(Exception, msg):
                S.talk({"mensagens": [{"de": "eu", "texto": "oi"}], "anexos": attachments})

    def test_o_arquivo_recusado_e_dito(self):
        """A tela leva a foto de uma pergunta que falhou na seguinte: a que a IA recusou faria toda pergunta falhar igual, e o servidor diz qual é."""
        self.prepares()

        def refused(error, attachments=("data:image/jpeg;base64,/9j/4AAQ",)):
            self.ha.ai_answers("Conversa", error, times=1)
            with self.assertRaises(self.S.SearchError) as e:
                self.S.talk({"mensagens": [{"de": "eu", "texto": "o que é isto?"}], "anexos": [{"nome": "a.jpg", "b64": b} for b in attachments]})
            return e.exception.refused_file
        for error in (Err(500, "This entity does not support attachments"), Err(500, "Unsupported file type."), Err(400, "prompt is too long")):
            with self.subTest(error.body):
                self.assertTrue(refused(error))
                self.assertFalse(refused(error, ()), "sem arquivo, a recusa não é dele")
        for error in (Err(400, "400: Bad Request"), Err(500, '503 UNAVAILABLE. {"error": {"code": 503, "status": "UNAVAILABLE"}}'), Err(429, "Too Many Requests")):
            with self.subTest(error.body):
                self.assertFalse(refused(error), "a IA fora do ar ou no limite não viu a foto: ela volta")

    def test_as_instrucoes_e_a_conversa(self):
        S, ha = self.S, self.ha
        ha.ai_answers("Conversa", {"resposta": "Certo.", "acoes": []})
        self.prepares()
        msgs = [{"de": "eu" if i % 2 == 0 else "ia", "texto": f"mensagem {i}" + " …" * (600 if i < 4 else 0)} for i in range(255)]
        msgs.append({"de": "eu", "texto": "  e agora?\n\n  com   espaços  " + "x" * 5000})
        S.talk({"mensagens": msgs, "tela": "ofertas"})
        t = ha.ai_calls[-1]["instructions"]
        self.assertIn("Você é a IA do EconomIA", t)
        # O contexto da família (a mesma frase em todos os apps)
        self.assertIn(S.AI_FAMILY, t)
        for app in ("ResolvIA (listas de tarefas)", "CronologIA (agenda", "GerencIA (finanças", "InventarIA (inventário", "MemorIA (blocos", "EconomIA (lista de compras", "OdisseIA (filmes, séries", "CorrerIA (os módulos no WhatsApp"):
            self.assertIn(app, S.AI_FAMILY)
        self.assertTrue(S.AI_FAMILY.endswith("Você só vê os dados deste módulo: se a pessoa perguntar algo que é de outro, diga em qual módulo está, sem inventar."))
        self.assertIn("com todos os acentos e o ç (você, às, não, alimentação)", t, "1.42.0: com os acentos (uma IA respondia sem eles)")
        self.assertIn("Você não muda nada sozinho.", t)
        for kind in ("por_na_lista", "tirar_da_lista", "comprei", "buscar", "abrir"):
            self.assertIn(f"- {kind} (", t)
        self.assertIn("Tela aberta no EconomIA: Ofertas.", t)
        self.assertEqual([f"mensagem {i}\n" in t for i in (4, 120, 254)], [True] * 3, "a conversa inteira, e não só as últimas 12")
        self.assertIn("(responda à última mensagem da pessoa):\nPessoa: mensagem 0 …", t)
        last = t[t.rindex("Pessoa: e agora?"):]
        self.assertTrue(last.startswith("Pessoa: e agora?\n\ncom espaços x"), "espaços de mais saem, quebras de linha ficam")
        self.assertEqual(len(last), len("Pessoa: ") + 4000, "cada mensagem com até 4000 letras")
        self.assertNotIn(CEP, t, "o CEP não precisa ir")

    # ----- a resposta -----
    def test_acoes_conferidas_com_a_lista(self):
        S, ha = self.S, self.ha
        ha.ai_answers("Conversa", {"resposta": "Feito o plano.", "acoes": [
            {"tipo": "por_na_lista", "produto": "  Pão   de forma "},
            {"tipo": "por_na_lista", "produto": "leite integral"},          # já está na lista
            {"tipo": "tirar_da_lista", "produto": "Detergente Ypê 500 ml"},
            {"tipo": "comprei", "produto": "cafe pilao"},                   # só um item bate
            {"tipo": "comprei", "produto": "Café Pilão 500 g"},             # repetida
            {"tipo": "buscar", "produto": "Picanha"},                       # não está na lista
            {"tipo": "Abrir", "tela": "Ofertas"},
            {"tipo": "abrir", "tela": "carrinho"},
            {"tipo": "apagar_tudo", "produto": "Leite integral"},
            {"tipo": "por_na_lista", "produto": "x"},
            "lixo"]})
        self.prepares()
        r = self.conversation("organiza aí")
        self.assertEqual(r["resposta"], "Feito o plano.")
        self.assertEqual(r["acoes"], [{"tipo": "por_na_lista", "produto": "Pão de forma"},
                                      {"tipo": "tirar_da_lista", "produto": "Detergente Ypê 500 ml"},
                                      {"tipo": "comprei", "produto": "Café Pilão 500 g"},
                                      {"tipo": "abrir", "tela": "ofertas"}])
        self.assertEqual([i["produto"] for i in S.load_config()["lista"]], [i["produto"] for i in list_cfg()],
                         "nada muda sozinho: a lista fica igual")

    def test_acoes_ambiguas_e_o_limite(self):
        S = self.S
        cfg = {"lista": [{"produto": "Leite integral 1 L"}, {"produto": "Leite desnatado 1 L"}]}
        self.assertEqual(S.valid_actions([{"tipo": "comprei", "produto": "leite"}], cfg), [], "dois itens batem: nenhuma")
        self.assertEqual(S.valid_actions([{"tipo": "comprei", "produto": "leite integral"}], cfg),
                         [{"tipo": "comprei", "produto": "Leite integral 1 L"}])
        many_list = [{"tipo": "por_na_lista", "produto": f"Produto {i}"} for i in range(40)]
        self.assertEqual(len(S.valid_actions(many_list, {"lista": []})), 40, "a compra ditada entra inteira")
        self.assertEqual(S.valid_actions({"tipo": "abrir"}, cfg), [], "fora de uma lista: nenhuma")
        self.assertEqual(S.valid_actions([{"tipo": "abrir", "produto": "minha lista"}], cfg), [{"tipo": "abrir", "tela": "lista"}])

    def test_todos_os_produtos_pedidos_viram_acao(self):
        S, ha = self.S, self.ha
        put = lambda n: [{"tipo": "por_na_lista", "produto": f"Produto {i}"} for i in range(n)]
        ha.ai_answers("Conversa", {"resposta": "Confira a lista.", "acoes": put(30)}, 1)
        self.prepares()
        r = self.conversation("põe estes 30 produtos na lista")
        self.assertEqual([a["produto"] for a in r["acoes"]], [f"Produto {i}" for i in range(30)])
        self.assertEqual(r["resposta"], "Confira a lista.")
        prompt = ha.ai_calls[-1]["instructions"]
        self.assertIn("Uma ação para cada coisa que a pessoa pediu", prompt)
        self.assertNotIn("No máximo 4 ações", prompt)
        # além da proteção, o que ficou de fora é dito
        ha.ai_answers("Conversa", {"resposta": "Confira a lista.", "acoes": put(S.MAX_CHAT_ACTIONS + 3)})
        r = self.conversation("e mais estes")
        self.assertEqual(len(r["acoes"]), S.MAX_CHAT_ACTIONS)
        self.assertEqual(r["resposta"], "Confira a lista.\n(Mais 3 ficam para depois: peça de novo.)")

    def test_resposta_em_texto_solto_e_em_bloco(self):
        S, ha = self.S, self.ha
        self.prepares()
        ha.ai_answers("Conversa", "O café está mais barato no Mercado Sol.", times=1)
        self.assertEqual(self.conversation("e o café?"), {"resposta": "O café está mais barato no Mercado Sol.", "acoes": []})
        ha.ai_answers("Conversa", "Use a {chave} certa, não sei de JSON", times=1)
        self.assertEqual(self.conversation("oi")["resposta"], "Use a {chave} certa, não sei de JSON")
        ha.ai_answers("Conversa", 'Claro!\n```json\n{"resposta": "No bloco.", "acoes": [{"tipo": "abrir", "tela": "roteiro"}]}\n```', times=1)
        self.assertEqual(self.conversation("oi"), {"resposta": "No bloco.", "acoes": [{"tipo": "abrir", "tela": "roteiro"}]})
        ha.ai_answers("Conversa", {"texto": "Com outra chave.", "actions": [{"tipo": "abrir", "tela": "mais"}]}, times=1)
        self.assertEqual(self.conversation("oi"), {"resposta": "Com outra chave.", "acoes": [{"tipo": "abrir", "tela": "mais"}]})
        ha.ai_answers("Conversa", {"resposta": "", "acoes": [{"tipo": "abrir", "tela": "ofertas"}]}, times=1)
        self.assertEqual(self.conversation("abre as ofertas")["acoes"], [{"tipo": "abrir", "tela": "ofertas"}], "só a ação, sem texto, vale")
        ha.ai_answers("Conversa", {"resposta": "   ", "acoes": []}, times=1)
        with self.assertRaisesRegex(S.SearchError, "A IA não respondeu"):
            self.conversation("oi")
        u = S.usage_summary()["hoje"]
        self.assertEqual(u["tipos"], {"conversa": 6})
        self.assertEqual(u["erros"], 0, "texto solto na conversa não é erro de formato")

    def test_ia_desligada_pergunta_vazia_e_erros(self):
        S, ha = self.S, self.ha
        self.prepares(usar_ia=False)
        with self.assertRaises(S.SearchError) as e:
            self.conversation("oi")
        self.assertEqual(str(e.exception), S.AI_DISABLED)
        self.assertEqual(ha.ai_calls, [], "desligada: nem pergunta")
        self.prepares()
        for datum in ({}, {"mensagens": "oi"}, {"mensagens": [{"de": "eu", "texto": "   "}]}, {"mensagens": [{"de": "eu", "texto": "oi"}, {"de": "ia", "texto": "olá"}]}):
            with self.assertRaisesRegex(S.SearchError, "Escreva a sua pergunta"):
                S.talk(datum)
        self.assertEqual(ha.ai_calls, [])
        ha.ai_answers("Conversa", Err(429, "quota"), times=1)
        with self.assertRaises(S.QuotaError):
            self.conversation("oi")
        ha.ai_answers("Conversa", Err(500, "Internal Server Error"), times=1)
        with self.assertRaisesRegex(S.SearchError, r"^A IA não respondeu. Tente de novo.$"):
            self.conversation("oi")
        latest = S.usage_summary()["ultimas"]
        self.assertEqual([(u["tipo"], u["resultado"]) for u in latest[:2]], [("conversa", "erro"), ("conversa", "cota")])

    def test_avaliar_um_produto_usa_a_ia_de_busca(self):
        S, ha = self.S, self.ha
        ha.task_ai("ai_task.fotos", "Fotos")
        ha.task_ai("ai_task.busca", "Busca")
        ha.ai_answers("Conversa", {"resposta": "Vale a pena.", "acoes": []})
        self.prepares(ia={"fotos": "ai_task.fotos", "busca": "ai_task.busca"})
        self.assertEqual(S.conversation_ai(web=True), "ai_task.busca", "avaliar: a IA de busca primeiro (tem a busca na web)")
        r = S.talk({"mensagens": [{"de": "eu", "texto": "Vale a pena? Picanha kg, R$ 59,90 no Mercado Sol."}], "tela": "ofertas", "web": True})
        self.assertEqual(r["resposta"], "Vale a pena.")
        c = ha.ai_calls[-1]
        self.assertEqual(c["entity_id"], "ai_task.busca")
        self.assertIn("Comece com o veredito (Vale a pena, Depende ou Não vale)", c["instructions"])
        self.assertIn("use a busca na web agora: a nota e as avaliações", c["instructions"], "1.41.1: pela busca na web, não de memória")
        self.assertIn("não use o que você lembra de antes", c["instructions"])
        self.assertNotIn("se puder", c["instructions"])
        # Comparar com IA (as opções marcadas na Minha lista): a marca, o rendimento e o preço do que se aproveita
        self.assertIn("Para comparar opções", c["instructions"])
        self.assertIn("quanto custa o que se aproveita de verdade (o osso e a pele do frango", c["instructions"])
        self.prepares(ia={"conversa": "ai_task.fotos", "fotos": "ai_task.fotos", "busca": "ai_task.busca"})
        S.talk({"mensagens": [{"de": "eu", "texto": "e o café?"}], "web": "sim"})
        self.assertEqual(ha.ai_calls[-1]["entity_id"], "ai_task.fotos", "só web: true vale; o resto é conversa (a de conversar)")
        self.prepares(ia={"conversa": "ai_task.fotos", "busca": "conversation.gemini"})
        self.assertEqual(S.conversation_ai(web=True), "ai_task.fotos", "a de pesquisar é assistente de conversa: fica de fora")
        self.assertEqual(S.usage_summary()["hoje"]["tipos"], {"conversa": 2}, "conta como Conversa")

    def test_tipo_de_uso(self):
        self.assertEqual(self.S.usage_kind("EconomIA: Conversa por chat"), "conversa")
        self.assertEqual(self.S.task_ai("conversa"), "EconomIA: Conversa por chat", "1.134.1: o nome inteiro, igual no CorrerIA")


    # ----- O manual só entra na pergunta de como usar -----
    def request(self, text, response):
        self.prepares()
        requests = []
        self.ha.ai_answers("Conversa", lambda body: (requests.append(body["instructions"]), {"resposta": response, "acoes": []})[1])
        return self.conversation(text), requests[-1]

    def test_a_pergunta_de_como_usar_leva_o_manual_e_traz_a_tela(self):
        d, p = self.request("Como faço para ver a foto do que a gente compra?", "Ligue em Mais › Configurações › Opções › Lista de compras.")
        self.assertIn("[Foto do que vocês compram]", p)
        self.assertIn('O que está ligado agora: {"tem_cep"', p)
        self.assertEqual(d["caminhos"], [["Mais", "Configurações", "Opções", "Lista de compras"]])

    def test_a_pergunta_das_compras_nao_leva(self):
        d, p = self.request("O que falta comprar?", "Falta o café. Veja Mais › Lojas.")
        self.assertNotIn("Manual do EconomIA", p)
        self.assertNotIn("caminhos", d)

    def test_a_ferramenta(self):
        self.prepares()
        t = self.S.use_tool("como_usar", {"pergunta": "foto do que a gente compra"})
        self.assertIn("Telas: Mais › Configurações › Opções › Lista de compras", t)
        with self.assertRaisesRegex(self.S.ToolError, "o que a pessoa quer saber fazer"):
            self.S.use_tool("como_usar", {"pergunta": "  "})


class ConversationViaAPI(Server):
    """POST /api/chat no servidor de verdade."""

    def test_rota(self):
        ha = self.ha
        ha.ai_answers("Conversa", {"resposta": "Tem picanha em oferta.", "acoes": [{"tipo": "por_na_lista", "produto": "Picanha kg"}]})
        self.config(lista=[{"produto": "Café Pilão 500 g"}])
        st, d = self.asks("POST", "/api/chat", {"mensagens": [{"de": "eu", "texto": "tem churrasco?"}], "tela": "ofertas"})
        self.assertEqual((st, d), (200, {"resposta": "Tem picanha em oferta.", "acoes": [{"tipo": "por_na_lista", "produto": "Picanha kg"}]}))
        self.assertIn("Tela aberta no EconomIA: Ofertas.", ha.ai_calls[-1]["instructions"])
        self.assertIn("- Café Pilão 500 g", ha.ai_calls[-1]["instructions"])
        st, d = self.asks("POST", "/api/chat", {"mensagens": []})
        self.assertEqual((st, d), (400, {"erro": "Escreva a sua pergunta."}))
        st, d = self.asks("POST", "/api/chat", {"mensagens": [{"de": "eu", "texto": "e isto?"}], "anexos": [{"b64": "data:text/plain;base64,eA=="}]})
        self.assertEqual((st, d["arquivo_recusado"]), (400, True), "a tela não leva este arquivo na pergunta seguinte")
        st, d = self.asks("POST", "/api/chat", raw=b"[1, 2]")
        self.assertEqual((st, d["erro"]), (400, "Conteúdo inválido."))
        self.assertEqual(self.size_only("POST", "/api/chat", self.S.MAX_CHAT_BODY + 1), (413, {"erro": "O pedido é grande demais."}),
                         "grande demais: recusa sem ler")
        st, d = self.asks("GET", "/api/uso-ia")
        self.assertEqual(d["hoje"]["tipos"].get("conversa"), 1)
        self.config(usar_ia=False)
        st, d = self.asks("POST", "/api/chat", {"mensagens": [{"de": "eu", "texto": "oi"}]})
        self.assertEqual((st, d["erro"]), (400, self.S.AI_DISABLED))
