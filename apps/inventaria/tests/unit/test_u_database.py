"""Os dados no SQLite. O database.py tem os testes dele (test_database_module.py); aqui, o que é do InventarIA: a primeira abertura de uma casa da 1.244.0,
as visões, os dados que estragam, a volta de uma versão antiga, as fotos em uso e o Baixar banco. Tudo inventado."""
from __future__ import annotations

import glob
import json
import os
import re
import time
import unittest
import unittest.mock as mock

from _boot import UnitBase, estragar, helpers, server as S

OUTROS = {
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


def casa_cheia():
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


class Banco(UnitBase):
    def antiga(self, dados=None):
        """O /data de uma casa da 1.244.0, aberto por esta versão."""
        os.remove(S.BANCO.arquivo)
        S.BANCO.esquecer()
        for nome, d in {"inventario.json": dados or casa_cheia(), **OUTROS}.items():
            helpers.write_file(os.path.join(S.DATA_DIR, nome), json.dumps(d))
        return self.abrir()

    def abrir(self):
        S.BANCO.esquecer()
        S.STORE = self.store = S.Store()
        self.store.load()
        return self.store

    def ruins(self):
        return [n for n in os.listdir(S.DATA_DIR) if n.startswith("inventaria.db.corrompido-")]

    def test_a_primeira_abertura(self):
        casa = casa_cheia()
        st = self.antiga(casa)
        self.assertEqual((st.ruim, st.voltou, len(st.data["items"]), st.data["items"][0]["lentTo"]), (False, "", 41, "Beto"))
        self.assertEqual({k: v for k, v in S.BANCO.ler("inventario").items() if k != "rooms"}, {k: v for k, v in casa.items() if k != "rooms"})
        self.assertEqual((st.settings, [x["id"] for x in st.apagados.itens], S.usage_summary()["recent"][0]["kind"]), ({"zones": True, "ai": False}, ["ap1"], "foto"))
        for arq, doc in S.DO_BANCO.items():
            nome = os.path.basename(arq)
            self.assertFalse(os.path.exists(arq), nome)
            if doc != "inventario":
                self.assertEqual(S.BANCO.ler(doc), OUTROS[nome], nome)
        self.assertEqual(sorted(os.listdir(os.path.join(S.DATA_DIR, "antes-do-sqlite"))), sorted(["inventario.json", *(n for n in OUTROS if n != "segredos.json")]))
        self.assertTrue(os.path.exists(S.SEGREDOS_FILE), "as chaves ficam onde estavam")
        self.assertNotIn(b"segredo-inventado", S.BANCO.baixar())

    def test_as_visoes(self):
        self.antiga()
        with S.BANCO._abrir() as c:
            nomes = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view' ORDER BY name")]
            tudo = {}
            for v in nomes:
                r = c.execute(f"SELECT * FROM {v}")
                cols = [x[0] for x in r.description]
                tudo[v] = [dict(zip(cols, linha)) for linha in r]
        self.assertEqual(nomes, sorted(S._visoes()))
        self.assertEqual({v for v, linhas in tudo.items() if not linhas}, set(), "nenhuma visão vazia")
        um = tudo["v_itens"][0]
        self.assertEqual((len(tudo["v_itens"]), um["nome"], um["comodo"], um["categoria"], um["valor"], um["emprestado_para"], um["garantia_ate"]),
                         (38, "Sofá de 3 lugares cinza-azulado", "Sala de estar", "Móveis", 1800, "Beto", "2027-01-15"))
        self.assertEqual([(x["nome"], x["categoria"], x["valor"]) for x in tudo["v_bens"]], [("Carro Exemplo", "Veículos", 50000)])
        self.assertEqual([(x["nome"], x["categoria"], x["dura_dias"], x["validade"], x["usado_em"]) for x in tudo["v_consumiveis"]],
                         [("Detergente", "Limpeza", 30, "2027-05-01", "Cozinha, Sala de estar"), ("Ração", "Bichos", None, None, None)])
        self.assertEqual([(x["nome"], x["comodo"], x["categoria"], x["vendido_por"], x["vendido_em"]) for x in tudo["v_vendidos"]],
                         [("Rádio antigo", "Sala de estar", "Eletrônicos", 80, "2026-10-01")])
        sala = next(x for x in tudo["v_comodos"] if x["id"] == "sala")
        da_sala = [i for i in casa_cheia()["items"] if i["room"] == "sala"]
        self.assertEqual((sala["codigo"], sala["itens"], sala["valor"]), ("SAL", len(da_sala), sum(i["value"] or 0 for i in da_sala)))
        self.assertEqual((tudo["v_novidades"][0]["nome"], tudo["v_novidades"][0]["titulo"]), ("Sofá de 3 lugares cinza-azulado", "Versão nova"))
        self.assertEqual((tudo["v_precos_de_usados"][0]["preco_medio"], tudo["v_uso_ia"][0]["pedidos"]), (450.5, 3))

    def test_gravar_mexe_so_no_que_mudou(self):
        st = self.antiga()
        st.save()
        st.data["items"][3]["name"] = "Outro nome"
        mexeu, real = [], S.BANCO._por

        def por(*a, **k):
            mexeu.append(real(*a, **k))
            return mexeu[-1]
        with mock.patch.object(S.BANCO, "_por", por):
            st.save()
        self.assertLessEqual(mexeu[0], 3, "o item, a revisão e a data")
        self.assertEqual(S.BANCO.ler("inventario")["items"][3]["name"], "Outro nome")

    def test_nao_passou_e_a_tela_avisa(self):
        with mock.patch.object(S.BANCO, "_conferir_igual", side_effect=ValueError("diferente")):
            st = self.antiga()
        self.assertEqual((st.ruim, len(st.data["items"]), bool(S.BANCO.falhou)), (False, 41, True))
        rev = st.data["rev"]
        st.create_room({"name": "Copa"})
        with open(S.DATA_FILE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["rev"], rev + 1, "enquanto isso, grava no arquivo de antes")
        h = mock.Mock(headers={})
        S.r_data(h, {})
        self.assertIs(h.send_json.call_args[0][0]["sem_banco"], True)
        self.assertApiError(409, S.r_export, h, "db", {}, msg_part="depois da primeira gravação")
        st = self.abrir()  # ao reiniciar, tenta de novo
        self.assertEqual((st.data["rev"], os.path.exists(S.DATA_FILE), S.BANCO.falhou), (rev + 1, False, ""))
        S.r_data(h, {})
        self.assertIs(h.send_json.call_args[0][0]["sem_banco"], False)

    def test_o_banco_estraga_e_so_ha_a_copia_do_dia(self):
        self.antiga()
        self.assertTrue(S.BANCO.copia_do_dia())
        helpers.write_file(S.BANCO.arquivo, "o cartão com defeito")
        st = self.abrir()
        self.assertEqual((st.ruim, len(st.data["items"]), st.settings["zones"], [x["id"] for x in st.apagados.itens]), (False, 41, True, ["ap1"]))
        self.assertEqual((st.voltou, len(self.ruins())), (S.BANCO.copia_boa(), 1))
        st.create_room({"name": "Copa"})

    def test_a_copia_do_dia_que_nao_serve(self):
        self.antiga()
        S.BANCO.copia_do_dia()
        helpers.write_file(S.BANCO.arquivo, "o cartão com defeito")
        for nome, falha in (("refazer", {"side_effect": OSError("sem espaço")}), ("da_copia", {"return_value": {}}), ("da_copia", {"side_effect": OSError("não leu")})):
            with self.subTest(nome=nome, falha=falha), mock.patch.object(S.BANCO, nome, **falha):
                st = self.abrir()
                self.assertEqual((st.ruim, st.voltou, os.path.exists(S.VOLTOU_FILE)), (True, "", False))

    def test_ao_ligar_um_pedaco_estragado_e_refeito(self):
        self.antiga()
        real, vezes = S.BANCO.conferir, iter(["página 9 com defeito", "página 9 com defeito"])
        with mock.patch.object(S.BANCO, "conferir", side_effect=lambda arq=None: next(vezes, None) or real(arq)):
            st = self.abrir()
        self.assertEqual((st.ruim, st.voltou, len(st.data["items"]), st.settings["zones"], len(self.ruins())), (False, "", 41, True, 1), "nada se perdeu")
        with mock.patch.object(S.BANCO, "conferir", return_value="página 9 com defeito"), mock.patch.object(S.BANCO, "repor", side_effect=OSError("sem espaço")):
            self.assertFalse(self.abrir().ruim, "sem conseguir refazer, o app abre do mesmo jeito")
        with mock.patch.object(S.BANCO, "conferir", side_effect=OSError("ocupado")), mock.patch.object(S.BANCO, "repor") as repor:
            self.assertEqual((self.abrir().ruim, repor.called), (False, False), "não deu para olhar: nada é refeito")

    def test_volta_ao_mais_novo_entre_a_versao_e_a_copia_do_dia(self):
        st = self.antiga()
        st.create_room({"name": "Copa"})
        S.BANCO.copia_do_dia()
        for v in glob.glob(os.path.join(S.HISTORY_DIR, "inventario-*.json")):
            os.utime(v, (time.time() - 3600,) * 2)
        S._ficou_de_fora(json.dumps({"rooms": [], "items": [{"id": "x", "name": "De uma versão antiga"}]}))
        helpers.write_file(S.BANCO.arquivo, "o cartão com defeito")
        st = self.abrir()
        self.assertEqual((len(st.data["rooms"]), len(st.data["items"])), (9, 41), "a cópia do dia já tinha a Copa")

    def test_as_opcoes_que_nao_abrem_no_banco(self):
        self.antiga()
        estragar("opcoes")
        st = self.abrir()
        self.assertEqual((st.settings, len(st.data["items"]), len(self.ruins())), ({}, 41, 1))

    def test_gravar_num_banco_que_estragou_agora(self):
        st = self.antiga()
        helpers.write_file(S.BANCO.arquivo, "o cartão com defeito")
        rev = st.data["rev"]
        self.assertApiError(409, st.create_room, {"name": "Copa"})
        self.assertEqual((st.data["rev"], len(st.data["rooms"])), (rev, 8), "o pedido que falhou não muda nada")
        with self.assertRaises(OSError):
            S.write_json_atomic(S.USAGE_FILE, {})
        st.apagados.apagou("item", [{"id": "x", "name": "Vaso"}], lambda d: None)  # nunca derruba o pedido de apagar
        self.assertEqual(S.fotos_varrer(), 0, "sem ler os dados, nenhuma foto sai")

    def test_quem_usou_uma_versao_antiga(self):
        self.antiga()
        helpers.write_file(S.DATA_FILE, json.dumps({"rooms": [], "items": []}))
        st = self.abrir()
        self.assertEqual((len(st.data["items"]), [(v["reason"], v["items"]) for v in st.history_list()]), (41, [("ficou-de-fora", 0)]))

    def test_um_texto_cortado_no_meio_do_emoji_nao_entra(self):
        st = self.antiga()
        rev = st.data["rev"]
        st.data["items"][0]["name"] = "Sofá \ud83d"
        with self.assertRaises(UnicodeEncodeError):
            st.save()
        self.assertEqual((st.data["rev"], st.data["items"][0]["name"]), (rev, "Sofá de 3 lugares cinza-azulado"))

    def test_as_fotos_que_so_o_banco_cita(self):
        dados = casa_cheia()
        dados["items"][0]["photos"] = ["so-no-banco.jpg"]
        self.antiga(dados)
        for n in ("so-no-banco.jpg", "de-ninguem.jpg", "do-estragado.jpg"):
            helpers.write_file(os.path.join(S.PHOTOS_DIR, n), helpers.jpeg())
        helpers.write_file(S.BANCO.arquivo + ".corrompido-20261101-100000", b'\0\x01{"photos":["do-estragado.jpg"]}\0\xff')
        S.fotos_varrer(1000)
        S.fotos_varrer(1000 + (S.ANEXO_SOLTO_DIAS + 1) * 86400)
        fotos = os.listdir(S.PHOTOS_DIR)
        self.assertEqual([n in fotos for n in ("so-no-banco.jpg", "de-ninguem.jpg", "do-estragado.jpg")], [True, False, True])

    def test_baixar_e_a_copia_do_dia(self):
        self.antiga()
        h = mock.Mock()
        S.r_export(h, "db", {})
        h.so_quem_administra.assert_called_once_with("/api/export.db")
        st, corpo, tipo, cab = h.send_bytes.call_args[0]
        self.assertEqual((st, corpo[:15], tipo), (200, b"SQLite format 3", "application/vnd.sqlite3"))
        self.assertRegex(cab["Content-Disposition"], r'inventaria-\d{4}-\d{2}-\d{2}\.db"')
        self.assertIn("banco", [a for rx, a in S.SO_ADM if re.fullmatch(rx, "/api/export.db")])
        self.assertEqual(S.admin_only.recusa(lambda c: [{"id": "u-beto", "group_ids": []}], "u-beto", "banco", False)[1], "Só quem administra baixa o banco de dados.")

        class Fim(Exception):
            pass
        for falha in (None, OSError("sem espaço")):
            with mock.patch.object(S.time, "sleep", side_effect=Fim), mock.patch.object(S.BANCO, "copia_do_dia", side_effect=falha) as copia, self.assertRaises(Fim):
                S.faxina_loop()
            copia.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
