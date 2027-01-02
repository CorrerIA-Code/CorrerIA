"""As instruções das issues em que uma pessoa confere (tools/tables/robot/by_hand.py): cada uma diz o endereço, onde olhar, o valor de hoje e o que fazer depois."""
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
import watch  # noqa: E402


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


def changed_page(name):
    """O passo a passo de uma página da vigia, com as tabelas de verdade."""
    _, tables, title, url, _ = next(page for page in watch.PAGES if page[0] == name)
    contents = {table: update.load(TABLES, table) for table in tables}
    return by_hand.changed_page(title, url or contents[tables[0]]["source"], contents)


class ChangedPage(unittest.TestCase):
    def check(self, text):
        self.assertRegex(text, r"(?ms)^### 1\. .+\n1\. .+^### 2\. .+\n1\. .+^### 3\. .+\n1\. .+^### No fim\n- ", "um passo a passo numerado")
        for part in ("](https://", "python3 tools/test.py ", "feche esta issue", "peça à IA", "**A página não abriu ou não diz:**"):
            self.assertIn(part, text)
        self.assertTrue(all(url.startswith("https://") and not re.search(r"[\s(]", url) for url in re.findall(r"\]\(([^)]*)\)", text)))
        for path in re.findall(r"(?<![\w./-])(?:tools|shared|apps|\.agents)/[\w./-]*\w", text):
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), f"{path} não existe no repositório")

    def test_every_watched_page_has_its_steps(self):
        for name, tables, title, _, _ in watch.PAGES:
            with self.subTest(page=name):
                text = changed_page(name)
                self.check(text)
                for table in tables:
                    self.assertIn(f"/edit/main/tables/{table}.json", text, "o atalho para mudar")
                for path in re.findall(r"`([a-z_]+(?:\.[a-z_]+)+)`", title) if tables else ():
                    if not path.endswith((".py", ".js")):
                        self.assertIn(f"| `{path}` | ", text, "o nome que o título diz existe na tabela")

    def test_the_value_of_today(self):
        text = changed_page("brave-rate")
        self.assertIn(f"| `brave.por_segundo` | {update.load(TABLES, 'service-limits')['data']['brave']['por_segundo']} |", text)
        self.assertIn("--apps shared/tables/service-limits.json`", text)
        self.assertNotIn("| Hoje |", changed_page("vaccines-list"), "sem um nome no título, não há o que mostrar")

    def test_a_page_of_two_tables(self):
        text = changed_page("open-facts-api")
        self.assertIn("`shared/tables/service-addresses.json` ou `shared/tables/service-limits.json`", text)
        self.assertIn("--apps shared/tables/service-addresses.json shared/tables/service-limits.json`", text)

    def test_a_page_that_only_the_code_reads(self):
        text = changed_page("mercado-livre-condition")
        self.assertIn("Rode `python3 tools/test.py economia` e `python3 tools/test.py inventaria`.", text, "um arquivo de dois módulos")
        self.assertIn("/blob/main/shared/python/mercado_livre_condition.py)", text)
        self.assertIn("`.agents/skills/release/SKILL.md`", text)
        self.assertNotIn("Commit changes", text)
        for name, tables, *_ in watch.PAGES:
            if not tables:
                for app in re.findall(r"tools/test\.py (\w+)", changed_page(name)):
                    self.assertTrue(os.path.isdir(os.path.join(ROOT, "apps", app)), f"{name}: {app}")


if __name__ == "__main__":
    unittest.main()
