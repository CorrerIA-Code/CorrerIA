"""As peças pequenas que as buscas usam: a resposta da IA fora do formato, o JSON escondido no texto, o tipo de cada
chamada no uso da IA, preço e data no jeito brasileiro, o @ do Instagram, os blocos de texto de uma página, o tamanho
das imagens (WebP, PNG, JPEG), os períodos dos folhetos, o robots.txt (o mais específico vale, * e $), o que o teste
de um site diz quando ele não responde, a distância entre palavras e os tamanhos repetidos."""
import struct
import sys
import urllib.error
from unittest import mock

from support import APP, Scenario, read_screen
import facade

if APP not in sys.path:
    sys.path.insert(0, APP)
from shared import robots  # noqa: E402


class AiFormat(Scenario):
    def test_mensagem_conforme_o_trecho(self):
        S = self.S
        self.assertEqual(str(S.FormatError()), "Não deu para ler a resposta da IA. Tente de novo.")
        self.assertEqual(str(S.FormatError("Não sei   responder\nisso")), "Não deu para ler a resposta da IA. Tente de novo.")
        e = S.FormatError('{"lojas": [ quebrado')
        self.assertIn("Não deu para ler a resposta da IA.", str(e))
        self.assertEqual(len(S.FormatError("x" * 500).excerpt), 220, "guarda só um trecho")

    def test_json_dentro_do_texto(self):
        S = self.S
        self.assertEqual(S.extracts_json('Aqui está:\n```json\n{"a": 1}\n```\nAbraço'), {"a": 1})
        self.assertEqual(S.extracts_json('Resultado: {"a": [1, 2,], "b": 3,} fim'), {"a": [1, 2], "b": 3}, "vírgula sobrando")
        self.assertEqual(S.extracts_json({"a": 1}), {"a": 1})

    def test_json_como_texto_entre_aspas(self):
        S = self.S
        self.assertEqual(S.extracts_json('"{\\"lojas\\": []}"'), {"lojas": []})
        self.assertEqual(S.extracts_json('A resposta: {\\"lojas\\": [{\\"nome\\": \\"Mercado Sol\\"}]}\nfim'), {"lojas": [{"nome": "Mercado Sol"}]},
                         "aspas escapadas no meio do texto")

    def test_texto_entre_aspas_que_nao_e_json(self):
        S = self.S
        with self.assertRaises(S.FormatError) as c:
            S.extracts_json('"Não encontrei ofertas hoje."')
        self.assertIn("Não encontrei ofertas hoje.", c.exception.excerpt)

    def test_sem_json_registra_e_avisa(self):
        S = self.S
        with self.assertRaises(S.FormatError) as c:
            S.extracts_json("Desculpe, não consegui buscar agora.")
        self.assertEqual(c.exception.excerpt, "Desculpe, não consegui buscar agora.")
        self.assertTrue(any("resposta da IA fora do formato: Desculpe" in str(m) for m in self.log))
        with self.assertRaises(S.FormatError):
            S.extracts_json("[1, 2, 3]")

    def test_tipo_de_cada_chamada(self):
        """O task_name é «EconomIA: » e o nome claro do tipo (AI_TASKS); o usage_kind faz o caminho de volta."""
        S = self.S
        self.assertEqual({k: S.usage_kind(S.task_ai(k)) for k in S.AI_TASKS}, {k: k for k in S.AI_TASKS})
        self.assertEqual(S.task_ai("busca"), "EconomIA: Pesquisar preços da lista na internet")
        self.assertEqual(S.task_ai("sentido"), "EconomIA: Reconhecer o mesmo produto nas lojas e ofertas", "o mesmo nome do CorrerIA")
        self.assertEqual([S.usage_kind(n) for n in (None, "", "EconomIA: mercados", "outra coisa")], ["busca"] * 4, "outro nome conta como busca")
        names = list(S.AI_TASKS.values())
        self.assertEqual(len(set(names)), len(names), "um nome por tipo")
        long_items = [k for k, v in S.AI_TASKS.items() if len(v) > 40 and k != "sentido"]
        self.assertEqual(long_items, [], "até 40 letras: o Uso da IA do CorrerIA corta o resto (o sentido não vai como task_name)")

    def test_toda_chamada_tem_um_nome_claro(self):
        """Todo pedido à IA do servidor usa task_ai(tipo) com um tipo do AI_TASKS: nada de nome solto, nem de loja, clube ou categoria dentro do
        nome (o CorrerIA agrupa o custo pelo nome)."""
        import re
        source = facade.source(APP)
        calls = re.findall(r"\b(?:call_ai_task|ai_with_files|records_usage)\(\s*([^,]+?),", source)
        defs = {"name", "name, instructions"}  # as definições das funções (def call_ai_task(nome,...))
        loose = [c for c in calls if c.strip() not in defs and not re.fullmatch(r'(?:usage\.)?task_ai\("\w+"( if [^)]*)?\)', c.strip())]
        self.assertEqual(loose, [], "chamada à IA sem tarefa_ia")
        self.assertEqual(sum(c.strip() == "name" for c in calls), 5, "o nome solto só nas definições e nos repasses de ia_com_arquivos e chamar_ai_task")
        kinds = re.findall(r'task_ai\("(\w+)"', source) + re.findall(r'task_ai\("\w+" if [^)]* else "(\w+)"\)', source)
        self.assertGreater(len(kinds), 20)
        self.assertEqual(set(kinds) - set(self.S.AI_TASKS), set(), "tipo sem nome claro")
        self.assertEqual(set(self.S.AI_TASKS) - set(kinds), set(), "nome claro que ninguém usa")
        for n in self.S.AI_TASKS.values():
            self.assertNotRegex(n, r"\{|Mercado Sol|mercados|farmacias", "sem loja, clube nem categoria")

    def test_cada_tipo_tem_nome_na_tela(self):
        """O USAGE_TYPE da página é o AI_TASKS do servidor: o Uso da IA daqui e o do CorrerIA dizem o mesmo nome."""
        import re
        page = read_screen()
        names = dict(re.findall(r"(\w+):'([^']+)'", re.search(r"var USAGE_TYPE = \{([^}]*)\}", page).group(1)))
        self.assertEqual(names, self.S.AI_TASKS)

class BrazilianWay(Scenario):
    def test_preco_e_data(self):
        S = self.S
        self.assertEqual([S.br_price(v) for v in (4.5, 1299.9, 1234567.891, 0)], ["R$ 4,50", "R$ 1.299,90", "R$ 1.234.567,89", "R$ 0,00"])
        self.assertEqual(S.br_date("2026-11-03"), "03/11/2026")

    def test_o_preco_escrito_num_texto(self):
        for txt, price in (("Leve 3 por 9,99", 9.99), ("2 por R$ 10,00", 10), ("de R$ 12,90 por R$ 9,99", 9.99), ("3 por apenas 9,99", 9.99), ("9,99 (3 un)", 9.99), ("R$ 1.299", 1299),
                           ("1 299,90", 1299.9), ("R$ 1.299,90 em 12x de R$ 108,33", 1299.9), ("10% de desconto: R$ 8,90", 8.9), ("R$ 5,99/kg", 5.99), ("12x de R$ 108,33", None)):
            self.assertEqual(self.S.number(txt), price, txt)
        self.assertEqual(self.S.number("4,8 de 5", price=False), 4.8)

    def test_numero_de_texto(self):
        S = self.S
        self.assertEqual([S.number(v) for v in ("R$ 1.299,90", "12.5", "0", "-3", "abc", None, 7, "R$ 0,00")],
                         [1299.9, 12.5, None, 3.0, None, None, 7.0, None], "o sinal some: '-3' vira 3")

    def test_medida_fora_do_razoavel(self):
        S = self.S
        self.assertEqual(S.measurement("500", "g"), (0.5, "kg"))
        self.assertEqual(S.measurement(2, "L."), (2.0, "L"))
        self.assertEqual([S.measurement(*x) for x in ((0, "kg"), (100000, "g"), ("muito", "kg"), (1, "caixa"), (1, None))], [None] * 5)

    def test_nomes_da_lista_e_similares(self):
        S = self.S
        cfg = {"lista": [{"produto": " Leite "}, "Café", {"produto": ""}, None, {"produto": "Sabão", "similares": True}, {"produto": " ", "similares": True}]}
        self.assertEqual(S.list_names(cfg), ["Leite", "Café", "Sabão"])
        self.assertEqual(S.wants_similar(cfg), {"sabao"})
        self.assertEqual(S.name_of_item(None), "")
        self.assertEqual(S.name_of_item({"quantidade": 2}), "", "item sem produto (de um PUT direto) não derruba")
        self.assertEqual(S.name_of_item({"produto": None}), "")


class Instagram(Scenario):
    def test_arroba_da_loja(self):
        S = self.S
        cases = {"https://www.instagram.com/mercado_boidourado/": "mercado_boidourado", "@Mercado.Boi": "mercado.boi",
                 "instagram.com/loja.": "loja", "https://www.instagram.com/p/Cxyz/": None, "https://www.instagram.com/reel/abc": None,
                 "@a": None, "mercado_boi": None, "": None, None: None, "https://www.facebook.com/boi": None}
        self.assertEqual({k: S.insta_handle(k) for k in cases}, cases)

    def test_rede_social(self):
        S = self.S
        self.assertTrue(S.social_store("https://www.instagram.com/boi/"))
        self.assertIsNone(S.social_store("https://www.boi.com.br/"))


class Pages(Scenario):
    def test_blocos_de_texto(self):
        S = self.S
        html = ("<html><head><title>x</title></head><body><script>var a = 'R$ 1,00';</script><style>.a{}</style>"
                "<div><h3>Arroz Tio João 5 kg</h3><del>R$ 29,90</del><span>R$</span><span>21</span><span>,90</span></div>"
                "<p>Feijão &amp; cia</p></body></html>")
        self.assertEqual(S.page_blocks(html), ["Arroz Tio João 5 kg", "~R$ 29,90~", "R$ 21,90", "Feijão & cia"])

    def test_resumo_da_pagina_vazia(self):
        S = self.S
        self.assertEqual(S.empty_summary("", 202, {"Server": "CloudFront"}), "código 202, 0 bytes, servidor CloudFront")
        self.assertEqual(S.empty_summary("ç", 200, None), "código 200, 2 bytes")
        self.assertEqual(S.strip_tags("<p>Oi&nbsp;<b>você</b></p>\n<br>tudo"), "Oi você tudo")


class ImageSize(Scenario):
    def test_desconhecida_ou_cortada(self):
        S = self.S
        dht = b"\xff\xc4" + struct.pack(">H", 4) + b"\0\0"
        self.assertEqual([S.image_size(d) for d in (b"GIF89a" + b"\0" * 30, b"\xff\xd8" + dht + b"\xff\xd9" + b"\0" * 4, b"", b"RIFF\0\0\0\0WEBPVP8Z")],
                         [None] * 4, "GIF, JPEG sem o quadro do tamanho, vazio e WebP de outro tipo")


class DateRanges(Scenario):
    def test_por_mes_escrito(self):
        S = self.S
        for today, text, correct, why_is in (
                ("2026-11-02", "Ofertas de 30 out. até 10 nov.", ("2026-10-30", "2026-11-10"), "dentro do período"),
                ("2026-12-26", "28 dezembro a 3 janeiro", ("2026-12-28", "2027-01-03"), "vira o ano"),
                ("2027-01-02", "31 dez. até 8 jan.", ("2026-12-31", "2027-01-08"), "lido depois da virada: começou no ano que passou"),
                ("2026-12-30", "2 jan. até 8 jan.", ("2027-01-02", "2027-01-08"), "lido antes da virada: é do ano que vem"),
                ("2027-01-02", "20 dez. até 28 dez.", ("2026-12-20", "2026-12-28"), "acabou no ano que passou"),
                ("2027-06-15", "25 fev. até 29 fev.", ("2028-02-25", "2028-02-29"), "o 29 de fevereiro só existe num deles"),
                ("2026-11-02", "31 fev - 2 mar", (None, None), "dia que não existe"),
                ("2026-11-02", "sem data", (None, None), "sem data")):
            with self.subTest(why_is), mock.patch.object(S, "today_br", lambda h=today: h):
                self.assertEqual(S.month_date_range(text), correct)

    def test_o_ano_escrito_e_o_do_fim(self):
        S = self.S
        for text, correct in (("de 28/12 a 03/01/2027", ("2026-12-28", "2027-01-03")),
                             ("30/10 até 05/11/2026", ("2026-10-30", "2026-11-05")),
                             ("28/12 a 03/01/27", ("2026-12-28", "2027-01-03")),
                             ("28/12/2026 a 03/01/2027", ("2026-12-28", "2027-01-03")),
                             ("28/12 a 40/01/2027", ("2027-12-28", None)),
                             ("40/12 a 03/01/2027", (None, "2027-01-03"))):
            with self.subTest(text):
                self.assertEqual(S.date_range_of(S.DATE_RANGE.search(text)), correct)

    def test_por_barras(self):
        S = self.S
        m = S.DATE_RANGE.search("Válido de 30/10 a 05/11/2026")
        self.assertEqual(S.date_range_of(m), ("2026-10-30", "2026-11-05"), "o ano do fim vale para o começo")
        m = S.DATE_RANGE.search("28/12/2025 até 03/01/2026")
        self.assertEqual(S.date_range_of(m), ("2025-12-28", "2026-01-03"))


class Robots(Scenario):
    def test_o_mais_especifico_vale(self):
        rule_list = robots.parse_rules("User-agent: *\nDisallow: /busca\nAllow: /busca/ofertas\nDisallow: /*.pdf$\nDisallow:\nAllow: /x\nDisallow: /x\n")
        self.assertTrue(robots.is_allowed(rule_list, "/busca/ofertas/hoje"))
        self.assertFalse(robots.is_allowed(rule_list, "/busca?q=leite"))
        self.assertFalse(robots.is_allowed(rule_list, "/encarte/semana.pdf"))
        self.assertTrue(robots.is_allowed(rule_list, "/encarte/semana.pdf?v=2"), "$ é o fim do endereço")
        self.assertTrue(robots.is_allowed(rule_list, "/x"), "empate: Allow vale")
        self.assertTrue(robots.is_allowed(rule_list, "/"), "Disallow vazio não proíbe nada")

    def test_grupos_com_varios_programas(self):
        txt = "User-agent: Googlebot\nUser-agent: *\nDisallow: /a # comentário\nUser-agent: GPTBot\nDisallow: /\nlinha solta\n"
        self.assertEqual(robots.parse_rules(txt), [("disallow", "/a")])
        self.assertEqual(robots.parse_rules(None), [])


class SiteTest(Scenario):
    def with_error(self, e):
        S = self.S
        S.page_txt = lambda *a, **k: (_ for _ in ()).throw(e)
        return S.testa_site("https://loja.com.br", "13010100")

    def test_cada_erro_explicado(self):
        S = self.S
        cases = [(TimeoutError("timed out"), "demorou demais para responder"),
                 (urllib.error.URLError(ConnectionResetError(104, "Connection reset by peer")), "fechou a conexão sem responder ao EconomIA"),
                 (urllib.error.URLError(OSError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")), "teve erro de conexão segura"),
                 (urllib.error.URLError(OSError("[Errno -2] Name or service not known")), "não foi encontrado"),
                 (ValueError("estranho"), "não respondeu")]
        for e, msg in cases:
            with self.subTest(msg=msg):
                r = self.with_error(e)
                self.assertTrue(r["sem_resposta"])
                self.assertTrue(r["erro"].startswith(msg), r["erro"])
        self.assertEqual((r["erro"], r["detalhe"]), ("não respondeu", "ValueError: estranho"), "1.144.0: o texto do programa só no detalhe")
        self.assertLess(r["em"], S.now(), "sem resposta: guardado como velho, para testar de novo amanhã")

    def test_erros_http(self):
        h = lambda c: urllib.error.HTTPError("https://loja.com.br/robots.txt", c, "x", {}, None)  # noqa: E731
        self.assertEqual(self.with_error(h(403))["erro"], "recusou o acesso de programas (erro 403)")
        self.assertEqual(self.with_error(h(500))["erro"], "respondeu com erro 500")
        r = self.with_error(h(404))
        self.assertNotIn("sem_resposta", r)
        self.assertTrue(r["paginas"], "sem robots.txt: pode ler as páginas")


class Words(Scenario):
    def test_distancia_com_troca_de_vizinhas(self):
        S = self.S
        d = S._distance
        self.assertEqual([d("limpeza", "lompeza"), d("leite", "leiet"), d("cafe", "cafe"), d("arroz", "arrozinho"), d("abcdef", "badcfe")],
                         [1, 1, 0, 3, 3], "longe demais para no limite + 1")
        self.assertEqual(S._erasers1("cafe"), {"afe", "cfe", "cae", "caf"})

    def test_cabeca_do_nome(self):
        S = self.S
        S.vocab()["set"].update({"secante", "limpador", "alcool"})
        orig = S.is_kind
        S.is_kind = lambda w: w in ("secante", "limpador", "alcool", "pao", "leite")
        try:
            self.assertTrue(S.head_matches("secante", ["jimo", "secante", "500ml"]), "a marca antes do tipo")
            self.assertFalse(S.head_matches("alcool", ["limpador", "lavanda", "alcool"]), "outro tipo antes")
            self.assertFalse(S.head_matches("leite", ["marca", "outra", "coisa", "leite"]), "além das 3 primeiras")
            self.assertTrue(S.head_matches("churu", ["petisco", "churu", "atum"]), "item pela marca: basta estar no começo")
            self.assertFalse(S.head_matches("churu", ["pao", "churu"]), "o produto é de outro tipo, que o item nem cita")
            self.assertTrue(S.head_matches("churu", ["pao", "churu"], ["pao"]), "a não ser que o item seja desse tipo")
        finally:
            S.is_kind = orig


class Sizes(Scenario):
    def test_sem_repetir_fica_o_ultimo(self):
        S = self.S
        t = [{"rede": "a", "quantidade": 1, "preco": 5, "nome": "Leite"}, {"rede": "a", "quantidade": 1.0, "preco": 4, "nome": "LEITE"},
             {"rede": "a", "quantidade": 2, "preco": 9}, {"rede": "a", "quantidade": None, "preco": 1}, "x", {"rede": "b", "quantidade": 1, "preco": 0}]
        self.assertEqual(S.dedupe_sizes(t), [t[1], t[2]])

    def test_oferta_do_folheto_vira_preco(self):
        S = self.S
        ofs = [{"produto": "Leite Integral Tirol 1L", "preco": "4,99"}, {"produto": "Picanha bovina", "preco": 59.9, "unidade": "kg"},
               {"produto": "Leite em pó", "preco": None}, "x"]
        out = S.prices_by_offer(ofs, ["Leite integral", "Picanha", "Café"], {"Café"})
        self.assertEqual([x["produto"] for x in out], ["Leite integral", "Picanha"])
        self.assertEqual(out[0]["precos"][0]["preco"], 4.99)
        self.assertEqual(out[1]["base"], {"quantidade": 1.0, "unidade": "kg"}, "por quilo")


class Texts(Scenario):
    def test_entrega_e_lojas_ja_consultadas(self):
        S = self.S
        self.offers({"categorias": [{"id": "mercados", "redes": [{"id": "m-a", "nome": "Mercado Sol"}, {"id": "m-b", "nome": "Atacado Norte"}],
                                      "lojas": [{"rede": "m-a", "distancia_km": 1.0}, {"rede": "m-b", "distancia_km": 9.0}, "x"]}, "y"]})
        cfg = {"raio_km": 3, "categorias": ["mercados", "online"]}
        t = S.delivery_txt(cfg)
        self.assertIn("procure também supermercados da cidade e da região, inclusive fora do raio de 3 km", t)
        self.assertIn("Não precisa trazer estas lojas, que ficam perto e já são buscadas: Mercado Sol.", t)
        self.assertEqual(S.delivery_txt({"online": {"mercados_entrega": False}}), "")
        self.assertEqual(S.nearby_stores({"raio_km": "x"}), ["Mercado Sol"], "raio inválido: 2 km")
        self.assertEqual(S.nearby_stores_cat({"raio_km": "x"}), {"mercado sol": "mercados"})
        self.assertEqual(S.store_category("Atacado Norte", S.nearby_stores_cat({"raio_km": 10})), "mercados", "nome parecido com a do bairro")
        self.assertEqual(S.store_category("Loja Distante", {"mercado sol": "mercados"}), "online", "a que não fica no bairro entrega")
        self.assertEqual(S.already_have_txt({"_ja_tenho": {"mercados": ["Mercado Sol", "Mercado Lua"]}}, "mercados"),
                         "Os preços da lista destas lojas já vieram direto do site delas: Mercado Sol, Mercado Lua. Não traga preços da lista dessas lojas; procure as outras.")
        self.assertEqual(S.already_have_txt({}, "mercados"), "")
