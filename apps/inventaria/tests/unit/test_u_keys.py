"""A lista das ferramentas do CorrerIA segue as chaves daqui (a que depende de uma chave desligada sai; as que ficam perdem os campos e as frases
dela; chamada assim mesmo, diz por quê); o correria.json leva o `recursos` (o que está ligado), gravado de novo quando muda; o que depende do
GerencIA e do EconomIA diz por quê quando eles não compartilham; com Usar bens desligado, nenhum pedido à Tabela FIPE; a IA desligada tira os
sensores. Casa inventada."""
import json
import os
import tempfile
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import definitions_inventaria as definitions  # noqa: E402
from assistant import values_inventaria as values  # noqa: E402

ANA = {"id": "person.ana", "nome": "Ana"}
FEATURES = {"consumiveis", "bens", "areas", "novidades", "valor_hoje", "compras_economia", "ia", "zonas", "garantia", "anexos", "aparelhos", "luz", "pecas"}


def props(sch, pre=""):
    out = set()
    for k, v in sch.get("properties", {}).items():
        out.add(pre + k)
        if v.get("type") == "array" and isinstance(v.get("items"), dict):
            out |= props(v["items"], pre + k + ".")
    return out


class Base(UnitBase):
    def setUp(self):
        super().setUp()
        folder = tempfile.mkdtemp(prefix="inv-chaves-")
        self.ger = os.path.join(folder, "gerencia.json")
        self.echo = os.path.join(folder, "economia.json")
        self.mem = os.path.join(folder, "memoria.json")
        for name, file in (("GERENCIA_FILE", self.ger), ("ECONOMIA_FILE", self.echo), ("RESOLVIA_FILE", os.path.join(folder, "resolvia.json")),
                          ("MEMORIA_APP_FILE", self.mem)):
            if hasattr(S, name):
                p = mock.patch.object(S, name, file)
                p.start()
                self.addCleanup(p.stop)
        S._ger.update(mtime=None, taxas=None)

    def turns_on(self, **kw):
        self.store.settings.update(kw)

    def item_list(self):
        return {f["nome"]: f for f in definitions.item_list(only_enabled=True)}

    def writes(self, file, body):
        with open(file, "w", encoding="utf-8") as f:
            json.dump(body, f)


class ItemList(Base):
    def test_sem_o_servidor_todas(self):
        self.assertEqual([f["nome"] for f in definitions.item_list()], [f["nome"] for f in definitions.TOOLS])

    def test_o_formato_continua_o_do_contrato(self):
        for f in definitions.item_list(only_enabled=True):
            with self.subTest(f=f["nome"]):
                e = f["entrada"]
                self.assertLessEqual(set(e["required"]), set(e["properties"]))
                self.assertGreater(len(f["descricao"]), 30)
                self.assertLessEqual(len(f["descricao"]), 1500, "o CorrerIA corta em 1500")
                self.assertNotIn("  ", f["descricao"])

    def test_consumiveis_desligados_saem(self):
        self.turns_on(consumiveis=False)
        ls = self.item_list()
        consumables_only = {n for n, p in definitions.NEEDS.items() if "consumiveis" in p}
        self.assertFalse(consumables_only & set(ls), "as dos consumíveis saem")
        b = ls["buscar_itens"]
        self.assertFalse({"acaba_em_dias", "acaba_de", "acaba_ate", "vencimento", "arquivados", "gosto", "usado_em"} & set(b["entrada"]["properties"]))
        self.assertNotIn("acaba", b["entrada"]["properties"]["ordem"]["enum"])
        for n in ("buscar_itens", "cadastrar_itens", "editar_item", "resumo", "agora", "mover_itens", "ver_item", "cadastrar_por_foto"):
            self.assertNotIn("onsum", ls[n]["descricao"], n)
        self.assertNotIn("itens.duracao_dias", props(ls["cadastrar_itens"]["entrada"]))
        self.assertIn("consumiveis", ls["mudar_opcoes"]["entrada"]["properties"], "o mudar_opcoes fica inteiro: é ele que liga")
        self.turns_on(consumiveis=True)
        ls = self.item_list()
        self.assertLessEqual(consumables_only - {"avaliar", "pareceres", "avaliar_varios"}, set(ls))
        self.assertIn("acaba", ls["buscar_itens"]["entrada"]["properties"]["ordem"]["enum"])
        self.assertIn("itens.duracao_dias", props(ls["cadastrar_itens"]["entrada"]))

    def test_ia_desligada(self):
        self.turns_on(ai=False, consumiveis=True, news=True)
        ls = self.item_list()
        for n in ("ler_arquivo", "avaliar", "pareceres", "avaliar_varios", "recursos", "buscar_recursos", "apagar_pesquisa", "novidades", "conferir_novidades"):
            self.assertNotIn(n, ls)
        self.turns_on(ai=True)
        self.assertLessEqual({"ler_arquivo", "avaliar", "recursos", "novidades"}, set(self.item_list()))

    def test_novidades_desligadas(self):
        self.turns_on(news=False, news_apps=True, news_pc=True)
        self.assertFalse({"novidades", "conferir_novidades", "apps_novidades", "apps_computador"} & set(self.item_list()))
        self.turns_on(news=True)
        self.assertLessEqual({"novidades", "conferir_novidades", "apps_novidades", "apps_computador"}, set(self.item_list()))

    def test_bens_desligados(self):
        self.turns_on(bens=False, consumiveis=True)
        ls = self.item_list()
        self.assertNotIn("fipe", ls)
        self.assertNotIn("itens.fipe", props(ls["cadastrar_itens"]["entrada"]))
        self.assertFalse({"fipe", "tipo"} & set(ls["alterar_itens"]["entrada"]["properties"]) | {"fipe"} & set(ls["editar_item"]["entrada"]["properties"]))
        self.assertIn("tipo", ls["odiar_marca"]["entrada"]["properties"], "o tipo do odiar (marca ou produto) fica")
        self.assertNotIn("Bens", ls["mover_itens"]["descricao"])
        self.assertNotIn("os bens (casa", ls["resumo"]["descricao"])

    def test_itens_da_casa_desligados(self):
        self.turns_on(itens=False)
        ls = self.item_list()
        self.assertFalse({"novo_comodo", "editar_comodo", "ordenar_comodos"} & set(ls))
        self.assertIn("vendas", ls, "os bens ainda vendem")
        self.assertNotIn("os cômodos (id", ls["resumo"]["descricao"])
        self.assertTrue(ls["cadastrar_itens"]["descricao"].startswith("Cadastra um ou mais itens em Bens"))
        self.turns_on(bens=False, consumiveis=True)
        ls = self.item_list()
        self.assertFalse({"vendas", "por_a_venda", "marcar_vendido", "recursos", "fipe"} & set(ls), "sem itens da casa e sem bens, nada de vendas")
        self.assertNotIn("Valor:", ls["cadastrar_itens"]["descricao"])

    def test_zonas_e_garantia(self):
        self.turns_on(zones=False, garantia=False, consumiveis=True)
        ls = self.item_list()
        for n, f in ls.items():
            if n != "mudar_opcoes":
                self.assertFalse({p.split(".")[-1] for p in props(f["entrada"])} & {"zona", "garantia_ate", "garantia_em_dias"}, n)
        self.assertNotIn("garantia", ls["alterar_itens"]["entrada"]["properties"])
        self.assertNotIn("garantia", ls["buscar_itens"]["entrada"]["properties"]["ordem"]["enum"])
        self.assertNotIn("garantias", ls["agora"]["descricao"])
        self.assertIn("garantia", ls["mudar_opcoes"]["entrada"]["properties"])
        self.turns_on(zones=True, garantia=True)
        ls = self.item_list()
        self.assertIn("zona", ls["mover_itens"]["entrada"]["properties"])
        self.assertIn("garantia_em_dias", ls["buscar_itens"]["entrada"]["properties"])

    def test_agora_segue_o_que_esta_ligado(self):
        """Com as notas por lançar (dos itens da casa ou dos consumíveis) e as novidades por ler, o agora só sai com tudo isso desligado."""
        self.turns_on(consumiveis=False, garantia=False, news=False, itens=False)
        self.assertNotIn("agora", self.item_list())
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("agora", {}, {}, "Claude")
        self.assertIn("Os itens da casa, os consumíveis, a garantia e as Novidades estão desligados", str(cm.exception))
        self.turns_on(garantia=True)
        self.assertEqual(self.item_list()["agora"]["descricao"], "Em poucas linhas, o que precisa de atenção agora: as garantias que acabam nos "
                                                              "próximos 30 dias, os mais urgentes primeiro. Para os detalhes, use inventario_buscar_itens.")
        self.turns_on(garantia=False, consumiveis=True)
        self.assertEqual(self.item_list()["agora"]["descricao"], "Em poucas linhas, o que precisa de atenção agora: os consumíveis que acabaram, venceram, acabam ou vencem nesta "
                         "semana (com na_lista, os que já estão na lista de compras do EconomIA) e as notas fiscais lidas que ainda não foram lançadas "
                         "(notas_por_lancar diz quantas são), os mais urgentes primeiro. Para os detalhes, use inventario_buscar_itens.")
        self.turns_on(consumiveis=False, news=True)
        self.assertEqual(self.item_list()["agora"]["descricao"], "Em poucas linhas, o que precisa de atenção agora: as novidades dos equipamentos e dos apps que "
                         "ninguém leu ainda (novidades_para_ler diz quantas são), os mais urgentes primeiro. Para os detalhes, use inventario_buscar_itens e "
                         "inventario_novidades.")

    def test_os_outros_apps(self):
        ls = self.item_list()
        self.assertFalse({"tarefas_do_item", "criar_tarefa_do_item", "concluir_tarefa_do_item", "receber_venda"} & set(ls),
                         "sem o ResolvIA e sem o GerencIA compartilhando")
        self.writes(self.ger, {"app": "gerencia", "url": "http://127.0.0.1:9", "chave": "x" * 40, "recebimentos": "/api/integracao/nova"})
        self.assertIn("receber_venda", self.item_list())

    def test_so_com_diz_o_recurso(self):
        for name, rid in definitions.ONLY_WITH.items():
            self.assertIn(name, definitions.BY_NAME_MAP)
            self.assertIn(rid, FEATURES)
        self.assertEqual(self.item_list()["fipe"]["so_com"], "bens")
        self.assertNotIn("so_com", self.item_list()["resumo"])

    def test_cada_chave_desligada_deixa_frases_inteiras(self):
        for k in definitions.ALL:
            on = dict(definitions.ALL, **{k: False})
            for n, fn in definitions.DESCRIPTIONS.items():
                with self.subTest(chave=k, ferramenta=n):
                    t = fn(on)
                    self.assertFalse(any(x in t for x in ("  ", " ,", " .", "()", "( ", ",.", ";.")), t)

    def test_chamar_a_desligada_diz_por_que_e_nao_chama_nada(self):
        self.turns_on(bens=False)
        with mock.patch.object(S, "fipe_of", side_effect=AssertionError("não consulta a FIPE")):
            with self.assertRaises(values.ToolError) as cm:
                F.call_fn("fipe", {"codigo": "001234-5", "ano": 2020}, ANA, "Claude")
        self.assertEqual(str(cm.exception), definitions.DISABLED["bens"])
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("receber_venda", {"id": "x"}, ANA, "Claude")
        self.assertEqual(str(cm.exception), "O GerencIA não está compartilhando: ligue em GerencIA › Integrações com outros módulos.")


class Features(Base):
    def correria(self):
        with open(S.CORRERIA.share_file, encoding="utf-8") as f:
            return json.load(f)

    def test_o_recursos_no_correria_json(self):
        S.apply_settings({"correria": True})
        r = self.correria()["recursos"]
        self.assertEqual(set(r), FEATURES)
        self.assertTrue(all(isinstance(v, bool) for v in r.values()))
        self.assertEqual((r["consumiveis"], r["bens"], r["areas"], r["ia"], r["valor_hoje"], r["compras_economia"]), (False, True, True, True, False, False))
        S.apply_settings({"consumiveis": True})
        self.assertIs(self.correria()["recursos"]["consumiveis"], True, "gravado de novo na hora")
        S.apply_settings({"ai": False})
        r = self.correria()["recursos"]
        self.assertEqual((r["ia"], r["novidades"]), (False, False), "sem a IA, as novidades não andam")
        S.apply_settings({"zones": True, "garantia": False})
        r = self.correria()["recursos"]
        self.assertEqual((r["zonas"], r["garantia"]), (True, False))

    def test_valor_de_hoje_e_compras_seguem_os_outros_apps(self):
        S.apply_settings({"correria": True, "deprec": True, "consumiveis": True})
        self.assertIs(self.correria()["recursos"]["valor_hoje"], False, "a chave ligada, sem o GerencIA")
        self.writes(self.ger, {"depreciacao": {"eletronicos": 20}})
        self.writes(self.echo, {"url": "http://127.0.0.1:9", "chave": "y" * 40, "compras": "/api/integracao/compras"})
        S.correria_check()
        r = self.correria()["recursos"]
        self.assertEqual((r["valor_hoje"], r["compras_economia"]), (True, True))
        before = self.correria()["gravado_em"]
        with mock.patch.object(S.CORRERIA, "publish", side_effect=AssertionError("igual: não grava")):
            S.correria_check()
        self.assertEqual(self.correria()["gravado_em"], before)

    def test_desligado_o_correria_json_some(self):
        S.apply_settings({"correria": True})
        S.apply_settings({"correria": False})
        self.assertFalse(os.path.exists(S.CORRERIA.share_file))
        S.correria_check()
        self.assertFalse(os.path.exists(S.CORRERIA.share_file), "conferir não grava com o CorrerIA desligado")


class Reasons(Base):
    def test_sem_os_outros_apps_diz_por_que(self):
        self.assertEqual(S.reasons(), {"valor_hoje": S.GERENCIA_NOT_SHARED, "receber": S.GERENCIA_NOT_SHARED, "memoria": S.MEMORIA_DOES_NOT_SHARE})
        self.assertEqual(S.MEMORIA_DOES_NOT_SHARE, "O MemorIA não está compartilhando: ligue em MemorIA › Integrações › InventarIA › Equipamentos do InventarIA.")
        self.writes(self.mem, {"url": "http://127.0.0.1:9", "chave": "z" * 40})
        self.assertIn("memoria", S.reasons(), "o MemorIA sem as anotações (Equipamentos do InventarIA desligado lá)")
        self.writes(self.mem, {"url": "http://127.0.0.1:9", "chave": "z" * 40, "anotacoes": "/api/integracao/anotacoes"})
        self.assertNotIn("memoria", S.reasons())
        self.turns_on(consumiveis=True)
        self.assertEqual(S.reasons()["compras"], "O EconomIA não está compartilhando: ligue em EconomIA › Opções › Reposição › Consumíveis do InventarIA.")
        self.writes(self.ger, {"url": "http://127.0.0.1:9", "chave": "x" * 40, "recebimentos": "/api/integracao/nova"})
        self.assertEqual(S.reasons().get("valor_hoje"), S.GERENCIA_WITHOUT_DEPRECIATION, "compartilha, sem a depreciação")
        self.assertNotIn("receber", S.reasons())
        self.writes(self.ger, {"url": "http://127.0.0.1:9", "chave": "x" * 40, "recebimentos": "/api/integracao/nova", "depreciacao": {"outros": 10}})
        os.utime(self.ger, (5, 5))
        echo = {"url": "http://127.0.0.1:9", "chave": "y" * 40, "compras": "/api/integracao/compras"}
        for src, is_accepted in ((["CronologIA"], False), ([], False), ("InventarIA", False), (["CronologIA", "InventarIA"], True), (None, True)):
            self.writes(self.echo, {**echo, "compras_de": src})  # O campo veio: vale ele
            self.assertEqual("compras" not in S.reasons(), is_accepted, f"compras_de: {src}")
        self.writes(self.echo, echo)  # um EconomIA de antes da 1.151.0
        self.assertEqual(S.reasons(), {})

    def test_as_rotas_dizem_o_mesmo_sem_chamar_os_outros_apps(self):
        self.turns_on(consumiveis=True)
        with mock.patch("urllib.request.OpenerDirector.open", side_effect=AssertionError("não chama ninguém")):
            with self.assertRaises(S.ApiError) as cm:
                S.economia_request("GET", "?nome=Sabonete")
            self.assertEqual((cm.exception.status, cm.exception.msg), (409, S.ECONOMIA_NOT_SHARED))
            with self.assertRaises(S.ApiError) as cm:
                S.gerencia_receive({"name": "Cadeira", "soldValue": 10, "soldAt": "2026-11-01"})
            self.assertEqual((cm.exception.status, cm.exception.msg), (409, S.GERENCIA_NOT_SHARED))


class Disabled(Base):
    def test_fipe_com_bens_desligados_nao_consulta(self):
        well = self.store.create_room({"kind": "bens"})
        it = self.store.create_items([{"room": well["id"], "name": "Carro de teste", "fipe": "001234-5", "fipeYear": 2020}], None)[0]
        self.turns_on(bens=False)
        with mock.patch.object(S, "fipe_rows", side_effect=AssertionError("não consulta a FIPE")):
            with self.assertRaises(S.ApiError) as cm:
                S.fipe_item(it["id"])
        self.assertEqual(cm.exception.status, 409)

    def test_a_ia_desligada_tira_os_sensores(self):
        done = []

        class Now:  # a thread roda na hora, para o teste ver
            def __init__(self, target, daemon=None):
                self.target = target

            def start(self):
                done.append(self.target)
                self.target()
        self.turns_on(ha_sensors=True, news=True)
        with mock.patch.object(S.threading, "Thread", Now), mock.patch.object(S, "remove_usage_sensor") as strip_usage, \
                mock.patch.object(S, "remove_recall_sensor") as removes_recall, mock.patch.object(S, "publish_usage_sensor") as usage, \
                mock.patch.object(S, "publish_more_sensors") as more:
            S.apply_settings({"ai": False})
            self.assertEqual((strip_usage.call_count, removes_recall.call_count), (1, 1), "a IA desligada tira os dois sensores dela")
            self.assertEqual(more.call_count, 1, "1.192.0: os dos consumíveis e das garantias ficam")
            S.apply_settings({"ai": True, "news": False})
            self.assertEqual((usage.call_count, removes_recall.call_count), (1, 2), "as novidades desligadas tiram o do recall")
        self.assertEqual(len(done), 2, "cada mudança, uma vez")


if __name__ == "__main__":
    import unittest
    unittest.main()
