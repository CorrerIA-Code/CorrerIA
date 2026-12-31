"""Ligação com os outros apps (ResolvIA e GerencIA), sem servidor: a chave (Conexao.chave), o endereço (endereco),
o arquivo em share/inventario (publicar), a autorização (autorizado) e o que /api/integracao/comodos e /api/integracao/itens
respondem (r_integration_rooms e r_integration_items, com um objeto que faz o papel da requisição)."""
import json
import os
import shutil
import socket
import stat
import time
import unittest
from datetime import datetime
from http.client import HTTPMessage
import unittest.mock as mock

from _boot import UnitBase, server as S

NOW = "2026-11-15T10:00:00-03:00"


class Response:
    """Faz o papel do Handler nas funções r_*: guarda o que seria enviado."""

    def __init__(self):
        self.sent = []

    def send_json(self, obj, status=200):
        self.sent.append((status, json.loads(json.dumps(obj))))  # como sairia pela rede


class Key(UnitBase):
    def test_chave_do_arquivo_e_reaproveitada_sem_a_quebra_de_linha(self):
        stored = "k" * 40
        with open(os.path.join(S.DATA_DIR, "integracao.key"), "w", encoding="utf-8") as f:
            f.write(stored + "\n")
        self.assertEqual(S.Connection().key(), stored)
        with open(os.path.join(S.DATA_DIR, "integracao.key"), encoding="utf-8") as f:
            self.assertEqual(f.read(), stored + "\n", "o arquivo de uma chave boa não é regravado")

    def test_chave_de_32_caracteres_e_aceita(self):
        stored = "a1" * 16
        with open(os.path.join(S.DATA_DIR, "integracao.key"), "w", encoding="utf-8") as f:
            f.write(stored)
        self.assertEqual(S.Connection().key(), stored)

    def test_chave_curta_no_arquivo_e_regravada_com_a_nova(self):
        file = os.path.join(S.DATA_DIR, "integracao.key")
        with open(file, "w", encoding="utf-8") as f:
            f.write("curta")
        new_one = S.Connection().key()
        with open(file, encoding="utf-8") as f:
            self.assertEqual(f.read(), new_one, "o app reiniciado lê a chave nova, não a curta")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(file).st_mode), 0o600)

    def test_chave_cria_a_pasta_de_dados_que_falta(self):
        folder = os.path.join(S.DATA_DIR, "nova", "dados")
        with mock.patch.object(S, "DATA_DIR", folder):
            c = S.Connection()
            k = c.key()
        self.assertTrue(os.path.isfile(os.path.join(folder, "integracao.key")))
        self.assertEqual(c.key_file, os.path.join(folder, "integracao.key"))
        self.assertGreaterEqual(len(k), 32)

    def test_chave_fica_na_memoria_do_app_rodando(self):
        c = S.Connection()
        k = c.key()
        os.unlink(c.key_file)
        self.assertEqual(c.key(), k, "apagar o arquivo não troca a chave que os outros apps já leram")
        self.assertFalse(os.path.exists(c.key_file), "nem regrava o arquivo a cada chamada")

    def test_cada_instalacao_tem_a_sua_chave(self):
        k1 = S.Connection().key()
        with mock.patch.object(S, "DATA_DIR", os.path.join(S.DATA_DIR, "outra-casa")):
            k2 = S.Connection().key()
        self.assertNotEqual(k1, k2)

    def test_chave_so_tem_caracteres_seguros_para_cabecalho(self):
        k = S.Connection().key()
        self.assertRegex(k, r"^[A-Za-z0-9_-]{43,}$", "vai num cabeçalho Authorization sem precisar de escape")


class Address(UnitBase):
    def test_sem_url_interna_usa_o_nome_da_maquina_e_o_ip(self):
        with mock.patch.dict(os.environ), mock.patch.object(S.socket, "gethostname", return_value="inventaria-teste"), \
                mock.patch.object(S.socket, "gethostbyname", return_value="172.30.33.5") as resolve:
            os.environ.pop("INV_URL_INTERNA", None)
            self.assertEqual(S.Connection().own_address(), (f"http://inventaria-teste:{S.PORT}", f"http://172.30.33.5:{S.PORT}"))
        resolve.assert_called_once_with("inventaria-teste")

    def test_nome_que_nao_resolve_fica_sem_ip(self):
        with mock.patch.dict(os.environ), mock.patch.object(S.socket, "gethostname", return_value="inventaria-teste"), \
                mock.patch.object(S.socket, "gethostbyname", side_effect=socket.gaierror("sem nome")):
            os.environ.pop("INV_URL_INTERNA", None)
            self.assertEqual(S.Connection().own_address(), (f"http://inventaria-teste:{S.PORT}", None))

    def test_url_interna_vazia_e_ignorada(self):
        with mock.patch.dict(os.environ, {"INV_URL_INTERNA": ""}), mock.patch.object(S.socket, "gethostname", return_value="maquina"), \
                mock.patch.object(S.socket, "gethostbyname", return_value="172.30.33.9"):
            self.assertEqual(S.Connection().own_address(), (f"http://maquina:{S.PORT}", f"http://172.30.33.9:{S.PORT}"))

    def test_url_interna_nao_procura_o_ip(self):
        with mock.patch.dict(os.environ, {"INV_URL_INTERNA": "http://inventaria.local:8099//"}), \
                mock.patch.object(S.socket, "gethostbyname") as resolve:
            self.assertEqual(S.Connection().own_address(), ("http://inventaria.local:8099", None))
        resolve.assert_not_called()


class Publish(UnitBase):
    def read(self, c):
        with open(c.share_file, encoding="utf-8") as f:
            return json.load(f)

    def test_grava_url_e_ip_url_com_a_porta(self):
        c = S.Connection()
        with mock.patch.object(c, "own_address", return_value=("http://inventaria-teste:8099", f"http://172.30.33.5:{S.PORT}")):
            c.publish()
        info = self.read(c)
        self.assertEqual((info["url"], info["ip_url"]), ("http://inventaria-teste:8099", f"http://172.30.33.5:{S.PORT}"))
        self.assertEqual(c.share_file, os.path.join(S.SHARE_DIR, "integracao.json"))

    def test_sem_ip_grava_ip_url_nulo(self):
        c = S.Connection()
        with mock.patch.dict(os.environ, {"INV_URL_INTERNA": "http://inventaria.local:8099"}):
            c.publish()
        info = self.read(c)
        self.assertEqual(info["url"], "http://inventaria.local:8099")
        self.assertIsNone(info["ip_url"])

    def test_grava_a_hora_da_gravacao(self):
        c = S.Connection()
        c.publish()
        when = datetime.fromisoformat(self.read(c)["gravado_em"])
        self.assertIsNotNone(when.tzinfo, "com o fuso, como nos outros apps da família")
        self.assertLess(abs((datetime.now().astimezone() - when).total_seconds()), 120, "um arquivo velho quer dizer que o app parou")

    def test_substitui_o_arquivo_anterior(self):
        c = S.Connection()
        with open(c.share_file, "w", encoding="utf-8") as f:
            json.dump({"app": "InventarIA", "chave": "velha", "url": "http://antigo:1"}, f)
        c.publish()
        info = self.read(c)
        self.assertEqual(info["chave"], c.key())
        self.assertNotEqual(info["url"], "http://antigo:1")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(c.share_file).st_mode), 0o600)

    def test_cria_a_pasta_share_que_falta(self):
        shutil.rmtree(S.SHARE_DIR)
        c = S.Connection()
        c.publish()
        self.assertEqual(self.read(c)["chave"], c.key())

    def test_falha_ao_gravar_fica_no_registro(self):
        c = S.Connection()
        with open(os.path.join(S.SHARE_DIR, "um-arquivo"), "w") as f:
            f.write("x")
        c.share_file = os.path.join(S.SHARE_DIR, "um-arquivo", "integracao.json")
        with self.assertLogs("inventaria", "WARNING") as cm:
            c.publish()
        self.assertIn("não consegui gravar", cm.output[0])
        self.assertFalse(os.path.exists(os.path.join(S.SHARE_DIR, "integracao.json")), "nada pela metade em outro lugar")

    def test_a_chave_do_arquivo_e_a_que_abre_a_integracao(self):
        c = S.Connection()
        c.publish()
        key = self.read(c)["chave"]
        another = S.Connection()  # o app reiniciado
        self.assertTrue(another.authorized({"Authorization": f"Bearer {key}"}))


class Authorization(UnitBase):
    def setUp(self):
        super().setUp()
        self.c = S.Connection()
        self.k = self.c.key()

    def test_espacos_em_volta_da_chave_sao_ignorados(self):
        self.assertTrue(self.c.authorized({"Authorization": f"Bearer   {self.k}  "}))

    def test_bearer_vazio_e_recusado(self):
        for h in ("Bearer ", "Bearer    ", "Bearer"):
            with self.subTest(h=h):
                self.assertFalse(self.c.authorized({"Authorization": h}))

    def test_chave_com_acentos_e_recusada_sem_erro(self):
        self.assertFalse(self.c.authorized({"Authorization": "Bearer chave-com-ção-e-ñ"}))

    def test_cabecalhos_da_requisicao_sem_diferenca_de_maiusculas(self):
        m = HTTPMessage()  # o que o servidor recebe em self.headers
        m["authorization"] = f"Bearer {self.k}"
        m["x-app"] = "GerencIA"
        self.assertTrue(self.c.authorized(m))
        self.assertEqual(self.c.last["app"], "GerencIA")

    def test_sem_x_app_registra_outro_app(self):
        self.assertTrue(self.c.authorized({"Authorization": f"Bearer {self.k}"}))
        self.assertEqual(self.c.last["app"], "outro módulo")

    def test_nome_do_app_longo_e_cortado(self):
        self.assertTrue(self.c.authorized({"Authorization": f"Bearer {self.k}", "X-App": "R" * 100}))
        self.assertEqual(self.c.last["app"], "R" * 40)

    def test_ultimo_acesso_tem_a_hora(self):
        self.c.authorized({"Authorization": f"Bearer {self.k}", "X-App": "ResolvIA"})
        when = datetime.fromisoformat(self.c.last["em"])
        self.assertIsNotNone(when.tzinfo, "com fuso, como o resto do app")
        self.assertLess(abs(time.time() - when.timestamp()), 120)

    def test_pedido_recusado_nao_muda_o_ultimo_acesso(self):
        self.c.authorized({"Authorization": f"Bearer {self.k}", "X-App": "ResolvIA"})
        before = dict(self.c.last)
        self.assertFalse(self.c.authorized({"Authorization": "Bearer errada", "X-App": "Invasor"}))
        self.assertEqual(self.c.last, before)

    def test_nenhum_acesso_ainda(self):
        self.assertFalse(self.c.authorized({"X-App": "ResolvIA"}))
        self.assertIsNone(self.c.last)


class RoomsIntegration(UnitBase):
    def rooms(self):
        h = Response()
        S.r_integration_rooms(h, {})
        (status, obj), = h.sent
        self.assertEqual(status, 200)
        return obj

    def test_cada_comodo_tem_id_nome_codigo_e_itens(self):
        out = self.rooms()
        self.assertEqual(out["versao"], S.VERSION)
        self.assertEqual([set(c) for c in out["comodos"]], [{"id", "nome", "codigo", "itens", "cor"}] * 6)
        self.assertEqual(out["comodos"][1], {"id": "cozinha", "nome": "Cozinha", "codigo": "COZ", "itens": 7, "cor": "coral"})

    def test_conta_os_itens_de_cada_comodo(self):
        account = {c["id"]: c["itens"] for c in self.rooms()["comodos"]}
        self.assertEqual(account, {"sala": 12, "cozinha": 7, "quarto": 6, "escritorio": 5, "lavanderia": 5, "varanda": 3})

    def test_na_ordem_de_organizar(self):
        self.store.reorder_rooms(["varanda", "cozinha", "sala", "quarto", "escritorio", "lavanderia"])
        self.assertEqual([c["id"] for c in self.rooms()["comodos"]], ["varanda", "cozinha", "sala", "quarto", "escritorio", "lavanderia"])

    def test_comodo_novo_aparece_com_zero_itens(self):
        r = self.store.create_room({"name": "Garagem", "code": "GAR"})
        last = self.rooms()["comodos"][-1]
        self.assertEqual(last, {"id": r["id"], "nome": "Garagem", "codigo": "GAR", "itens": 0, "cor": "turquesa"})

    def test_comodo_sem_nome_usa_o_id_e_sem_codigo_fica_vazio(self):
        self.store.data["rooms"].append({"id": "sotao", "order": 99})
        # sem cor gravada (fora do rooms_with_color), o Grafite
        self.assertEqual(self.rooms()["comodos"][-1], {"id": "sotao", "nome": "sotao", "codigo": "", "itens": 0, "cor": "grafite"})

    def test_item_excluido_sai_da_contagem(self):
        self.store.delete_item("var-001")
        self.assertEqual(next(c for c in self.rooms()["comodos"] if c["id"] == "varanda")["itens"], 2)

    def test_item_movido_conta_no_comodo_novo(self):
        self.store.update_item("var-002", {"room": "lavanderia"}, None)
        account = {c["id"]: c["itens"] for c in self.rooms()["comodos"]}
        self.assertEqual((account["varanda"], account["lavanderia"]), (2, 6))


class ItemsIntegration(UnitBase):
    def response(self):
        h = Response()
        S.r_integration_items(h, {})
        (status, obj), = h.sent
        self.assertEqual(status, 200)
        return obj

    def items(self):
        return {i["id"]: i for i in self.response()["itens"]}

    def test_cada_item_tem_so_os_campos_combinados(self):
        out = self.response()
        self.assertEqual(out["versao"], S.VERSION)
        self.assertEqual(len(out["itens"]), 38)
        for it in out["itens"]:
            self.assertEqual(set(it), {"id", "nome", "comodo", "zona", "categoria", "valor", "valor_em", "quantidade"}, "nada de fotos, detalhes ou observações")

    def test_valores_do_item(self):
        refrigerator = self.items()["coz-004"]
        self.assertEqual(refrigerator, {"id": "coz-004", "nome": "Geladeira frost free inox", "comodo": "cozinha", "zona": "Geladeira",
                                     "categoria": "cozinha", "valor": 2600.0, "valor_em": "2026-10-06", "quantidade": 1})
        self.assertIsInstance(refrigerator["valor"], float)

    def test_ordem_por_comodo_e_depois_por_nome(self):
        out = self.response()["itens"]
        order = {r["id"]: r["order"] for r in self.store.data["rooms"]}
        keys = [(order[i["comodo"]], i["nome"].lower()) for i in out]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(out[0]["comodo"], "sala")
        self.assertEqual(out[-1]["comodo"], "varanda")

    def test_ordem_do_nome_sem_diferenca_de_maiusculas(self):
        self.store.data["items"] += [{"id": "v-b", "room": "varanda", "name": "banco"}, {"id": "v-a", "room": "varanda", "name": "Alpendre"}]
        names = [i["nome"] for i in self.response()["itens"] if i["comodo"] == "varanda"]
        self.assertEqual(names[:2], ["Alpendre", "banco"])

    def test_item_sem_valor_vai_com_zero(self):
        self.store.data["items"] += [{"id": "x-1", "room": "sala", "name": "Sem valor"}, {"id": "x-2", "room": "sala", "name": "Nulo", "value": None},
                                     {"id": "x-3", "room": "sala", "name": "Zero", "value": 0}]
        it = self.items()
        self.assertEqual([it[k]["valor"] for k in ("x-1", "x-2", "x-3")], [0.0, 0.0, 0.0])

    def test_valor_com_centavos_arredondado(self):
        self.store.update_item("sal-002", {"value": "1.234,567"}, None)
        self.assertEqual(self.items()["sal-002"]["valor"], 1234.57)

    def test_valor_em_e_a_data_do_valor_novo(self):
        with mock.patch.object(S, "now_iso", return_value=NOW):
            self.store.update_item("sal-001", {"value": 1500}, None)
        self.assertEqual(self.items()["sal-001"]["valor_em"], "2026-11-15")

    def test_valor_igual_nao_marca_data_do_valor(self):
        with mock.patch.object(S, "now_iso", return_value=NOW):
            self.store.update_item("coz-001", {"value": 650, "_base": self.item("coz-001")["updatedAt"]}, None)
        self.assertNotIn("valueAt", self.item("coz-001"))

    def test_item_novo_tem_a_data_da_criacao(self):
        with mock.patch.object(S, "now_iso", return_value=NOW):
            new_item, = self.store.create_items([{"room": "sala", "name": "Abajur", "value": 120}], None)
        self.assertEqual(self.items()[new_item["id"]]["valor_em"], "2026-11-15")

    def test_valor_em_nao_muda_quando_so_o_nome_muda(self):
        before = self.items()["sal-001"]["valor_em"]
        with mock.patch.object(S, "now_iso", return_value=NOW):
            self.store.update_item("sal-001", {"name": "Sofá de 3 lugares azul", "checked": True}, None)
        self.assertEqual(self.items()["sal-001"]["valor_em"], before, "o valor não mudou: a data do valor também não")

    def test_valor_em_usa_a_criacao_sem_atualizacao(self):
        self.store.data["items"].append({"id": "x-1", "room": "sala", "name": "Antigo", "value": 10, "createdAt": "2025-03-04T08:00:00-03:00"})
        self.assertEqual(self.items()["x-1"]["valor_em"], "2025-03-04")

    def test_valor_em_vazio_sem_nenhuma_data(self):
        self.store.data["items"].append({"id": "x-1", "room": "sala", "name": "Sem data", "value": 10})
        self.assertEqual(self.items()["x-1"]["valor_em"], "")

    def test_categoria_vazia_vai_como_outros(self):
        self.store.data["items"] += [{"id": "x-1", "room": "sala", "name": "A"}, {"id": "x-2", "room": "sala", "name": "B", "cat": ""}]
        it = self.items()
        self.assertEqual((it["x-1"]["categoria"], it["x-2"]["categoria"]), ("outros", "outros"))

    def test_categorias_padrao_com_os_nomes(self):
        self.assertEqual(self.response()["categorias"], S.CATS)

    def test_categorias_com_os_nomes_da_casa(self):
        new_one = self.store.create_cat({"name": "Ferramentas"})
        self.store.update_cat("moveis", {"name": "Mobília"})
        self.store.update_item("lav-005", {"cat": new_one["id"]}, None)
        out = self.response()
        self.assertEqual(out["categorias"][new_one["id"]], "Ferramentas")
        self.assertEqual(out["categorias"]["moveis"], "Mobília")
        self.assertEqual(next(i for i in out["itens"] if i["id"] == "lav-005")["categoria"], new_one["id"])

    def test_categoria_excluida_some_e_os_itens_vao_para_outros(self):
        self.store.delete_cat("plantas")
        out = self.response()
        self.assertNotIn("plantas", out["categorias"])
        self.assertNotIn("plantas", {i["categoria"] for i in out["itens"]})

    def test_no_maximo_2000_itens(self):
        self.store.data["items"] += [{"id": f"x-{n:04d}", "room": "varanda", "name": f"Caixa {n:04d}", "value": 1} for n in range(2100)]
        out = self.response()["itens"]
        self.assertEqual(len(out), 2000)
        self.assertEqual(sum(1 for i in out if i["comodo"] != "varanda"), 35, "os primeiros cômodos vêm inteiros; o corte é no fim")

    def test_item_sem_id_fica_de_fora(self):
        self.store.data["items"] += [{"room": "sala", "name": "Sem id"}, {"id": "", "room": "sala", "name": "Id vazio"}]
        names = {i["nome"] for i in self.response()["itens"]}
        self.assertFalse({"Sem id", "Id vazio"} & names)

    def test_item_de_comodo_que_nao_existe_vai_para_o_fim(self):
        self.store.data["items"].append({"id": "x-1", "room": "garagem", "name": "Aaa primeiro no nome"})
        out = self.response()["itens"]
        self.assertEqual((out[-1]["id"], out[-1]["comodo"]), ("x-1", "garagem"))

    def test_nome_e_zona_encurtados(self):
        self.store.data["items"].append({"id": "x-1", "room": "sala", "name": "N" * 300, "zone": "Z" * 100})
        it = self.items()["x-1"]
        self.assertEqual((len(it["nome"]), len(it["zona"])), (200, 60))

    def test_sem_zona_e_sem_nome_vao_vazios(self):
        self.store.data["items"].append({"id": "x-1", "room": "sala", "name": None, "zone": None})
        it = self.items()["x-1"]
        self.assertEqual((it["nome"], it["zona"]), ("", ""))

    def test_valor_em_tem_so_a_data(self):
        for it in self.response()["itens"]:
            self.assertRegex(it["valor_em"], r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
