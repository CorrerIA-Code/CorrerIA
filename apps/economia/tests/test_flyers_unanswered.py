"""O folheto quando alguém não responde (o site de folhetos, a IA das capas), quando ele vence e quando a casa muda de cidade. Lojas inventadas."""
import unittest
from unittest import mock

from fake_ha import Err
from support import CLOSES
from test_flyers import JPG, Base

OFFER = {"ofertas": [{"produto": "Café Lume 500 g", "preco": 9.9}], "lista": []}


class Flyers(Base):
    def setUp(self):
        super().setUp()
        self.cfg = self.config(lista=[{"produto": "Café"}])
        self.S.silent_stores.reset_query()

    def search(self, name="Rede", cfg=None):
        res, st = self.S.search_flyers(cfg or self.cfg, [{"nome": name, "categoria": "mercados"}])
        return [c["lojas"][0]["folheto"].strip("/").split("-")[-1] for c, _ in res], st[self.S.norm(name)]

    def kept(self):
        return self.S.read_json(self.S.FLYERS)

    def reads(self, answer=OFFER, name="Rede"):
        asked = []
        self.ha.ai_answers(("Ler os encartes", name, "Extraia as ofertas"), lambda body: asked.append(1) or answer)
        return asked

    def undated(self, name, fid):
        """A página da loja no Seus Folhetos, com um folheto sem data."""
        self.stores.pages[f"/seusfolhetos/{name}-ofertas"] = (200, f'<html><a href="/seusfolhetos/{name}-ofertas/folheto-semanal">Semana</a></html>', "text/html")
        self.stores.pages[f"/seusfolhetos/{name}-ofertas/folheto-semanal"] = (200, f'<html><img src="/public/gimg/{fid}/8/1-800-2400.jpg"></html>', "text/html")
        self.stores.pages[f"/public/gimg/{fid}/8/1-800-2400.jpg"] = (200, JPG, "image/jpeg")


class DidNotReply(Flyers):
    def test_a_site_that_falls_for_a_minute(self):
        """Com os quatro fora do ar por um instante, a loja ficava sete dias sem folheto. Agora a próxima busca acha."""
        reads = self.reads()
        self.kimbino("rede", [(1234567, -3, 4)])
        real = self.S.web.answer_page
        with mock.patch.object(self.S.web, "answer_page", mock.Mock(side_effect=OSError("caiu"))):
            found, st = self.search()
        self.assertEqual((found, st["sem_resposta"], "sem_folheto" in st), ([], [a["nome"] for a in self.S.AGGREGATORS], False))
        self.assertEqual(self.S.answers.notices(), ["Kimbino, Seus Folhetos, Portafolhetos e Catálogos Ofertas não responderam. Os folhetos ficam para a próxima busca."])
        self.assertIs(self.S.web.answer_page, real)
        self.assertEqual((self.search()[0], reads), (["1234567"], [1]))

    def test_the_robots_file_that_did_not_come(self):
        """Era lembrado por um dia como se o site não deixasse."""
        self.reads()
        self.kimbino("rede", [(1234567, -3, 4)])
        self.stores.pages["/kimbino/robots.txt"] = CLOSES
        self.assertEqual(self.search()[1]["sem_resposta"], ["Kimbino"])
        del self.stores.pages["/kimbino/robots.txt"]
        self.assertEqual(self.search()[0], ["1234567"])

    def test_one_that_answered_someone_is_not_named(self):
        """O aviso da busca é do site que não respondeu a nenhuma loja; a loja que ele deixou sem resposta diz na linha dela."""
        self.reads()
        self.kimbino("rede", [(1234567, -3, 4)])
        self.stores.pages["/kimbino/lua/"] = CLOSES
        _res, st = self.S.search_flyers(self.cfg, [{"nome": n, "categoria": "mercados"} for n in ("Lua", "Rede")])
        self.assertEqual((st["lua"]["sem_resposta"], self.S.answers.notices()), (["Kimbino"], []))

    def test_the_silent_site_does_not_hold_the_search(self):
        """Depois de duas lojas sem resposta, ele não é mais perguntado nesta busca: cada espera são 20 segundos."""
        for name in ("lua", "sol", "mar"):
            self.stores.pages[f"/kimbino/{name}/"] = CLOSES
        _res, st = self.S.search_flyers(self.cfg, [{"nome": n, "categoria": "mercados"} for n in ("Lua", "Sol", "Mar")])
        self.assertEqual([st[n]["sem_resposta"] for n in ("lua", "sol", "mar")], [["Kimbino"]] * 3)
        self.assertEqual([len(self.stores.requests_of(f"/kimbino/{n}/")) for n in ("lua", "sol", "mar")], [1, 1, 0])

    def test_what_was_read_stays(self):
        """O folheto que ainda vale não some porque o site caiu depois de lido."""
        self.reads()
        self.kimbino("rede", [(1234567, -3, 4)])
        self.search()
        self.stores.pages["/kimbino/rede/"] = CLOSES
        found, st = self.search()
        self.assertEqual((found, st["guardados"], st["sem_resposta"]), (["1234567"], 1, ["Kimbino"]))

    def test_the_ai_did_not_look_at_the_covers(self):
        """A cota acabou na hora das capas, e a loja dizia que os folhetos não valiam para a cidade."""
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        self.ha.ai_answers(("Ler os encartes", "primeira página de", "Rede"), Err(500, "falhou"))
        _found, st = self.search()
        self.assertEqual(st["erro"], "A IA não respondeu na hora de olhar as capas dos folhetos. A próxima busca tenta de novo.")
        self.assertEqual(self.S.answers.notices(), ["A IA não respondeu. Os folhetos ficam para a próxima busca."])
        self.assertEqual(self.kept()["_vale"], {}, "e o que não se sabe não fica guardado")

    def test_the_covers_did_not_open(self):
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        for fid in (3000001, 3000002, 3000003):
            self.stores.pages[f"/kimbino/rede/ofertas-{fid}/"] = CLOSES
        self.assertEqual(self.search()[1]["erro"], self.S.weekly.SITE_STOPPED)
        self.assertEqual(self.ha.ai_calls, [])


class Expired(Flyers):
    def test_the_new_one_is_in_another_site(self):
        """Um site ainda mostra o vencido, sem a data; o novo, no seguinte, ficava escondido."""
        reads = self.reads()
        self.undated("rede", 7)
        self.search()
        cache = self.kept()
        next(iter(cache["itens"].values()))["ate"] = self.iso(-1)
        self.S.write_json(self.S.FLYERS, cache)
        self.stores.pages["/portafolhetos/rede/"] = (200, f'<html><a href="/portafolhetos/rede/ofertas-7654321/">x</a> <p>{self.br(0)} - {self.br(5)}</p></html>', "text/html")
        b = self.stores.base
        self.stores.pages["/portafolhetos/rede/ofertas-7654321/"] = (200, f'<html><img src="{b}/leafletscdn.com/0x0/data/7654321/9/1.jpg"></html>', "text/html")
        self.stores.pages["/leafletscdn.com/0x0/data/7654321/9/1.jpg"] = (200, JPG, "image/jpeg")
        _found, st = self.search()
        self.assertEqual((st["fonte"], len(reads)), ("Portafolhetos", 2))

    def test_the_date_only_the_ai_sees(self):
        """A validade já passada só estava na imagem: o preço valia naquela busca."""
        reads = self.reads({**OFFER, "validade": self.iso(-1)})
        self.undated("rede", 7)
        found, st = self.search()
        self.assertEqual((found, st["ofertas"], st["erro"]), ([], 0, f"O folheto do Seus Folhetos venceu em {self.br(-1)}."))
        self.search()
        self.assertEqual((len(reads), self.kept()["itens"]), (1, {}))

    def test_without_a_date_it_is_read_once(self):
        """Sem data em lugar nenhum, a IA o lia de novo toda semana. Com outra capa no mesmo endereço, é outro folheto."""
        reads = self.reads()
        self.undated("rede", 7)
        self.search()
        cache = self.kept()
        for kept in cache["itens"].values():
            kept["lido_em"] = "2020-01-01T00:00:00+00:00"
        self.S.write_json(self.S.FLYERS, cache)
        for _ in range(2):
            self.assertEqual(self.search()[0], [])
        self.assertEqual(len(reads), 1)
        self.undated("rede", 9)
        self.assertEqual((len(self.search()[0]), len(reads)), (1, 2))

    def test_the_one_still_there_after_two_months(self):
        """O vencido sai da memória depois de 60 dias sem ser visto, e não enquanto ainda está no site."""
        reads = self.reads()
        self.undated("rede", 7)
        fid = "seusfolhetos:seusfolhetos-rede-ofertas-folheto-semanal"
        self.S.write_json(self.S.FLYERS, {**self.kept(), "_vencidos": {fid: self.iso(-59), "kimbino:1": self.iso(-61)}})
        self.search()
        self.assertEqual((self.kept()["_vencidos"], reads), ({fid: self.iso(0)}, []))


class AnotherCity(Flyers):
    def test_the_covers_are_asked_again(self):
        """O «não vale» era da cidade antiga, e a loja ficava sem folheto na nova até ele vencer."""
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        here, asked = ["nao"], []
        self.ha.ai_answers(("Ler os encartes", "primeira página de", "Rede"), lambda body: asked.append(1) or {"encartes": [{"n": n, "vale": here[0]} for n in (1, 2, 3)]})
        self.reads()
        for _ in range(2):
            self.assertEqual(self.search()[1]["erro"], "Os folhetos desta semana não valem para a sua cidade.")
        self.assertEqual(len(asked), 1)
        here[0] = "sim"
        with mock.patch.object(self.S.weekly.postal_code, "cep_city", lambda cep, cache: ("Cidade Nova", "SP")):
            self.assertEqual(sorted(self.search()[0]), ["3000001", "3000002"])
            self.search()
        self.assertEqual(len(asked), 2)
        self.assertEqual({v["cidade"] for v in self.kept()["_vale"].values()}, {"cidade nova sp"})

    def test_the_answers_of_an_older_version(self):
        """Sem a cidade escrita, a resposta é da cidade da última leitura: na mesma, a IA não é perguntada; em outra, é."""
        self.kimbino("rede", [(3000001, -1, 5), (3000002, -2, 5), (3000003, -3, 5)])
        asked = []
        self.ha.ai_answers(("Ler os encartes", "primeira página de", "Rede"), lambda body: asked.append(1) or {"encartes": [{"n": n, "vale": "sim"} for n in (1, 2, 3)]})
        self.reads()
        old = {**self.kept(), "_vale": {f"kimbino:300000{n}": {"v": "nao", "ate": self.iso(5)} for n in (1, 2, 3)}}
        self.S.write_json(self.S.FLYERS, old)
        self.assertEqual((self.search()[0], asked), ([], []))
        self.S.write_json(self.S.FLYERS, old)
        with mock.patch.object(self.S.weekly.postal_code, "cep_city", lambda cep, cache: ("Cidade Nova", "SP")):
            self.assertEqual((len(self.search()[0]), asked), (2, [1]))


if __name__ == "__main__":
    unittest.main()
