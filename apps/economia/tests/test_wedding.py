"""Casamento do item da lista com o produto da loja: tipo, palavras, parecido, restrições, "ou", vocabulário aprendido."""
import unittest

from support import VOCAB_NAMES, clean, server

BRANDS = ["Ypê", "Veja", "Tirol", "Omo", "Comfort", "Neve", "Pilão", "Bauducco", "Qboa", "Scotch", "Araras", "Lysoform", "Itambé",
          "Melitta", "Santa", "Coamo", "Limpol", "Brilhante", "Downy", "Sadia"]


class Base(unittest.TestCase):
    vocabulary = True

    def setUp(self):
        self.S, self.folder, self.log = server()
        if self.vocabulary:
            extra = [f"Leite Desnatado {m} 1L" for m in BRANDS] + [f"Café Torrado e Moído {m} 500g" for m in BRANDS]
            self.S.learn_names(VOCAB_NAMES + extra, BRANDS)

    def tearDown(self):
        clean(self.folder)


class SearchWords(Base):
    vocabulary = False

    def test_tira_tamanho_numeros_e_palavras_vazias(self):
        S = self.S
        self.assertEqual(S.search_words("Detergente Ypê 500 ml"), ["detergente", "ype"])
        self.assertEqual(S.search_words("Papel higiênico com 12"), ["papel", "higienico"])
        self.assertEqual(S.search_words("Coxinha da asa ou asinha"), ["coxinha", "asa", "asinha"])
        self.assertEqual(S.search_words(""), [])

    def test_alternativas_com_ou(self):
        S = self.S
        self.assertEqual(S.alternatives("Coxinha da asa ou asinha"), ["Coxinha da asa", "asinha"])
        self.assertEqual(S.alternatives("Arroz OU feijão"), ["Arroz", "feijão"])
        self.assertEqual(S.alternatives("Ovos"), ["Ovos"])
        self.assertEqual(S.alternatives("ou"), ["ou"], "sem palavra dos dois lados não divide")
        self.assertEqual(S.alternatives("Ouro branco"), ["Ouro branco"], "'ou' dentro de palavra não divide")

    def test_palavra_bate_igual_prefixo_e_fragrancia(self):
        S = self.S
        self.assertTrue(S.word_matches("leite", ["leite", "integral"]))
        self.assertTrue(S.word_matches("desinf", ["desinfetante"]), "prefixo de 4 letras ou mais")
        self.assertTrue(S.word_matches("desinfetantes", ["desinfetante"]), "plural")
        self.assertFalse(S.word_matches("sab", ["sabao"]), "prefixo de 3 letras não vale")
        self.assertTrue(S.word_matches("perfumado", ["alcool", "eucalipto"]), "perfumado vale pela fragrância")
        self.assertFalse(S.word_matches("perfumado", ["alcool", "tradicional"]))


class HomeList(Base):
    def home(self, item, *names):
        return self.S.home_list(item, list(names))

    def test_ate_tres_palavras_precisa_de_todas(self):
        self.assertEqual(self.home("Leite integral", "Leite Integral Tirol 1L", "Leite Desnatado Tirol 1L"), [True, False])

    def test_tipo_tem_de_ser_o_tipo_do_produto(self):
        # "Limpador … e Álcool" não é álcool: outro tipo vem antes
        r = self.home("Álcool", "Limpador Multiuso Limpeza Pesada Veja e Álcool 500ml", "Álcool Líquido 46 INPM Limpeza Araras 1L")
        self.assertEqual(r, [False, True])

    def test_marca_antes_do_tipo(self):
        self.assertEqual(self.home("Detergente Ypê", "Ypê Detergente Líquido Neutro 500ml"), [True])

    def test_quatro_palavras_aceita_faltar_uma_mas_nao_a_segunda(self):
        r = self.home("Carne moída bovina primeira", "Carne Moída Bovina Patinho kg", "Carne Bovina Primeira Acém kg")
        self.assertEqual(r, [True, False], "falta 'primeira' passa; falta 'moída' (logo depois do tipo) não")

    def test_restricao_nunca_fica_de_fora(self):
        self.assertEqual(self.home("Leite sem lactose", "Leite Integral Tirol 1L"), [False])
        self.assertEqual(self.home("Leite zero lactose", "Leite Zero Lactose Tirol 1L"), [True])

    def test_parecido_so_quando_ninguem_casa_inteiro(self):
        # nenhum álcool tem "cozinha" no nome: o mais parecido entra, marcado como "parecido"
        r = self.home("Álcool limpeza cozinha", "Álcool Líquido 46 INPM Limpeza Araras 1L", "Desinfetante Pinho Veja 500ml")
        self.assertEqual(r, ["parecido", False])
        r = self.home("Álcool limpeza cozinha", "Álcool Líquido 46 INPM Limpeza Araras 1L", "Álcool Limpeza Cozinha Qboa 1L")
        self.assertEqual(r, [False, True], "com casamento inteiro, o parecido sai")

    def test_perfumado_pela_fragrancia(self):
        r = self.home("Álcool perfumado", "Álcool Líquido 46 INPM Limpeza Araras Lavanda 1L", "Álcool Líquido 46 INPM Limpeza Araras 1L")
        self.assertEqual(r, [True, False])

    def test_ou_casa_com_qualquer_lado(self):
        r = self.home("Detergente Ypê ou Limpol", "Detergente Líquido Neutro Limpol 500ml", "Detergente Líquido Neutro Ypê 500ml",
                      "Detergente Líquido Neutro Brilhante 500ml")
        self.assertEqual(r, [True, True, False])

    def test_combina_sem_traducao(self):
        S = self.S
        self.assertTrue(S.combines("Leite integral", "Leite Integral Tirol 1L"))
        self.assertFalse(S.combines("Álcool limpeza cozinha", "Álcool Líquido 46 INPM Limpeza Araras 1L"), "sem parecido no casamento firme")

    def test_dose_com_ou_sem_espaco(self):
        S = self.S
        self.assertTrue(S.combines("Dipirona 500 mg", "Dipirona Monoidratada 500mg 10 Comprimidos"), "500 mg = 500mg")
        self.assertTrue(S.combines("Dipirona 500mg", "Dipirona Sódica 500 mg Gotas"))
        self.assertTrue(S.combines("Vitamina D 2000 UI", "Vitamina D 2000UI 30 Cápsulas"))
        self.assertFalse(S.combines("Dipirona 500 mg", "Dipirona Monoidratada 1000 mg 10 Comprimidos"), "outra dose não é o mesmo remédio")
        self.assertEqual(S.search_words("Paracetamol 750 mg"), ["paracetamol", "750mg"])

    def test_item_vazio_nao_casa_nada(self):
        self.assertEqual(self.home("", "Leite Integral Tirol 1L"), [False])
        self.assertEqual(self.home("500 ml", "Leite Integral Tirol 1L"), [False])


class CoreTerm(Base):
    def test_tipo_e_marca_com_acento(self):
        S = self.S
        self.assertEqual(S.core_term("Álcool perfumado"), "Álcool")
        self.assertEqual(S.core_term("Detergente Ypê limão"), "Detergente Ypê")
        self.assertIsNone(S.core_term("Leite"), "uma palavra: não há o que tirar")
        self.assertIsNone(S.core_term("Leite Tirol"), "tipo + marca: já é o núcleo")


class LearnedKind(Base):
    def test_eh_tipo_pelo_vocabulario(self):
        S = self.S
        for w in ("leite", "detergente", "alcool", "limpador"):
            self.assertTrue(S.is_kind(w), w)
        for w in ("integral", "limpeza", "ype"):
            self.assertFalse(S.is_kind(w), w)

    def test_sem_vocabulario_nada_e_tipo(self):
        S, folder, _ = server()
        try:
            self.assertFalse(S.is_kind("leite"))
        finally:
            clean(folder)

    def test_vocabulario_gravado_e_lido_de_novo(self):
        S = self.S
        S.write_vocab()
        S2, _, _ = server({"OFERTAS_DATA": self.folder})
        self.assertEqual(len(S2.vocab()["nomes"]), len(S.vocab()["nomes"]))
        self.assertIn("ype", S2.vocab()["marcas"])
        self.assertEqual(S2.vocab()["formas"].get("alcool"), "álcool", "a forma com acento também é guardada")

    def test_nome_repetido_e_sem_tipo_nao_entram(self):
        S = self.S
        n = len(S.vocab()["nomes"])
        S.learn_names(["Leite Integral Tirol 1L", "Leite", "12"])
        self.assertEqual(len(S.vocab()["nomes"]), n)


class VocabularyEdges(Base):
    """O vocabulário fica com os nomes mais recentes e as palavras associadas (variantes que andam junto de uma palavra)."""

    def test_vocabulario_fica_com_os_mais_recentes(self):
        S = self.S
        S.MAX_VOCAB_NAMES = 5
        S.learn_names([f"Produto {chr(97 + i)}{chr(97 + i)}{chr(97 + i)} Bom" for i in range(8)])
        v = S.vocab()
        self.assertEqual(v["nomes"], [f"produto {chr(97 + i) * 3} bom" for i in range(3, 8)])
        self.assertNotIn("produto aaa bom", v["set"])

    def test_palavras_associadas(self):
        S = self.S
        letters = lambda i: chr(97 + i // 26) + chr(97 + i % 26)  # noqa: E731
        names = [f"biscoito sabor{letters(i)}" for i in range(200)]
        names += [f"pacote extra{letters(i)}" for i in range(20)]
        names += ["amaciante concentrado brisa", "amaciante concentrado lavanda pacote", "amaciante diluido brisa",
                  "amaciante concentrado talco pacote", "amaciante comfort concentrado pacote", "amaciante ype concentrado"]
        v = S.vocab()
        v.update(nomes=names, set=set(names), stats=None, assoc={})
        v["marcas"].update({"ype", "comfort"})
        self.assertEqual(S.linked("amaciante"), {"concentrado"}, "brisa aparece pouco; pacote é comum demais; marca não conta")
        self.assertIs(S.linked("amaciante"), v["assoc"]["amaciante"], "fica guardado")
        self.assertEqual(S.linked("talco"), set(), "palavra que aparece em menos de 3 nomes")
        v.update(nomes=names[:50], assoc={}, stats=None)
        self.assertEqual(S.linked("amaciante"), set(), "vocabulário pequeno: nada")


class Correction(Base):
    def test_corrige_com_acento_e_maiuscula(self):
        S = self.S
        self.assertEqual(S.fix_text("Álcool de lompeza"), "Álcool de limpeza")
        self.assertEqual(S.fix_text("Detergemte Ypê"), "Detergente Ypê")
        self.assertEqual(S.fix_text("Papel higienco"), "Papel higiênico")
        self.assertEqual(S.fix_text("desinfetamte"), "desinfetante")

    def test_nao_mexe_no_que_esta_certo_ou_e_desconhecido(self):
        S = self.S
        for t in ("Leite integral", "Café Pilão 500 g", "Amaciante", "Xyzw", "Sabão em pó", ""):
            self.assertIsNone(S.fix_text(t), t)

    def test_marca_e_palavra_curta_nao_sao_corrigidas(self):
        S = self.S
        self.assertIsNone(S.fix_word("tirol"))
        self.assertIsNone(S.fix_word("lei"))
        self.assertIsNone(S.fix_word("leite"))

    def test_precisa_de_vocabulario(self):
        S, folder, _ = server()
        try:
            S.learn_names(VOCAB_NAMES[:20])
            self.assertIsNone(S.fix_text("Álcool de lompeza"), "com menos de 150 nomes, não arrisca")
        finally:
            clean(folder)

    def test_sugestoes_dos_itens_sem_preco(self):
        S = self.S
        self.assertEqual(S.suggestions_for(["Álcool de lompeza", "Leite integral"]), {"Álcool de lompeza": "Álcool de limpeza"})

    def test_distancia(self):
        S = self.S
        self.assertEqual(S._distance("limpeza", "limpeza"), 0)
        self.assertEqual(S._distance("lompeza", "limpeza"), 1)
        self.assertEqual(S._distance("lmipeza", "limpeza"), 1, "troca de vizinhas conta 1")
        self.assertEqual(S._distance("abc", "abcdef", 2), 3, "passou do limite")

    def test_indice_refeito_quando_o_vocabulario_muda(self):
        S = self.S
        self.assertIsNone(S.fix_word("framboeza"))
        S.learn_names(["Geleia de Framboesa Queensberry 320g", "Iogurte Framboesa Batavo 170g"])
        S.write_vocab()
        self.assertEqual(S.fix_word("framboeza"), "framboesa")


class Barcode(Base):
    vocabulary = False

    def test_digito_verificador(self):
        S = self.S
        for e in ("7891000100103", "7896004000855", "78912342", "0036000291452", "17891000100100"):
            self.assertTrue(S.valid_ean(e), e)
        for e in ("7891000100104", "789100010010", "abc", "", "78912343"):
            self.assertFalse(S.valid_ean(e), e)

    def test_eans_da_lista(self):
        S = self.S
        cfg = {"lista": [{"produto": "Leite", "ean": "7891000100103"}, {"produto": "Café", "ean": "123"}, "Pão", {"produto": "Ovos"}]}
        self.assertEqual(S.list_eans(cfg), {"leite": "7891000100103"})

    def test_casados_guarda_ean_e_secao_por_loja(self):
        S = self.S
        S.store_matched("Leite integral", ["7891000100103", "x", ""], "sol", ["laticinios/leites", ""])
        S.store_matched("Leite integral", ["7891000100103"], "lua", ["frios/leite"])
        c = S.matched()["leite integral"]
        self.assertEqual(c["eans"], ["7891000100103"])
        self.assertEqual(c["secoes"], {"sol": ["laticinios/leites"], "lua": ["frios/leite"]})
        S.store_matched("Leite integral", [])  # nada novo: não regrava
        self.assertEqual(S.matched()["leite integral"], c)


if __name__ == "__main__":
    unittest.main()
