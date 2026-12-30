"""Com a opção desligada, o servidor também para: o parecer da IA sem a IA, e as novidades na Conversa sem o Usar novidades. O que já foi achado fica
guardado e volta com ela. Itens inventados."""
import json

from _boot import UnitBase, server as S

from ai import tools_inventaria as F


class OptionsOff(UnitBase):
    def view(self, item_id):
        return json.loads(F.call_fn("ver_item", {"id": item_id}, {"nome": "Ana"}, "Claude"))

    def test_o_parecer_da_ia_so_sai_com_a_ia(self):
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        polish = self.store.create_items([{"room": area["id"], "name": "Pasta de polir Exemplo"}], "Ana")[0]
        S.par_save(polish["id"], S.par_clean({"nota": 4, "resumo": "Boa."}))
        self.assertEqual(self.view(polish["id"])["parecer"]["nota"], 4)
        self.store.settings["ai"] = False
        self.assertNotIn("parecer", self.view(polish["id"]))
        self.store.settings["ai"] = True
        self.assertEqual(self.view(polish["id"])["parecer"]["nota"], 4, "guardado: volta com a IA")

    def test_as_novidades_so_vao_para_a_conversa_com_elas_ligadas(self):
        lamp = self.store.create_items([{"room": self.store.data["rooms"][0]["id"], "name": "Lâmpada Lumi LX20", "cat": "eletronicos"}], "Ana")[0]
        S.news_save_result(lamp["id"], S.news_clean({"novidades": [{"tipo": "firmware", "titulo": "Firmware novo", "data": "2026-10-20", "url": "https://exemplo.com.br/lx20"}]}))
        for screen in ({"view": "item", "item": lamp["id"]}, {"view": "news"}):
            self.assertIn("Firmware novo", S.chat_context(screen), screen)
            self.store.settings["news"] = False
            text = S.chat_context(screen)
            self.assertNotIn("Firmware novo", text, screen)
            self.assertNotIn("Novidades:", text, screen)
            self.store.settings["news"] = True
            self.assertIn("Firmware novo", S.chat_context(screen), screen)


if __name__ == "__main__":
    import unittest
    unittest.main()
