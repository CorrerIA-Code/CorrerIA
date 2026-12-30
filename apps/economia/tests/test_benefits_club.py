"""Benefícios do clube. A IA procura o que o clube de vantagens da loja dá, com a fonte; a resposta é conferida (textos curtos, só benefícios com
título, a fonte só se for endereço), guardada em clubes.json por loja e vai para a página em /api/estado; com a IA desligada, a rota recusa."""
import unittest

from support import Scenario


class Benefits(Scenario):
    def test_procura_confere_e_guarda(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers(("benefícios do clube", "da loja Atacado Norte"), {"clube": "Clube Mais", "custo": "Grátis", "como_entrar": "CPF no caixa ou o app",
                                                 "beneficios": [{"titulo": "Preço de clube", "detalhe": "Até 30% menos em produtos marcados."},
                                                                {"titulo": "", "detalhe": "sem título: sai"}, "lixo",
                                                                {"titulo": "Cupons no app", "detalhe": "x" * 400}],
                                                 "fonte": "https://www.atacadonorte.exemplo/clube"})
        r = S.club_benefits({"nome": "Atacado Norte", "clube": "Clube Mais"})
        self.assertEqual((r["clube"], r["custo"], r["como_entrar"], r["fonte"], r["loja"]),
                         ("Clube Mais", "Grátis", "CPF no caixa ou o app", "https://www.atacadonorte.exemplo/clube", "Atacado Norte"))
        self.assertEqual([b["titulo"] for b in r["beneficios"]], ["Preço de clube", "Cupons no app"])
        self.assertLessEqual(len(r["beneficios"][1]["detalhe"]), 220)
        kept = S.read_json(S.CLUBS_FILE)
        self.assertEqual(kept[S.store_key("Atacado Norte")]["clube"], "Clube Mais")
        request = ha.requests_of("ai_task/generate_data")[-1][3]
        self.assertIn("Atacado Norte (Clube Mais)", request["instructions"])
        self.assertEqual(S.usage_summary()["hoje"]["tipos"], {"clube": 1}, "conta no Uso da IA como Benefícios do clube")

    def test_sem_clube_e_respostas_estranhas(self):
        S, ha = self.S, self.ha
        self.config()
        ha.ai_answers(("benefícios do clube", "da loja Mercadinho"), {"clube": None})
        r = S.club_benefits({"nome": "Mercadinho"})
        self.assertEqual((r["clube"], r["beneficios"]), (None, []))
        ha.ai_answers(("benefícios do clube", "da loja Outra"), {"clube": "Vantagens", "beneficios": [], "fonte": "não é endereço"})
        self.assertIsNone(S.club_benefits({"nome": "Outra"})["fonte"])
        with self.assertRaises(S.SearchError):
            S.club_benefits({"nome": ""})
        with self.assertRaises(S.SearchError):
            S.clean_club(["lista"])

    def test_encontrar_lojas_procura_os_clubes(self):
        # No Encontrar lojas, uma pergunta por rede acompanhada (farmácias, mercados e pet shops) ainda não procurada ou procurada há mais de 60
        # dias; uma vez cada rede, até o máximo; online fica de fora
        S, ha = self.S, self.ha
        cfg = self.config()
        ha.ai_answers("benefícios do clube", {"clube": "Clube Teste", "beneficios": [{"titulo": "Desconto", "detalhe": "10%"}]})
        stale = (S.datetime.now(S.timezone.utc) - S.timedelta(days=90)).isoformat(timespec="seconds")
        S.write_json(S.CLUBS_FILE, {S.store_key("Farmácia Lua"): {"clube": None, "beneficios": [], "em": S.now()},
                                      S.store_key("Atacado Sol"): {"clube": "Velho", "beneficios": [], "em": stale}})
        targets = [("farmacias", "farm-lua", "Farmácia Lua", {}), ("mercados", "merc-sol", "Atacado Sol", {}),
                 ("mercados", "merc-azul", "Mercado Azul", {}), ("mercados", "merc-azul2", "Mercado Azul", {}),
                 ("online", "onli-x", "Loja Online", {}), ("petshops", "pets-cao", "Pet Cão", {})]
        self.assertEqual(S.store_clubs(cfg, targets), 3, "Atacado Sol (velho), Mercado Azul (uma vez) e Pet Cão")
        names = [p[3]["instructions"] for p in ha.requests_of("ai_task/generate_data")]
        self.assertEqual(sum("Mercado Azul" in t for t in names), 1)
        self.assertFalse(any("Farmácia Lua" in t or "Loja Online" in t for t in names))
        self.assertEqual(S.read_json(S.CLUBS_FILE)[S.store_key("Atacado Sol")]["clube"], "Clube Teste")
        self.assertEqual(S.store_clubs(cfg, targets), 0, "tudo procurado: nenhuma pergunta")
        self.assertEqual(S.store_clubs(cfg, [("mercados", "m1", "Rede Um", {}), ("mercados", "m2", "Rede Dois", {})], maximum=1), 1)
        self.assertEqual(S.store_clubs(dict(cfg, usar_ia=False), [("mercados", "m3", "Rede Tres", {})]), 0, "sem a IA, nada")

    def test_ia_desligada(self):
        self.config(usar_ia=False)
        with self.assertRaises(self.S.SearchError):
            self.S.club_benefits({"nome": "Atacado Norte"})


if __name__ == "__main__":
    unittest.main()
