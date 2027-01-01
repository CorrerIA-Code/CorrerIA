"""As instruções das tabelas que só uma pessoa confere (tools/tables/robot/by_hand.py): cada uma diz o endereço, onde olhar, o valor de hoje e o que fazer depois."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TABLES = os.path.join(ROOT, "shared", "tables")
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import by_hand  # noqa: E402
import issues  # noqa: E402
import update  # noqa: E402


def issue(table, **changes):
    content = {**update.load(TABLES, table), **changes}
    return by_hand.issue(table, content, *update.BY_HAND[table][1:])


class ByHand(unittest.TestCase):
    def test_every_table_checked_by_a_person_has_its_steps(self):
        self.assertEqual(set(by_hand.STEPS), set(update.BY_HAND))

    def test_what_every_issue_says(self):
        for table in by_hand.STEPS:
            title, text = issue(table)
            with self.subTest(table=table):
                self.assertNotIn(f"{table}:", title.replace("streamings do Brasil", ""), "o nome dela em português, e não o do arquivo")
                self.assertNotIn("não está mais na tabela", text, "todo caminho existe na tabela de verdade")
                self.assertIn(f"/edit/main/tables/{table}.json", text, "o atalho para mudar")
                self.assertRegex(text, r"(?m)^### 1\. .+\n1\. ", "um passo a passo numerado")
                for part in ("**Nada mudou:**", "**Mudou:**", "**A página não abriu ou não diz:**"):
                    self.assertIn(part, text)
                self.assertTrue(all(url.startswith("https://") and " " not in url for url in re.findall(r"\]\(([^)]*)\)", text)))
                self.assertLess(len(text), issues.MAX_BODY)

    def test_the_price_of_whatsapp(self):
        title, text = issue("whatsapp-price", updated="2026-12-29", data={"gratis_por_mes": 1000, "dolar_por_resposta": 0.0068})
        self.assertEqual(title, "Conferir o preço do WhatsApp: começou um trimestre")
        self.assertIn("Conferida pela última vez em 29/12/2026.", text)
        self.assertIn("(https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)", text)
        self.assertIn("| Preço de uma resposta, em dólar | 0,0068 | `dolar_por_resposta` |", text)
        self.assertIn("| Respostas grátis por mês | 1.000 | `gratis_por_mes` |", text)
        self.assertIn("troque `2026-12-29` pelo dia de hoje", text)

    def test_a_list_becomes_boxes_to_tick(self):
        _, text = issue("subscriptions")
        rows = update.load(TABLES, "subscriptions")["data"]
        self.assertEqual(text.count("- [ ] ["), len(rows["promocoes"]) + len(rows["precos"]))
        self.assertIn(f"- [ ] [{rows['promocoes'][0]['nome']}]({rows['promocoes'][0]['url']})", text)
        code, phrase = next(iter(update.load(TABLES, "service-errors")["data"]["whatsapp"].items()))
        self.assertIn(f"- [ ] `{code}`: {phrase}", issue("service-errors")[1], "o código com a nossa frase, para comparar o sentido")

    def test_a_table_that_lost_a_field_still_opens_the_issue(self):
        self.assertIn("| Respostas grátis por mês | não está mais na tabela |", issue("whatsapp-price", data={"dolar_por_resposta": 0.0068})[1])
        self.assertIn("### No fim", issue("subscriptions", data={})[1])


if __name__ == "__main__":
    unittest.main()
