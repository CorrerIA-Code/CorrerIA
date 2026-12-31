"""O Manual e recall (web_search.py e o server.py), com a central do CorrerIA de mentira, sem rede. Só itens inventados (a Geladeira Marca X modelo
AB123); o número de série, o IMEI, o telefone, o cômodo, o valor e quem cadastrou nunca chegam ao pedido. Sem a chave própria (a migração ao
iniciar) e a conferência de recall com o componente da família (a cada N dias, no horário; o aviso só do recall novo, uma vez por item, também com
as Novidades). A IA da busca (o Claude ou o Gemini pelo CorrerIA, com o buscar.ia do central.json); com o CorrerIA antigo, como antes."""
from __future__ import annotations

import json
import os
import threading
import time
import unittest
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import unittest.mock as mock

from _boot import UnitBase, server as S

from ai import web_search as B
from assistant import definitions_inventaria as definitions  # noqa: E402

from _boot import helpers

MANUAL = "https://marcax.example/manuais/ab123.pdf"
NOTICE = "https://recall.example/avisos/geladeira-ab123"
DATA = {"resumo": "A Marca X publica o manual do AB123 em PDF. Há um recall do lote de 2025.",
         "manual": {"url": MANUAL, "titulo": "Manual da geladeira AB123"},
         "recall": {"ha": True, "resumo": "Risco no compressor: a Marca X troca de graça.", "url": NOTICE}}
SOURCES = [{"titulo": "marcax.example", "url": MANUAL}, {"titulo": "recall.example", "url": NOTICE}]
class Fake:
    """Um servidor de mentira (a central do CorrerIA ou o Gemini): guarda os pedidos e responde o que o teste pôs na fila."""

    def __init__(self):
        self.requests, self.responses = [], []
        owner = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                owner.requests.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "corpo": body.decode("utf-8")})
                st, out = owner.responses.pop(0) if owner.responses else (200, {})
                raw = out if isinstance(out, bytes) else json.dumps(out).encode()
                self.send_response(st)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.t = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.t.start()

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.t.join(5)

    def everything(self) -> str:
        """Tudo o que chegou (o caminho, os cabeçalhos e o corpo), para procurar o que não podia chegar."""
        return json.dumps(self.requests, ensure_ascii=False)


class H:
    """O pedido de mentira para as rotas (read_body, send_json, user)."""

    def __init__(self, body=None, user="Carla", headers=None):
        self.body, self.out, self.st, self._user, self.headers = body or {}, None, None, user, headers or {}

    def read_body(self):
        return self.body

    def send_json(self, obj, status=200):
        self.out, self.st = obj, status

    def user(self):
        return self._user


# ---------------------------------------------------------------------------- o web_search.py sozinho
class Module(unittest.TestCase):
    def test_limpo_e_proibido(self):
        self.assertEqual(B.cleaned("  Marca   X "), "Marca X")
        self.assertEqual(B.cleaned("AB123"), "AB123")
        for bad in ("IMEI 111111111111111", "111111111111111", "(00) 90000-0000", "SN ABC123", "serial XK-12", "número de série 12AB", "CPF 1"):
            self.assertEqual(B.cleaned(bad), "", bad)
            self.assertTrue(B.forbidden(bad), bad)
        self.assertFalse(B.forbidden(""))
        self.assertFalse(B.forbidden("Série 8"), "a linha de um produto não é o número de série")
        self.assertEqual(len(B.cleaned("x" * 999)), 200)

    def test_a_chave_do_cache(self):
        self.assertEqual(B.key_of("Marca X", "AB-123"), "marca x|ab123")
        self.assertEqual(B.key_of(" Marça  X", "ab 123"), "marca x|ab123", "sem acento, maiúscula nem pontuação")
        self.assertEqual(B.key_of("Marca X", ""), "", "sem modelo, sem chave")

    def test_a_pergunta_so_com_marca_modelo_e_categoria(self):
        p, instr = B.question("Marca X", "AB123", "Utilidades", "GUARDA")
        self.assertEqual(p, "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        self.assertTrue(instr.startswith("GUARDA\n") and "Senacon" in instr and '"recall"' in instr)
        p, _ = B.question("", "AB123 IMEI 111111111111111", "")
        self.assertEqual(p, "Marca: não informada\nModelo: \nCategoria: não informada", "o que parece IMEI não sai")

    def test_a_resposta_sempre_do_mesmo_jeito(self):
        r = B.response("Aqui está:\n```json\n" + json.dumps(DATA) + "\n```", None, SOURCES + SOURCES + [{"titulo": "x", "url": "javascript:alert(1)"}, "lixo"])
        self.assertEqual(r["manual"], {"url": MANUAL, "titulo": "Manual da geladeira AB123"})
        self.assertEqual((r["recall"]["ha"], r["recall"]["url"]), (True, NOTICE))
        self.assertEqual([f["url"] for f in r["fontes"]], [MANUAL, NOTICE], "sem repetir e só http")
        self.assertEqual(B.links(r), {MANUAL, NOTICE})
        r = B.response("", {"resumo": "Sem recall.", "manual": {"url": "ftp://x"}, "recall": {"ha": False, "resumo": "nada", "url": NOTICE}},
                       [{"title": "", "uri": "https://www.site.example/a"}] * 1 + [{"url": f"https://s{k}.example/"} for k in range(12)])
        self.assertEqual((r["manual"], r["recall"]), (None, {"ha": False, "resumo": "", "url": ""}))
        self.assertEqual((r["fontes"][0]["titulo"], len(r["fontes"])), ("site.example", 8))
        r = B.response("Não achei nada sobre este modelo.")
        self.assertEqual((r["resumo"], r["recall"]["ha"], r["fontes"]), ("Não achei nada sobre este modelo.", None, []))
        self.assertEqual(B.response('{"resumo": "ok", "manual": "x", "recall": 3}')["recall"]["ha"], None)
        self.assertEqual(B.links({"fontes": ["x", {"url": ""}], "manual": None}), set())

    def test_ler_json(self):
        self.assertEqual(B.read_json('lixo {quebrado e depois {"a": 1} fim'), {"a": 1})
        self.assertIsNone(B.read_json("[1, 2] sem objeto"))
        self.assertIsNone(B.read_json(None))

    def test_a_central(self):
        file = os.path.join(S.DATA_DIR, "central-teste.json")
        os.makedirs(S.DATA_DIR, exist_ok=True)
        self.assertIsNone(B.central(file), "sem o arquivo")

        def writes(body):
            with open(file, "w", encoding="utf-8") as f:
                f.write(body if isinstance(body, str) else json.dumps(body))
        for bad in ("{middle", [], {"versao": 1, "url": "http://correria:8097"}, {"url": "http://c", "buscar": "sim"},
                     {"url": "http://c", "buscar": {"rota": "/fora"}}, {"url": "correria:8097", "buscar": {"rota": "/api/central/buscar"}}):
            writes(bad)
            self.assertIsNone(B.central(file), bad)
        writes({"versao": 1, "url": "http://correria:8097/", "ip_url": "http://172.30.33.5:8097", "buscar": {"modelo": "gemini-2.5-flash", "rota": "/api/central/buscar"}})
        self.assertEqual(B.central(file), {"urls": ["http://correria:8097", "http://172.30.33.5:8097"], "rota": "/api/central/buscar", "modelo": "gemini-2.5-flash"})
        self.assertEqual(B.default_ai(B.central(file)), "correria.gemini", "o CorrerIA antigo: o Gemini")
        # O buscar.ia (só os dois ids, sem repetir); vazia ou de outro jeito, como o CorrerIA antigo
        for ais, awaited in ((["correria.claude", "ai_task.x", "correria.claude", "correria.gemini"], ["correria.claude", "correria.gemini"]),
                              (["correria.claude"], ["correria.claude"]), (["correria.chatgpt"], ["correria.chatgpt"]), ("correria.claude", None), (["outra"], None), ([], None)):
            writes({"url": "http://correria:8097", "buscar": {"rota": "/api/central/buscar", "ia": ais}})
            self.assertEqual(B.central(file).get("ia"), awaited, ais)
        self.assertEqual([B.default_ai(x) for x in (None, {"ia": ["correria.claude"]}, {"ia": ["correria.claude", "correria.gemini"]}, {"ia": ["correria.chatgpt"]})],
                         ["correria.gemini", "correria.claude", "correria.gemini", "correria.chatgpt"], "sem o ia no pedido: o Gemini quando ele busca")

    def test_o_cache_e_o_mes(self):
        now, est = datetime(2026, 11, 4, 10), {}
        B.stash(est, "marca x|ab123", {"recall": {"ha": True}}, "correria", now - timedelta(days=29))
        self.assertTrue(B.do_cache(est, "marca x|ab123", now))
        self.assertIsNone(B.do_cache(est, "marca x|ab123", now + timedelta(days=2)), "passou de 30 dias")
        self.assertIsNone(B.do_cache({"cache": {"k": {"em": "ontem", "r": {}}}}, "k", now))
        self.assertIsNone(B.do_cache({"cache": {"k": "lixo"}}, "k", now))
        self.assertIsNone(B.do_cache(None, "k", now))
        with mock.patch.object(B, "CACHE_MAX", 2):
            for k in range(4):
                B.stash(est, f"m|{k}", {}, "correria", now + timedelta(minutes=k))
        self.assertEqual(sorted(est["cache"]), ["m|2", "m|3"], "os mais antigos saem")
        items = [{"name": "A", "brand": "Marca X", "model": "AB1"}, {"name": "A2", "brand": "marca x", "model": "ab-1"},
                 {"name": "B", "brand": "Marca Y", "model": "CD2"}, {"name": "C", "brand": "Marca Z", "model": "EF3"}, {"name": "Sem modelo"}]
        est = {}
        B.stash(est, "marca y|cd2", {"recall": {"ha": True}}, "correria", now - timedelta(days=40))
        B.stash(est, "marca z|ef3", {"recall": {"ha": False}}, "correria", now - timedelta(days=3))
        self.assertEqual([i["name"] for i in B.to_check(items, est, now, 5)], ["A", "B"], "um por marca e modelo; o que nunca foi conferido primeiro; o recente não")
        self.assertEqual([i["name"] for i in B.to_check(items, est, now, 1)], ["A"])
        self.assertEqual(B.to_check(items, est, now, -3), [])
        self.assertEqual(B.recalls(items, est), {"n": 1, "nomes": ["B"]})
        self.assertEqual(B.recalls(items, {"cache": {"marca y|cd2": {"r": {"recall": None}}}}), {"n": 0, "nomes": []})
        # A conferência de recall usa o A cada (aqui, 6 dias): o de 3 dias fica, o de 40 volta
        B.stash(est, "marca x|ab1", {"recall": {"ha": False}}, "correria", now - timedelta(days=8))
        self.assertEqual([i["name"] for i in B.to_check(items, est, now, 5, 6)], ["B", "A"], "8 dias passam de 6; o mais antigo primeiro")
        self.assertEqual([i["name"] for i in B.to_check(items, est, now, 5)], ["B"], "8 dias não passam de 30")

    def test_o_recall_novo(self):
        """O mesmo recall (pelo aviso; sem ele, pelo resumo) nunca é novo duas vezes."""
        rec = {"ha": True, "resumo": "Risco no compressor.", "url": NOTICE}
        self.assertEqual((B.subscription(rec), B.subscription({"ha": True, "resumo": "Risco, no Compressor!"}), B.subscription({"ha": False}), B.subscription("x")),
                         (NOTICE, "risco no compressor", "", ""))
        self.assertEqual(B.subscription({"ha": True}), "recall")
        est = {}
        self.assertEqual(B.recall_new(est, "k", None, {"recall": rec}), NOTICE, "nunca visto: novo")
        self.assertEqual(B.recall_new(est, "k", None, {"recall": rec}), "", "visto numa conferência: não é novo")
        est2 = {}
        self.assertEqual(B.recall_new(est2, "k", {"r": {"recall": rec}}, {"recall": rec}), "", "já estava na resposta de antes (a ficha): não é novo")
        self.assertEqual(est2["recalls_vistos"], {"k": [NOTICE]})
        self.assertEqual(B.recall_new(est, "k", None, {"recall": {"ha": False}}), "", "sem recall")
        other = {"ha": True, "resumo": "Outro defeito.", "url": "https://recall.example/outro"}
        self.assertEqual(B.recall_new(est, "k", {"r": {"recall": rec}}, {"recall": other}), other["url"], "outro recall do mesmo modelo: novo")
        for k in range(12):
            B.recall_new(est, "k", None, {"recall": {"ha": True, "url": f"https://recall.example/{k}"}})
        self.assertEqual(len(est["recalls_vistos"]["k"]), 10, "só os 10 últimos")
        self.assertFalse(hasattr(B, "via_gemini"), "1.186.0: sem o pedido direto ao Google")


# ---------------------------------------------------------------------------- no servidor
class Base(UnitBase):
    def setUp(self):
        super().setUp()
        self.fake = Fake()
        self.addCleanup(self.fake.stop)
        self.central = os.path.join(S.DATA_DIR, "central.json")
        self.write_central()
        p = mock.patch.object(S, "HUB_FILE", self.central)
        p.start()
        self.addCleanup(p.stop)
        self.store.settings["correria"] = True
        self.it = self.store.create_items([{"room": "cozinha", "name": "Geladeira Marca X modelo AB123", "cat": "utilidades", "brand": "Marca X",
                                            "model": "AB123", "value": 3217, "flag": "Presente do Beto",
                                            "details": "Número de série SN998877665544, IMEI 111111111111111, assistência 00 90000-0000"}], "Carla")[0]

    def write_central(self, urls=None, fetch=True, ia=None):
        """ia: o buscar.ia do CorrerIA 1.138.0; sem ela, o CorrerIA antigo."""
        os.makedirs(S.DATA_DIR, exist_ok=True)
        u = urls or [self.fake.url]
        with open(self.central, "w", encoding="utf-8") as f:
            json.dump({"versao": 1, "url": u[0], "ip_url": u[1] if len(u) > 1 else None,
                       **({"buscar": {"modelo": "gemini-2.5-flash", "rota": "/api/central/buscar", **({"ia": ia} if ia else {})}} if fetch else {})}, f)

    def central_response(self, st=200, out=None):
        self.fake.responses.append((st, out if out is not None else {"texto": json.dumps(DATA), "dados": DATA, "fontes": SOURCES, "modelo": "gemini-2.5-flash"}))


class TheChoice(Base):
    def test_pelo_correria_quando_ele_oferece(self):
        info = S.fetch_info()
        self.assertEqual((info["escolha"], info["modo"], info["central"], info["motivo"]), ("correria", "correria", True, ""))
        self.assertNotIn("chave", info, "1.186.0: sem a chave própria")
        self.store.settings["correria"] = False
        self.assertEqual((S.search_choice(), S.search_mode(), S.fetch_info()["motivo"]), ("desligado", "desligado", S.NO_CORRERIA),
                         "sem o CorrerIA ligado aqui, não oferece; a frase diz para ligar")
        self.store.settings["correria"] = True
        self.write_central(fetch=False)
        self.assertEqual(S.search_mode(), "desligado")
        self.assertIn("Chaves para os módulos", S.SEARCH_WITHOUT_HUB, "o caminho da tela no CorrerIA")
        self.store.settings["busca"] = "correria"
        self.assertEqual((S.fetch_info()["modo"], S.fetch_info()["motivo"]), ("desligado", S.SEARCH_WITHOUT_HUB), "escolhido e sem a central: diz por quê")
        self.assertApiError(409, S.apply_settings, {"busca": "correria"}, msg_part="Dividir com os outros módulos")
        self.store.settings["correria"] = False
        self.assertApiError(409, S.apply_settings, {"busca": "correria"}, msg_part="Usar com o CorrerIA")
        self.store.settings["correria"] = True
        self.write_central()
        self.store.settings["ai"] = False
        self.assertEqual(S.search_mode(), "desligado", "sem a IA, nada da IA")

    def test_as_opcoes(self):
        for bad in ({"busca": "outra"}, {"busca": "propria"}, {"recall_every": 366}, {"recall_every": 2.5}, {"recall_every": True}, {"recall_hora": "9h"},
                     {"recall_aviso": "sim"}, {"recall_para": ["todos"]}, {"recall_para": "person.ana"}, {"recall_max": 0}, {"recall_max": 1001}, {"recall_max": True}):
            self.assertApiError(400, S.apply_settings, bad)
        # O Outro: qualquer número da faixa, e o erro diz a faixa
        self.assertApiError(400, S.apply_settings, {"recall_every": 400}, msg_part="Escolha de 1 a 365 dias.")
        self.assertApiError(400, S.apply_settings, {"recall_max": 4000}, msg_part="Escolha de 1 a 1000 itens por mês.")
        S.apply_settings({"recall_every": 3, "recall_max": 7})
        self.assertEqual((S.recall_every(), S.recall_max(), S.fetch_info()["recall_max"]), (3, 7, 7))
        S.apply_settings({"busca": "desligado", "recall_every": 15, "recall_hora": "08:30", "recall_aviso": True,
                           "recall_para": ["person.ana", "person.ana", "person.beto"], "recall_max": 20})
        self.assertEqual((S.search_mode(), S.recall_every(), S.recall_hour(), S.recall_notice_text(), S.recall_for(), S.recall_max(), S.recall_enabled()),
                         ("desligado", 15, "08:30", True, ["person.ana", "person.beto"], 20, False), "desligada, a conferência não roda")
        S.apply_settings({"busca": "correria"})
        self.assertTrue(S.recall_enabled())
        info = S.fetch_info()
        self.assertEqual((info["recall_every"], info["recall_hora"], info["recall_aviso"], info["recall_para"]), (15, "08:30", True, ["person.ana", "person.beto"]))
        self.store.settings.update(recall_max="9", recall_every="7", recall_hora="25:00", recall_para="x")
        self.assertEqual((S.recall_max(), S.recall_every(), S.recall_hour(), S.recall_for()), (10, 0, "10:00", []), "o que não vale: o padrão")
        self.assertNotIn("news_every", self.store.settings, "os ajustes dela, à parte dos das Novidades")

    def test_a_migracao(self):
        """Ao iniciar: a Chave própria vira Pelo CorrerIA (com a central) ou Desligado; o gemini.key some; o recall do mês ligado vira a conferência
        a cada 30 dias, às 10:00."""
        def key():
            with open(S.STALE_GEMINI_KEY, "w", encoding="utf-8") as f:
                f.write("AIzaFalsaDeTeste_0123456789abcdefghijklm")
        key()
        self.store.settings.update(busca="propria", recall_mensal=True)
        S.search_migrate()
        self.assertEqual((self.store.settings["busca"], self.store.settings["recall_every"], self.store.settings["recall_hora"]), ("correria", 30, "10:00"))
        self.assertNotIn("recall_mensal", self.store.settings)
        self.assertFalse(os.path.exists(S.STALE_GEMINI_KEY), "a chave própria foi apagada")
        self.assertEqual(S.DATABASE.read("opcoes")["busca"], "correria", "gravado")
        key()
        self.store.settings.update(busca="propria", recall_mensal=False, correria=False)
        S.search_migrate()
        self.assertEqual((self.store.settings["busca"], S.recall_every()), ("desligado", 30), "sem a central: desligado; o A cada de antes fica")
        self.assertNotIn("recall_mensal", self.store.settings)
        self.assertFalse(os.path.exists(S.STALE_GEMINI_KEY))
        self.store.settings.pop("recall_every")
        self.store.settings["recall_mensal"] = False
        S.search_migrate()
        self.assertEqual((S.recall_every(), "recall_mensal" in self.store.settings), (0, False), "desligado: continua desligada")
        S.search_migrate()  # nada a mudar, sem a chave: nada quebra

    def test_as_rotas_da_chave_sairam(self):
        route_list = [(m, p.pattern) for m, p, _ in S.ROUTES]
        self.assertFalse([r for r in route_list if "busca/chave" in r[1]], "sem salvar nem apagar a chave")
        self.assertIn(("POST", "/api/recall/notify-test"), route_list)
        self.assertFalse(hasattr(S, "r_busca_chave") or hasattr(S, "gemini_chave"))


class ViaCentral(Base):
    def test_o_pedido_a_resposta_e_o_cache(self):
        self.central_response()
        out = S.search_manual(self.it)
        self.assertEqual((out["cache"], out["fonte"], out["r"]["manual"]["url"], out["r"]["recall"]["ha"]), (False, "correria", MANUAL, True))
        ped = self.fake.requests[0]
        self.assertEqual(ped["path"], "/api/central/buscar")
        self.assertEqual((ped["headers"]["authorization"], ped["headers"]["x-app"]), ("Bearer " + S.CORRERIA.key(), "inventario"))
        body = json.loads(ped["corpo"])
        self.assertEqual((sorted(body), body["formato"]), (["formato", "instrucoes", "pergunta"], "json"))
        self.assertEqual(body["pergunta"], "Marca: Marca X\nModelo: AB123\nCategoria: Utilidades")
        again = S.search_manual(self.it)
        self.assertEqual((again["cache"], len(self.fake.requests)), (True, 1), "30 dias guardado: sem pedir de novo")
        self.central_response(out={"texto": "Sem JSON, só texto.", "fontes": "lixo"})
        new_item = S.search_manual(self.it, once_more=True)
        self.assertEqual((new_item["r"]["resumo"], new_item["r"]["manual"], len(self.fake.requests)), ("Sem JSON, só texto.", None, 2))
        usage = S.usage_summary()["today"]
        self.assertEqual((usage["kinds"].get("manual"), usage["entities"].get("Gemini pelo CorrerIA")), (2, 2), "no Uso da IA, com o nome das caixas da IA")
        self.assertEqual((out["ia"], new_item["ia"]), ("correria.gemini", "correria.gemini"), "quem buscou fica guardado (a ficha diz)")

    def test_nunca_sai_serie_imei_telefone_comodo_valor_nem_dono(self):
        """O pedido leva só a marca, o modelo e a categoria: os campos de série e IMEI (até os que um app antigo deixou no item),
        os detalhes, a observação, o cômodo, o valor e quem cadastrou nunca chegam."""
        it = self.store.item(self.it["id"])
        it.update({"serial": "SN998877665544", "imei": "111111111111111", "numero_serie": "XK-77", "phone": "00900000000"})
        self.central_response()
        S.search_manual(it)
        self.assertEqual([p["path"] for p in self.fake.requests], ["/api/central/buscar"])
        everything = self.fake.everything()
        for secret in ("998877665544", "111111111111111", "XK-77", "00900000000", "90000-0000", "Número de série", "serial", "imei", "IMEI",
                        "Geladeira Marca X modelo AB123", "Cozinha", "cozinha", "3217", "3.217", "Carla", "Beto", "Presente", self.it["id"]):
            self.assertNotIn(secret, everything, secret)
        self.assertIn("Marca X", everything)

    def test_o_ip_url_quando_o_nome_nao_responde(self):
        self.write_central(["http://127.0.0.1:9", self.fake.url])
        self.central_response()
        self.assertEqual(S.search_manual(self.it)["r"]["manual"]["url"], MANUAL)
        self.write_central(["http://127.0.0.1:9"])
        self.assertApiError(502, S.search_manual, self.it, True, msg_part="não respondeu")

    def test_os_erros_da_central(self):
        for st, body, status, part in ((401, {}, 502, "não reconheceu"), (403, {}, 409, "Dividir com os outros módulos"),
                                         (429, {"espera": 30}, 429, "30 segundos"), (429, {"espera": "x"}, 429, "60 segundos"),
                                         (503, b"nao json", 503, "sem a chave do Gemini, ou o Google não respondeu"), (500, {"erro": "Quebrou lá."}, 502, "Quebrou lá."),
                                         (200, [1], 502, "estranha"), (200, b"{meio", 504, "a tempo")):
            self.central_response(st, body)
            self.assertApiError(status, S.search_manual, self.it, True, msg_part=part)
        self.assertEqual(S.usage_summary()["today"]["quota"], 2, "o 429 conta como cota")
        # Pelo Claude, o texto diz o Claude
        self.write_central(ia=["correria.claude", "correria.gemini"])
        self.store.settings["ai_search"] = "correria.claude"
        self.central_response(503, {"erro": "Sem a chave."})
        self.assertApiError(503, S.search_manual, self.it, True, msg_part="sem a chave do Claude, ou o Claude não respondeu")

    def test_sem_marca_modelo_e_desligado(self):
        it = dict(self.it, brand="")
        self.assertApiError(400, S.search_manual, it, msg_part="marca e o modelo")
        self.store.settings["busca"] = "desligado"
        self.assertApiError(409, S.search_manual, self.it, msg_part="desligada")


class TheSearchAI(Base):
    """Com o buscar.ia do central.json, a IA da busca é o Claude ou o Gemini pelo CorrerIA e o pedido leva o "ia" só com a escolha; a escolhida que
    sai da lista fica escolhida e a busca responde 409; com o CorrerIA antigo, como antes (só o Gemini, sem o "ia"). A escolha é a IA Para
    pesquisar na internet (ai_search; vazia, a de conversar); uma do Home Assistant não busca pelo CorrerIA, e vale o padrão da central."""

    def test_a_de_pesquisar_ou_a_de_conversar(self):
        self.write_central(ia=["correria.claude", "correria.gemini"])
        self.store.settings.update(ai_search="", ai_chat="correria.claude")
        self.assertEqual(S.ai_search(), "correria.claude", "vazia: a de conversar")
        self.store.settings.update(ai_search="correria.gemini")
        self.assertEqual(S.ai_search(), "correria.gemini", "a de pesquisar manda")
        self.store.settings.update(ai_search="ai_task.google_ai_task", ai_chat="correria.claude")
        self.assertEqual((S.ai_search(), S.fetch_info()["ia"]), ("", "correria.gemini"), "uma do Home Assistant: o padrão da central")
        self.store.settings["busca_ia"] = "correria.claude"
        self.assertEqual(S.ai_search(), "", "o busca_ia de antes não vale mais")

    def body(self):
        return json.loads(self.fake.requests[-1]["corpo"])

    def test_o_correria_antigo_como_antes(self):
        self.store.settings["ai_search"] = "correria.claude"
        info = S.fetch_info()
        self.assertEqual((info["ias"], info["ia"], info["ia_saiu"]), ([], "", ""), "sem a lista: sem a escolha")
        self.central_response()
        out = S.search_manual(self.it)
        self.assertEqual(("ia" in self.body(), out["ia"]), (False, "correria.gemini"), "sem o ia, mesmo com uma guardada: o Gemini")

    def test_a_escolhida_vai_no_pedido(self):
        self.write_central(ia=["correria.claude", "correria.gemini"])
        info = S.fetch_info()
        self.assertEqual((info["ias"], info["ia"], info["ia_saiu"]),
                         ([{"id": "correria.claude", "nome": "Claude pelo CorrerIA"}, {"id": "correria.gemini", "nome": "Gemini pelo CorrerIA"}], "correria.gemini", ""),
                         "sem escolha: o padrão da central, com o nome das caixas da IA")
        self.central_response()
        S.search_manual(self.it)
        self.assertNotIn("ia", self.body(), "sem escolha, sem o ia")
        S.apply_settings({"ai_search": "correria.claude"})
        self.assertEqual(S.fetch_info()["ia"], "correria.claude")
        self.central_response(out={"texto": json.dumps(DATA), "dados": DATA, "fontes": SOURCES, "modelo": "claude-de-teste"})
        out = S.search_manual(self.it, once_more=True)
        self.assertEqual((self.body()["ia"], out["ia"], out["r"]["manual"]["url"]), ("correria.claude", "correria.claude", MANUAL))
        self.assertEqual(S.usage_summary()["today"]["entities"], {"Gemini pelo CorrerIA": 1, "Claude pelo CorrerIA": 1}, "no Uso da IA")
        # só o Claude na lista e nada escolhido: o padrão é ele, sem o ia
        S.apply_settings({"ai_search": ""})
        self.write_central(ia=["correria.claude"])
        self.assertEqual(S.fetch_info()["ia"], "correria.claude")
        self.central_response()
        self.assertEqual(S.search_manual(self.it, once_more=True)["ia"], "correria.claude")
        self.assertNotIn("ia", self.body())

    def test_a_escolhida_que_saiu(self):
        self.write_central(ia=["correria.claude"])
        S.apply_settings({"ai_search": "correria.gemini"})
        has_left = "O Gemini pelo CorrerIA não está mais disponível. Ligue em Mais › Configurações › Integrações › CorrerIA e confira as Chaves para os módulos no CorrerIA."
        info = S.fetch_info()
        self.assertEqual((info["ia"], info["ia_saiu"], [x["id"] for x in info["ias"]]), ("correria.gemini", has_left, ["correria.claude"]),
                         "fica escolhida e o cartão diz por quê")
        e = self.assertApiError(409, S.search_manual, self.it, True)
        self.assertEqual((e.msg, self.fake.requests), (has_left, []), "nada vai, nem outra IA no lugar")
        self.write_central(ia=["correria.claude", "correria.gemini"])
        self.assertEqual(S.fetch_info()["ia_saiu"], "", "voltou para a lista: vale de novo")


def wait(jid, limit=10.0):
    t0 = time.time()
    while time.time() - t0 < limit:
        j = S.WEB_JOBS.get(jid)
        if not j or j.get("stage") != "busy":
            return j
        time.sleep(0.02)
    return S.WEB_JOBS.get(jid)


class RecallsAndManuals(Base):
    """Pesquisas da IA › Recalls e Manuais. Os itens com marca e modelo (um por marca e modelo), a resposta guardada de cada um, o lote dos que
    faltam e dos escolhidos, Apagar (um) e Limpar (todos); o link guardado na ficha e os recalls já vistos ficam."""

    def setUp(self):
        super().setUp()
        living_room = next(r["id"] for r in self.store.data["rooms"] if not r.get("kind") and r["id"] != self.it["room"])
        self.is_equal = self.store.create_items([{"room": living_room, "name": "Geladeira da sala", "cat": "utilidades", "brand": "marca x", "model": "AB-123"}], "Ana")[0]
        self.tv = self.store.create_items([{"room": living_room, "name": "TV Marca Y", "cat": "eletronicos", "brand": "Marca Y", "model": "CD456"}], "Ana")[0]
        self.without = self.store.create_items([{"room": living_room, "name": "Ventilador sem marca", "cat": "utilidades"}], "Ana")[0]
        self.store.settings["consumiveis"] = True
        cons = self.store.create_room({"kind": "consumiveis"})["id"]
        self.cons = self.store.create_items([{"room": cons, "name": "Filtro Marca X", "dur": 90, "brand": "Marca X", "model": "F1"}], "Ana")[0]
        # os itens de exemplo com marca e modelo ficam de fora: o teste olha só os daqui
        for it in self.store.data["items"]:
            if it["id"] not in (self.it["id"], self.is_equal["id"], self.tv["id"], self.without["id"], self.cons["id"]):
                it.pop("brand", None), it.pop("model", None)

    def test_a_lista(self):
        ov = S.manual_overview()
        self.assertEqual(set(ov["itens"]), {self.it["id"], self.is_equal["id"], self.tv["id"]}, "sem o sem marca nem o consumível")
        self.assertEqual(ov["grupos"][self.it["id"]], ov["grupos"][self.is_equal["id"]], "a mesma marca e modelo: um grupo")
        self.assertEqual((ov["itens"][self.it["id"]], ov["job"]), (None, None), "ainda não buscado")
        self.central_response()
        S.search_manual(self.it)
        ov = S.manual_overview()
        r = ov["itens"][self.is_equal["id"]]
        self.assertEqual((r["manual"]["url"], r["recall"]["ha"], r["ia"]), (MANUAL, True, "correria.gemini"), "a resposta vale para o igual")
        self.assertIsNone(ov["itens"][self.tv["id"]])
        self.assertIsNone(S.manual_overview(now=datetime.now() + timedelta(days=31))["itens"][self.it["id"]], "passou de 30 dias: falta")
        self.store.settings["busca"] = "desligado"
        self.assertApiError(409, S.manual_overview, msg_part="A busca com fonte está desligada")
        self.assertApiError(409, S.manual_batch_start, {})

    def test_o_lote_dos_que_faltam_e_dos_escolhidos(self):
        self.central_response()
        S.search_manual(self.it)
        self.central_response()
        jid = S.manual_batch_start({})["id"]
        self.assertEqual(S.manual_batch_start({})["id"], jid, "um lote andando: o mesmo")
        st = wait(jid)
        self.assertEqual((st["stage"], st["summary"]), ("done", {"buscados": 1, "erros": 0, "total": 1}), "só a TV faltava (a geladeira igual já tinha)")
        self.assertEqual(len(self.fake.requests), 2)
        self.assertIn("Marca Y", json.loads(self.fake.requests[-1]["corpo"])["pergunta"])
        self.assertApiError(400, S.manual_batch_start, {}, msg_part="Todos os itens com marca e modelo já foram buscados.")
        # os escolhidos: de novo, mesmo com a resposta guardada; o erro de um não para os outros
        self.fake.responses.append((500, {"erro": "Quebrou lá."}))
        self.central_response()
        st = wait(S.manual_batch_start({"itens": [self.is_equal["id"], self.tv["id"]]})["id"])
        self.assertEqual((st["stage"], st["summary"]["buscados"], st["summary"]["erros"]), ("done", 1, 1))
        for bad, part in (({"itens": "x"}, "numa lista"), ({"itens": [1]}, "numa lista"), ({"itens": [self.without["id"], self.cons["id"]]}, "pelo menos um")):
            self.assertApiError(400, S.manual_batch_start, bad, msg_part=part)

    def test_o_limite_para_o_lote(self):
        self.fake.responses.append((429, {"erro": "Acabou o limite do InventarIA no CorrerIA."}))
        st = wait(S.manual_batch_start({"itens": [self.it["id"], self.tv["id"]]})["id"])
        self.assertEqual((st["stage"], st["msg"]), ("error", "O CorrerIA pediu um tempo: tente de novo em 60 segundos."))
        self.assertEqual(len(self.fake.requests), 1, "o limite para no primeiro")
        self.central_response()
        self.fake.responses.append((503, {"erro": "Sem a chave."}))
        st = wait(S.manual_batch_start({"itens": [self.it["id"], self.tv["id"]]})["id"])
        self.assertTrue(st["msg"].startswith("1 buscado antes de parar. "), st["msg"])
        with mock.patch.object(S, "search_manual", side_effect=RuntimeError("boom")):
            st = wait(S.manual_batch_start({"itens": [self.tv["id"]]})["id"])
        self.assertEqual(st["msg"], "Não consegui buscar agora. Tente de novo em instantes.")
        # sem nenhum item com marca e modelo
        for it in (self.it, self.is_equal, self.tv):
            S.STORE.item(it["id"]).pop("model")
        self.assertApiError(400, S.manual_batch_start, {}, msg_part="Nenhum item com marca e modelo")

    def test_parar_apagar_e_limpar(self):
        # parar: o item que sumiu no meio e o lote cancelado
        with mock.patch.object(S, "search_manual", side_effect=lambda it, once_more: time.sleep(0.3)):
            jid = S.manual_batch_start({"itens": [self.it["id"], self.tv["id"]]})["id"]
            time.sleep(0.1)
            S.WEB_JOBS[jid]["cancelled"] = True
            st = wait(jid)
        self.assertEqual(st["summary"]["buscados"], 1, "parou depois do primeiro")

        def removes_the_tv(it, once_more):
            S.STORE.data["items"] = [i for i in S.STORE.data["items"] if i["id"] != self.tv["id"]]
        with mock.patch.object(S, "search_manual", side_effect=removes_the_tv) as bm:
            st = wait(S.manual_batch_start({"itens": [self.it["id"], self.tv["id"]]})["id"])
        self.assertEqual((bm.call_count, st["summary"]["buscados"]), (1, 1), "o item apagado no meio fica de fora")
        self.central_response()
        S.search_manual(self.it)
        S.STORE.item(self.it["id"])["manual"] = {"url": MANUAL, "titulo": "Manual", "em": "2026-12-01T10:00:00"}
        with S.SEARCH_LOCK:
            est = S.search_state()
        seen_items = est.get("recalls_vistos")
        S.manual_delete(self.is_equal["id"])
        self.assertIsNone(S.manual_overview()["itens"][self.it["id"]], "apagar um vale para a mesma marca e modelo")
        self.assertEqual(S.STORE.item(self.it["id"])["manual"]["url"], MANUAL, "o link guardado na ficha fica")
        self.assertEqual(S.manual_delete(self.it["id"]), {}, "já apagado: nada muda")
        self.assertApiError(400, S.manual_delete, self.cons["id"])
        self.central_response()
        S.search_manual(self.it)
        S.WEB_JOBS["b" * 16] = {"kind": "manual-lote", "stage": "busy", "msg": "…", "at": time.time()}
        self.assertEqual(S.manual_clear(), {})
        with S.SEARCH_LOCK:
            est = S.search_state()
        self.assertEqual((est.get("cache"), est.get("recalls_vistos"), "b" * 16 in S.WEB_JOBS), ({}, seen_items, False), "os recalls vistos ficam: nenhum aviso volta")
        self.assertEqual(S.manual_clear(), {}, "vazio: nada muda")

    def test_as_rotas(self):
        out = []

        class H:
            def __init__(self, body=None):
                self.b = body or {}

            def read_body(self):
                return self.b

            def send_json(self, data, status=200):
                out.append((status, data))
        S.r_manual_all(H(), {})
        self.assertIn(self.tv["id"], out[-1][1]["itens"])
        self.central_response()
        S.r_manual_batch(H({"itens": [self.tv["id"]]}), {})
        self.assertEqual(out[-1][0], 202)
        jid = out[-1][1]["id"]
        wait(jid)
        S.r_manual_status(H(), jid, {})
        self.assertEqual((out[-1][1]["stage"], out[-1][1]["summary"]["buscados"]), ("done", 1))
        S.r_manual_del(H(), {"item": [self.tv["id"]]})
        self.assertIsNone(S.manual_overview()["itens"][self.tv["id"]])
        S.r_manual_del(H(), {"todos": ["1"]})
        self.assertEqual(out[-1], (200, {}))
        self.assertEqual([p for m, p, _f in [(m, rx.pattern, f) for m, rx, f in S.ROUTES] if "manual" in p][:5],
                         [r"/api/manual/todos", r"/api/manual/lote", r"/api/manual/([a-f0-9]{16})", r"/api/manual/([a-f0-9]{16})", r"/api/manual"])


class NoItem(Base):
    def test_a_marca_e_o_modelo(self):
        it = self.store.item(self.it["id"])
        self.assertEqual((it["brand"], it["model"]), ("Marca X", "AB123"))
        self.assertApiError(400, self.store.create_items, [{"room": "sala", "name": "TV", "brand": "Marca Y", "model": "IMEI 111111111111111"}], "Carla",
                            msg_part="O modelo não pode ter número de série")
        self.assertApiError(400, self.store.update_item, it["id"], {"brand": "SN ABC12"}, "Carla", msg_part="A marca não pode")
        self.store.update_item(it["id"], {"model": ""}, "Carla")
        self.assertNotIn("model", self.store.item(it["id"]))
        area = (self.store.settings.update(consumiveis=True) or self.store.create_room({"kind": "consumiveis"}))
        cons = self.store.create_items([{"room": area["id"], "name": "Sabão Sol", "brand": "Marca X", "model": "S1"}], "Carla")
        self.assertNotIn("brand", cons[0], "um consumível não tem marca nem modelo")
        self.store.data["items"][-1].update(brand="Marca X", model="S1", manual={"url": MANUAL})
        self.store.update_item(cons[0]["id"], {"name": "Sabão Sol 2"}, "Carla")
        self.assertFalse({"brand", "model", "manual"} & set(self.store.item(cons[0]["id"])))

    def test_guardar_o_link_so_com_o_toque(self):
        self.central_response()
        S.search_manual(self.it)
        self.assertNotIn("manual", self.store.item(self.it["id"]), "nada é guardado sozinho")
        self.assertApiError(400, S.r_manual_store, H({"item": self.it["id"], "url": "https://outro.example/manual.pdf"}), {}, msg_part="não veio da busca")
        h = H({"item": self.it["id"], "url": MANUAL, "titulo": "Manual da geladeira AB123"})
        rev = self.store.data["rev"]
        S.r_manual_store(h, {})
        m = self.store.item(self.it["id"])["manual"]
        self.assertEqual((m["url"], m["titulo"], h.out["rev"], h.out["item"]["updatedBy"]), (MANUAL, "Manual da geladeira AB123", rev + 1, "Carla"))
        S.r_manual_store(H({"item": self.it["id"], "url": NOTICE}), {})  # uma das fontes também vale
        self.assertEqual(self.store.item(self.it["id"])["manual"]["titulo"], "recall.example")
        S.r_manual_store(H({"item": self.it["id"], "url": ""}, user=None), {})
        self.assertNotIn("manual", self.store.item(self.it["id"]), "url vazia tira")
        S.r_manual_store(H({"item": self.it["id"], "url": MANUAL}), {})
        self.store.update_item(self.it["id"], {"brand": "Marca X", "model": "AB123"}, "Carla")
        self.assertIn("manual", self.store.item(self.it["id"]), "a mesma marca e o mesmo modelo: fica")
        self.store.update_item(self.it["id"], {"model": "AB124"}, "Carla")
        self.assertNotIn("manual", self.store.item(self.it["id"]), "outro modelo: o manual de antes sai")
        self.assertApiError(400, S.r_manual_store, H({"item": self.it["id"], "url": MANUAL}), {}, msg_part="não veio da busca")

    def test_o_desfazer_traz_o_manual(self):
        restored = self.store.create_items([{**self.it, "id": None, "seq": None, "manual": {"url": MANUAL, "titulo": "M", "em": "x"}}], "Carla", restore=True)[0]
        self.assertEqual(restored["manual"], {"url": MANUAL, "titulo": "M", "em": "x"})
        self.assertIsNone(S.clean_manual({"url": "javascript:x"}))
        self.assertIsNone(S.clean_manual("x"))
        self.assertEqual(S.clean_manual({"url": MANUAL})["titulo"], "marcax.example")

    def test_as_rotas(self):
        h = H()
        S.r_manual_get(h, {"item": [self.it["id"]]})
        self.assertEqual(h.out, {"r": None}, "antes de buscar, nada (e sem pedir)")
        self.central_response()
        h = H({"item": self.it["id"]})
        S.r_manual_post(h, {})
        self.assertEqual(h.out["r"]["manual"]["url"], MANUAL)
        h = H()
        S.r_manual_get(h, {"item": [self.it["id"]]})
        self.assertEqual((h.out["cache"], h.out["r"]["recall"]["ha"]), (True, True))
        self.assertEqual(len(self.fake.requests), 1)
        self.assertApiError(404, S.r_manual_get, H(), {"item": ["nao-existe"]})
        cons = self.store.create_items([{"room": (self.store.settings.update(consumiveis=True) or self.store.create_room({"kind": "consumiveis"}))["id"], "name": "Sabão Sol"}], "Carla")[0]
        self.assertApiError(400, S.r_manual_post, H({"item": cons["id"]}), {}, msg_part="itens da casa e dos bens")
        self.assertEqual(S.search_category({"room": "nao-existe", "cat": "x"}), "")


class RecallCheck(Base):
    """A cada N dias, no horário, até N buscas por mês; o aviso no celular só do recall novo, uma vez por item (também com as Novidades)."""

    def setUp(self):
        super().setUp()
        self.tv, self.gel2 = self.store.create_items([
            {"room": "sala", "name": "TV Marca Y", "cat": "eletronicos", "brand": "Marca Y", "model": "TV55"},
            {"room": "quarto", "name": "Outra geladeira igual", "cat": "utilidades", "brand": "marca x", "model": "ab-123"}], "Carla")
        self.notices = []
        p = mock.patch.object(S, "send_recall_notice", side_effect=lambda name, summary, iid="", **k: self.notices.append((name, summary, iid)) or 1)
        p.start()
        self.addCleanup(p.stop)

    def turns_on(self, **kw):
        S.apply_settings({"recall_every": 7, "recall_max": 5, **kw})

    def no_recall(self):
        self.central_response(out={"texto": "", "dados": {"resumo": "Nada.", "recall": {"ha": False}}, "fontes": []})

    def test_desligada_de_inicio(self):
        self.assertEqual((S.recall_every(), S.recall_check(), S.recall_tick(datetime(2026, 11, 4, 12))), (0, 0, 0))
        self.assertIsNone(S.charts_ctx()["recalls"])
        self.assertNotIn("recalls", [x["id"] for x in S.indicators()["itens"]])

    def test_ate_n_por_mes_e_o_indicadores(self):
        self.turns_on()
        self.central_response()
        self.no_recall()
        now = datetime(2026, 11, 4, 9)
        self.assertEqual(S.recall_check(now), 2, "um por marca e modelo")
        self.assertEqual(S.recall_check(now), 0, "conferidos há menos do A cada")
        self.assertEqual(S.search_state()["meses"], {"2026-11": 2})
        ids = {x["id"]: x for x in S.indicators()["itens"]}
        self.assertEqual((ids["recalls"]["valor"], ids["recalls"]["sinal"]), (2, "ruim"), "as duas geladeiras da Marca X AB123")
        self.assertIn("Geladeira Marca X modelo AB123", ids["recalls"]["detalhe"])
        from ai import tools_inventaria as F
        self.assertTrue(definitions.active()["recalls"] and definitions.active()["indicadores"])
        self.assertIn("recall", definitions._d_indices(definitions.active()))
        self.assertEqual(S.fetch_info()["recall_mes"], 2, "as buscas do mês (INV_HOJE: novembro)")
        self.central_response()
        self.no_recall()
        self.assertEqual(S.recall_check(now + timedelta(days=7)), 2, "passou o A cada (7 dias): de novo, não só depois de 30")

    def test_o_limite_e_o_erro(self):
        self.turns_on()
        S.write_json_atomic(S.SEARCH_FILE, {"meses": {"2026-11": 4}})
        self.central_response()
        self.assertEqual(S.recall_check(datetime(2026, 11, 4, 9)), 1, "só o que falta para o limite")
        self.assertEqual(S.search_state()["recall_ultima"], "2026-11-04T09:00:00", "sem erro: feita")
        self.central_response(429, {"espera": 10})
        self.central_response()
        self.assertEqual(S.recall_check(datetime(2026, 12, 1, 9)), 0, "o limite do CorrerIA: para")
        self.assertEqual(S.search_state()["meses"]["2026-12"], 1, "a tentativa conta")
        self.assertEqual(S.search_state()["recall_ultima"], "2026-11-04T09:00:00", "com erro: não fica como feita")
        est = S.search_state()
        est["meses"].update({f"2025-{m:02d}": 1 for m in range(1, 13)})
        S.write_json_atomic(S.SEARCH_FILE, est)
        self.central_response()
        S.recall_check(datetime(2026, 12, 2, 9))
        self.assertEqual(len(S.search_state()["meses"]), 12, "só os últimos 12 meses")

    def test_a_agenda(self):
        """A cada N dias, no horário: nunca feita, hoje a partir do horário; depois, N dias depois do dia da última; uma
        tentativa espera 6 horas."""
        self.turns_on(recall_hora="09:30")
        self.assertFalse(S.recall_right_away(datetime(2026, 11, 4, 9, 0)), "antes do horário")
        self.assertTrue(S.recall_right_away(datetime(2026, 11, 4, 9, 30)))
        with mock.patch.object(S, "recall_check", return_value=3) as conf:
            self.assertEqual(S.recall_tick(datetime(2026, 11, 4, 9, 45)), 3)
            self.assertEqual(S.recall_tick(datetime(2026, 11, 4, 10, 15)), 0, "tentou há pouco: espera 6 horas")
        self.assertEqual(conf.call_count, 1)
        self.assertEqual(S.search_state()["recall_tentativa"], "2026-11-04T09:45:00")
        est = S.search_state()
        est["recall_ultima"] = "2026-11-04T09:46:00"
        S.write_json_atomic(S.SEARCH_FILE, est)
        self.assertFalse(S.recall_right_away(datetime(2026, 11, 10, 23, 0)), "antes dos 7 dias")
        self.assertFalse(S.recall_right_away(datetime(2026, 11, 11, 9, 0)), "no 7º dia, antes do horário")
        self.assertTrue(S.recall_right_away(datetime(2026, 11, 11, 9, 30)))
        S.apply_settings({"recall_every": 30})
        self.assertFalse(S.recall_right_away(datetime(2026, 11, 11, 9, 30)), "a cada 30 dias")
        self.assertTrue(S.recall_right_away(datetime(2026, 12, 4, 9, 30)))
        S.apply_settings({"busca": "desligado"})
        self.assertFalse(S.recall_right_away(datetime(2026, 12, 4, 9, 30)), "sem a busca com fonte, não confere")
        with mock.patch.object(S, "recall_tick", side_effect=[RuntimeError("x"), KeyboardInterrupt]), mock.patch.object(S.time, "sleep"):
            with self.assertRaises(KeyboardInterrupt):
                S.recall_loop()

    def test_o_aviso_so_do_recall_novo(self):
        self.turns_on(recall_aviso=True, recall_para=["person.ana"])
        self.central_response()  # a Marca X AB123: com recall
        self.no_recall()  # a TV
        S.recall_check(datetime(2026, 11, 4, 9))
        self.assertEqual(self.notices, [("Geladeira Marca X modelo AB123 e Outra geladeira igual", DATA["recall"]["resumo"], self.it["id"])],
                         "um aviso por recall, com os nomes dos itens e o resumo, abrindo o primeiro")
        self.central_response()
        self.no_recall()
        S.recall_check(datetime(2026, 11, 11, 9))
        self.assertEqual(len(self.notices), 1, "o mesmo recall nunca avisa duas vezes")
        other = {**DATA, "recall": {"ha": True, "resumo": "Outro defeito: a porta.", "url": "https://recall.example/porta"}}
        self.central_response(out={"texto": json.dumps(other), "dados": other, "fontes": SOURCES})
        self.no_recall()
        S.recall_check(datetime(2026, 11, 18, 9))
        self.assertEqual(self.notices[-1][1], "Outro defeito: a porta.", "outro recall do mesmo modelo: avisa")
        self.assertEqual(S.recall_notified("recall", datetime(2026, 11, 18, 10)), {self.it["id"], self.gel2["id"]})

    def test_o_recall_que_nenhum_celular_recebeu_vai_na_volta_seguinte(self):
        """Com o Home Assistant reiniciando na hora, o recall novo já não era novo na conferência seguinte, e ninguém ficava sabendo."""
        self.addCleanup(lambda: os.path.exists(S.WAITING_FILE) and os.remove(S.WAITING_FILE))
        self.turns_on(recall_aviso=True, recall_para=["person.ana"])
        accepts, refused = S.send_recall_notice, S.ApiError(502, "O Home Assistant não respondeu.")
        expected = ("Geladeira Marca X modelo AB123 e Outra geladeira igual", DATA["recall"]["resumo"], self.it["id"])

        def check(day):
            S.write_json_atomic(S.SEARCH_FILE, {})
            self.central_response()
            self.no_recall()
            with mock.patch.object(S, "send_recall_notice", side_effect=refused):
                S.recall_check(day)
                self.assertEqual(S.waiting_tick(), 0, "ainda sem resposta")
            self.assertTrue(os.path.exists(S.WAITING_FILE))
        check(datetime(2026, 11, 4, 9))
        with mock.patch.object(S, "send_recall_notice", accepts):
            self.assertEqual((S.waiting_tick(), S.waiting_tick()), (1, 0), "uma vez só")
        self.assertEqual(self.notices, [expected])
        self.assertEqual(S.recall_notified("recall"), {self.it["id"], self.gel2["id"]})
        check(datetime(2026, 11, 12, 9))
        self.assertEqual(S.waiting_tick(datetime.now() + timedelta(days=3, minutes=1)), 0, "três dias depois, não vai mais")
        self.assertFalse(os.path.exists(S.WAITING_FILE))
        check(datetime(2026, 11, 20, 9))
        S.recall_mark_notified([self.it["id"], self.gel2["id"]], "novidades")
        self.assertEqual((S.waiting_tick(), len(self.notices)), (0, 1), "o aviso das Novidades já contou")
        for leaves in (lambda: self.store.data.update(items=[i for i in self.store.data["items"] if i["id"] not in (self.it["id"], self.gel2["id"])]), S.forget_waiting):
            S.keep_waiting("recall", "Geladeira", "Resumo", [self.it["id"]])
            leaves()
            with mock.patch.object(S, "recall_notified", return_value=set()):
                self.assertEqual((S.waiting_tick(), len(self.notices)), (0, 1), "o item saiu da casa, ou o Começar do zero")

    def test_sem_o_aviso_ou_ja_visto_na_ficha(self):
        self.turns_on()
        self.central_response()
        S.search_manual(self.it)  # a pessoa abriu o Manual e recall na ficha: já viu o recall
        S.apply_settings({"recall_aviso": True, "recall_para": ["person.ana"]})
        self.no_recall()  # a TV, nunca conferida, primeiro
        self.central_response()
        S.recall_check(datetime.now() + timedelta(days=8))
        self.assertEqual(self.notices, [], "o recall que já estava na resposta de antes não é novo")
        S.apply_settings({"recall_aviso": False})
        S.write_json_atomic(S.SEARCH_FILE, {})
        self.central_response()
        self.no_recall()
        S.recall_check(datetime(2026, 11, 4, 9))
        self.assertEqual(self.notices, [], "Avisar no celular desligado")
        self.assertEqual(S.search_state()["recalls_vistos"], {"marca x|ab123": [NOTICE]}, "visto: não avisa depois, ao ligar")

    def test_uma_vez_com_as_novidades(self):
        """O item que as Novidades já avisaram por um recall não recebe o aviso daqui, e o contrário."""
        self.turns_on(recall_aviso=True, recall_para=["person.ana"])
        S.recall_mark_notified([self.it["id"], self.gel2["id"]], "novidades", datetime(2026, 10, 1, 9))
        self.central_response()
        self.no_recall()
        S.recall_check(datetime(2026, 11, 4, 9))
        self.assertEqual(self.notices, [], "as Novidades já avisaram este item")
        self.assertEqual(S.recall_notified("novidades", datetime(2027, 3, 1)), set(), "passados 90 dias, vale de novo")
        S.recall_mark_notified([], "recall")
        S.recall_mark_notified([f"x{k}" for k in range(505)], "recall")
        self.assertEqual(len(S.search_state()["avisos_itens"]), 500, "só os 500 últimos")


class RecallNotice(Base):
    """O aviso de recall no celular, com o componente da família (o mesmo envio das Novidades, ha_notify)."""

    def test_o_aviso_no_celular(self):
        self.store.settings.update(recall_para=["person.ana"])
        people_list = [{"id": "person.ana", "name": "Ana", "phones": ["mobile_app_cel_ana"]}, {"id": "person.beto", "name": "Beto", "phones": []}]
        sent = []
        with mock.patch.object(S, "news_people", return_value=people_list), mock.patch.object(S, "SUPERVISOR_TOKEN", "x"), \
                mock.patch.object(S, "ingress_path", return_value="/app/a1b2_inventario"), \
                mock.patch.object(S, "ha_request", side_effect=lambda m, p, body=None, **k: sent.append((p, body))):
            self.assertEqual(S.send_recall_notice("Geladeira", "Risco no compressor.", self.it["id"]), 1)
            path, body = sent[-1]
            self.assertEqual(path, "/services/notify/mobile_app_cel_ana")
            self.assertEqual((body["title"], body["message"]), ("InventarIA · ⚠️ Recall", "Geladeira: Risco no compressor."))
            self.assertEqual((body["data"]["url"], body["data"]["channel"], body["data"]["tag"]),
                             (f"/app/a1b2_inventario/i/{self.it['id']}", "Recalls", f"inventaria-recall-{self.it['id']}"), "abre a página do item")
            h = H(headers={"X-Remote-User-Id": "u1"})
            with mock.patch.object(S, "my_person", return_value=people_list[0]):
                S.r_recall_notify_test(h, {})
            self.assertEqual((h.out["sent"], sent[-1][1]["title"], sent[-1][1]["data"]["url"]), (1, "InventarIA · ⚠️ Recall (teste)", "/app/a1b2_inventario/graficos"))
            with mock.patch.object(S, "my_person", return_value=None):
                self.assertApiError(400, S.r_recall_notify_test, H(), {}, msg_part="não está ligada a uma pessoa")
            self.store.settings["recall_para"] = ["person.beto"]
            self.assertApiError(400, S.send_recall_notice, "Geladeira", "x", msg_part="Ninguém escolhido tem celular")
            self.store.settings["recall_para"] = []
            self.assertApiError(400, S.send_recall_notice, "Geladeira", "x", msg_part="Escolha quem avisar")
        self.assertEqual(S.recall_notice("TV", "", "")["message"], "TV: o fabricante chamou este modelo de volta.")
        with mock.patch.object(S, "ingress_path", return_value=None):
            self.assertIsNone(S.recall_notice("TV", "x", "abc")["link"])


class WithTheNews(UnitBase):
    """O item que só tem um recall novo nas Novidades, e que a conferência de recall já avisou, fica fora do aviso das Novidades; o que as Novidades
    avisam por um recall fica marcado para a conferência não avisar de novo."""

    def setUp(self):
        super().setUp()
        file = os.path.join(S.DATA_DIR, "novidades-teste.json")
        os.makedirs(S.DATA_DIR, exist_ok=True)
        with open(file, "w", encoding="utf-8") as f:
            json.dump({"produto": "Produto de exemplo", "novidades": [
                {"tipo": "recall", "titulo": "Recall do carregador", "resumo": "O fabricante chama de volta o lote com risco de aquecer.",
                 "data": "2026-10-01", "fonte": "https://exemplo.com/recall", "boato": False}]}, f)
        for p in (mock.patch.object(S, "AI_MOCK", True), mock.patch.object(S.time, "sleep", lambda s: None),
                  mock.patch.dict(os.environ, {"INV_MOCK_NEWS": file})):
            p.start()
            self.addCleanup(p.stop)
        self.store.settings.update(news=True, news_aviso=True, news_para=["person.pessoa_de_teste"])

    def check(self):
        """A conferência sozinha, sem a thread (o aviso vem depois do «done»: aqui, tudo termina antes de voltar)."""
        class Together:
            def __init__(self, target, args=(), daemon=None):
                self.target, self.args = target, args

            def start(self):
                self.target(*self.args)
        with mock.patch.object(S.threading, "Thread", Together):
            jid = S.news_batch_start(auto=True)["id"]
        return S.WEB_JOBS[jid]

    def test_um_aviso_so(self):
        ids = [i["id"] for i in self.store.data["items"]]
        S.recall_mark_notified(ids[:1], "recall")
        with mock.patch.object(S, "send_news_notice") as notice:
            job = self.check()
        self.assertGreater(job["summary"]["novos"], 1)
        checked_items = set(S.news_read()["itens"])
        self.assertEqual(notice.call_args.args[0], job["summary"]["novos"], "nenhum avisado antes: todos contam")
        self.assertEqual(S.recall_notified("novidades"), checked_items, "os avisados pelas Novidades por um recall ficam marcados")
        self.assertNotIn(ids[0], checked_items, "o marcado pela conferência de recall não é um eletrônico")
        S.news_clear()
        S.write_json_atomic(S.SEARCH_FILE, {})
        one = S.news_group_ids(sorted(checked_items)[0])
        S.recall_mark_notified(one, "recall")
        with mock.patch.object(S, "send_news_notice") as notice:
            job = self.check()
        self.assertEqual(notice.call_args.args[0], job["summary"]["novos"] - 1, "o equipamento que a conferência de recall já avisou não conta")
        self.assertTrue(set(one).isdisjoint(S.recall_notified("novidades")))
        S.news_clear()
        S.recall_mark_notified(ids, "recall")
        with mock.patch.object(S, "send_news_notice") as notice:
            self.check()
        self.assertFalse(notice.called, "todos já avisados: nenhum aviso")


class OnScreen(UnitBase):
    """O app.js: a escolha nas Integrações, a seção na ficha e a marca e o modelo no Editar, só com a busca valendo."""

    def setUp(self):
        super().setUp()
        self.js = helpers.screen_source()

    def test_o_cartao_e_a_ficha(self):
        for part in ('<h2>${sectionIcon("search")}Manual e recall</h2>', 'switchHtml("busca-on", on, "search-h", !b.central)', "Usar a busca com fonte",
                      "Conferir recalls sozinho", 'switchHtml("recall-aviso", notice, "recall-notice-h")', 'whoGets("recall")',
                      '"recall-notify-test": "recall"', 'data-act="item-manual-guardar"', "Guardar o link do manual",
                      "const searchOn = () => aiOn() && !!S.busca && S.busca.modo !== \"desligado\";", 'manual: "Manual e recall"',
                      'if (!cons && searchOn()) { body.brand = F.brand.trim(); body.model = F.model.trim(); }',
                      "Pelo Gemini com a busca do Google", "Pelo Claude com a busca na web"):
            self.assertIn(part, self.js, part)
        self.assertNotIn("api/manual/guardar\", { item: it.id, url: m.url, titulo: m.titulo, auto", self.js)
        for outside in ("Chave própria", "aistudio.google.com/apikey", "api/busca/chave", "recall_mensal", "Conferir recalls todo mês",
                     "IA da busca", 'data-input="busca-ia"', "busca_ia: t.value", "Limpar manuais e recalls"):
            self.assertNotIn(outside, self.js, outside)


class ClearOnePart(unittest.TestCase):

    def test_limpar_so_os_manuais_ou_so_os_recalls(self):
        now = datetime(2026, 12, 16, 10, 0)
        est = {}
        B.stash(est, "k", {"manual": {"url": "https://exemplo.com/m.pdf"}, "recall": {"ha": True, "resumo": "Bateria"}}, "", now)
        self.assertFalse(B.missing(est, "k", now))
        B.clean_part(est["cache"]["k"], "manual")
        e = est["cache"]["k"]
        self.assertEqual((e["r"]["manual"], e["r"]["recall"]["resumo"], e["limpo"]), (None, "Bateria", ["manual"]), "o recall fica")
        self.assertTrue(B.missing(est, "k", now), "volta para os que faltam")
        B.clean_part(e, "recall")
        B.clean_part(e, "outra")
        self.assertEqual((e["r"]["recall"], e["limpo"]), ({}, ["manual", "recall"]))
        B.clean_part(None, "manual")
        B.stash(est, "k", {"manual": None, "recall": {}}, "", now)
        self.assertNotIn("limpo", est["cache"]["k"], "a busca de novo traz as duas")
        self.assertTrue(B.missing(est, "outra", now), "sem resposta")


if __name__ == "__main__":
    unittest.main()
