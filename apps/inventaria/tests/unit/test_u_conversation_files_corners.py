"""As fotos e os arquivos que vêm na conversa do CorrerIA, e o que os outros módulos pedem ao InventarIA, no limite de cada regra. Casa de teste, hoje 04/11/2026."""
import base64
import unittest
import unittest.mock as mock

from _ask import ask
from _boot import UnitBase, helpers

from assistant import files as F, values_inventaria as values
from integrations import apps as integrations_apps
import settings

TV, SOUND = "sal-007", "sal-009"


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings.update(ai=True, consumiveis=True, anexos=True, bens=True)

    def refused(self, part, fn, *a):
        with self.assertRaises(values.ToolError) as e:
            fn(*a)
        self.assertIn(part, str(e.exception))

    def consumables(self, *names, **more):
        room = self.store.create_room({"kind": "consumiveis"})
        made = self.store.create_items([{"room": room["id"], "name": n or "x"} for n in names], None)
        for it, n in zip(made, names, strict=True):
            it.update(name=n, **more)
        return made


class Photos(Base):
    def test_which_photos_came(self):
        one, two = {"b64": "a"}, {"b64": "b"}
        for attachment, several, came in ((one, [one, two], [one, two]), (one, [], [one]), (one, None, [one]), (one, {"b64": "b"}, [one]), (None, None, []), (one, ["torto", two], [two])):
            self.assertEqual(F._came_list(attachment, several), came)

    def test_the_numbers_of_the_photos(self):
        self.assertEqual([F._numbers(v, 3, "") for v in (None, [], 2, [3, 1, 3])], [None, None, [2], [3, 1]])
        for bad in ("1", 1.5, [1.5], [True], ["1"], {"a": 1}, {}):
            self.refused("fotos é uma lista", F._numbers, bad, 3, "")
        for bad in ([0], [4]):
            self.refused("não há a foto", F._numbers, bad, 3, "")

    def test_the_same_thing_in_two_photos(self):
        """Todas as palavras de um nome, duas pelo menos, dentro do outro."""
        same = lambda a, b: F._same_thing(a, b)  # noqa: E731
        self.assertEqual([same("Ventilador Brisa", "Ventilador de mesa Brisa 30"), same("Ventilador", "Ventilador Brisa"), same("Ventilador", "VENTILADOR"), same("Ventilador Lua", "Ventilador Brisa 30")],
                         [True, False, True, False])

    def test_the_photo_as_it_came(self):
        """Com o «data:» na frente ou sem; o arquivo que não chegou é dito."""
        saved = []
        with mock.patch.object(F.photos, "save_photo", lambda body: saved.append(body["full"]) or {"file": "x.jpg"}):
            for fn in (F._attachment_photo, F._attachment_file):
                for b64 in ("data:image/jpeg;base64,QUJD", "QUJD", "QU,JD", "data:QUJD"):
                    fn({"b64": b64})
            for fn in (F._attachment_photo, F._attachment_file):
                for bad in (None, "x", {}, {"b64": 5}):
                    self.refused("Não chegou nenhuma foto", fn, bad)
        self.assertEqual(saved, ["QUJD", "QUJD", "QU,JD", "data:QUJD"] * 2)

    def test_a_pdf_of_the_exact_size(self):
        pdf = b"%PDF-1.4 inventado"
        b64 = base64.b64encode(pdf).decode()
        with mock.patch.object(settings, "ATTACHMENT_MAX", len(pdf)):
            for sent in (b64, "data:application/pdf;base64," + b64):
                self.assertEqual(F._attachment_file({"b64": sent}), (pdf, "application/pdf"))
        with mock.patch.object(settings, "ATTACHMENT_MAX", len(pdf) - 1):
            self.refused("15 MB", F._attachment_file, {"b64": b64})

    def test_a_consumable_by_the_photo(self):
        """O cômodo Consumíveis, ou a duração, diz à IA que é um consumível; a cozinha, não."""
        asked = []
        with mock.patch.object(F, "_read_photos", lambda files, body: asked.append(body["consumivel"]) or [[]]):
            for a in ({"comodo": "Consumíveis"}, {"comodo": "cozinha", "duracao_dias": 30}, {"comodo": "cozinha"}, {}):
                self.refused("Não reconheci", F._by_photo, a, "Ana", {"b64": base64.b64encode(helpers.jpeg()).decode()})
        self.assertEqual(asked, [True, True, False, False])

    def read(self, answers, **a):
        """O Ler a foto: (o pedido à IA, a resposta)."""
        seen = []
        with mock.patch.object(F, "_attachment_file", lambda x: (b"", "image/png")), mock.patch.object(F, "_read_photos", lambda files, body: seen.append(body) or answers):
            txt = F._read_file(a, None, [{"b64": "x"}] * len(answers))
        return seen[0], txt

    def test_reading_without_keeping(self):
        """O cômodo da casa vai para a IA, e uma área não; só o consumível que já existe é dito como já cadastrado."""
        self.consumables("Café")
        self.store.create_room({"kind": "bens"})
        self.assertEqual([self.read([[]], comodo=c)[0].get("room") for c in ("cozinha", "Bens", "")], ["cozinha", None, None])
        txt = self.read([[{"name": "CAFE"}, {"name": "Soundbar"}]], consumiveis=True)[1]
        self.assertIn("- CAFE [já está nos consumíveis: Café]", txt)
        self.assertNotIn("- Soundbar [", txt, "o que é da casa não é um consumível")
        for n, which in ((1, "ler a foto ("), (2, "ler as fotos (")):
            self.refused(which, self.read_all, [settings.ApiError(502, "Falhou.")] * n)

    def read_all(self, answers):
        self.read(answers)


class Papers(Base):
    def test_the_attachments_of_an_item(self):
        """Os de um item, com outro já vendido na casa; 1.024 bytes são 1 KB."""
        name = "a" * 24 + ".pdf"
        paper = {"file": name, "nome": "Nota.pdf", "tipo": "application/pdf", "tam": 2048 * 1024, "em": "2026-11-01T10:00"}
        self.store.sell_item(SOUND, 100, "2026-11-01", "Ana")
        self.item(TV)["anexos"] = [paper]
        d = values.json.loads(F._attachments({"id": TV}))
        self.assertEqual((d["nome"], d["vendido"], d["anexos"]), ("Smart TV 55 polegadas", False, [{"nome": "Nota.pdf", "tipo": "PDF", "tamanho_kb": 2048, "em": "2026-11-01"}]))
        self.assertEqual(values.json.loads(F._attachments({"id": SOUND.upper()}))["vendido"], True)
        self.refused("Falta o id", F._attachments, {})

    def test_a_new_part_is_new(self):
        """Guardar uma peça com o id de outra põe mais uma; corrigir muda a que existe."""
        part = {"id": "abcd1234", "nome": "Filtro", "codigo": "F1", "cada": 30}
        self.item(TV)["pecas"] = [part]
        for action, pid in (("guardar", ""), ("corrigir", "abcd1234")):
            with mock.patch.object(F.manual_recall, "store_part", return_value={"peca": part}) as kept, mock.patch.object(F.manual_recall, "parts_item", lambda iid: self.item(iid)):
                F._what_they_use({"id": TV, "acao": action, "peca": "abcd1234", "nome": "Filtro novo"}, "Ana")
            self.assertEqual(kept.call_args[0][1]["id"], pid, action)


class Modules(Base):
    def ask(self, method, path, body=None):
        with mock.patch.object(integrations_apps.CONNECTION, "authorized", lambda headers: True):
            return ask(method, "/api/integracao/" + path, body)[1]

    def test_the_consumables_for_the_shopping(self):
        """Por ordem alfabética, com a foto de quem tem; os gostos dos arquivados por último."""
        made = self.consumables("Sal", "arroz", None, "Café")
        made[0]["photos"] = list(self.item(TV)["photos"])
        for it, archived in zip(made, (True, False, False, False), strict=True):
            it["gosto"] = {"v": "amei"}
            if archived:
                it["archived"] = "2026-10-01"
        d = self.ask("GET", "consumiveis")
        self.assertEqual([x["nome"] for x in d["consumiveis"]], ["", "arroz", "Café"])
        self.assertEqual([x["nome"] for x in d["gostos"]], ["", "arroz", "Café", "Sal"])
        made[0].pop("archived")
        self.assertEqual([x["nome"] for x in self.ask("GET", "consumiveis")["consumiveis"] if x.get("foto")], ["Sal"])

    def test_a_barcode(self):
        from routes import family
        for info, answer in (({"nome": "Café", "marca": "Orion", "quantidade": "500 g", "categoria": "c-despensa", "fonte": "X"}, ("Café", "Orion", "500 g", "c-despensa")), ({"nome": "Café"}, ("Café", "", "", ""))):
            with mock.patch.object(family.barcodes, "fetch_ean_cached", lambda *a, info=info, **k: info):
                d = self.ask("GET", "ean/7891000100103")
            self.assertEqual(tuple(d[k] for k in ("nome", "marca", "quantidade", "categoria")), answer)
        for info in (None, {}, {"marca": "Orion"}):
            with mock.patch.object(family.barcodes, "fetch_ean_cached", lambda *a, info=info, **k: info):
                self.assertIs(self.ask("GET", "ean/7891000100103")["ok"], False, info)

    def test_undoing_a_purchase(self):
        """A validade ou o lote da embalagem nova, já lidos, ficam quando a compra é desfeita."""
        for field, value in (("validade", "2027-05-01"), ("lote", "L1")):
            it, = self.consumables("Café", dur=30, durAt="2026-10-01T10:00:00-03:00", validade="2026-11-10")
            self.ask("POST", "consumiveis/comprado", {"nome": "Café"})
            it[field] = value
            r = self.ask("POST", "consumiveis/desfazer", {"nome": "Café", "dura_ate": "2026-10-31"})
            self.assertEqual((r["ok"], r["dura_ate"], it.get(field)), (True, "2026-10-31", value))
            self.assertEqual(it.get("validade"), value if field == "validade" else None, "a da embalagem velha não volta por cima")
            self.store.delete_item(it["id"])


if __name__ == "__main__":
    unittest.main()
