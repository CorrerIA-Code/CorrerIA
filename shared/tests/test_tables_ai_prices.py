"""Os preços das IAs no robô das tabelas (tools/tables/robot/ai_prices.py), com trechos das três páginas em shared/tests/pages: o preço com dia marcado, a página que
não foi entendida, o salto, o modelo que sumiu e a comparação com o models.dev."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools", "tables", "robot"))
import ai_prices as prices  # noqa: E402
import fetch  # noqa: E402
import update  # noqa: E402

FILES = {"claude": "claude-pricing.md", "gemini": "gemini-pricing.md", "chatgpt": "openai-pricing.md"}
TODAY = "2026-12-29"
USES = {"gemini": {"fala": ["gemini-transcribe-1"], "sentido": ["gemini-embedding-001", "gemini-embedding-2"]}, "chatgpt": {"fala": ["gpt-transcribe"]}}


def page(company):
    with open(os.path.join(HERE, "pages", FILES[company]), encoding="utf-8") as f:
        return f.read()


def price(entry, out, read=None, write=None, since="", **more):
    return {"desde": since, "entrada": entry, "saida": out, "cache_lido": read, "cache_gravado": write, **more}


def empty(day="2026-12-20"):
    return {"name": "ai-prices", "updated": day, "source": "https://platform.claude.com/docs/en/about-claude/pricing", "about": "Exemplo", "data": {"empresas": {}, "modelos": {}}}


class Site:
    """As três páginas; pages[empresa] troca uma, e None é a que não abre."""

    def __init__(self, **pages):
        self.pages = {**{c: page(c) for c in FILES}, **pages}

    def __call__(self, url):
        text = self.pages[next(c for c, u in prices.PAGES.items() if u == url)]
        if text is None:
            raise fetch.FetchError("o site respondeu 503")
        return text


class ReadTest(unittest.TestCase):
    def test_claude(self):
        models, extra = prices.read_page("claude", page("claude"), USES)
        self.assertEqual(extra, {"busca": [{"desde": "", "preco": 10}]})
        self.assertEqual(models, {
            "claude-fable-5-2": [price(8, 40, 0.2, 10)], "claude-mythos-5-2": [price(8, 40, 0.2, 10)], "claude-opus-5-6": [price(4, 20, 0.2, 5)], "claude-sonnet-5": [price(2, 10, 0.2, 2.5)],
            "claude-haiku-5-5": [price(0.1, 0.5, 0.01, 0.125, grande={"acima": 100_000, "entrada": 0.5, "saida": 2.5, "cache_lido": 0.05, "cache_gravado": 0.625})]}, "sem o que saiu do ar")

    def test_gemini(self):
        models, extra = prices.read_page("gemini", page("gemini"), USES)
        self.assertEqual(extra, {"busca": [{"desde": "", "preco": 14}]})
        self.assertEqual(models, {
            "gemini-helium": [price(1.5, 7.5, 0.075)], "gemini-3.8-flash": [price(0.75, 3.75, 0.075), price(1.5, 7.5, 0.15, since="2027-01-01")],
            "gemini-3.1-flash-lite": [price(0.25, 1.5, 0.025)], "gemini-transcribe-1": [price(1.25, 7.5)], "gemini-embedding-001": [price(0.15, 0)],
            "gemini-5-pro": [price(2, 12, 0.2, grande={"acima": 200_000, "entrada": 4, "saida": 18, "cache_lido": 0.4, "cache_gravado": None})]}, "só o preço normal, sem o de foto")

    def test_chatgpt(self):
        models, extra = prices.read_page("chatgpt", page("chatgpt"), USES)
        self.assertEqual(extra, {"busca": [{"desde": "", "preco": 10}], "fala": [{"desde": "", "preco": 0.0045}]})
        self.assertEqual(sorted(models), ["gpt-5-vega", "gpt-5.6-terra", "gpt-6-luna", "gpt-6.2-sol", "gpt-6.3-astra"])
        self.assertEqual(models["gpt-6.2-sol"], [price(2, 10, 0.1, 2.5, grande={"acima": 272_000, "entrada": 4, "saida": 15, "cache_lido": 0.2, "cache_gravado": 5})])
        self.assertEqual((models["gpt-5.6-terra"], models["gpt-5-vega"]), ([price(2, 12, 0.2)], [price(0.75, 4.5, 0.075)]))

    def test_a_dated_price_in_the_other_two(self):
        text = page("claude").replace("| Claude Opus 5.6 | $4 / MTok |", "| Claude Opus 5.6 | $4 / MTok through January 31, 2027<br/>$3 / MTok starting February 1, 2027 |")
        self.assertEqual([(r["desde"], r["entrada"], r["saida"]) for r in prices.read_page("claude", text, USES)[0]["claude-opus-5-6"]], [("", 4, 20), ("2027-02-01", 3, 20)])

    def test_what_it_does_not_understand_stops_the_company(self):
        for company, old, new, why in (
                ("claude", "$4 / MTok", "$4 per call", "não entendi um preço do claude-opus-5-6"), ("claude", "Claude Opus 5.6 |", "Claude Opus 5.6 (new customers) |", "não entendi a nota"),
                ("claude", "| $20 / MTok |", "|", "uma linha com 5 colunas"), ("claude", "## Feature-specific", "Feature-specific", "não achei a parte"), ("claude", "## Model pricing", "## Models", "não achei a parte"),
                ("claude", "web search costs", "web search is", "busca na internet"), ("claude", "over 100,000", "over 200,000", "faixa de pedido grande"), ("claude", "$4 / MTok", "$4000 / MTok", "alto demais"),
                ("claude", "Base input tokens", "Input", "não entendi um preço"), ("claude", "Claude Sonnet 5 |", "Claude Opus 5.6 |", "duas linhas"), ("claude", "Claude Opus 5.6 |", "Opus |", "não entendi o modelo"),
                ("claude", "$0.50 / MTok | $0.625", "$50 / MTok | $0.625", "salto grande demais"),
                ("gemini", "$1.50\n</td>", "$1.50 per image\n</td>", "não entendi um preço do gemini-helium"), ("gemini", "\nStandard\n", "\nNormal\n", "não achei o preço normal"), ("gemini", "Input price", "Cost", "não achei a entrada"),
                ("gemini", "January 1, 2027", "January 41, 2027", "não entendi a data"), ("gemini", "then $14 per", "then $15 per", "busca na internet"), ("gemini", "## Pricing for tools", "", "não achei a parte"),
                ("gemini", "then $14", "free", "busca na internet"), ("gemini", "> 200k tokens", "> 300k tokens", "faixa de pedido grande"),
                ("chatgpt", "| gpt-6.2-sol | $2.00", "| gpt-6.2-sol | free", "não entendi um preço do gpt-6.2-sol"), ("chatgpt", "up to 272,000", "above 272,000", "pedido é grande"), ("chatgpt", "$0.0045 / minute", "$0.0045", "fala por minuto"),
                ("chatgpt", "### Standard", "### Normal", "não achei a parte"), ("chatgpt", "gpt-6-luna", "gpt-6.2-sol", "duas linhas"), ("chatgpt", "| gpt-6.2-sol | $2.00", "| gpt-6.2-sol | $0.00", "falta um preço")):
            text = page(company).replace(old, new, 1 if company != "gemini" or "then $14" not in old or new == "then $15 per" else -1)
            self.assertNotEqual(text, page(company), old)
            with self.subTest(old=old[:30], new=new[:30]):
                with self.assertRaisesRegex(prices.WrongPage, why):
                    prices.read_page(company, text, USES)
        with self.assertRaisesRegex(prices.WrongPage, "só 1 modelos"):
            prices.read_page("claude", "\n".join(x for x in page("claude").splitlines() if not x.startswith("| Claude") or "Fable" in x), USES)


class MergeTest(unittest.TestCase):
    def update(self, table, today=TODAY, **pages):
        return prices.update(table, today, Site(**pages), uses=USES)

    def test_the_first_time_and_the_next_day(self):
        table, wrong, failed = self.update(empty())
        self.assertEqual((wrong, failed, table["updated"]), ({}, {}, TODAY))
        self.assertEqual([r["desde"] for r in table["data"]["modelos"]["gemini-3.8-flash"]], [TODAY, "2027-01-01"])
        self.assertEqual({(c["lido"], c["fonte"].split("/")[2]) for c in table["data"]["empresas"].values()}, {(TODAY, h) for h in ("platform.claude.com", "ai.google.dev", "developers.openai.com")})
        again = self.update(table, "2026-12-30")[0]
        self.assertEqual((again["updated"], again["data"]["modelos"]), ("2026-12-30", table["data"]["modelos"]), "o preço que não mudou mantém o desde")
        self.assertEqual(prices.changes(table["data"], again["data"]), [])
        self.assertEqual(json.loads(prices.dump(again)), again)

    def test_the_day_the_price_changes(self):
        table = self.update(empty())[0]
        later = self.update(table, "2027-01-02")[0]["data"]["modelos"]["gemini-3.8-flash"]
        self.assertEqual(later, [price(1.5, 7.5, 0.15, since="2027-01-01")], "a página ainda com as duas linhas")
        plain = page("gemini").replace("$0.75 through December 31, 2026.   \n$1.50 starting January 1, 2027.", "$1.50").replace("$3.75 through December 31, 2026.   \n$7.50 starting January 1, 2027.", "$7.50")
        plain = plain.replace("$0.075 through December 31, 2026.   \n$0.15 starting January 1, 2027.   \n$0.50 / 1,000,000 tokens per hour (storage price) through December 31, 2026.", "$0.15")
        self.assertNotIn("2027", plain)
        self.assertEqual(self.update(table, "2027-01-02", gemini=plain)[0]["data"]["modelos"]["gemini-3.8-flash"], later, "e só com o preço novo")
        gone = self.update(table, TODAY, gemini=plain.replace("$1.50", "$0.75").replace("$7.50", "$3.75"))[0]["data"]["modelos"]["gemini-3.8-flash"]
        self.assertEqual(len(gone), 1, "o aumento que a página não anuncia mais não acontece")

    def test_a_change_without_a_date_is_from_today(self):
        table = self.update(empty(), "2026-12-01")[0]
        new, _, _ = self.update(table, TODAY, claude=page("claude").replace("| $4 / MTok", "| $3 / MTok"))
        self.assertEqual(new["data"]["modelos"]["claude-opus-5-6"], [price(3, 20, 0.2, 5, since=TODAY)])
        self.assertEqual(new["data"]["modelos"]["claude-fable-5-2"][0]["desde"], "2026-12-01")
        self.assertEqual(prices.changes(table["data"], new["data"]), ["claude-opus-5-6: 3 e 20"])

    def test_the_locks(self):
        table = self.update(empty())[0]
        new, wrong, failed = self.update(table, "2026-12-30", claude=page("claude").replace("| $4 / MTok", "| $90 / MTok"), chatgpt=None, gemini="<html>")
        self.assertEqual((new["data"], new["updated"]), (table["data"], TODAY), "nada mudou, nem o dia")
        self.assertIn("salto grande demais em claude-opus-5-6: de 4.0 para 90.0", wrong["claude"])
        self.assertIn("não achei a parte", wrong["gemini"])
        self.assertEqual(failed, {"chatgpt": "o site respondeu 503"})
        new, wrong, _ = self.update(table, "2026-12-30", gemini="<html>")
        self.assertEqual(({c: x["lido"] for c, x in new["data"]["empresas"].items()}, list(wrong)), ({"claude": "2026-12-30", "gemini": TODAY, "chatgpt": "2026-12-30"}, ["gemini"]), "as outras seguem")

    def test_the_model_that_left_the_page_keeps_its_price(self):
        table = self.update(empty())[0]
        new = self.update(table, "2026-12-30", claude="\n".join(x for x in page("claude").splitlines() if "Claude Fable" not in x))[0]
        self.assertEqual(new["data"]["modelos"]["claude-fable-5-2"], table["data"]["modelos"]["claude-fable-5-2"])


class RunTest(unittest.TestCase):
    DEV = {"anthropic": {"models": {"claude-opus-5-6-20261101": {"cost": {"input": 4, "output": 20, "cache_read": 0.2, "cache_write": 5}}, "claude-sonnet-5": {"cost": None}, "x": 3}},
           "google": {"models": {"gemini-3.8-flash": {"cost": {"input": 1.5, "output": 7.5, "cache_read": 0.075}}}}, "openai": {"models": {}}}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        update.write(os.path.join(self.folder, "ai-prices.json"), prices.dump(empty()))
        update.write(os.path.join(self.folder, "ai-models.json"), json.dumps({"data": {"usos": {"gemini": {"fala": "gemini-transcribe-1", "sentido": "gemini-embedding-001"}, "chatgpt": {"fala": "gpt-transcribe"}}, "saem": {}}}))

    def run_it(self, save=True, today=TODAY, dev=None, **pages):
        def download(url):
            if dev is None:
                raise fetch.FetchError("fora")
            return json.dumps(dev).encode()
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            return *update.run_ai_prices(self.folder, today, save, Site(**pages), download), log.getvalue()

    def saved(self):
        return update.load(self.folder, "ai-prices")

    def test_a_good_day(self):
        self.run_it(save=False)
        self.assertEqual(self.saved(), empty(), "sem o --out, nada é gravado")
        issues, failed, message, summary, _ = self.run_it(dev=self.DEV)
        self.assertEqual((issues, failed, message.startswith("Preços das IAs: ")), ([], [], True))
        self.assertIn("| `gemini-3.8-flash` | entrada | 0.75 | 1.5 |", summary)
        self.assertNotIn("claude-opus-5-6` |", summary, "igual nos dois")
        self.assertEqual(self.run_it()[2], "", "a mesma leitura no mesmo dia: nada para o commit")
        issues, _, message, summary, _ = self.run_it(today="2026-12-30")
        self.assertEqual((message, self.saved()["updated"]), ("Preços das IAs: lidos, sem mudança", "2026-12-30"))
        self.assertIn("Nenhum preço mudou.", summary)
        self.assertIn("O models.dev não respondeu", summary)
        self.assertIn("Tudo igual ao models.dev.", self.run_it(today="2026-12-30", dev={**self.DEV, "google": {"models": {}}})[3])

    def test_a_strange_page_opens_an_issue_and_does_not_give_orders(self):
        self.run_it()
        issues, failed, _, _, log = self.run_it(today="2026-12-30", claude=page("claude").replace("Claude Opus 5.6 |", "Claude Opus 5.6 (``` @ana ::add-mask::x) |"), chatgpt=None)
        self.assertEqual((len(issues), failed), (1, ["Preços do ChatGPT: o site respondeu 503"]))
        self.assertIn(prices.PAGES["claude"], issues[0]["body"])
        self.assertIn("''' @ana", issues[0]["body"], "o texto da página fica preso no bloco")
        self.assertNotRegex(log, r"(?m)^\s*(::|##\[)")


if __name__ == "__main__":
    unittest.main()
