"""Os dados no SQLite. O database.py tem os testes dele (test_database_module.py); aqui, o que é do InventarIA: a primeira abertura de uma casa da 1.244.0,
as visões, os dados que estragam, a volta de uma versão antiga, as fotos em uso e o Baixar banco de dados. Tudo inventado."""
from __future__ import annotations

import glob
import json
import os
import re
import time
import unittest
import unittest.mock as mock

from _boot import UnitBase, spoil, helpers, server as S

OTHERS = {
    "settings.json": {"zones": True, "ai": False},
    "apagados.json": {"versao": 1, "itens": [{"id": "ap1", "em": 1793700000, "tipo": "item", "comodo": "Sala", "dado": {"id": "sal-090", "name": "Vaso azul"}}]},
    "novidades.json": {"itens": {"sal-001": {"at": "2026-11-01", "news": {"novidades": [{"titulo": "Versão nova", "data": "2026-10-20", "resumo": "Saiu.", "fonte": "https://a.exemplo"}]}}},
                       "ultima": {"at": "2026-11-01"}},
    "recursos.json": {"sal-001": {"sig": "x", "recursos": [{"nome": "Dimerizável"}]}},
    "pareceres.json": {"con-001": {"sig": "x", "nota": 9}},
    "precos_mercado.json": {"sal-001": {"at": "2026-11-02T10:00:00-03:00", "sig": "x", "preco_medio": 450.5, "preco_min": 300, "preco_max": 600, "preco_novo": 900}},
    "apps.json": {"apps": {"com.exemplo.mapa": {"nome": "Mapa", "pessoas": ["Ana"]}}, "lido": {}, "apagados": {}},
    "apps_pc.json": {"apps": {"pc.editor": {"nome": "Editor Sol"}}},
    "indicadores.json": {"meses": {"2026-11": {"itens": 38}}},
    "uso_ia.json": {"days": {"2026-11-03": {"calls": 3, "tokens": 1200, "custo_usd": 0.02}}, "recent": [{"kind": "foto", "at": "2026-11-03"}]},
    "segredos.json": {"serpapi": "segredo-inventado"},
}


def full_home():
    """A casa de teste com um bem, dois consumíveis, um vendido e um emprestado."""
    d = helpers.fixture_data()
    d["rooms"] += [{"id": "bens", "code": "BEN", "name": "Bens", "kind": "bens", "order": 90, "photos": [], "cor": "azul"},
                   {"id": "consumiveis", "code": "CON", "name": "Consumíveis", "kind": "consumiveis", "order": 91, "photos": [], "cor": "menta"}]
    base = {"zone": "", "details": "", "qty": "1", "value": 0, "photos": [], "checked": False, "flag": None}
    d["items"] += [{**base, "id": "ben-001", "room": "bens", "seq": 1, "name": "Carro Exemplo", "cat": "veiculos", "value": 50000},
                   {**base, "id": "con-001", "room": "consumiveis", "seq": 1, "name": "Detergente", "cat": "c-limpeza", "dur": 30, "durAt": "2026-10-20T08:00:00-03:00",
                    "usedIn": ["cozinha", "sala"], "validade": "2027-05-01", "lote": "L7"},
                   {**base, "id": "con-002", "room": "consumiveis", "seq": 2, "name": "Ração", "cat": "c-minha"}]
    d["items"][0].update(lentTo="Beto", lentAt="2026-10-30", warranty="2027-01-15")
    d["consCats"] = [{"id": "c-minha", "name": "Bichos", "cor": "coral"}]
    d["sold"] = [{**base, "id": "sal-077", "room": "sala", "seq": 77, "name": "Rádio antigo", "cat": "eletronicos", "value": 100, "soldValue": 80, "soldAt": "2026-10-01",
                  "soldRoom": "Sala de estar"}]
    return d


class Database(UnitBase):
    def old(self, data=None):
        """O /data de uma casa da 1.244.0, aberto por esta versão."""
        os.remove(S.DATABASE.file)
        S.DATABASE.forget()
        for name, d in {"inventario.json": data or full_home(), **OTHERS}.items():
            helpers.write_file(os.path.join(S.DATA_DIR, name), json.dumps(d))
        return self.open_()

    def open_(self):
        S.DATABASE.forget()
        S.STORE = self.store = S.Store()
        self.store.load()
        return self.store

    def bad(self):
        return [n for n in os.listdir(S.DATA_DIR) if n.startswith("inventaria.db.corrompido-")]

    def test_a_primeira_abertura(self):
        home = full_home()
        st = self.old(home)
        self.assertEqual((st.bad, st.came_back, len(st.data["items"]), st.data["items"][0]["lentTo"]), (False, "", 41, "Beto"))
        self.assertEqual({k: v for k, v in S.DATABASE.read("inventario").items() if k != "rooms"}, {k: v for k, v in home.items() if k != "rooms"})
        self.assertEqual((st.settings, [x["id"] for x in st.deleted.items], S.usage_summary()["recent"][0]["kind"]), ({"zones": True, "ai": False}, ["ap1"], "foto"))
        for file, doc in S.OF_BANK.items():
            name = os.path.basename(file)
            self.assertFalse(os.path.exists(file), name)
            if doc != "inventario":
                self.assertEqual(S.DATABASE.read(doc), OTHERS[name], name)
        self.assertEqual(sorted(os.listdir(os.path.join(S.DATA_DIR, "antes-do-sqlite"))), sorted(["inventario.json", *(n for n in OTHERS if n != "segredos.json")]))
        self.assertTrue(os.path.exists(S.SECRETS_FILE), "as chaves ficam onde estavam")
        self.assertNotIn(b"segredo-inventado", S.DATABASE.download())

    def test_as_visoes(self):
        self.old()
        with S.DATABASE._open() as c:
            names = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name")]
            everything = {}
            for v in names:
                r = c.execute(f"SELECT * FROM {v}")
                cols = [x[0] for x in r.description]
                everything[v] = [dict(zip(cols, row)) for row in r]
        self.assertEqual(names, sorted(S._overviews()))
        self.assertEqual({v for v, rows in everything.items() if not rows}, set(), "nenhuma visão vazia")
        one = everything["v_itens"][0]
        self.assertEqual((len(everything["v_itens"]), one["nome"], one["comodo"], one["categoria"], one["valor"], one["emprestado_para"], one["garantia_ate"]),
                         (38, "Sofá de 3 lugares cinza-azulado", "Sala de estar", "Móveis", 1800, "Beto", "2027-01-15"))
        self.assertEqual([(x["nome"], x["categoria"], x["valor"]) for x in everything["v_bens"]], [("Carro Exemplo", "Veículos", 50000)])
        self.assertEqual([(x["nome"], x["categoria"], x["dura_dias"], x["validade"], x["usado_em"]) for x in everything["v_consumiveis"]],
                         [("Detergente", "Limpeza", 30, "2027-05-01", "Cozinha, Sala de estar"), ("Ração", "Bichos", None, None, None)])
        self.assertEqual([(x["nome"], x["comodo"], x["categoria"], x["vendido_por"], x["vendido_em"]) for x in everything["v_vendidos"]],
                         [("Rádio antigo", "Sala de estar", "Eletrônicos", 80, "2026-10-01")])
        living_room = next(x for x in everything["v_comodos"] if x["id"] == "sala")
        of_room = [i for i in full_home()["items"] if i["room"] == "sala"]
        self.assertEqual((living_room["codigo"], living_room["itens"], living_room["valor"]), ("SAL", len(of_room), sum(i["value"] or 0 for i in of_room)))
        self.assertEqual((everything["v_novidades"][0]["nome"], everything["v_novidades"][0]["titulo"]), ("Sofá de 3 lugares cinza-azulado", "Versão nova"))
        self.assertEqual((everything["v_precos_de_usados"][0]["preco_medio"], everything["v_uso_ia"][0]["pedidos"]), (450.5, 3))

    def test_gravar_mexe_so_no_que_mudou(self):
        st = self.old()
        st.save()
        st.data["items"][3]["name"] = "Outro nome"
        has_touched, real = [], S.DATABASE._by

        def by(*a, **k):
            has_touched.append(real(*a, **k))
            return has_touched[-1]
        with mock.patch.object(S.DATABASE, "_by", by):
            st.save()
        self.assertLessEqual(has_touched[0], 3, "o item, a revisão e a data")
        self.assertEqual(S.DATABASE.read("inventario")["items"][3]["name"], "Outro nome")

    def test_nao_passou_e_a_tela_avisa(self):
        with mock.patch.object(S.DATABASE, "_check_same", side_effect=ValueError("diferente")):
            st = self.old()
        self.assertEqual((st.bad, len(st.data["items"]), bool(S.DATABASE.failed)), (False, 41, True))
        rev = st.data["rev"]
        st.create_room({"name": "Copa"})
        with open(S.DATA_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["rev"], rev + 1, "enquanto isso, grava no arquivo de antes")
        h = mock.Mock(headers={})
        S.r_data(h, {})
        self.assertIs(h.send_json.call_args[0][0]["sem_banco"], True)
        self.assertApiError(409, S.r_export, h, "db", {}, msg_part="depois da primeira gravação")
        st = self.open_()  # ao reiniciar, tenta de novo
        self.assertEqual((st.data["rev"], os.path.exists(S.DATA_FILE), S.DATABASE.failed), (rev + 1, False, ""))
        S.r_data(h, {})
        self.assertIs(h.send_json.call_args[0][0]["sem_banco"], False)

    def test_o_banco_estraga_e_so_ha_a_copia_do_dia(self):
        self.old()
        self.assertTrue(S.DATABASE.daily_backup())
        helpers.write_file(S.DATABASE.file, "o cartão com defeito")
        st = self.open_()
        self.assertEqual((st.bad, len(st.data["items"]), st.settings["zones"], [x["id"] for x in st.deleted.items]), (False, 41, True, ["ap1"]))
        self.assertEqual((st.came_back, len(self.bad())), (S.DATABASE.good_backup(), 1))
        st.create_room({"name": "Copa"})

    def test_a_copia_do_dia_que_nao_serve(self):
        self.old()
        S.DATABASE.daily_backup()
        helpers.write_file(S.DATABASE.file, "o cartão com defeito")
        for name, failure in (("redo", {"side_effect": OSError("sem espaço")}), ("from_backup", {"return_value": {}}), ("from_backup", {"side_effect": OSError("não leu")})):
            with self.subTest(nome=name, falha=failure), mock.patch.object(S.DATABASE, name, **failure):
                st = self.open_()
                self.assertEqual((st.bad, st.came_back, os.path.exists(S.CAME_BACK_FILE)), (True, "", False))

    def test_ao_ligar_um_pedaco_estragado_e_refeito(self):
        self.old()
        real, times = S.DATABASE.check, iter(["página 9 com defeito", "página 9 com defeito"])
        with mock.patch.object(S.DATABASE, "check", side_effect=lambda file=None: next(times, None) or real(file)):
            st = self.open_()
        self.assertEqual((st.bad, st.came_back, len(st.data["items"]), st.settings["zones"], len(self.bad())), (False, "", 41, True, 1), "nada se perdeu")
        with mock.patch.object(S.DATABASE, "check", return_value="página 9 com defeito"), mock.patch.object(S.DATABASE, "restock", side_effect=OSError("sem espaço")):
            self.assertFalse(self.open_().bad, "sem conseguir refazer, o app abre do mesmo jeito")
        with mock.patch.object(S.DATABASE, "check", side_effect=OSError("ocupado")), mock.patch.object(S.DATABASE, "restock") as restock:
            self.assertEqual((self.open_().bad, restock.called), (False, False), "não deu para olhar: nada é refeito")

    def test_volta_ao_mais_novo_entre_a_versao_e_a_copia_do_dia(self):
        st = self.old()
        st.create_room({"name": "Copa"})
        S.DATABASE.daily_backup()
        for v in glob.glob(os.path.join(S.HISTORY_DIR, "inventario-*.json")):
            os.utime(v, (time.time() - 3600,) * 2)
        S._left_out(json.dumps({"rooms": [], "items": [{"id": "x", "name": "De uma versão antiga"}]}))
        helpers.write_file(S.DATABASE.file, "o cartão com defeito")
        st = self.open_()
        self.assertEqual((len(st.data["rooms"]), len(st.data["items"])), (9, 41), "a cópia do dia já tinha a Copa")

    def test_as_opcoes_que_nao_abrem_no_banco(self):
        self.old()
        spoil("opcoes")
        st = self.open_()
        self.assertEqual((st.settings, len(st.data["items"]), len(self.bad())), ({}, 41, 1))

    def test_gravar_num_banco_que_estragou_agora(self):
        st = self.old()
        helpers.write_file(S.DATABASE.file, "o cartão com defeito")
        rev = st.data["rev"]
        self.assertApiError(409, st.create_room, {"name": "Copa"})
        self.assertEqual((st.data["rev"], len(st.data["rooms"])), (rev, 8), "o pedido que falhou não muda nada")
        with self.assertRaises(OSError):
            S.write_json_atomic(S.USAGE_FILE, {})
        st.deleted.did_delete("item", [{"id": "x", "name": "Vaso"}], lambda d: None)  # nunca derruba o pedido de apagar
        self.assertEqual(S.sweep_photos(), 0, "sem ler os dados, nenhuma foto sai")

    def test_quem_usou_uma_versao_antiga(self):
        self.old()
        helpers.write_file(S.DATA_FILE, json.dumps({"rooms": [], "items": []}))
        st = self.open_()
        self.assertEqual((len(st.data["items"]), [(v["reason"], v["items"]) for v in st.history_list()]), (41, [("ficou-de-fora", 0)]))

    def test_um_texto_cortado_no_meio_do_emoji_nao_entra(self):
        st = self.old()
        rev = st.data["rev"]
        st.data["items"][0]["name"] = "Sofá \ud83d"
        with self.assertRaises(UnicodeEncodeError):
            st.save()
        self.assertEqual((st.data["rev"], st.data["items"][0]["name"]), (rev, "Sofá de 3 lugares cinza-azulado"))

    def test_as_fotos_que_so_o_banco_cita(self):
        data = full_home()
        data["items"][0]["photos"] = ["so-no-banco.jpg"]
        self.old(data)
        for n in ("so-no-banco.jpg", "de-ninguem.jpg", "do-estragado.jpg"):
            helpers.write_file(os.path.join(S.PHOTOS_DIR, n), helpers.jpeg())
        helpers.write_file(S.DATABASE.file + ".corrompido-20261101-100000", b'\0\x01{"photos":["do-estragado.jpg"]}\0\xff')
        S.sweep_photos(1000)
        S.sweep_photos(1000 + (S.LOOSE_ATTACHMENT_DAYS + 1) * 86400)
        photos = os.listdir(S.PHOTOS_DIR)
        self.assertEqual([n in photos for n in ("so-no-banco.jpg", "de-ninguem.jpg", "do-estragado.jpg")], [True, False, True])

    def test_baixar_e_a_copia_do_dia(self):
        self.old()
        h = mock.Mock()
        S.r_export(h, "db", {})
        h.admins_only.assert_called_once_with("/api/export.db")
        st, body, kind, hdr = h.send_bytes.call_args[0]
        self.assertEqual((st, body[:15], kind), (200, b"SQLite format 3", "application/vnd.sqlite3"))
        self.assertRegex(hdr["Content-Disposition"], r'inventaria-\d{4}-\d{2}-\d{2}\.db"')
        self.assertIn("banco", [a for rx, a in S.ADM_ONLY if re.fullmatch(rx, "/api/export.db")])
        self.assertEqual(S.admin_only.refusal(lambda c: [{"id": "u-beto", "group_ids": []}], "u-beto", "banco", False)[1], "Só quem administra baixa o banco de dados.")

        class End(Exception):
            pass
        for failure in (None, OSError("sem espaço")):
            with mock.patch.object(S.time, "sleep", side_effect=End), mock.patch.object(S.DATABASE, "daily_backup", side_effect=failure) as backup, self.assertRaises(End):
                S.cleanup_loop()
            backup.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
