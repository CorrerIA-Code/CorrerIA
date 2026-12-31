"""As sugestões ao digitar o nome de um item (Minha lista › Itens da lista): os nomes genéricos, sem marca e sem tamanho, que abrem os nomes de
produto vistos nas lojas, do mais visto para o menos visto. Marcas e produtos inventados."""
import unittest

from support import clean, server

# marcas inventadas: duas de uma palavra e duas de duas palavras (as lojas mandam a marca de cada produto)
BRANDS = ["Pratinho", "Brilhux", "Tio Zeca", "Vale Verde"]
NAMES = (
    [f"Arroz Branco {m} Tipo 1 5kg" for m in BRANDS] + ["Arroz Branco Agulhinha Pratinho 1kg"]
    + [f"Arroz Integral {m} 1kg" for m in BRANDS[:3]]
    + ["Arroz Parboilizado Pratinho 5kg", "Arroz Parboilizado Tio Zeca 1kg"]
    + ["Arroz Arbóreo Vale Verde 500g"]  # visto uma vez só: fica de fora
    + ["Arroz Tio Zeca Tipo 1 5kg", "Arroz Tio Zeca Parboilizado 2kg", "Arroz Pratinho Tipo 1 1kg"]  # a marca logo depois do tipo
    + ["Sabão em Pó Brilhux 1,6kg", "Sabão em Pó Vale Verde 800g", "Sabão em Pó Pratinho Lavanda 2kg", "Sabão Líquido Brilhux 3L",
       "Sabão Líquido Vale Verde 1L", "Sabão Barra Brilhux 5 Unidades", "Sabão Barra Pratinho Pacote 5un"]
    + [f"Sabonete Líquido {m} 250ml" for m in BRANDS] + ["Sabonete Barra Brilhux 90g", "Sabonete Barra Pratinho 85g"]
    + ["Sabonete Pacote Brilhux 6 unidades", "Sabonete Pacote Vale Verde 12"]  # embalagem: não é um tipo de sabonete
    + ["Café em Pó Pratinho 500g", "Café em Pó Tio Zeca 250g", "Café Solúvel Brilhux 100g", "Café Solúvel Pratinho 200g"]
    + ["Chá de Camomila Brilhux 10 sachês", "Chá de Camomila Vale Verde 15g"]
    + ["Pratinho Pipoca Doce 100g", "Pratinho Pipoca Salgada 100g"]  # nomes que começam pela marca
    # O "sem lactose" vem com outras palavras no meio, e às vezes como "zero"
    + ["Leite UHT Integral Zero Lactose Pratinho 1L", "Leite Integral Sem Lactose Vale Verde 1L", "Leite Desnatado Zero Lactose Brilhux 1L",
       "Leite UHT Integral Pratinho 1L", "Leite UHT Desnatado Brilhux 1L"]
    # a marca no meio do nome (quem digita só a marca, como "Pinho Sol")
    + ["Tira Manchas Brilhux Oxi 450g", "Tira Manchas Brilhux Rosa 1L", "Alvejante Brilhux 1L", "Doce de Leite Vale Verde 400g",
       "Doce de Leite Pratinho 200g"]
)


class Suggestions(unittest.TestCase):
    """Os nomes vistos nas lojas, sem a lista pronta (ela fica nos testes de baixo)."""
    def setUp(self):
        self.S, self.folder, self.log = server({"OFERTAS_ITENS": ""})
        self.S.learn_names(NAMES, BRANDS)

    def tearDown(self):
        clean(self.folder)

    def test_o_tipo_ganha_uma_palavra_sem_marca_do_mais_visto_para_o_menos_visto(self):
        self.assertEqual(self.S.name_suggestions("arroz"), ["Arroz branco", "Arroz integral", "Arroz parboilizado"],
                         "o arbóreo foi visto uma vez só; Arroz Tio Zeca e Arroz Pratinho são marcas")
        self.assertEqual(self.S.name_suggestions("ARROZ  "), self.S.name_suggestions("arroz"), "maiúsculas e espaços não contam")

    def test_a_palavra_que_esta_sendo_digitada_completa(self):
        self.assertEqual(self.S.name_suggestions("sab"),
                         ["Sabonete", "Sabão", "Sabonete líquido", "Sabão em pó", "Sabão barra", "Sabão líquido", "Sabonete barra"],
                         "as duas palavras primeiro (estão em mais nomes); o empate, em ordem alfabética")
        self.assertEqual(self.S.name_suggestions("arroz int"), ["Arroz integral"])
        self.assertEqual(self.S.name_suggestions("arroz branco"), [], "Arroz Branco Agulhinha foi visto uma vez só (e o resto é marca)")

    def test_palavra_de_ligacao_nao_fecha_o_nome_e_o_acento_volta(self):
        self.assertEqual(self.S.name_suggestions("sabão"), ["Sabão em pó", "Sabão barra", "Sabão líquido"],
                         "sabão em pó, com o acento das lojas (pó vem da lista das palavras curtas)")
        self.assertEqual(self.S.name_suggestions("cafe"), ["Café em pó", "Café solúvel"])
        self.assertEqual(self.S.name_suggestions("cha"), ["Chá de camomila"], "o chá de camomila; o próprio chá já foi digitado")

    def test_marca_e_embalagem_cortam(self):
        self.assertEqual(self.S.name_suggestions("sabonete"), ["Sabonete líquido", "Sabonete barra"], "o Sabonete Pacote fica de fora")
        self.assertEqual(self.S.name_suggestions("prat"), [], "completar com uma marca, não")
        self.assertEqual(self.S.name_suggestions("pratinho"), ["Pratinho pipoca"], "mas quem escreve a marca inteira vê o que ela tem")

    def test_texto_curto_numeros_e_tamanho(self):
        self.assertEqual(self.S.name_suggestions("a"), [])
        self.assertEqual(self.S.name_suggestions(""), [])
        self.assertEqual(self.S.name_suggestions("5 kg"), [])
        self.assertEqual(self.S.name_suggestions("arroz 5kg"), self.S.name_suggestions("arroz"), "o tamanho não conta")
        self.assertEqual(self.S.name_suggestions("feijao"), [], "nada visto")

    def test_palavras_no_meio_e_sem_igual_a_zero(self):
        self.assertEqual(self.S.name_suggestions("leite sem lac"), ["Leite sem lactose"],
                         "1.32.0: as lojas escrevem Leite UHT Integral Zero Lactose; a sugestão fica com o que foi digitado")
        self.assertEqual(self.S.name_suggestions("leite zero lac"), ["Leite zero lactose"])
        self.assertEqual(self.S.name_suggestions("leite uht"), ["Leite uht integral"], "do começo (o desnatado foi visto uma vez só)")
        self.assertEqual(self.S.name_suggestions("leite integral lac"), ["Leite integral lactose"], "com saltos também na ordem")
        self.assertEqual(self.S.name_suggestions("leite sem lactose"), [], "a palavra já completa não vira sugestão")
        self.assertEqual(self.S.name_suggestions("leite sem pra"), [], "completar com a marca, não")

    def test_a_palavra_no_meio_do_nome(self):
        """A marca (ou outra palavra) que as lojas escrevem no meio do nome."""
        self.assertIn("Tira manchas Brilhux", self.S.name_suggestions("brilhux"), "a marca sozinha acha o produto dela")
        self.assertIn("Tira manchas Brilhux", self.S.name_suggestions("brilh"), "e enquanto digita")
        self.assertIn("Doce de leite", self.S.name_suggestions("leite"), "leite também acha o doce de leite (depois dos do começo)")
        self.assertEqual(self.S.name_suggestions("leite")[0], "Leite uht", "os que começam pelo que foi digitado primeiro")
        self.assertNotIn("Alvejante Brilhux", self.S.name_suggestions("brilhux"), "visto uma vez só")

    def test_o_nome_do_item_sem_marca_tamanho_e_embalagem(self):
        """Similares › Pôr na lista e Trocar por este levam só o item, para ainda comparar as lojas."""
        n = self.S.item_label
        self.assertEqual(n("Sabão em Pó Brilhux 1,6kg"), "Sabão em pó")
        self.assertEqual(n("Arroz Integral Tio Zeca 1kg"), "Arroz integral", "a marca de duas palavras corta")
        self.assertEqual(n("Frango a Passarinho Congelado IQF Pratinho Pacote 1kg"), "Frango a passarinho congelado")
        self.assertEqual(n("Coxa e Sobrecoxa de Frango Resfriada Preço por quilo"), "Coxa e sobrecoxa de frango resfriada",
                         "sem marca: tira o preço por quilo (e o por que sobra no fim)")
        self.assertEqual(n("Acém Moído Bovino Kg"), "Acém moído bovino")
        self.assertEqual(n("Pratinho Pipoca Doce 100g"), "Pratinho pipoca doce", "a marca no começo fica (senão não sobra o item)")
        self.assertEqual(n("1kg"), "1kg", "sem nada que sobre, o nome de antes")

    def test_no_maximo_o_limite(self):
        self.assertEqual(len(self.S.name_suggestions("sab", limit=3)), 3)

    def test_as_marcas_de_mais_palavras_sao_aprendidas(self):
        m = self.S.vocab()["marcas"]
        self.assertLessEqual({"tio zeca", "vale verde", "pratinho", "brilhux"}, m)
        self.S.learn_names([], ["Uma Marca Comprida Demais", " "])
        self.assertNotIn("uma marca comprida demais", self.S.vocab()["marcas"], "até 3 palavras")

    def test_o_indice_e_refeito_quando_o_vocabulario_muda(self):
        self.assertEqual(self.S.name_suggestions("feijao"), [])
        self.S.learn_names(["Feijão Carioca Pratinho 1kg", "Feijão Carioca Brilhux 1kg", "Feijão Preto Pratinho 1kg"], [])
        self.S.write_vocab()  # o vocabulário novo refaz as contas
        self.assertEqual(self.S.name_suggestions("feijao"), ["Feijão carioca"])


class ReadyList(unittest.TestCase):
    """A lista pronta dos itens comuns e das marcas mais vendidas (app/matching/common_items.txt)."""
    def setUp(self):
        self.S, self.folder, self.log = server()

    def tearDown(self):
        clean(self.folder)

    def test_a_lista_tem_os_itens_comuns_sem_repetir(self):
        item_list = self.S.common_items()
        self.assertGreater(len(item_list), 5000, "1.34.0: com as linhas de produtos das marcas")
        self.assertEqual(len({n for n, _, _ in item_list}), len(item_list), "sem repetir")
        names = {x for _, x, _ in item_list}
        self.assertLessEqual({"Leite sem lactose", "Tira manchas Vanish", "Sabão em pó", "Papel higiênico", "Dipirona"}, names)
        self.assertTrue(all(x[:1].isupper() or x[:1].isdigit() for x in names), "a primeira letra maiúscula")
        self.assertLessEqual({"Café do Ponto tradicional", "Café Maratá"}, names, "o nome da marca como ela escreve")
        self.assertEqual([x for x in names if x.startswith("Café Café")], [], "a marca que já começa por café não repete a palavra")

    def test_sem_nada_visto_nas_lojas_a_lista_pronta_sugere(self):
        v = self.S.name_suggestions("vanish")
        self.assertTrue(v[0].startswith("Vanish") and "Tira manchas Vanish" in v, f"só a marca: as linhas dela e o produto ({v})")
        self.assertEqual(self.S.name_suggestions("leite sem lac")[0], "Leite sem lactose", "o do começo primeiro (depois o creme de leite sem lactose...)")
        self.assertEqual(self.S.name_suggestions("arroz")[:3], ["Arroz branco", "Arroz integral", "Arroz parboilizado"])
        self.assertIn("Arroz Tio João", self.S.name_suggestions("arroz ti"), "a marca com o item")
        self.assertIn("Sabão em pó Omo", self.S.name_suggestions("sabão omo"), "as palavras na ordem, com outras no meio")
        self.assertTrue(all("doce" in self.S.norm(x) for x in self.S.name_suggestions("doce de lei")))
        self.assertEqual(self.S.name_suggestions("xyzw"), [])
        self.assertLessEqual(len(self.S.name_suggestions("sab")), 8)

    def test_os_vistos_nas_lojas_vem_primeiro(self):
        self.S.learn_names(["Arroz Arbóreo Pratinho 1kg", "Arroz Arbóreo Brilhux 1kg"], ["Pratinho", "Brilhux"])
        self.assertEqual(self.S.name_suggestions("arroz")[0], "Arroz arbóreo", "visto nas lojas: antes da lista pronta")
        self.assertEqual(self.S.name_suggestions("arroz").count("Arroz arbóreo"), 1, "sem repetir com a lista")

    def test_sem_o_arquivo_nao_quebra(self):
        self.S.ITEMS_FILE = "/nao/existe.txt"
        self.assertEqual(self.S.common_items(), [])
        self.assertEqual(self.S.name_suggestions("vanish"), [])


if __name__ == "__main__":
    unittest.main()
