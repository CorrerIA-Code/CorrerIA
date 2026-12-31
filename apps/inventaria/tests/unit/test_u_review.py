"""A revisão completa de 9/12: o número de um item que não volta depois do Começar do zero, de apagar o cômodo ou de
restaurar; o recebimento da venda lançado uma vez só; importar e restaurar conferindo tudo antes de trocar; a categoria
que não é texto; a garantia e a FIPE fora de um consumível no Alterar; os lotes da IA; o rev de cada resposta; e a cópia
«antes de apagar tudo» que às vezes não era feita. A casa é a de teste; nomes e valores inventados."""
import copy
import json
import os
import threading
import time
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

from _boot import UnitBase, server as S

from ai import tools_inventaria as F
from assistant import values_inventaria as values  # noqa: E402


class H:
    """Um pedido de mentira para chamar as rotas direto."""

    headers = {}

    def __init__(self, body=None):
        self.body, self.out = body, None

    def read_body(self):
        return self.body

    def send_json(self, obj, status=200):
        self.out = (status, obj)

    def user(self):
        return "Ana"


class NumberNotReturned(UnitBase):
    def new_item(self, rid, name="Item novo"):
        return self.store.create_items([{"room": rid, "name": name}], "Ana")[0]

    def test_comecar_do_zero_nao_devolve_os_numeros(self):
        stale_list = {i["id"] for i in self.items_in("sala")}
        larger = max(i["seq"] for i in self.items_in("sala"))
        h = H({"confirm": True})
        S.r_erase(h, {})
        self.assertEqual(h.out[0], 200)
        living_room = self.store.create_room({"name": "Sala", "code": "SAL"})
        self.assertEqual(living_room["code"], "SAL")
        it = self.new_item(living_room["id"])
        self.assertNotIn(it["id"], stale_list, "o sal-001 de antes tinha tarefas no ResolvIA e novidades")
        self.assertEqual(it["seq"], larger + 1)
        self.store.load()
        self.assertEqual(self.store.data["lastSeqs"]["SAL"], larger, "a marca vai para a gravação")

    def test_apagar_o_comodo_nao_devolve_os_numeros(self):
        larger = max(i["seq"] for i in self.items_in("varanda"))
        for i in list(self.items_in("varanda")):
            self.store.delete_item(i["id"])
        self.store.delete_room("varanda")
        new_one = self.store.create_room({"name": "Varanda", "code": "VAR"})
        self.assertEqual(new_one["code"], "VAR")
        self.assertEqual(self.new_item(new_one["id"])["seq"], larger + 1)

    def test_restaurar_uma_versao_mais_velha_nao_devolve_o_numero(self):
        before = copy.deepcopy(self.store.data)
        it = self.new_item("cozinha")
        self.store.replace_all(before)
        self.assertIsNone(self.store.item(it["id"]), "a versão de antes não tinha o item")
        self.assertEqual(self.new_item("cozinha")["seq"], it["seq"] + 1, "o número do item que saiu não volta")

    def test_o_id_de_quando_nasceu_tambem_marca(self):
        it = self.new_item("sala")
        self.store.update_item(it["id"], {"room": "cozinha"}, "Ana")
        self.store.delete_item(it["id"])
        self.assertGreaterEqual(self.store.data["lastSeqs"]["SAL"], it["seq"])
        self.store._mark_seq("", 3)
        self.store._mark_seq("SAL", True)
        self.store._mark_seq("SAL", -1)
        self.assertNotIn("", self.store.data["lastSeqs"])

    def test_marcas_que_nao_valem_saem(self):
        self.assertEqual(S.clean_brands({"sal": 4, "COZ": True, "QUA": -1, "": 2, 5: 3, "ESC": "7"}), {"SAL": 4})
        self.assertEqual(S.clean_brands([1]), {})
        d = copy.deepcopy(self.store.data)
        d["lastSeqs"] = {"sal": 40, "x": "y"}
        self.assertEqual(S.Store.check_inventory(d)["lastSeqs"], {"SAL": 40})
        d["lastSeqs"] = "nada"
        self.assertNotIn("lastSeqs", S.Store.check_inventory(d))
        d["lastSeqs"] = {"SAL": 40}
        self.store.replace_all(d)
        self.assertEqual(self.new_item("sala")["seq"], 41, "a marca do arquivo restaurado vale")
        living_room = self.store.room("sala")
        living_room["lastSeq"] = "não é número"  # um arquivo feito à mão: a conta segue pelos itens e pela marca
        self.assertEqual(self.store.next_seq("sala"), 42)
        self.store.delete_item(self.items_in("sala")[0]["id"])
        self.assertIsInstance(living_room["lastSeq"], int)


class Gerencia(BaseHTTPRequestHandler):
    requests, waits = [], 0.0

    def log_message(self, *a):
        pass

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        type(self).requests.append(self.path)
        time.sleep(type(self).waits)
        datum = json.dumps({"ok": True, "id": "l-1"}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(datum)))
        self.end_headers()
        self.wfile.write(datum)


class Receipt(UnitBase):
    def setUp(self):
        super().setUp()
        Gerencia.requests, Gerencia.waits = [], 0.0
        self.it = self.items_in("sala")[0]
        self.vend = self.store.sell_item(self.it["id"], 300, None, "Ana")

    def gerencia(self, url=None, ip_url=None):
        if url is None:
            srv = ThreadingHTTPServer(("127.0.0.1", 0), Gerencia)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.addCleanup(lambda: (srv.shutdown(), srv.server_close()))
            url = f"http://127.0.0.1:{srv.server_address[1]}"
        file = os.path.join(S.DATA_DIR, "gerencia-integracao.json")
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"url": url, "ip_url": ip_url or "", "chave": "segredo-de-teste", "recebimentos": "/api/integracao/nova"}, f)
        p = mock.patch.object(S, "GERENCIA_FILE", file)
        p.start()
        self.addCleanup(p.stop)

    def opener(self, *effects):
        """Um urllib de mentira: cada chamada do open dá o próximo efeito (uma exceção)."""
        calls = []

        class Opener:
            def open(self, req, timeout=None):
                calls.append(req.full_url)
                raise effects[len(calls) - 1]

        p = mock.patch.object(S.urllib.request, "build_opener", lambda *a: Opener())
        p.start()
        self.addCleanup(p.stop)
        return calls

    def test_sem_resposta_depois_de_mandar_nao_manda_de_novo(self):
        self.gerencia("http://gerencia.local", "http://10.0.0.9")
        for error in (TimeoutError("timed out"), ConnectionResetError(), ValueError("json")):
            with self.subTest(erro=type(error).__name__):
                calls = self.opener(error)
                with self.assertRaises(S.ApiError) as cm:
                    S.gerencia_receive(self.vend)
                self.assertEqual(len(calls), 1, "o outro endereço lançava a receita de novo")
                self.assertIn("Confira lá", cm.exception.msg)

    def test_sem_conexao_tenta_o_outro_endereco(self):
        self.gerencia("http://gerencia.local", "http://10.0.0.9")
        calls = self.opener(urllib.error.URLError("sem nome"), urllib.error.URLError("recusou"))
        with self.assertRaises(S.ApiError) as cm:
            S.gerencia_receive(self.vend)
        self.assertEqual([c.split("/api")[0] for c in calls], ["http://gerencia.local", "http://10.0.0.9"])
        self.assertIn("não respondeu", cm.exception.msg)

    def test_dois_toques_juntos_lancam_uma_vez(self):
        self.gerencia()
        Gerencia.waits = 0.4
        exits, errors = [], []

        def play():
            h = H({})
            try:
                S.r_sold_receive(h, self.it["id"], {})
                exits.append(h.out)
            except S.ApiError as e:
                errors.append(e)

        ts = [threading.Thread(target=play) for _ in range(2)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertEqual(len(Gerencia.requests), 1, "a receita entrava duas vezes no GerencIA")
        self.assertEqual((len(exits), [e.status for e in errors]), (1, [409]))
        self.assertEqual(exits[0][1]["sold"]["soldReceived"], "gerencia")
        self.assertEqual(exits[0][1]["rev"], self.store.data["rev"])
        self.assertFalse(self.store.receiving, "a marca de em andamento sai")
        self.assertEqual(self.store.reserve_receive.__name__, "reserve_receive")
        with self.assertRaises(S.ApiError) as cm:
            self.store.reserve_receive(self.it["id"])
        self.assertEqual(cm.exception.status, 409)
        with self.assertRaises(S.ApiError) as cm:
            self.store.reserve_receive("nao-existe")
        self.assertEqual(cm.exception.status, 404)

    def test_a_falha_tira_a_marca(self):
        self.gerencia("http://gerencia.local")
        self.opener(TimeoutError())
        with self.assertRaises(S.ApiError):
            S.receive_sold(self.it["id"])
        self.assertFalse(self.store.receiving)
        self.assertNotIn("soldReceived", self.store.sold_item(self.it["id"]))

    def test_a_ferramenta_usa_a_mesma_reserva(self):
        self.gerencia()
        self.store.reserve_receive(self.it["id"])
        with self.assertRaises(values.ToolError) as cm:
            F.call_fn("receber_venda", {"id": self.it["id"]}, {"nome": "Ana"}, "Claude")
        self.assertIn("já está indo", str(cm.exception))
        self.store.release_receive(self.it["id"])
        self.assertIn("Recebimento lançado", F.call_fn("receber_venda", {"id": self.it["id"]}, {"nome": "Ana"}, "Claude"))
        self.assertEqual(len(Gerencia.requests), 1)

    def test_vender_e_receber_com_o_rev(self):
        self.gerencia()
        other = self.items_in("cozinha")[0]
        h = H({"value": 120, "receber": True})
        S.r_item_sell(h, other["id"], {})
        out = h.out[1]
        self.assertEqual((out["recebido"], out["rev"]), (True, self.store.data["rev"]))
        h = H({"value": 80})
        S.r_item_sell(h, self.items_in("cozinha")[0]["id"], {})
        self.assertEqual((h.out[1]["recebido"], h.out[1]["rev"]), (False, self.store.data["rev"]))


class Import(UnitBase):
    def test_ordem_misturada_nao_quebra_e_o_rev_sobe(self):
        d = copy.deepcopy(self.store.data)
        d["rooms"][0]["order"], d["rooms"][1]["order"], d["rooms"][2]["order"] = "2", 3, "x"
        rev = self.store.data["rev"]
        self.store.replace_all(d)
        self.assertEqual([r["order"] for r in self.store.data["rooms"]], list(range(len(d["rooms"]))))
        self.assertGreater(self.store.data["rev"], rev)

    def test_com_erro_ao_gravar_fica_o_de_antes(self):
        before = self.store.data
        d = copy.deepcopy(before)
        d["rooms"][0]["name"] = "Outro nome"
        real = S.write_json_atomic

        def full(path, obj, *a, **k):  # só o inventário não grava (a lista dos porquês das versões grava)
            if path == S.DATA_FILE:
                raise OSError("disco cheio")
            return real(path, obj, *a, **k)

        with mock.patch.object(S, "write_json_atomic", full), self.assertRaises(OSError):
            self.store.replace_all(d)
        self.assertIs(self.store.data, before, "o arquivo que não gravou não fica na memória")
        self.assertNotEqual(self.store.data["rooms"][0]["name"], "Outro nome")

    def test_arquivo_ruim(self):
        base = self.store.data
        for touches, part in ((lambda d: d["rooms"].append(dict(d["rooms"][0])), "dois cômodos"),
                            (lambda d: d["items"].append(dict(d["items"][0])), "dois itens"),
                            (lambda d: d["rooms"][0].update(id=["sala"]), "cômodo sem id"),
                            (lambda d: d["items"][0].update(id={"a": 1}), "item sem id")):
            d = copy.deepcopy(base)
            touches(d)
            # A tela diz o texto da família (danificado); o motivo vai para o registro
            with self.subTest(parte=part), self.assertRaises(S.ApiError) as cm, self.assertLogs("inventaria", "WARNING") as logs:
                S.Store.check_inventory(d)
            self.assertIn("danificado", cm.exception.msg)
            self.assertIn(part, "\n".join(logs.output))
        d = copy.deepcopy(base)
        d["rooms"][0]["photos"], d["items"][0]["photos"], d["rev"] = None, None, "5"
        d = S.Store.check_inventory(d)
        self.assertEqual((d["rooms"][0]["photos"], d["items"][0]["photos"], d["rev"]), ([], [], 0), "photos null era um erro 500")
        d = copy.deepcopy(base)
        stale = d["rooms"][0]["id"]
        d["rooms"][0]["id"] = 7
        for i in d["items"]:
            if i["room"] == stale:
                i["room"] = 7
        self.assertIn(7, [i["room"] for i in S.Store.check_inventory(d)["items"]], "um número de id feito à mão vale")


class Category(UnitBase):
    def test_categoria_que_nao_e_texto(self):
        it = self.items_in("sala")[0]
        for fn in (lambda: self.store.create_items([{"room": "sala", "name": "X", "cat": ["outros"]}], "Ana"),
                   lambda: self.store.update_item(it["id"], {"cat": {"id": "outros"}}, "Ana"),
                   lambda: self.store.update_items([{"id": it["id"], "cat": ["outros"]}], "Ana")):
            self.assertApiError(400, fn, msg_part="categoria")
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        sab = self.store.create_items([{"room": area["id"], "name": "Sabonete Aurora"}], "Ana")[0]
        self.assertApiError(400, self.store.substitute, sab["id"], {"name": "Outro", "cat": [1]}, "Ana", msg_part="categoria")
        self.assertEqual(self.store.create_items([{"room": "sala", "name": "Y", "cat": None}], "Ana")[0]["cat"], "outros")


class UpdateMany(UnitBase):
    def setUp(self):
        super().setUp()
        self.store.settings["consumiveis"] = True
        self.cons = self.store.create_room({"kind": "consumiveis"})
        self.assets = self.store.create_room({"kind": "bens"})
        self.car = self.store.create_items([{"room": self.assets["id"], "name": "Carro Exemplo", "cat": "veiculos",
                                               "warranty": "2030-01-01", "fipe": "001234-5", "fipeYear": 2020}], "Ana")[0]

    def test_no_consumivel_sai_a_garantia_e_a_fipe(self):
        self.assertEqual((self.car.get("warranty"), self.car.get("fipe")), ("2030-01-01", "001234-5"))
        it = self.store.update_items([{"id": self.car["id"], "room": self.cons["id"]}], "Ana")[0]
        for k in ("warranty", "fipe", "fipeYear", "sale"):
            self.assertNotIn(k, it)

    def test_fora_dos_veiculos_sai_a_fipe(self):
        it = self.store.update_items([{"id": self.car["id"], "cat": "outros"}], "Ana")[0]
        self.assertNotIn("fipe", it)
        self.assertEqual(it.get("warranty"), "2030-01-01", "a garantia de um bem fica")

    def test_fora_dos_consumiveis_sai_o_arquivado(self):
        sab = self.store.create_items([{"room": self.cons["id"], "name": "Sabonete Aurora"}], "Ana")[0]
        self.store.archive_item(sab["id"], True, "Ana")
        it = self.store.update_items([{"id": sab["id"], "room": "sala"}], "Ana")[0]
        self.assertNotIn("archived", it)


class Batches(UnitBase):
    def test_a_copia_dos_trabalhos(self):
        S.WEB_JOBS["a" * 16] = {"stage": "busy", "kind": "par-lote", "at": time.time()}
        backup = S.web_jobs()
        S.WEB_JOBS.clear()
        self.assertEqual([j for j, _ in backup], ["a" * 16])
        with S.WEB_LOCK:
            self.assertIsNone(S.running_batch("par-lote"))

    def test_dois_toques_juntos_comecam_um_lote(self):
        self.store.settings.update(consumiveis=True, ai=True)
        area = self.store.create_room({"kind": "consumiveis"})
        self.store.create_items([{"room": area["id"], "name": "Sabonete Aurora"}], "Ana")
        other = "b" * 16

        def in_middle(*a, **k):  # o outro pedido cria o lote entre a primeira conferência e a criação
            S.WEB_JOBS[other] = {"stage": "busy", "kind": "par-lote", "at": time.time()}

        with mock.patch.object(S, "AI_MOCK", True), mock.patch.object(S, "web_jobs_cleanup", in_middle), \
                mock.patch.object(S.threading, "Thread") as thread:
            self.assertEqual(S.par_batch_start({}), {"id": other})
            thread.assert_not_called()
        self.assertEqual([j for j, v in S.WEB_JOBS.items() if v.get("kind") == "par-lote"], [other])

    def test_o_mesmo_nos_precos_e_nas_novidades(self):
        self.store.settings.update(ai=True, news=True)
        for kind, starts, body in (("merc-lote", S.market_batch_start, {}), ("lote", S.news_batch_start, None)):
            S.WEB_JOBS.clear()
            other = "c" * 16

            def in_middle(*a, _k=kind, **k):
                S.WEB_JOBS[other] = {"stage": "busy", "kind": _k, "at": time.time()}

            with self.subTest(kind=kind), mock.patch.object(S, "AI_MOCK", True), mock.patch.object(S, "web_jobs_cleanup", in_middle), \
                    mock.patch.object(S.threading, "Thread") as thread:
                try:
                    out = starts(body) if body is not None else starts()
                except S.ApiError as e:  # sem nada para pesquisar na casa de teste: o lote nem começa
                    self.assertIn(e.status, (400, 409))
                    continue
                self.assertEqual(out, {"id": other})
                thread.assert_not_called()


class RevFromOwnChange(UnitBase):
    def test_a_outra_mudanca_espera_a_resposta(self):
        a, b = self.items_in("sala")[:2]
        real = self.store.update_item
        other = threading.Thread(target=lambda: real(b["id"], {"details": "Mudou no outro aparelho"}, "Beto"))

        def is_in_middle(*args, **kw):
            it = real(*args, **kw)
            other.start()
            other.join(0.3)  # sem a trava, a outra mudança entrava aqui e a resposta levava o rev dela
            return it

        h = H({"details": "Mudou aqui"})
        with mock.patch.object(self.store, "update_item", is_in_middle):
            S.r_item_update(h, a["id"], {})
        other.join()
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"] - 1, "a tela, com o rev do outro, não buscava a mudança dele")

    def test_as_rotas_respondem_com_o_rev(self):
        it = self.items_in("sala")[0]
        cases = [
            (S.r_item_create, ({"room": "sala", "name": "Novo"},), ()),
            (S.r_items_bulk, ({"items": [{"id": it["id"], "zone": "Canto"}]},), ()),
            (S.r_items_batch, ({"items": [{"room": "sala", "name": "Lote"}]},), ()),
            (S.r_room_update, ({"name": "Sala de estar"},), ("sala",)),
            (S.r_room_photo, ({"file": "nao-existe.jpg"},), ("sala",)),
            (S.r_cat_create, ({"name": "Ferramentas"},), ()),
            (S.r_rooms_order, ({"ids": ["cozinha", "sala"]},), ()),
            (S.r_room_create, ({"name": "Garagem"},), ()),
        ]
        for fn, (body,), args in cases:
            h = H(body)
            try:
                fn(h, *args, {})
            except S.ApiError:
                continue
            with self.subTest(fn=fn.__name__):
                self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        cat = next(c for c in self.store.cats() if c["name"] == "Ferramentas")
        h = H({"name": "Ferramentas da casa"})
        S.r_cat_update(h, cat["id"], {})
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        h = H(None)
        S.r_cat_delete(h, cat["id"], {})
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        new_item = self.store.create_items([{"room": "sala", "name": "Para apagar"}], "Ana")[0]
        h = H({})
        S.r_item_delete(h, new_item["id"], {})
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        garage = next(r for r in self.store.data["rooms"] if r["name"] == "Garagem")
        h = H({})
        S.r_room_delete(h, garage["id"], {})
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        vend = self.store.sell_item(it["id"], 10, None, "Ana")
        for fn in (S.r_sold_restore,):
            h = H({})
            fn(h, vend["id"], {})
            self.assertEqual(h.out[1]["rev"], self.store.data["rev"])
        self.store.sell_item(it["id"], 10, None, "Ana")
        h = H({})
        S.r_sold_delete(h, it["id"], {})
        self.assertEqual(h.out[1]["rev"], self.store.data["rev"])


class RevConsumables(UnitBase):
    def test_arquivar_e_substituir_respondem_com_o_rev(self):
        self.store.settings["consumiveis"] = True
        area = self.store.create_room({"kind": "consumiveis"})
        sab = self.store.create_items([{"room": area["id"], "name": "Sabonete Aurora"}], "Ana")[0]
        h = H({"name": "Sabonete Beto"})
        S.r_item_substitute(h, sab["id"], {})
        self.assertEqual((h.out[1]["criado"], h.out[1]["rev"]), (True, self.store.data["rev"]))
        h = H({"on": False})
        S.r_item_archive(h, sab["id"], {})
        self.assertEqual((h.out[1]["item"].get("archived"), h.out[1]["rev"]), (None, self.store.data["rev"]))


class BackupBeforeDelete(UnitBase):
    def test_o_relogio_do_disco_atrasado_nao_pula_a_copia(self):
        self.store.last_snapshot = 0
        self.store.create_cat({"name": "Ferramentas"})  # o save faz a cópia automática e grava a mudança
        t = self.store.last_snapshot - 0.01  # o disco marca a gravação com o relógio em passos: parece antes da cópia
        os.utime(S.DATABASE.file, (t, t))
        S.r_erase(H({"confirm": True}), {})
        reasons = S.read_json(os.path.join(S.HISTORY_DIR, S.HISTORY_REASONS)) or {}
        self.assertIn("erase", reasons.values(), "sem a cópia «antes de apagar tudo», a categoria nova se perdia")

    def test_duas_copias_seguidas_sem_mudanca_viram_uma(self):
        self.store.create_cat({"name": "Ferramentas"})
        S.safety_backup("antes-de-importar")
        n = len([f for f in os.listdir(S.HISTORY_DIR) if f.endswith(".json") and f != S.HISTORY_REASONS])
        self.store.replace_all(copy.deepcopy(self.store.data), "import")
        self.assertEqual(len([f for f in os.listdir(S.HISTORY_DIR) if f.endswith(".json") and f != S.HISTORY_REASONS]), n)
