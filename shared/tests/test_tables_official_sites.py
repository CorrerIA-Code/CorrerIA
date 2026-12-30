"""O robô dos sites oficiais (tools/tables/robot/official_sites.py e central_bank.py), com um Wikidata, um Banco Central e um registro.br de mentira: um site só entra
sozinho quando duas fontes confirmam."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
import unittest.mock as mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools", "tables", "robot"))
import central_bank  # noqa: E402
import fetch  # noqa: E402
import official_sites as sites  # noqa: E402
import update  # noqa: E402

BANK = {"nome": "do Banco Exemplo", "site": "bancoexemplo.com.br", "outros": [], "no_endereco": ["bancoexemplo"], "na_mensagem": ["banco exemplo"], "cnpj": ["11222333"], "wikidata": "Q1"}
SHOP = {"nome": "da Loja Azul", "site": "lojaazul.com", "outros": ["lj.az"], "no_endereco": ["lojaazul"], "na_mensagem": ["loja azul"], "cnpj": [], "wikidata": "Q2"}
TABLE = {"name": "scam-signs", "updated": "2026-10-01", "source": "https://exemplo.test/", "about": "Exemplo",
         "data": {"marcas": [BANK, SHOP], "encurtadores": ["cur.to"], "iscas": ["pix"], "servicos": {"paginas.test": "Páginas"}, "conversas": {"conversa.me": "Conversa"}, "abre": {"mapa.ex": "um mapa"},
                  "finais": ["com"], "finais_com_barra": ["me"]}}
DAY = "2026-12-30"


def claim(url, rank="normal", **more):
    return {"rank": rank, "mainsnak": {"datavalue": {"value": url}}, **more}


class Base(unittest.TestCase):
    def setUp(self):
        self.claims = {"Q1": [claim("https://www.bancoexemplo.com.br/")], "Q2": [claim("https://lojaazul.com")]}
        self.domains = [("11222333", "bancoexemplo.com.br", "Dominio próprio")]
        self.owners = {"bancoexemplo.com.br": "11.222.333/0001-81"}
        self.first, self.second = ["cur.to"], ["cur.to"]
        self.down, self.asked = set(), []
        for target, name, value in ((sites, "PAUSE", 0), (central_bank, "FEWEST_DOMAINS", 1), (central_bank, "FEWEST_BANKS", 1)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def get(self, url, limit=0):
        self.asked.append(url)
        if any(url.startswith(x) for x in self.down):
            raise fetch.FetchError("sem resposta (TimeoutError)")
        if url.startswith(sites.WIKIDATA):
            return json.dumps({"entities": {code: {"claims": {"P856": claims}} for code, claims in self.claims.items()}}).encode()
        if url.startswith(central_bank.SERVICE):
            return json.dumps({"value": [{"CNPJ": c, "DOMINIO": d, "TIPO_DE_DOMINIO": t} for c, d, t in self.domains]}).encode()
        if url.startswith(sites.OWNERS):
            name = url.removeprefix(sites.OWNERS)
            if name not in self.owners:
                raise fetch.FetchError("o site respondeu 404")
            number = self.owners[name]
            return json.dumps({"entities": [{"roles": ["technical"], "publicIds": [{"type": "cnpj", "identifier": "99.999.999/0001-99"}]},
                                            {"roles": ["registrant"], "publicIds": [{"type": "cnpj" if "/" in number else "cpf", "identifier": number}]}]}).encode()
        return json.dumps({"list": self.first}).encode() if url == sites.MISP else ("# lista\n" + "\n".join(self.second)).encode()

    def update(self):
        before = copy.deepcopy(TABLE)
        *done, wrong = sites.update(TABLE, DAY, self.get)
        self.assertEqual((TABLE, wrong), (before, {}), "a tabela de antes não muda por dentro")
        return tuple(done)


class SitesTest(Base):
    def test_nothing_new(self):
        self.assertEqual(self.update(), (None, [], [], {}))
        self.assertEqual(len([u for u in self.asked if u.startswith(sites.OWNERS)]), 1, "cada domínio uma vez, e só os .br")

    def test_two_sources_put_a_site_in(self):
        self.claims["Q1"].append(claim("http://www.novobanco.com.br/conta"))
        self.domains += [("11222333", "app.bancodigital.com.br", "Dominio próprio"), ("11222333", "docolega.com.br", "Domínio de intregrante do conglomerado"), ("99999999", "deoutro.com.br", "Dominio próprio")]
        self.owners |= {"novobanco.com.br": "11.222.333/0002-62", "bancodigital.com.br": "11.222.333/0001-81", "docolega.com.br": "11.222.333/0001-81"}
        table, added, doubts, failed = self.update()
        self.assertEqual((table["updated"], table["data"]["marcas"][0]["outros"]), (DAY, ["novobanco.com.br", "app.bancodigital.com.br"]))
        self.assertEqual((added, doubts, failed), (["novobanco.com.br (do Banco Exemplo)", "app.bancodigital.com.br (do Banco Exemplo)"], [], {}))

    def test_one_source_is_only_a_doubt(self):
        # naoexiste.com.br: ninguém é dono, e qualquer um pode registrar; não entra e não vira issue
        self.claims["Q1"] += [claim("https://bancofalso.com.br"), claim("https://semdono.com.br"), claim("https://naoexiste.com.br"), claim("https://bancoexemplo.com")]
        self.claims["Q2"].append(claim("https://lojaazul.net"))
        self.owners |= {"bancofalso.com.br": "44.555.666/0001-77", "semdono.com.br": "529.982.247-25"}
        table, added, doubts, _ = self.update()
        self.assertEqual((table, added), (None, []))
        self.assertEqual(sorted(d["mark"].split()[-1] for d in doubts), ["bancoexemplo.com", "bancofalso.com.br", "lojaazul.net", "semdono.com.br"])
        self.assertNotIn("529", json.dumps(doubts), "de quem é o domínio não vai para a issue")

    def test_what_is_left_out(self):
        self.claims["Q1"] += [claim("https://velho.com.br", "deprecated"), claim("https://antigo.com.br", qualifiers={"P582": []}), claim("https://bancoexemplo.it"), claim("https://conta.bancoexemplo.com.br/x"),
                              claim("javascript:alert(1)"), claim("https://[lixo"), {"rank": "normal", "mainsnak": {}}]
        self.assertEqual(self.update(), (None, [], [], {}))

    def test_a_site_that_changed_owner(self):
        for now, said in (("44.555.666/0001-77", "outro CNPJ"), (None, "não conhece mais")):
            with self.subTest(said):
                self.owners = {"bancoexemplo.com.br": now} if now else {}
                table, _, doubts, failed = self.update()
                self.assertEqual((table, failed, len(doubts)), (None, {}, 1))
                self.assertIn(said, doubts[0]["body"])

    def test_one_source_down_does_not_stop_the_others(self):
        self.first = self.second = ["cur.to", "novo.ly"]
        self.down = {sites.WIKIDATA, sites.OWNERS, central_bank.SERVICE}
        table, added, doubts, failed = self.update()
        self.assertEqual((table["data"]["encurtadores"], added, doubts), (["cur.to", "novo.ly"], ["1 encurtadores"], []))
        self.assertEqual(failed, dict.fromkeys(("Wikidata", "Banco Central", "registro.br"), "sem resposta (TimeoutError)"))

    def test_the_shorteners(self):
        self.first = ["cur.to", "novo.ly", "sozinho.ly", "lj.az", "paginas.test", "conversa.me", "mapa.ex", "a.b.ly", "<b>.ly"]
        self.second = [x for x in self.first if x != "sozinho.ly"]
        table, added, _, _ = self.update()
        self.assertEqual((table["data"]["encurtadores"], added), (["cur.to", "novo.ly"], ["1 encurtadores"]))
        self.first = self.second = [f"curto{i}.ly" for i in range(sites.MOST_NEW + 1)]
        table, _, doubts, _ = self.update()
        self.assertEqual((table, len(doubts)), (None, 1))

    def test_an_answer_of_another_form(self):
        for read in (lambda get: sites.wikidata_sites(["Q1"], get), lambda get: sites.read_owner("a.com.br", get), sites.read_shorteners, central_bank.verified_domains, central_bank.banks):
            for answer in (b"<html>", b"[]", b'{"error": {}}', b'{"value": [1], "entities": [1], "list": 1}'):
                with self.subTest(answer=answer), self.assertRaises(fetch.WrongPage):
                    read(lambda url, limit, answer=answer: answer)

    def test_many_brands_in_few_requests(self):
        sites.wikidata_sites([f"Q{i}" for i in range(51)], self.get)
        self.assertEqual(len(self.asked), 2)

    def test_the_banks(self):
        rows = [{"CNPJ": "11222333", "NOME_INSTITUICAO": "BANCO EXEMPLO S.A.", "SITIO_NA_INTERNET": "WWW.BANCOEXEMPLO.COM.BR"}, {"CNPJ": "x", "NOME_INSTITUICAO": "", "SITIO_NA_INTERNET": None}]
        asked = []

        def get(url, limit):
            asked.append(url)
            return json.dumps({"value": rows}).encode()
        self.assertEqual(central_bank.banks(get), [{"cnpj": "11222333", "nome": "BANCO EXEMPLO S.A.", "site": "WWW.BANCOEXEMPLO.COM.BR"}])
        self.assertNotRegex(asked[0], "MAIL|TELEFONE|ENDERECO")
        self.assertEqual(sites.site_of("WWW.BANCOEXEMPLO.COM.BR"), "bancoexemplo.com.br")
        for name, read in (("FEWEST_BANKS", central_bank.banks), ("FEWEST_DOMAINS", central_bank.verified_domains)):
            with self.subTest(name), mock.patch.object(central_bank, name, 9), self.assertRaisesRegex(fetch.WrongPage, "só"):
                read(get if name == "FEWEST_BANKS" else self.get)

    def test_the_table_of_today_is_written_the_same(self):
        with open(os.path.join(ROOT, "shared", "tables", "scam-signs.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertEqual(sites.dump(json.loads(text)), text)


class RunTest(Base):
    def test_a_round(self):
        self.claims["Q1"].append(claim("https://novobanco.com.br"))
        self.claims["Q2"].append(claim("https://lojaazul.net"))
        self.owners["novobanco.com.br"] = "11.222.333/0001-81"
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            path = os.path.join(folder, "scam-signs.json")
            update.write(path, sites.dump(TABLE))
            run = lambda save, due=lambda name: True: update.run_official_sites(folder, DAY, save, due, lambda table, today: sites.update(table, today, self.get))  # noqa: E731
            issues, failed, message = run(False)
            self.assertEqual(([x["title"] for x in issues], failed, message), (["É golpe?: conferir o site lojaazul.net, da Loja Azul"], [], "Sites oficiais: novobanco.com.br (do Banco Exemplo)"))
            self.assertIn("scam-signs.json", issues[0]["body"])
            self.assertEqual(json.loads(Path(path).read_text(encoding="utf-8"))["updated"], "2026-10-01")
            run(True)
            self.assertEqual(json.loads(Path(path).read_text(encoding="utf-8"))["data"]["marcas"][0]["outros"], ["novobanco.com.br"])
            self.assertEqual(run(True)[2], "", "a segunda rodada não muda nada")
            self.asked.clear()
            self.assertEqual((run(True, lambda name: False), self.asked), (([], [], ""), []), "fora da vez, nem pergunta")
            self.claims, self.down = {"Q1": 1}, {sites.OWNERS}
            issues, failed, _ = run(True, lambda name: name == "Donos dos sites no registro.br")
            self.assertEqual(([x["title"] for x in issues], failed), (["Sites oficiais no Wikidata: não entendi a resposta"], ["Donos dos sites no registro.br: sem resposta (TimeoutError)"]))


if __name__ == "__main__":
    unittest.main()
