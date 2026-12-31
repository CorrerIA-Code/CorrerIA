"""server.py: a configuração (o token e a chave nunca voltam para a tela), quem pode conversar, o webhook da Meta (conferir
o endereço, a assinatura, https com o certificado), responder pelo app da família e a tela. A Meta e o GerencIA são de
mentira; pessoas e números inventados (Ana, Beto)."""
import base64
import http.client
import io
import hashlib
import hmac
import json
import re
import secrets
import os
import shutil
import socket
import ssl
import threading
from pathlib import Path
from datetime import datetime, timedelta
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests import base as T
from tests.base import import_server, FakeApp, FakeGoal, FakeServer, certificate, says_who_manages, temp_folder, ANA, ANA_WA, BETO, delete_folder, via_panel, remove
S = import_server()
import settings  # noqa: E402
from data import tables  # noqa: E402
from services import public_door  # noqa: E402
from integrations import apps, mcp_protocol  # noqa: E402
from integrations import whatsapp as W  # noqa: E402
from tests.test_whatsapp import delivery, text  # noqa: E402

SECRET = "segredo-do-app-123"
TOKEN = "EAAtoken-de-teste-0000-1234"


def wait(cond, s=8):
    end = time.time() + s
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.03)
    return False


def request_url(url, method="GET", body=None, hdr=None, context=None):
    data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json", **(hdr or {})})
    try:
        with urllib.request.urlopen(req, timeout=10, context=context) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class Base(unittest.TestCase):
    def setUp(self):
        S.NO_STRUCTURE.clear()  # cada teste começa com a resposta estruturada ligada
        for file in (S.CONFIG_FILE, S.CONVERSATIONS_FILE, S.SCREEN_CHATS_FILE, S.LOG_FILE, S.MCP_FILE):
            remove(file)  # o servidor de um teste anterior ainda pode tê-lo aberto (WinError 32)
        S.AUT.requests.clear()
        S.AUT.codes.clear()
        S.AUT.records.clear()
        S.STATE["ia"] = None
        delete_folder(S.SHARE_DIR)
        os.makedirs(S.SHARE_DIR)
        S.STATE.update(ultimo_webhook=None, verificado_em=None, conta=None, conta_em=None)
        self.meta = FakeGoal()
        self.addCleanup(self.meta.close)
        self.gerencia = FakeServer({"/api/integracao/conversa": lambda h, c: (200, {"resposta": f"Resposta para **{c['pessoa']['nome']}**: {c['texto']}"})})
        self.addCleanup(self.gerencia.close)
        for target, value in (("GRAPH", self.meta.url), ("APPS", apps.Apps(S.SHARE_DIR, S.log, cache=0))):
            p = mock.patch.object(S, target, value)
            p.start()
            self.addCleanup(p.stop)

    def configure(self, people_list=True, app=True, attachments=("image/jpeg", "application/pdf")):
        S.save_config({"numero_id": FakeGoal.NUMBER_ID, "token": TOKEN, "segredo": SECRET, "endereco": "casa-exemplo.duckdns.org:8443"})
        if people_list:
            S.save_person("person.ana", ANA)
            S.save_person("person.beto", BETO)
        if app:
            os.makedirs(os.path.join(S.SHARE_DIR, "gerencia"), exist_ok=True)
            with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w") as f:
                json.dump({"app": "gerencia", "nome": "GerencIA", "assunto": "finanças", "rota": "/api/integracao/conversa",
                           "url": self.gerencia.url, "chave": "chave-gerencia-" + "x" * 20, "anexos": list(attachments)}, f)

    def log(self):
        return [(r["tipo"], r["quem"], r["texto"]) for r in T.whole_log()][::-1]


# ---------------------------------------------------------------------------------------------------------------
class TestConfig(Base):
    def test_1_140_a_ordem_dos_cartoes_dos_graficos(self):
        # A ordem e os escondidos dos Gráficos, para a casa toda
        self.assertEqual(S.app_state()["graficos"], {"ordem": [], "ocultos": []}, "de início, a ordem de sempre")
        S.save_config({"graficos_ordem": ["q:placar", "hoje", "casa:saude_da_casa"], "graficos_ocultos": ["hoje"]})
        self.assertEqual(S.app_state()["graficos"], {"ordem": ["q:placar", "hoje", "casa:saude_da_casa"], "ocultos": ["hoje"]})
        for bad in ("hoje", ["hoje", "hoje"], ["outro"], ["q:"], [1], ["q:x"] * (S.MAX_CARDS + 1)):
            with self.subTest(ruim=str(bad)[:40]), self.assertRaisesRegex(ValueError, "ordem dos cartões"):
                S.save_config({"graficos_ordem": bad})
        self.assertEqual(S.load_config()["graficos_ordem"], ["q:placar", "hoje", "casa:saude_da_casa"], "o que não vale não muda nada")
        # o config.json mexido à mão: só os que valem, sem repetir
        self.assertEqual(S.card_list(["hoje", "hoje", "q:x", 3, "lixo", "casa:o_que_piorou"]), ["hoje", "q:x", "casa:o_que_piorou"])
        self.assertEqual(S.card_list(None), [])
        S.save_config({"graficos_ordem": []})
        self.assertEqual(S.load_config()["graficos_ordem"], [], "Voltar à ordem de sempre")

    def test_atalho_no_celular(self):
        # o caminho do app no Home Assistant, pelo nome do contêiner; fora dele, nada
        self.assertEqual(S.shortcut("a1b2c3d4-correria"), "/app/a1b2c3d4_correria")
        self.assertIsNone(S.shortcut("meu-computador"))
        self.assertIsNone(S.shortcut(""))
        with mock.patch.dict(os.environ, {"CORRERIA_HOST": "e5f6a7b8-correria"}):
            self.assertEqual(S.app_state()["atalho"], "/app/e5f6a7b8_correria")

    def test_painel_da_cronologia(self):
        # O endereço da CronologIA no navegador (o tela do integracao.json dela) com ?painel=1; sem ele ou estranho, nada
        file = os.path.join(S.SHARE_DIR, "cronologia", "integracao.json")
        self.assertIsNone(S.dashboard())
        os.makedirs(os.path.dirname(file), exist_ok=True)
        for screen, awaited in (("/api/hassio_ingress/AbC123_-xyz/", "/api/hassio_ingress/AbC123_-xyz/?painel=1"), ("/api/hassio_ingress/../../x", None),
                               ("https://outro.site/api/hassio_ingress/AbC123_-xyz", None), ("", None), (None, None)):
            with open(file, "w") as f:
                json.dump({"app": "CronologIA", "tela": screen}, f)
            self.assertEqual(S.dashboard(), awaited, screen)
        with open(file, "w") as f:
            f.write("não é json")
        self.assertIsNone(S.dashboard())
        with open(file, "w") as f:
            json.dump({"app": "CronologIA", "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
        self.assertEqual(S.app_state()["painel"], "/api/hassio_ingress/AbC123_-xyz/?painel=1")
        self.assertFalse(S.app_state()["painel_cabecalho"])
        # Da CronologIA 1.97.0 em diante, &conversa=1 (os botões no alto do painel, sem a faixa daqui)
        for version, hdr in (("1.96.1", False), ("1.97.0", True), ("1.100.2", True), ("2.0.0", True), ("1.97", False), ("x", False)):
            with open(file, "w") as f:
                json.dump({"app": "cronologia", "versao": version, "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)
            e = S.app_state()
            self.assertEqual((e["painel"], e["painel_cabecalho"]), ("/api/hassio_ingress/AbC123_-xyz/?painel=1" + ("&conversa=1" if hdr else ""), hdr), version)

    def test_casa_do_home_assistant(self):
        # A casa (o Assist) como mais um app, ligada de início; só dentro do Home Assistant
        c = S.load_config()
        self.assertEqual((c["casa"], c["recolher"]), (True, 3))
        self.assertEqual((S.app_state()["casa"], S.app_state()["recolher"]), ({"ligado": True, "disponivel": False, "kwh_preco": 0, "kwh_gerencia": False}, 3))
        self.assertFalse(any(f["id"].startswith("casa_") for f in S.TOOL_DEF.every_one()), "fora do Home Assistant, sem a casa")
        response = {"response": {"response_type": "action_done", "speech": {"plain": {"speech": "Luz da entrada ligada"}}, "data": {"success": [{"type": "entity", "name": "Luz da entrada"}]}}}
        ha = FakeServer({"/api/conversation/process": (200, response), "/api/states": (200, [{"entity_id": "light.entrada", "state": "off", "attributes": {"friendly_name": "Luz da entrada"}}])})
        self.addCleanup(ha.close)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            self.assertTrue(S.TOOL_DEF.has())
            self.assertEqual([f["id"] for f in S.TOOL_DEF.every_one()], ["casa_comando", "casa_estado", "casa_historico", "casa_tempo", "casa_manutencao", "casa_avisar"])
            message, names = S.execute([{"ferramenta": "casa_comando", "argumentos": {"pedido": "liga a luz da entrada"}, "resumo": "Ligar a luz da entrada"}], {"id": "person.ana", "nome": "Ana"}, "WhatsApp")
            self.assertEqual((message, names), ("Feito!\n- Luz da entrada ligada", ["Casa"]))
            method, full_path, hdr, body = ha.requests[-1]
            self.assertEqual((method, full_path, hdr["Authorization"], body), ("POST", "/api/conversation/process", "Bearer t", {"text": "liga a luz da entrada", "language": "pt-BR", "agent_id": "conversation.home_assistant"}))
            # A leitura é só do que está exposto ao Assist (o assist_expostos, pelo WebSocket: TestExposed174)
            with mock.patch.object(S, "exposed_assist", lambda: frozenset({"light.entrada"})):
                message, _ = S.TOOL_DEF.use(S.TOOL_DEF.find("casa_estado"), {"busca": "entrada"}, {}, "Claude")
            self.assertEqual(message, "- Luz da entrada: desligado (light.entrada)")
            with mock.patch.object(S, "exposed_assist", frozenset):
                message, _ = S.TOOL_DEF.use(S.TOOL_DEF.find("casa_estado"), {"busca": "entrada"}, {}, "Claude")
            self.assertTrue(message.startswith("Nada com “entrada”") and "exposto ao Assist" in message, message)
            S.save_config({"casa": False})
            self.assertEqual(S.app_state()["casa"], {"ligado": False, "disponivel": True, "kwh_preco": 0, "kwh_gerencia": False})
            self.assertFalse(S.TOOL_DEF.has())
        S.save_config({"recolher": 5})
        self.assertEqual(S.load_config()["recolher"], 5)
        # O preço do kWh é o da Conta de luz do GerencIA (o correria.json dele); aqui não se escreve
        self.assertEqual((S.kwh_from_gerencia(), S.HOME._price()), (0, 0))
        os.makedirs(os.path.join(S.SHARE_DIR, "gerencia"), exist_ok=True)
        for v, stays in ((0.95, 0.95), (1.2345, 1.2345), (0, 0), (50, 0), ("0,95", 0), (True, 0), (None, 0)):
            with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w", encoding="utf-8") as f:
                json.dump({"app": "gerencia", "nome": "GerencIA", "url": "http://127.0.0.1:9", "chave": "k", "kwh_preco": v}, f)
            S.APPS.item_list(force=True)
            self.assertEqual((S.kwh_from_gerencia(), S.app_state()["casa"]["kwh_preco"], S.HOME._price()), (stays, stays, float(stays)), v)
        self.assertTrue(S.app_state()["casa"]["kwh_gerencia"])
        S.save_config({"kwh_preco": "0,50"})
        self.assertNotIn("kwh_preco", S.load_config(), "o preço de antes, escrito aqui, não vale mais")
        os.remove(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"))
        S.APPS.item_list(force=True)
        self.assertEqual((S.kwh_price(50, silenced=True), S.kwh_price(True), S.kwh_price("R$ 0,95")), (0, 0, 0.95))
        with self.assertRaises(ValueError):
            S.kwh_price(50)
        # O Outro da tela, de 1 a 120 minutos
        for v in (7, 45, 1, 120):
            S.save_config({"recolher": v})
            self.assertEqual((S.load_config()["recolher"], S.app_state()["recolher"]), (v, v))
        for bad in (0, 121, -3, True, "5", 2.5, None, [5]):
            with self.assertRaisesRegex(ValueError, r"^De 1 a 120 minutos\.$"):
                S.save_config({"recolher": bad})
        self.assertEqual(S.load_config()["recolher"], 120, "o que não vale não muda nada")
        uncooked = S.read_json(S.CONFIG_FILE)
        self.addCleanup(S.write_config, uncooked)
        for kept in (0, 500, "3", True, None):
            S.write_config(dict(uncooked, recolher=kept))
            self.assertEqual(S.load_config()["recolher"], 3, f"mexido à mão ({kept!r}): o de início")

    def test_token_de_verificacao_criado_uma_vez(self):
        v = S.load_config()["verificacao"]
        self.assertGreaterEqual(len(v), 16)
        self.assertEqual(S.load_config()["verificacao"], v)

    def test_salvar_e_o_que_a_tela_ve(self):
        self.configure(people_list=False, app=False)
        c = S.load_config()
        self.assertEqual((c["numero_id"], c["token"], c["segredo"], c["endereco"]), (FakeGoal.NUMBER_ID, TOKEN, SECRET, "https://casa-exemplo.duckdns.org:8443"))
        e = S.app_state()["config"]
        self.assertEqual((e["token"], e["segredo"]), ("••••1234", "••••-123"), "a tela só vê o fim")
        self.assertNotIn(TOKEN, json.dumps(S.app_state()))
        self.assertNotIn(SECRET, json.dumps(S.app_state()))
        self.assertEqual(e["webhook"], "https://casa-exemplo.duckdns.org:8443/webhook")
        self.assertTrue(S.app_state()["pronto"])
        S.save_config({"token": "", "segredo": "  "})
        self.assertEqual((S.load_config()["token"], S.load_config()["segredo"]), (TOKEN, SECRET), "vazio: fica o que estava")

    def test_validacoes(self):
        with self.assertRaisesRegex(ValueError, "só números"):
            S.save_config({"numero_id": "abc"})
        with self.assertRaisesRegex(ValueError, "token parece incompleto"):
            S.save_config({"token": "curto"})
        with self.assertRaisesRegex(ValueError, "chave secreta parece incompleta"):
            S.save_config({"segredo": "com espaço no meio"})
        with self.assertRaisesRegex(ValueError, "Endereço inválido"):
            S.save_config({"endereco": "https:// nada"})
        self.assertEqual(S.clean_address("https://casa-exemplo.duckdns.org:8443/webhook/"), "https://casa-exemplo.duckdns.org:8443")
        self.assertEqual(S.clean_address("  "), "")

    def test_o_endereco_do_conector_e_dele(self):
        """O endereço público do conector MCP é separado do do webhook: a Meta pode chegar pelo Duck DNS, na porta 8443, e as IAs por outro domínio
        (o do túnel da Cloudflare, na 443)."""
        S.save_config({"endereco": "casa-exemplo.duckdns.org:8443", "endereco_mcp": "correria.casa-exemplo.com.br/mcp/"})
        c = S.load_config()
        self.assertEqual((c["endereco"], c["endereco_mcp"]), ("https://casa-exemplo.duckdns.org:8443", "https://correria.casa-exemplo.com.br"))
        e = S.app_state()
        self.assertEqual((e["config"]["webhook"], e["mcp"]["endereco"], e["mcp"]["url"]),
                         ("https://casa-exemplo.duckdns.org:8443/webhook", "https://correria.casa-exemplo.com.br", "https://correria.casa-exemplo.com.br/mcp"))
        S.save_config({"endereco": "outra-casa.duckdns.org:8443"})
        self.assertEqual(S.load_config()["endereco_mcp"], "https://correria.casa-exemplo.com.br", "mudar o do webhook não mexe no do conector")
        S.save_config({"endereco_mcp": ""})
        e = S.app_state()
        self.assertEqual((e["mcp"]["endereco"], e["mcp"]["url"], e["config"]["endereco"]), ("", "", "https://outra-casa.duckdns.org:8443"), "vazio: sem conector, e o webhook fica")
        with self.assertRaisesRegex(ValueError, r"Endereço inválido\. Ex\.: https://correria\.casa-exemplo\.com\.br"):
            S.save_config({"endereco_mcp": "https:// nada"})
        self.assertEqual(S.clean_address("casa-exemplo.duckdns.org/mcp"), "https://casa-exemplo.duckdns.org/mcp", "o /mcp só sai do endereço do conector")

    def test_quem_atualiza_comeca_com_o_mesmo_endereco_nos_dois(self):
        """Antes havia um endereço só. Quem já tinha continua com ele no conector, até escrever outro."""
        c = S.read_json(S.CONFIG_FILE)
        c.pop("endereco_mcp", None)
        c["endereco"] = "https://casa-exemplo.duckdns.org"
        S.write_config(c)
        self.assertEqual(S.load_config()["endereco_mcp"], "https://casa-exemplo.duckdns.org")
        self.assertEqual(S.app_state()["mcp"]["url"], "https://casa-exemplo.duckdns.org/mcp")
        S.save_config({"endereco": "casa-exemplo.duckdns.org:8443"})
        c = S.load_config()
        self.assertEqual((c["endereco"], c["endereco_mcp"]), ("https://casa-exemplo.duckdns.org:8443", "https://casa-exemplo.duckdns.org"), "o do conector fica como estava")

    def test_o_certificado_do_conector_e_do_endereco_dele(self):
        from datetime import datetime, timezone
        S.save_config({"endereco": "casa-exemplo.duckdns.org:8443", "endereco_mcp": "correria.casa-exemplo.com.br"})
        with mock.patch.object(S, "certificate", return_value=("/ssl/fullchain.pem", "/ssl/privkey.pem")), \
                mock.patch.object(S, "certificate_validity", return_value=(datetime(2027, 1, 1, tzinfo=timezone.utc), "casa-exemplo.duckdns.org")):
            e = S.app_state()
        self.assertEqual((e["webhook"]["cert_confere"], e["mcp"]["cert_confere"]), (True, False))

    def test_pessoas(self):
        S.save_person("person.ana", "(11) 98765-0001")
        self.assertEqual(S.load_config()["pessoas"], {"person.ana": ANA}, "sem o código do país: Brasil")
        with self.assertRaisesRegex(ValueError, "já é de outra pessoa"):
            S.save_person("person.beto", ANA_WA)
        with self.assertRaisesRegex(ValueError, "Número inválido"):
            S.save_person("person.beto", "123")
        with self.assertRaisesRegex(ValueError, "Pessoa inválida"):
            S.save_person("../x", ANA)
        self.assertEqual(S.person_of_number(ANA_WA), {"id": "person.ana", "nome": "Ana"}, "o WhatsApp manda sem o 9")
        self.assertIsNone(S.person_of_number(BETO))
        S.save_person("person.ana", "")
        self.assertEqual(S.load_config()["pessoas"], {})

    def test_pessoas_do_home_assistant(self):
        ha = FakeServer({"/api/states": (200, [{"entity_id": "person.beto", "attributes": {"friendly_name": "Beto", "user_id": "u-beto"}},
                                                  {"entity_id": "person.ana", "attributes": {"friendly_name": "Ana"}},
                                                  {"entity_id": "sensor.x", "attributes": {}}])})
        self.addCleanup(ha.close)
        S._cached_people.update(t=0, v=None)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            self.assertEqual(S.ha_people(), [{"id": "person.ana", "nome": "Ana", "usuario": ""}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}])
            S.ha_people()
            self.assertEqual(len(ha.requests), 1, "guardado por 1 minuto")
            self.assertEqual(ha.requests[0][2]["Authorization"], "Bearer t")
        S._cached_people.update(t=0, v=None)
        S.STATES.forget()
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", "http://127.0.0.1:9/api"):
            self.assertEqual(S.ha_people(), [], "sem o Home Assistant: ninguém")
        S._cached_people.update(t=0, v=None)

    def test_pessoa_cadastrada_que_saiu_do_home_assistant(self):
        S.save_person("person.carla_souza", "5511900000003")
        p = next(x for x in S.app_state()["pessoas"] if x["id"] == "person.carla_souza")
        self.assertEqual((p["nome"], p["fora"]), ("Carla Souza", True))


# ---------------------------------------------------------------------------------------------------------------
class TestReply(Base):
    def do_send(self, *msgs, **kw):
        S.receive(delivery(*msgs, **kw))

    def test_pergunta_vai_para_o_gerencia_e_a_resposta_volta(self):
        self.configure()
        self.do_send(text("Quanto gastei?"))
        self.assertEqual(self.meta.read_items()[0]["message_id"], "wamid.1", "marca como lida e mostra digitando")
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Resposta para *Ana*: Quanto gastei?")], "no jeito do WhatsApp")
        _, _, _h, c = self.gerencia.requests[0]
        self.assertEqual((c["texto"], c["historico"], c["pessoa"]), ("Quanto gastei?", [], {"id": "person.ana", "nome": "Ana"}))
        self.assertEqual(self.log(), [("recebida", "Ana", "Quanto gastei?"), ("enviada", "Ana", "Resposta para *Ana*: Quanto gastei?")])
        self.assertEqual(T.whole_log()[0]["app"], "GerencIA")

    def test_ronda_pelo_whatsapp(self):
        """«ronda» é respondido pelas rondas (sem ir ao app); no meio de uma ronda, a resposta leva os botões Próxima e Sair."""
        self.configure()
        S.save_config({"rondas_on": True})  # Desligadas de início
        self.addCleanup(S.ACTIVE_ROUNDS.clear)
        self.addCleanup(S.WA_ROUNDS.clear)
        self.do_send(text("Ronda"))
        self.assertEqual(self.gerencia.requests, [], "não foi para o app")
        self.assertRegex(self.meta.texts()[-1][1], r"^(Qual ronda\?|Nenhuma ronda disponível)")
        self.assertEqual(S.history_log(ANA_WA)[0]["texto"], "Ronda")
        eid = S.rounds.ROUNDS["compras"]["etapas"][0]["id"]
        S.ACTIVE_ROUNDS["wa:" + W.canonical(ANA_WA)] = {"id": "compras", "onde": "", "i": 0, "etapas": [eid], "opcoes": [], "em": time.time()}
        self.do_send(text("Quanto gastei?", mid="wamid.2"))
        self.assertEqual(self.meta.buttons()[-1], [("proxima", "Próxima"), ("sair", "Sair da ronda")])
        self.do_send(text("Sair da ronda", mid="wamid.3"))
        self.assertEqual(self.meta.texts()[-1][1], "Saí da Ronda de compras.")
        self.assertEqual(S.ACTIVE_ROUNDS, {})

    def test_a_conversa_vai_junto(self):
        self.configure()
        self.do_send(text("Quanto gastei?"))
        self.do_send(text("e ontem?", mid="wamid.2"))
        hist = self.gerencia.requests[1][3]["historico"]
        self.assertEqual([m["papel"] for m in hist], ["eu", "ia"])
        self.assertEqual(hist[0]["texto"], "Quanto gastei?")
        self.assertEqual(S.history_log(BETO), [], "cada pessoa a sua")

    def test_conversa_velha_recomeca(self):
        self.configure()
        self.do_send(text("Quanto gastei?"))
        c = S.read_conversations()
        for m in c["conversas"][W.canonical(ANA)]:
            m["em"] = "2020-01-01T00:00:00"
        S._write_conversations(c)
        self.assertEqual(S.history_log(ANA_WA), [])

    def test_numero_sem_cadastro_nao_recebe_resposta(self):
        self.configure()
        self.do_send(text("oi", src="5531999990000"), contacts=[{"profile": {"name": "Desconhecido"}, "wa_id": "5531999990000"}])
        self.assertEqual((self.meta.requests, self.gerencia.requests), ([], []))
        self.assertEqual(self.log(), [("bloqueada", "Desconhecido", "oi")])

    def test_a_mesma_mensagem_uma_vez_so(self):
        self.configure()
        self.do_send(text("Quanto gastei?"))
        self.do_send(text("Quanto gastei?"))
        self.assertEqual(len(self.meta.texts()), 1, "a Meta manda de novo quando não recebe o 200 a tempo")

    def test_figurinha_e_video(self):
        self.configure()
        self.do_send({"from": ANA_WA, "id": "wamid.a", "type": "sticker", "sticker": {"id": "1"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, S.TEXT_ONLY)])
        self.assertEqual(self.gerencia.requests, [])
        self.assertEqual(self.log()[0], ("recebida", "Ana", "[sticker]"))

    # ---- fotos, PDFs e áudio
    def media(self, mid, data, kind):
        self.meta.route_list[f"/{mid}"] = (200, {"url": f"{self.meta.url}/arquivo/{mid}", "mime_type": kind, "file_size": len(data)})
        self.meta.route_list[f"/arquivo/{mid}"] = (200, data)

    def test_foto_vai_para_o_app_com_a_legenda(self):
        self.configure()
        self.media("FOTO1", b"\xff\xd8\xff-foto", "image/jpeg")
        self.gerencia.route_list["/api/integracao/conversa"] = (200, {"resposta": "Li 2 lançamentos na foto."})
        self.do_send({"from": ANA_WA, "id": "wamid.f", "type": "image", "image": {"id": "FOTO1", "mime_type": "image/jpeg", "caption": "Quanto deu?"}})
        c = self.gerencia.requests[0][3]
        self.assertEqual((c["texto"], c["anexo"]["tipo"], c["anexo"]["b64"]), ("Quanto deu?", "image/jpeg", "data:image/jpeg;base64,/9j/LWZvdG8="))
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Li 2 lançamentos na foto.")])
        self.assertEqual(self.log()[0], ("recebida", "Ana", "[foto] Quanto deu?"))
        self.assertEqual(S.history_log(ANA_WA)[0]["texto"], "[foto] Quanto deu?", "a conversa lembra da foto")

    def test_pdf(self):
        self.configure()
        self.media("DOC1", b"%PDF-1.7 fatura", "application/pdf")
        self.do_send({"from": ANA_WA, "id": "wamid.d", "type": "document", "document": {"id": "DOC1", "mime_type": "application/pdf", "filename": "fatura-nov.pdf"}})
        c = self.gerencia.requests[0][3]
        self.assertEqual((c["texto"], c["anexo"]["nome"], c["anexo"]["tipo"]), ("", "fatura-nov.pdf", "application/pdf"))
        self.assertEqual(self.log()[0], ("recebida", "Ana", "[arquivo]"))

    def test_arquivo_que_nenhum_app_le(self):
        self.configure(attachments=())
        self.do_send({"from": ANA_WA, "id": "wamid.d", "type": "document", "document": {"id": "DOC1", "mime_type": "application/zip", "filename": "x.zip"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, S.CANNOT_READ)])
        self.assertEqual(self.gerencia.requests, [])

    def test_arquivo_sem_app_nenhum(self):
        self.configure(app=False)
        self.do_send({"from": ANA_WA, "id": "wamid.d", "type": "image", "image": {"id": "F", "mime_type": "image/jpeg"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, S.NO_APP)])

    def test_arquivo_que_a_meta_nao_entrega(self):
        self.configure()
        self.do_send({"from": ANA_WA, "id": "wamid.f", "type": "image", "image": {"id": "SUMIU", "mime_type": "image/jpeg"}})
        self.assertTrue(self.meta.texts()[0][1].startswith("Não consegui pegar o arquivo. "))
        self.assertEqual(self.gerencia.requests, [])

    def test_app_com_erro_no_anexo(self):
        self.configure()
        self.media("FOTO1", b"\xff\xd8", "image/jpeg")
        self.gerencia.route_list["/api/integracao/conversa"] = (500, "pane")
        self.do_send({"from": ANA_WA, "id": "wamid.f", "type": "image", "image": {"id": "FOTO1", "mime_type": "image/jpeg"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Não consegui falar com o GerencIA agora. Tente de novo daqui a pouco.")])

    def test_audio_vira_texto_para_o_app(self):
        self.configure()
        self.media("AUD1", b"OggS-audio", "audio/ogg; codecs=opus")
        heard = []
        fake_speech = mock.Mock(text=lambda b, *a: heard.append(b) or "Quanto gastei com mercado?", status=lambda *a: {"pronta": True, "nome": "Teste"})
        with mock.patch.object(S, "SPEECH", fake_speech):
            self.do_send({"from": ANA_WA, "id": "wamid.a", "type": "audio", "audio": {"id": "AUD1", "mime_type": "audio/ogg; codecs=opus", "voice": True}})
        self.assertEqual(heard, [b"OggS-audio"])
        self.assertEqual(self.gerencia.requests[0][3]["texto"], "Quanto gastei com mercado?", "o app recebe o texto")
        self.assertEqual(self.log()[:2], [("recebida", "Ana", "[áudio] Quanto gastei com mercado?"), ("enviada", "Ana", "Resposta para *Ana*: Quanto gastei com mercado?")])

    def test_audio_sem_fala_para_texto(self):
        self.configure()
        self.media("AUD1", b"OggS", "audio/ogg")
        with mock.patch.object(S.SPEECH, "text", side_effect=S.speech_text.SpeechError("A fala para texto não aceitou o áudio.")):
            self.do_send({"from": ANA_WA, "id": "wamid.a", "type": "audio", "audio": {"id": "AUD1"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Não consegui ouvir o áudio: A fala para texto não aceitou o áudio. Escreva a pergunta, por favor.")])
        self.assertEqual(self.gerencia.requests, [])

    def test_1_158_o_home_assistant_falhou_agora(self):
        """O que falhou agora pede o áudio de novo, sem juntar «Tente de novo.» com «Escreva a pergunta»."""
        self.configure()
        self.media("AUD1", b"OggS", "audio/ogg")
        with mock.patch.object(S.SPEECH, "text", side_effect=S.speech_text.SpeechError("O Home Assistant não respondeu. Espere um pouco e tente de novo.", once_more=True)):
            self.do_send({"from": ANA_WA, "id": "wamid.a", "type": "audio", "audio": {"id": "AUD1"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Não consegui ouvir o áudio. Mande de novo ou escreva a pergunta, por favor.")])
        self.assertEqual(self.gerencia.requests, [])

    def test_1_158_audio_que_a_meta_nao_entrega(self):
        self.configure()
        self.meta.route_list["/AUD2"] = (200, {"url": "http://127.0.0.1:9/x", "mime_type": "audio/ogg"})
        with mock.patch.object(S, "log") as log:
            self.do_send({"from": ANA_WA, "id": "wamid.a2", "type": "audio", "audio": {"id": "AUD2"}})
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Não consegui ouvir o áudio. Mande de novo ou escreva a pergunta, por favor.")])
        self.assertTrue(any("Não consegui baixar o arquivo da Meta (" in str(c.args) for c in log.call_args_list), "o erro da rede, só no registro")

    def test_pausado_nao_responde(self):
        self.configure()
        S.save_config({"ligado": False})
        self.do_send(text("Quanto gastei?"))
        self.assertEqual(self.meta.requests, [])
        self.assertEqual(self.log(), [("recebida", "Ana", "Quanto gastei? (respostas pausadas)")])

    def test_sem_app_explica_o_que_ligar(self):
        self.configure(app=False)
        self.do_send(text("Quanto gastei?"))
        self.assertEqual(self.meta.texts(), [(ANA_WA, S.NO_APP)])

    def test_app_com_erro(self):
        self.configure()
        self.gerencia.route_list["/api/integracao/conversa"] = (400, {"erro": "A IA está desligada."})
        self.do_send(text("Quanto gastei?"))
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Não consegui falar com o GerencIA agora. Tente de novo daqui a pouco.")])
        self.assertIn(("erro", "GerencIA", "A IA está desligada."), self.log())

    def test_erro_ao_mandar_vai_para_o_registro(self):
        self.configure()
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}/messages"] = (400, {"error": {"code": 131047, "message": "Re-engagement"}})
        self.do_send(text("Quanto gastei?"))
        self.assertIn(("erro", "WhatsApp", W.ERRORS[131047]), self.log())

    def test_de_outro_numero_da_conta_e_falhas(self):
        self.configure()
        self.do_send(text("oi"), number_id="999")
        self.assertEqual(self.meta.requests, [], "mensagem para outro número da mesma conta da Meta")
        S.receive(delivery(statuses=[{"status": "failed", "recipient_id": ANA_WA, "errors": [{"code": 131026}]}]))
        self.assertEqual(self.log()[-1], ("erro", "WhatsApp", f"Não chegou para Ana: {W.ERRORS[131026]}"))

    def test_erro_inesperado_nao_derruba_as_outras(self):
        self.configure()
        with mock.patch.object(S, "person_of_number", side_effect=[KeyError("x"), {"id": "person.beto", "nome": "Beto"}]):
            self.do_send(text("um", mid="m1"), text("dois", src=BETO, mid="m2"))
        self.assertEqual([t for _, t in self.meta.texts()], ["Resposta para *Beto*: dois"])
        self.assertTrue(any(t == "erro" and q == "CorrerIA" for t, q, _ in self.log()))

    def test_fala_simulada_no_computador(self):
        self.assertEqual({k: S.app_state()["fala"][k] for k in ("pronta", "nome")}, {"pronta": True, "nome": "Fala simulada (teste)"})

    def test_escolher_a_fala_para_texto(self):
        """Integrações › Falar escolhe a fala para texto, a do microfone e a do WhatsApp."""
        S.save_config({"fala": "stt.outra_simulada"})
        e = S.app_state()
        self.assertEqual((e["fala_escolha"], e["fala_tela"]["nome"], e["fala"]["nome"], e["fala_tela"]["automatico"]),
                         ("stt.outra_simulada", "Outra fala simulada", "Outra fala simulada", "Fala simulada (teste)"))
        with self.assertRaises(ValueError):
            S.save_config({"fala": "conversation.x"})
        S.save_config({"fala": ""})
        self.assertEqual(S.app_state()["fala_tela"]["nome"], "Fala simulada (teste)")

    def test_um_canal_nao_tira_as_mensagens_do_outro(self):
        """Um dia de muito uso pelo Claude não apaga o WhatsApp; a tela traz as últimas de cada canal, diz quantas há e traz mais quando a pessoa pede."""
        S.record("recebida", "Ana", "o recado da escola")
        for n in range(130):
            S.record("mcp", "Claude", f"m{n}", channel="mcp")
        e = S.app_state()
        self.assertEqual(([r["texto"] for r in e["registro"]], len(e["registro_mcp"]), e["registro_mcp"][0]["texto"]), (["o recado da escola"], S.LOG_PAGE, "m129"))
        self.assertEqual(e["registro_total"], {"whatsapp": 1, "telegram": 0, "mcp": 130})
        self.assertEqual(len(S.app_state(log_size=120)["registro_mcp"]), 120)

    def test_as_ultimas_mensagens_saem_com_o_prazo_das_conversas(self):
        """Passado o prazo escolhido em Conversas, saem; as 60 últimas de cada canal ficam mesmo velhas, para quem conversa pouco."""
        stale = (datetime.now() - timedelta(days=40)).isoformat(timespec="seconds")
        rows = {f"whatsapp/{stale}.{n:06d}": {"em": stale, "tipo": "recebida", "quem": "Ana", "texto": f"v{n}", "canal": "whatsapp"} for n in range(100)}
        S.change_rows(S.LOG_FILE, {"linhas": rows})
        S.record("mcp", "Claude", "nova", channel="mcp")
        S.save_config({"apagar_dias": 0})
        self.assertEqual((S.clear_stale_conversations(), S.totals()["whatsapp"]), (0, 100), "com Sempre, ficam todas")
        S.save_config({"apagar_dias": 30})
        self.assertEqual((S.totals(), T.whole_log()[-1]["texto"]), ({"whatsapp": 60, "telegram": 0, "mcp": 1}, "v40"))

    def test_mascarar(self):
        self.assertEqual(S.mask("5531999990000"), "+5531•••0000")


# ---------------------------------------------------------------------------------------------------------------
class TestConversationScreen(Base):
    """Conversar com a IA pela tela do CorrerIA: a mesma ponte, com a conversa de quem está na tela (o login do HA)."""
    ANA = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}

    def setUp(self):
        super().setUp()
        self.addCleanup(S._write_screen, "u-ana", [])
        self.addCleanup(S._write_screen, "_", [])

    def test_quem_esta_na_tela(self):
        self.assertEqual(S.screen_person(self.ANA), ({"id": "person.ana", "nome": "Ana"}, "u-ana"), "a pessoa ligada ao login")
        self.assertEqual(S.screen_person({"X-Remote-User-Id": "u-x", "X-Remote-User-Name": "visita"}), ({"id": "", "nome": "visita"}, "u-x"))
        self.assertEqual(S.screen_person({}), ({"id": "", "nome": "Você"}, "_"))

    def test_ola_com_o_primeiro_nome(self):
        self.assertEqual(S.screen_hello(self.ANA), "Ana", "a pessoa ligada ao login")
        self.assertEqual(S.screen_hello({"X-Remote-User-Id": "u-x", "X-Remote-User-Display-Name": "Carla  Souza"}), "Carla", "sem pessoa: o nome do login")
        self.assertEqual(S.screen_hello({"X-Remote-User-Id": "u-x", "X-Remote-User-Name": "visita"}), "visita")
        self.assertEqual(S.screen_hello({}), "", "sem login: sem o Olá (nunca \"Olá, Você\")")
        accented = {"X-Remote-User-Id": "u-x", "X-Remote-User-Display-Name": "José Souza".encode().decode("latin-1")}
        self.assertEqual((S.screen_hello(accented), S.screen_person(accented)[0]["nome"]), ("José", "José Souza"), "o Ingress manda em UTF-8: aparecia «JosÃ©»")

    def test_pergunta_e_resposta_ficam_guardadas(self):
        self.configure()
        person, key = S.screen_person(self.ANA)
        r = S.talk({"texto": "Quanto gastei?"}, person, key)
        self.assertEqual([(m["papel"], m["texto"], m.get("app")) for m in r["mensagens"]],
                         [("eu", "Quanto gastei?", None), ("ia", "Resposta para *Ana*: Quanto gastei?", "GerencIA")])
        c = self.gerencia.requests[0][3]
        self.assertEqual((c["canal"], c["pessoa"], c["historico"]), ("correria", {"id": "person.ana", "nome": "Ana"}, []))
        S.talk({"texto": "e ontem?"}, person, key)
        self.assertEqual([m["texto"] for m in self.gerencia.requests[1][3]["historico"]], ["Quanto gastei?", "Resposta para *Ana*: Quanto gastei?"])
        self.assertEqual(len(S.conversation_screen("u-ana")), 4)
        self.assertEqual(S.conversation_screen("_"), [], "cada login a sua")
        self.assertEqual(self.meta.requests, [], "a conversa da tela não passa pela Meta")

    def test_trocar_de_conversa_enquanto_a_ia_pensa(self):
        """A revisão: a resposta vai para a conversa em que a pergunta foi feita. Antes, abrir outra conversa (ou a Nova
        conversa) enquanto a IA pensava punha a conversa de antes, com a resposta, por cima da que a pessoa abriu."""
        self.configure()
        person, key = S.screen_person(self.ANA)
        S.talk({"texto": "Conversa A"}, person, key)
        a = S.opened_conversation(key)
        S.new_conversation(key)
        S.talk({"texto": "Conversa B"}, person, key)
        b = S.opened_conversation(key)
        real = S.APPS.ask

        def in_middle(make):
            def f(*args, **kw):
                make()  # a pessoa mexe na tela enquanto o app responde
                return real(*args, **kw)
            return f

        def me(cid):
            conv = {x["id"]: x for x in T.screen_chats(key)["lista"]}
            return [m["texto"] for m in conv[cid]["mensagens"] if m["papel"] == "eu"]

        with mock.patch.object(S.APPS, "ask", side_effect=in_middle(lambda: S.open_conversation(key, a))):
            r = S.talk({"texto": "e em B?"}, person, key)
        self.assertEqual((r["conversa"], [m["texto"] for m in r["mensagens"] if m["papel"] == "eu"]), (b, ["Conversa B", "e em B?"]))
        self.assertEqual((me(a), me(b)), (["Conversa A"], ["Conversa B", "e em B?"]), "a A fica como estava")
        self.assertEqual(S.opened_conversation(key), a, "a aberta continua a que a pessoa abriu")
        S.new_conversation(key)
        with mock.patch.object(S.APPS, "ask", side_effect=in_middle(lambda: S.open_conversation(key, b))):
            r = S.talk({"texto": "Conversa C"}, person, key)
        c = r["conversa"]
        self.assertNotIn(c, (a, b, None))
        self.assertEqual((me(c), me(b), S.opened_conversation(key)), (["Conversa C"], ["Conversa B", "e em B?"], b),
                         "a nova vira uma conversa da lista, sem abrir por cima da B")
        with mock.patch.object(S.APPS, "ask", side_effect=in_middle(lambda: S.delete_conversation(key, b))):
            r = S.talk({"texto": "e agora?"}, person, key)
        self.assertIsNone(r["conversa"])
        self.assertNotIn(b, [x["id"] for x in S.conversations_screen(key)["conversas"]], "a apagada no meio fica apagada")
        self.assertEqual([x["id"] for x in S.conversations_screen(key)["conversas"]], [c, a])

    def test_foto_ou_pdf(self):
        self.configure()
        person, key = S.screen_person(self.ANA)
        r = S.talk({"texto": "", "anexo": {"nome": "nota.jpg", "b64": "data:image/jpeg;base64,/9j/"}}, person, key)
        c = self.gerencia.requests[0][3]
        self.assertEqual(c["anexo"], {"tipo": "image/jpeg", "nome": "nota.jpg", "b64": "data:image/jpeg;base64,/9j/"})
        self.assertEqual(r["mensagens"][0]["anexo"], "nota.jpg")
        r = S.talk({"anexo": {"nome": "x.zip", "b64": "data:application/zip;base64,UEs="}}, person, key)
        self.assertEqual(r["mensagens"][-1]["texto"], S.CANNOT_READ)
        with mock.patch.object(S.answer, "file_mb", lambda c: 0):
            with self.assertRaisesRegex(ValueError, "passa de 0 MB"):
                S.talk({"anexo": {"b64": "data:image/jpeg;base64,/9j/4AAQSkZJRg=="}}, person, key)

    def test_1_101_varios_arquivos_pela_rota(self):
        """O app que lê vários pela rota (anexos_max, o GerencIA 1.133.0) recebe todos; o de antes lê o primeiro, e a resposta diz."""
        self.configure()
        person, key = S.screen_person(self.ANA)
        photos = [{"nome": f"nota{n}.jpg", "b64": "data:image/jpeg;base64,/9j/"} for n in (1, 2)]
        r = S.talk({"texto": "quanto deu?", "anexos": photos}, person, key)
        self.assertNotIn("anexos", self.gerencia.requests[-1][3])
        self.assertIn("(O GerencIA leu só o primeiro arquivo. Mande os outros um de cada vez.)", r["mensagens"][-1]["texto"])
        file = os.path.join(S.SHARE_DIR, "gerencia", "correria.json")
        with open(file) as f:
            j = json.load(f)
        j["anexos_max"] = 6
        with open(file, "w") as f:
            json.dump(j, f)
        S.APPS._when = 0
        r = S.talk({"texto": "quanto deu?", "anexos": photos}, person, key)
        self.assertEqual([a["nome"] for a in self.gerencia.requests[-1][3]["anexos"]], ["nota1.jpg", "nota2.jpg"])
        self.assertNotIn("leu", r["mensagens"][-1]["texto"])
        j["anexos_max"] = 2
        with open(file, "w") as f:
            json.dump(j, f)
        S.APPS._when = 0
        r = S.talk({"texto": "quanto deu?", "anexos": photos + [dict(photos[0], nome="nota3.jpg")]}, person, key)
        self.assertIn("(O GerencIA leu os 2 primeiros arquivos. Mande os outros depois.)", r["mensagens"][-1]["texto"])

    def test_sem_app_e_erros(self):
        person, key = S.screen_person({})
        self.assertEqual(S.talk({"texto": "oi"}, person, key)["mensagens"][-1]["texto"], S.NO_APP)
        with self.assertRaisesRegex(ValueError, "Escreva uma mensagem."):
            S.talk({"texto": " "}, person, key)
        self.configure(people_list=False)
        self.gerencia.route_list["/api/integracao/conversa"] = (400, {"erro": "A IA está desligada."})
        self.assertEqual(S.talk({"texto": "oi"}, person, key)["mensagens"][-1]["texto"], "Não consegui falar com o GerencIA agora. A IA está desligada.")

    def test_guarda_todas_e_nao_atrapalha_o_resto(self):
        self.configure()
        S.record("recebida", "Ana", "do WhatsApp")
        with mock.patch.object(S, "PAGE", 4):
            for n in range(3):
                r = S.talk({"texto": f"pergunta {n}"}, {"id": "", "nome": "Ana"}, "u-ana")
        self.assertEqual(([m["texto"] for m in r["mensagens"] if m["papel"] == "eu"], r["anteriores"]), (["pergunta 1", "pergunta 2"], 2), "a tela recebe o fim, e sabe quantas há antes")
        self.assertEqual([m["texto"] for m in S.conversation_screen("u-ana") if m["papel"] == "eu"], ["pergunta 0", "pergunta 1", "pergunta 2"])
        S.record("recebida", "Ana", "outra")
        self.assertEqual(len(S.conversation_screen("u-ana")), 6, "gravar o registro do WhatsApp não apaga a conversa da tela")
        self.assertEqual(T.whole_log()[1]["texto"], "do WhatsApp")


class TestConversationList(Base):
    """As conversas da tela, como nos chats de sempre: a nova começa vazia, a anterior fica na lista, abrir e apagar."""
    ANA = "u-ana"

    def setUp(self):
        super().setUp()
        T.clear_conversations(S)

    def speak(self, *texts):
        for t in texts:
            item_list = S.conversation_screen(self.ANA) + [{"papel": "eu", "texto": t, "em": S.now_iso()}, {"papel": "ia", "texto": "ok", "em": S.now_iso()}]
            S._write_screen(self.ANA, item_list)

    def test_nova_abrir_apagar(self):
        self.speak("Quanto gastei no mercado?\nem outubro", "e em setembro?")
        self.assertEqual([(x["titulo"], x["mensagens"], x["aberta"]) for x in S.conversations_screen(self.ANA)["conversas"]], [("Quanto gastei no mercado?", 4, True)],
                         "o nome é a primeira pergunta (a primeira linha)")
        S.store_pending("tela:" + self.ANA, [{"ferramenta": "gerencia_lancar", "argumentos": {}}])
        r = S.new_conversation(self.ANA)
        self.assertEqual((r["mensagens"], r["conversa"], S.conversation_screen(self.ANA)), ([], None, []))
        self.assertIsNone(S.grab_pending("tela:" + self.ANA), "a mudança esperando o sim sai")
        self.assertEqual(len(S.conversations_screen(self.ANA)["conversas"]), 1, "a nova só entra na lista com a primeira mensagem")
        self.speak("Lança 20 de padaria")
        item_list = S.conversations_screen(self.ANA)["conversas"]
        self.assertEqual([(x["titulo"], x["aberta"]) for x in item_list], [("Lança 20 de padaria", True), ("Quanto gastei no mercado?", False)])
        r = S.open_conversation(self.ANA, item_list[1]["id"])
        self.assertEqual((len(r["mensagens"]), r["conversa"]), (4, item_list[1]["id"]))
        self.speak("e em agosto?")
        self.assertEqual(S.conversations_screen(self.ANA)["conversas"][0]["titulo"], "Quanto gastei no mercado?", "a que recebeu mensagem sobe")
        r = S.delete_conversation(self.ANA, item_list[1]["id"])
        self.assertEqual((r["mensagens"], r["conversa"], [x["titulo"] for x in r["conversas"]]), ([], None, ["Lança 20 de padaria"]),
                         "apagar a aberta: fica uma nova, vazia")
        with self.assertRaisesRegex(ValueError, "não existe mais"):
            S.open_conversation(self.ANA, item_list[1]["id"])
        self.assertEqual(S.conversations_screen("_")["conversas"], [], "cada login a sua")

    def test_apagar_e_desfazer(self):
        """A conversa apagada há pouco volta, com as mensagens, e a
        aberta volta aberta (se nenhuma outra abriu depois). Apagar outra não mexe na aberta, nem na ronda dela."""
        self.addCleanup(S._DELETED_ONES_F.clear)
        self.addCleanup(S.ACTIVE_ROUNDS.clear)
        self.speak("Quanto gastei?")
        S.new_conversation(self.ANA)
        self.speak("Lança 20 de padaria")
        opened, another = [x["id"] for x in S.conversations_screen(self.ANA)["conversas"]]
        S.ACTIVE_ROUNDS[self.ANA] = {"id": "casa"}
        S.store_pending("tela:" + self.ANA, [{"ferramenta": "gerencia_lancar", "argumentos": {}}])
        r = S.delete_conversation(self.ANA, another)
        self.assertEqual((r["conversa"], len(r["mensagens"]), [x["id"] for x in r["conversas"]]), (opened, 2, [opened]))
        self.assertTrue(self.ANA in S.ACTIVE_ROUNDS and S.grab_pending("tela:" + self.ANA), "a ronda e o Sim são da aberta: ficam")
        r = S.undo_delete(self.ANA, another)
        self.assertEqual((r["conversa"], [x["id"] for x in r["conversas"]]), (opened, [opened, another]), "de volta na lista, no lugar dela")
        with self.assertRaisesRegex(ValueError, "não existe mais"):
            S.undo_delete(self.ANA, another)  # uma vez só
        r = S.delete_conversation(self.ANA, opened)
        self.assertEqual((r["conversa"], self.ANA in S.ACTIVE_ROUNDS), (None, False), "a aberta: a ronda acaba")
        with self.assertRaisesRegex(ValueError, "não existe mais"):
            S.undo_delete("u-beto", opened)  # cada login a sua
        r = S.undo_delete(self.ANA, opened)
        self.assertEqual((r["conversa"], [m["texto"] for m in r["mensagens"]]), (opened, ["Lança 20 de padaria", "ok"]), "aberta de novo, com as mensagens")
        # com outra aberta no meio, volta só para a lista
        S.delete_conversation(self.ANA, opened)
        S.open_conversation(self.ANA, another)
        self.assertEqual(S.undo_delete(self.ANA, opened)["conversa"], another)
        # passado o tempo, não volta
        S.delete_conversation(self.ANA, another)
        with mock.patch.object(S.time, "time", return_value=time.time() + S.UNDO_DELETE + 1), self.assertRaisesRegex(ValueError, "não existe mais"):
            S.undo_delete(self.ANA, another)

    def test_conversas_tela_com_busca(self):
        """A busca olha o nome e as mensagens, sem acento nem maiúscula, e devolve o trecho da mensagem achada."""
        self.speak("Quanto gastei no mercado?")
        S.new_conversation(self.ANA)
        S._write_screen(self.ANA, [{"papel": "eu", "texto": "Tarefas da semana"},
                                  {"papel": "ia", "texto": "Você tem quatro tarefas para esta semana: trocar o filtro da geladeira da cozinha, pagar o condomínio do prédio e levar o cachorro ao veterinário na quinta."}])
        self.assertEqual(len(S.conversations_screen(self.ANA, "")["conversas"]), 2, "sem a busca, todas")
        found = S.conversations_screen(self.ANA, "  VETERINARIO ")["conversas"]
        self.assertEqual([x["titulo"] for x in found], ["Tarefas da semana"])
        self.assertIn("veterinário", found[0]["trecho"])
        self.assertTrue(found[0]["trecho"].startswith("…") and found[0]["trecho"].endswith("quinta."), found[0]["trecho"])
        by_name = S.conversations_screen(self.ANA, "mercado")["conversas"]
        self.assertEqual([(x["titulo"], x.get("trecho")) for x in by_name], [("Quanto gastei no mercado?", "Quanto gastei no mercado?")])
        self.assertEqual(S.conversations_screen(self.ANA, "padaria")["conversas"], [])
        self.assertEqual(S._excerpt("**Conta de luz**: R$ 230", "luz"), "Conta de luz: R$ 230", "sem as marcas")
        self.assertEqual(S._excerpt("nada aqui", "xyz"), "")
        # As palavras em qualquer ordem, na mesma mensagem ou no nome; o trecho em volta da primeira que aparece
        for q in ("filtro trocar", "cozinha  FILTRO", "condominio quinta"):
            self.assertEqual([x["titulo"] for x in S.conversations_screen(self.ANA, q)["conversas"]], ["Tarefas da semana"], q)
        self.assertIn("trocar o filtro", S.conversations_screen(self.ANA, "geladeira trocar")["conversas"][0]["trecho"])
        self.assertEqual([x["titulo"] for x in S.conversations_screen(self.ANA, "mercado gastei")["conversas"]], ["Quanto gastei no mercado?"])
        self.assertEqual(S.conversations_screen(self.ANA, "filtro padaria")["conversas"], [], "falta uma das palavras")
        self.assertEqual(S.conversations_screen(self.ANA, "filtro mercado")["conversas"], [], "cada uma numa conversa")
        self.assertEqual(S._excerpt("a chave da casa", "casa chave"), "a chave da casa")
        self.assertEqual(S._excerpt("a chave da casa", ""), "a chave da casa")
        T.put_screen_chats(self.ANA, [{"id": "c1", "titulo": "Só no nome", "atualizada": S.now_iso(), "mensagens": [{"papel": "eu", "texto": "oi"}]}])
        self.assertEqual([(x["titulo"], "trecho" in x) for x in S.conversations_screen(self.ANA, "nome")["conversas"]], [("Só no nome", False)], "achada pelo nome, sem trecho")
        self.assertEqual([(x["titulo"], "trecho" in x) for x in S.conversations_screen(self.ANA, "nome so")["conversas"]], [("Só no nome", False)], "no nome, em qualquer ordem")

    def test_titulos(self):
        self.assertEqual(S.title_of([{"papel": "eu", "texto": "x" * 80}]), "x" * 59 + "…")
        self.assertEqual(S.title_of([{"papel": "eu", "texto": "", "anexo": "nota.jpg"}]), "nota.jpg")
        self.assertEqual(S.title_of([{"papel": "ia", "texto": "oi"}]), "Conversa")

    def test_todas_as_conversas_e_todas_as_mensagens_ficam(self):
        """Com o prazo escolhido em Opções, nenhuma sai pelo número: a tela recebe as mais recentes, diz quantas há e pede o resto."""
        for n in range(70):
            S.new_conversation(self.ANA)
            S._write_screen(self.ANA, [{"papel": "eu", "texto": f"pergunta {n}"}])
        page = S.conversations_screen(self.ANA)
        self.assertEqual((page["total"], len(page["conversas"]), page["conversas"][0]["titulo"]), (70, S.LIST_PAGE, "pergunta 69"))
        whole = S.conversations_screen(self.ANA, how_many=120)["conversas"]
        self.assertEqual((len(whole), whole[-1]["titulo"]), (70, "pergunta 0"), "a mais velha continua lá")
        cid = S.open_conversation(self.ANA, whole[-1]["id"])["conversa"]
        for n in range(55):
            page = S._append_screen(self.ANA, cid, [{"papel": "eu", "texto": f"p{n}"}, {"papel": "ia", "texto": f"r{n}"}])
        self.assertEqual((len(page["mensagens"]), page["mensagens"][-1]["texto"], page["anteriores"]), (S.PAGE, "r54", 111 - S.PAGE))
        before = S.earlier_messages(self.ANA, cid, page["anteriores"])
        self.assertEqual((len(before["mensagens"]), before["anteriores"], before["mensagens"][-1]["texto"]), (S.PAGE, 31, "r34"))
        first = S.earlier_messages(self.ANA, cid, before["anteriores"])
        self.assertEqual((len(first["mensagens"]), first["anteriores"], first["mensagens"][0]["texto"]), (31, 0, "pergunta 0"), "a primeira mensagem também")
        self.assertEqual(len(S.conversation_page(self.ANA, cid, 31)["mensagens"]), 80, "quem está lendo as antigas continua com elas")
        with self.assertRaisesRegex(ValueError, "não existe mais"):
            S.earlier_messages("u-beto", cid, 40)

    def test_a_vizinha_na_lista(self):
        for t in ("velha", "do meio", "nova"):
            S.new_conversation(self.ANA)
            S._write_screen(self.ANA, [{"papel": "eu", "texto": t}])
        new, middle, stale = (x["id"] for x in S.conversations_screen(self.ANA)["conversas"])
        self.assertEqual(S.open_conversation(self.ANA, "", 1)["conversa"], new, "a conversa nova vem antes de todas")
        self.assertEqual(S.open_conversation(self.ANA, new, 1)["conversa"], middle)
        self.assertEqual((S.open_conversation(self.ANA, new, -1), S.open_conversation(self.ANA, stale, 1)), ({"fim": True},) * 2)
        self.assertEqual(S.opened_conversation(self.ANA), middle, "sem vizinha, fica onde estava")

    def test_a_ronda_so_acaba_quando_a_conversa_troca(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        for t in ("velha", "nova"):
            S.new_conversation(self.ANA)
            S._write_screen(self.ANA, [{"papel": "eu", "texto": t}])
        cid = S.opened_conversation(self.ANA)
        step = lambda d: json.loads(request_url(f"http://127.0.0.1:{srv.server_address[1]}/api/conversa/abrir", "POST", {"id": cid, "passo": d}, {"X-Remote-User-Id": self.ANA})[1])
        with mock.patch.object(S, "leave_round") as leave:
            self.assertEqual((step(-1), leave.called), ({"fim": True}, False), "arrastar no fim da lista não tira a pessoa da ronda")
            self.assertEqual((step(1)["mensagens"][0]["texto"], leave.called), ("velha", True))

    def test_a_busca_para_quando_enche_a_tela(self):
        for n in range(4):
            S.new_conversation(self.ANA)
            S._write_screen(self.ANA, [{"papel": "eu", "texto": f"o café número {n}"}])
        with mock.patch.object(S, "LIST_PAGE", 3):
            r = S.conversations_screen(self.ANA, "CAFE", 0)
            self.assertEqual(([x["titulo"][-1] for x in r["conversas"]], r["mais"]), (["3", "2", "1"], True))
            self.assertEqual(S.conversations_screen(self.ANA, "cafe", 6)["mais"], False)

    def test_apagar_todas_guarda_uma_versao_antes(self):
        S.save_config({"cor": "verde"})
        S._write_screen(self.ANA, [{"papel": "eu", "texto": "a receita da avó"}])
        S.delete_all(self.ANA)
        self.assertEqual(S.conversations_screen(self.ANA)["total"], 0)
        kept = next(x for x in S.backups.list_items(S.VERSIONS_DIR) if x["motivo"] == "antes de apagar conversas")
        S.restore_data("versao", kept["nome"])
        self.assertEqual([x["titulo"] for x in S.conversations_screen(self.ANA)["conversas"]], ["a receita da avó"])

    def test_a_conversa_da_versao_anterior_vira_a_primeira_da_lista(self):
        # as datas relativas a hoje: uma data fixa passa dos 30 dias da limpeza das conversas velhas e o teste vence
        before = datetime.now().replace(microsecond=0) - timedelta(days=2)
        at1, at2 = before.isoformat(), (before + timedelta(seconds=5)).isoformat()
        S.write_file(S.CONVERSATIONS_FILE, json.dumps({"tela": {self.ANA: [{"papel": "eu", "texto": "Quanto gastei?", "em": at1},
                                                                         {"papel": "ia", "texto": "R$ 300", "em": at2}]}}))
        S.move_to_rows()
        item_list = S.conversations_screen(self.ANA)["conversas"]
        self.assertEqual([(x["titulo"], x["aberta"], x["atualizada"]) for x in item_list], [("Quanto gastei?", True, at2)])
        self.assertEqual(S.open_conversation(self.ANA, item_list[0]["id"])["conversa"], item_list[0]["id"], "o mesmo id até gravar")
        self.assertEqual(len(S.conversation_screen(self.ANA)), 2)


# ---------------------------------------------------------------------------------------------------------------
class TestUnread(Base):
    """A mensagem da IA fica como não lida até a tela da pessoa dizer que a mostrou."""
    ANA = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}

    def setUp(self):
        super().setUp()
        clear = lambda: T.clear_conversations(S)
        clear()
        self.addCleanup(clear)

    def ia(self, message, at):
        return {"papel": "ia", "texto": message, "em": at, "app": "CorrerIA", "app_id": "_ia"}

    def test_a_resposta_entra_como_nao_lida(self):
        self.configure()
        person, key = S.screen_person(self.ANA)
        r = S.talk({"texto": "Quanto gastei?"}, person, key)
        self.assertEqual(["nova" in m for m in r["mensagens"]], [False, True], "só a resposta: a pergunta é da pessoa")
        cid = r["conversa"]
        self.assertEqual(S.unread(key), {cid: 1})
        S.talk({"texto": "e ontem?"}, person, key)
        self.assertEqual(S.unread(key), {cid: 2})
        self.assertEqual(S.unread("u-beto"), {}, "cada login as suas")
        self.assertFalse(any("nova" in m for m in self.gerencia.requests[1][3]["historico"]), "a marca não vai para a IA")
        S.new_conversation(key)
        another = S.talk({"texto": "Lança 20 de padaria"}, person, key)["conversa"]
        self.assertEqual(S.unread(key), {cid: 2, another: 1}, "de cada conversa")
        S.delete_conversation(key, cid)
        self.assertEqual(S.unread(key), {another: 1}, "a apagada não conta")

    def test_so_as_que_a_tela_mostrou(self):
        at = S.now_iso()  # todas no mesmo segundo: a marca é de cada mensagem, não a hora
        page = S._append_screen("u-ana", None, [{"papel": "eu", "texto": "Oi", "em": at}, self.ia("Um", at), self.ia("Dois", at), self.ia("Três", at)])
        cid, msgs = page["conversa"], page["mensagens"]
        of_beto = S._append_screen("u-beto", None, [self.ia("Do Beto", at)])["mensagens"]
        brands = [m["nova"] for m in msgs[1:]]
        self.assertEqual(len(set(brands)), 3)
        before = S.conversations_screen("u-ana")["conversas"][0]["atualizada"]
        self.assertEqual(S.read_conversation("u-ana", cid, brands[:2]), {"nao_lidas": {cid: 1}}, "a que chegou depois continua não lida")
        self.assertEqual(["nova" in m for m in S.conversation_screen("u-ana")], [False, False, False, True])
        with mock.patch.object(S, "change_rows", side_effect=AssertionError("gravou à toa")):
            for where, which_ones in (("nao-existe", brands), (cid, []), (cid, None), (cid, "tudo"), (cid, [None, 3])):
                self.assertEqual(S.read_conversation("u-ana", where, which_ones), {"nao_lidas": {cid: 1}})
        self.assertEqual(S.read_conversation("u-ana", cid, brands), {"nao_lidas": {}}, "as já lidas junto não atrapalham")
        self.assertEqual(S.conversations_screen("u-ana")["conversas"][0]["atualizada"], before, "ler não põe a conversa na frente das outras")
        S.read_conversation("u-ana", S.opened_conversation("u-beto"), [of_beto[0]["nova"]])
        self.assertEqual(len(S.unread("u-beto")), 1, "a Ana não lê pelo Beto")

    def test_as_de_antes_contam_como_lidas(self):
        """Quem atualiza não vê um número com tudo o que já conversou."""
        S._write_screen("u-ana", [{"papel": "eu", "texto": "Oi", "em": S.now_iso()}, {"papel": "ia", "texto": "Olá", "em": S.now_iso()}])
        self.assertEqual(S.unread("u-ana"), {})
        S.write_file(S.CONVERSATIONS_FILE, json.dumps({"tela": {"u-ana": [{"papel": "ia", "texto": "Da 0.5.0", "em": S.now_iso()}]}}))
        S.move_to_rows()
        self.assertEqual((S.unread("u-ana"), S.unread("u-x")), ({}, {}), "a lista de antes e quem nunca conversou")

    def test_o_resumo_do_dia_e_a_ronda(self):
        folks = [{"id": "person.ana", "usuario": "u-ana", "celulares": []}, {"id": "person.beto", "usuario": "u-beto", "celulares": []}]
        S.deliver_summary("dia", "Hoje: nada marcado.", folks)
        self.assertEqual([list(S.unread(u).values()) for u in ("u-ana", "u-beto")], [[1], [1]], "o resumo espera na Conversa de cada um")

    def test_pela_tela(self):
        self.configure()
        srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        read = lambda route, method="GET", body=None, hdr=self.ANA: json.loads(request_url(url + route, method, body, hdr)[1])
        cid = read("/api/conversa", "POST", {"texto": "Quanto gastei?"})["conversa"]
        self.assertEqual(read("/api/estado")["nao_lidas"], {cid: 1})
        self.assertEqual(read("/api/estado", hdr={"X-Remote-User-Id": "u-beto"})["nao_lidas"], {}, "o estado é de quem está na tela")
        self.assertNotIn("nao_lidas", read("/api/ia/verificar", "POST", {}), "as outras respostas não levam (a tela guarda à parte)")
        brand = read("/api/conversa")["mensagens"][-1]["nova"]
        self.assertEqual(read("/api/conversa/lida", "POST", {"conversa": cid, "lidas": [brand]}), {"nao_lidas": {}})
        self.assertEqual(read("/api/estado")["nao_lidas"], {})
        self.assertEqual(read("/api/conversa/lida", "POST", {}), {"nao_lidas": {}}, "sem a conversa, nada")


class FakeAI:
    """A IA do Home Assistant de mentira: devolve as respostas da fila (ou um erro) e guarda os pedidos."""

    def __init__(self, *responses):
        self.queue, self.requests = list(responses), []

    def __call__(self, instructions):
        self.requests.append(instructions)
        r = self.queue.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


POST = {"chamar": [{"ferramenta": "gerencia_lancar", "argumentos": {"descricao": "Feira", "valor": 32.5}, "resumo": "Lançar R$ 32,50 de Feira hoje"}]}
RENT = {"chamar": [{"ferramenta": "gerencia_lancar", "argumentos": {"descricao": "Aluguel", "valor": 2500}, "resumo": "Lançar R$ 2.500,00 de Aluguel"}]}


class TestWithTools(Base):
    """Os apps com ferramentas: a IA do Home Assistant lê e propõe; a mudança só acontece com o sim."""

    def setUp(self):
        super().setUp()
        self.configure(app=False)
        self.app = FakeApp("GerencIA")
        self.addCleanup(self.app.close)
        self.app.publish(S.SHARE_DIR, "gerencia")

    def ia(self, *responses, do_research=None, read=None):
        self.fake = FakeAI(*responses)
        p = mock.patch.object(S, "AGENT", S.ia.Agent(S.TOOL_DEF, self.fake, S.log, do_research=do_research, read=read))
        p.start()
        self.addCleanup(p.stop)

    def do_send(self, t, src=ANA_WA):
        n = len(self.meta.texts())
        S.receive(delivery(text(t, src=src, mid="wamid." + secrets.token_hex(4))))
        return self.meta.texts()[n:]

    def test_le_e_responde(self):
        self.ia({"chamar": [{"ferramenta": "gerencia_resumo", "argumentos": {}}]}, {"resposta": "Você tem **3 contas**."})
        self.assertEqual(self.do_send("O que vence?"), [(ANA_WA, "Você tem *3 contas*.")])
        self.assertIn("Quem está conversando: Ana", self.fake.requests[0])
        self.assertEqual(self.app.done[0]["cliente"], "WhatsApp")
        self.assertEqual(self.log()[-1], ("enviada", "Ana", "Você tem *3 contas*."))
        self.assertEqual(T.whole_log()[0]["app"], "GerencIA")

    def test_1_126_a_continuacao_e_o_tamanho_do_pedido(self):
        """A resposta guarda as ferramentas que chamou (no WhatsApp e na tela), a pergunta seguinte as vê, e o tamanho de cada rodada vai para o
        registro e para o Uso da IA (na memória, as últimas 30 perguntas)."""
        S.AI_REQUESTS.clear()
        self.assertIsNone(S.usage_request())
        self.assertIsNone(S.app_state()["uso_pedido"])
        S.note_request({"letras": []})
        self.assertIsNone(S.usage_request(), "sem rodada (a IA simulada), nada a guardar")
        self.ia({"chamar": [{"ferramenta": "gerencia_resumo", "argumentos": {}}]}, {"resposta": "Você tem 3 contas."}, {"resposta": "Ontem, 2."})
        self.do_send("O que vence?")
        self.assertEqual(S.history_log(ANA_WA)[-1]["usou"], [{"ferramenta": "gerencia_resumo", "argumentos": {}}])
        self.do_send("e ontem?")
        self.assertIn("IA [usou: gerencia_resumo {}]: Você tem 3 contas.", self.fake.requests[2])
        self.assertNotIn("usou", S.history_log(ANA_WA)[-1], "a resposta só de texto não chamou nada")
        u = S.usage_request()
        self.assertEqual((u["perguntas"], u["rodadas"]), (2, 1.5))
        self.assertLessEqual(abs(u["tokens"] - u["letras"] / 4), 0.75, "os tokens: as letras ÷ 4 (as letras vêm arredondadas)")
        self.assertEqual(u["ferramentas"], u["todas"], "um app só: o catálogo cabe e vai inteiro")
        self.assertEqual(S.app_state()["uso_pedido"], u)
        person, key = S.screen_person({"X-Remote-User-Id": "u-ana"})
        self.addCleanup(S._write_screen, "u-ana", [])
        self.ia({"chamar": [{"ferramenta": "gerencia_resumo", "argumentos": {"mes": "2026-11"}}]}, {"resposta": "Três contas."}, {"resposta": "Duas."})
        r = S.talk({"texto": "O que vence?"}, person, key)
        self.assertEqual(r["mensagens"][-1]["usou"], [{"ferramenta": "gerencia_resumo", "argumentos": {"mes": "2026-11"}}])
        S.talk({"texto": "e em dezembro?"}, person, key)
        self.assertIn('IA (GerencIA) [usou: gerencia_resumo {"mes":"2026-11"}]: Três contas.', self.fake.requests[2])
        with mock.patch.object(S.AGENT, "answer", side_effect=S.ia.AiError(S.apps.OFFLINE, "503 UNAVAILABLE: The model is overloaded.")):
            S.talk({"texto": "e agora?"}, person, key)
        self.assertEqual(S.usage_request()["perguntas"], 4, "o erro da IA não conta pedido sem rodada")

    def test_mudar_so_com_o_sim(self):
        self.ia(POST)
        r = self.do_send("lança 32,50 de feira")
        self.assertEqual(r[0][1], "Vou fazer isto:\n- Lançar R$ 32,50 de Feira hoje\n\nToque em *Sim* para confirmar.")
        code_id = S.pending_id("wa:" + S.whatsapp.canonical(ANA_WA))
        self.assertEqual(self.meta.buttons(), [[(f"sim:{code_id}", "Sim"), (f"nao:{code_id}", "Não")]], "1.10.0: o Sim e o Não em botões; 1.158.0: com o código da mudança")
        self.assertEqual(self.app.done, [])
        r = self.do_send("Sim!")
        self.assertEqual(r[0][1], "Feito!\n- Lançado: Feira · R$ 32.5.", "1.75.0: sem o id, que é para a IA")
        f = self.app.done[-1]
        self.assertEqual((f["nome"], f["argumentos"], f["pessoa"], f["cliente"]), ("lancar", {"descricao": "Feira", "valor": 32.5}, {"id": "person.ana", "nome": "Ana"}, "WhatsApp"))
        self.assertEqual(S.read_conversations()["pendentes"], {}, "vale uma vez só")
        self.ia({"resposta": "Sim o quê?"})
        self.assertEqual(self.do_send("sim")[0][1], "Sim o quê?", "sem nada esperando, sim é só uma mensagem")

    def test_o_sim_vale_so_para_a_mudanca_que_a_pessoa_leu(self):
        """A mesma pessoa em duas telas (a TV da sala e o celular): o Sim embaixo da feira não lança o aluguel, pedido depois na outra; a conversa
        volta com a mudança de agora e o aviso, e nada é feito nem escrito."""
        ana = {"id": "person.ana", "nome": "Ana"}
        self.addCleanup(S._write_screen, "u-ana", [])
        self.ia(POST, RENT)
        fair = S.talk({"texto": "lança 32,50 de feira"}, ana, "u-ana")["mensagens"][-1]
        rent_fee = S.talk({"texto": "lança 2500 de aluguel"}, ana, "u-ana")["mensagens"][-1]
        self.assertNotEqual(fair["mudanca"], rent_fee["mudanca"])
        for t in ("Sim", "Não"):
            r = S.talk({"texto": t, "mudanca": fair["mudanca"]}, ana, "u-ana")
            self.assertEqual((r["aviso"], r["mensagens"][-1]["mudanca"], len(r["mensagens"])), ("Essa mudança já foi trocada por outra. Confira a de agora.", rent_fee["mudanca"], 4))
        self.assertEqual(self.app.done, [])
        r = S.talk({"texto": "Sim", "mudanca": rent_fee["mudanca"]}, ana, "u-ana")
        self.assertNotIn("aviso", r)
        self.assertEqual([f["argumentos"]["descricao"] for f in self.app.done], ["Aluguel"])
        r = S.talk({"texto": "Sim", "mudanca": rent_fee["mudanca"]}, ana, "u-ana")  # a outra tela, que ainda mostra o Sim
        self.assertEqual((r["aviso"], len(self.app.done), len(r["mensagens"])), ("Essa mudança não espera mais o Sim. Veja como ficou.", 1, 6))
        # no meio do caminho, na hora de pegar: a que espera é outra, e ela fica
        code_id = S.store_pending("tela:u-ana", [{"ferramenta": "gerencia_lancar", "argumentos": {}}])
        self.assertIsNone(S.grab_pending("tela:u-ana", "outra"))
        self.assertEqual(S.pending_id("tela:u-ana"), code_id)

    def test_o_botao_de_uma_mensagem_antiga_do_whatsapp(self):
        """No WhatsApp os botões de uma mensagem antiga continuam lá: o Sim da feira não lança o aluguel."""
        def play(bid):
            n = len(self.meta.texts())
            m = {**text("", mid="wamid." + secrets.token_hex(4)), "type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": bid, "title": "Sim"}}}
            S.receive(delivery(m))
            return [t for _, t in self.meta.texts()[n:]]
        self.ia(POST, RENT)
        self.do_send("lança 32,50 de feira")
        self.do_send("lança 2500 de aluguel")
        fair, rent_fee = [b[0][0] for b in self.meta.buttons()[-2:]]
        self.assertEqual(play(fair), ["Essa mudança já foi trocada por outra. Confira a de agora."])
        self.assertEqual(self.app.done, [])
        self.assertTrue(play(rent_fee)[0].startswith("Feito!"))
        self.assertEqual([f["argumentos"]["descricao"] for f in self.app.done], ["Aluguel"])

    # ---- A foto que a pessoa mandou vai para a ferramenta que recebe foto (uma tarefa do ResolvIA)
    PHOTO_TOOL = [{"nome": "tarefas", "titulo": "Tarefas", "descricao": "As tarefas.", "entrada": {"type": "object", "properties": {}}, "grava": False},
                 {"nome": "anexar_foto", "titulo": "Pôr a foto na tarefa", "descricao": "Guarda a foto numa tarefa.",
                  "entrada": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}, "grava": True, "anexo": ["image/jpeg"]}]

    def resolvia(self):
        app = FakeApp("ResolvIA", tools=self.PHOTO_TOOL)
        self.addCleanup(app.close)
        normal = app.route_list["/api/integracao/ferramentas"]

        def route(h, c):
            if h.command != "GET" and h.headers.get("Authorization") == f"Bearer {app.key}" and c.get("nome") == "anexar_foto":
                app.done.append(c)
                return (200, {"texto": "Foto guardada em Arrumar o piso (Casa): agora tem 1 foto."}) if c.get("anexo") else (400, {"erro": "Falta a foto."})
            return normal(h, c)
        app.route_list["/api/integracao/ferramentas"] = route
        os.makedirs(os.path.join(S.SHARE_DIR, "resolvia"), exist_ok=True)
        with open(os.path.join(S.SHARE_DIR, "resolvia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "resolvia", "nome": "ResolvIA", "assunto": "listas de tarefas da casa", "url": app.url, "chave": app.key,
                       "versao": "2.82.0", "ferramentas": "/api/integracao/ferramentas"}, f)
        return app

    def test_foto_para_uma_tarefa_pela_tela(self):
        rv = self.resolvia()
        self.addCleanup(S.PHOTOS.clear)
        person, key = {"id": "person.ana", "nome": "Ana"}, "u-ana"
        attach = {"chamar": [{"ferramenta": "resolvia_anexar_foto", "argumentos": {"id": "todo.casa:u1"}, "resumo": "Pôr a foto em Arrumar o piso"}]}
        self.ia(attach)
        photo = "data:image/jpeg;base64,/9j/LWZvdG8="
        mini = "data:image/jpeg;base64,/9j/bWluaQ=="
        r = S.talk({"texto": "põe essa foto na tarefa de arrumar o piso", "anexo": {"nome": "piso.jpg", "b64": photo, "mini": mini}}, person, key)
        last = r["mensagens"][-1]
        # A miniatura que a tela fez fica na mensagem, e a resposta que usa o arquivo diz qual
        self.assertEqual((r["mensagens"][-2]["mini"], last["arquivo"]), (mini, "piso.jpg"))
        self.assertIn("Pôr a foto em Arrumar o piso", last["texto"])
        self.assertTrue(last.get("confirmar"), "espera o sim")
        self.assertIn("A pessoa mandou um arquivo há pouco (piso.jpg, foto JPG). Você não vê o arquivo e não pode adivinhar o que há nele.", self.fake.requests[0])
        self.assertIn("resolvia_anexar_foto | grava | ResolvIA: Guarda a foto numa tarefa.", self.fake.requests[0])
        self.assertIn("recebe o arquivo que a pessoa mandou (foto JPG; não vai nos argumentos", self.fake.requests[0])
        self.assertEqual(rv.done, [], "nada antes do sim")
        r = S.talk({"texto": "sim"}, person, key)
        self.assertIn("Foto guardada em Arrumar o piso (Casa): agora tem 1 foto.", r["mensagens"][-1]["texto"])
        self.assertEqual(r["mensagens"][-1]["arquivo"], "piso.jpg")
        self.assertNotIn("mini", rv.done[-1]["anexo"], "a miniatura não vai para o app")
        for bad in ("data:image/png;base64,AAAA", "javascript:alert(1)", "data:image/jpeg;base64," + "A" * 20000):
            self.ia({"resposta": "Certo."})
            m = S.talk({"texto": "tarefa nova com foto", "anexo": {"nome": "x.jpg", "b64": photo, "mini": bad}}, person, key)["mensagens"][-2]
            self.assertNotIn("mini", m)
        S.PHOTOS.clear()
        f = rv.done[-1]
        self.assertEqual((f["nome"], f["argumentos"], f["anexo"]), ("anexar_foto", {"id": "todo.casa:u1"}, {"tipo": "image/jpeg", "nome": "piso.jpg", "b64": photo}))
        self.assertIsNone(S.photo_of("tela:" + key), "a foto foi para o lugar dela: não vai duas vezes")
        # sem foto à mão, a ferramenta não chega ao app e a resposta diz o que falta
        self.ia(attach)
        S.talk({"texto": "põe a foto na tarefa do piso"}, person, key)
        n = len(rv.done)
        r = S.talk({"texto": "sim"}, person, key)
        self.assertIn("Não deu: Pôr a foto em Arrumar o piso. Falta o arquivo", r["mensagens"][-1]["texto"])
        self.assertEqual(len(rv.done), n)
        self.assertNotIn("A pessoa mandou um arquivo", self.fake.requests[-1])
        # as ferramentas que recebem foto não aparecem para as IAs conectadas (por lá não há como mandar a foto)
        names = [t["name"] for t in S.mcp.Server(S.TOOL_DEF, "9.9.9", "base").handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {})["result"]["tools"]]
        self.assertNotIn("resolvia_anexar_foto", names)
        self.assertIn("resolvia_tarefas", names)

    def test_a_ferramenta_de_ler_recebe_o_arquivo_na_hora_e_ele_continua_a_mao(self):
        """Uma ferramenta de LEITURA que recebe o arquivo (<app>_read_file: a IA do app lê a foto ou o PDF): roda na hora, com o arquivo, e ele
        fica à mão para a gravação seguinte. O tipo que a ferramenta não recebe é dito."""
        app = FakeApp("CronologIA", tools=[
            {"nome": "ler_arquivo", "titulo": "Ler foto ou PDF", "descricao": "Lê o arquivo.", "entrada": {"type": "object", "properties": {}}, "grava": False,
             "anexo": ["image/jpeg", "application/pdf"]}])
        self.addCleanup(app.close)
        seen_items = []

        def route(h, c):
            if h.command == "GET":
                return 200, {"instrucoes": "", "ferramentas": app.routes_list}
            seen_items.append(c)
            return 200, {"texto": "No arquivo há 1 compromisso:\n- Festa da Lia · 2026-12-05 15:00"}
        app.routes_list = [{"nome": "ler_arquivo", "titulo": "Ler foto ou PDF", "descricao": "Lê o arquivo.", "entrada": {"type": "object", "properties": {}}, "grava": False,
                            "anexo": ["image/jpeg", "application/pdf"]}]
        app.route_list["/api/integracao/ferramentas"] = route
        app.publish(S.SHARE_DIR, "cronologia")
        self.addCleanup(S.PHOTOS.clear)
        person, key = {"id": "person.ana", "nome": "Ana"}, "u-ana"
        self.ia({"chamar": [{"ferramenta": "cronologia_ler_arquivo", "argumentos": {}}]}, {"resposta": "Achei a Festa da Lia, dia 5 às 15h. Ponho na agenda?"})
        pdf = "data:application/pdf;base64,JVBERi0="
        r = S.talk({"texto": "põe esse convite na agenda", "anexo": {"nome": "convite.pdf", "b64": pdf}}, person, key)
        self.assertEqual(r["mensagens"][-1]["texto"], "Achei a Festa da Lia, dia 5 às 15h. Ponho na agenda?")
        self.assertEqual(seen_items[0]["anexo"], {"tipo": "application/pdf", "nome": "convite.pdf", "b64": pdf}, "a leitura recebe o arquivo, fora dos argumentos")
        self.assertIn("A pessoa mandou um arquivo há pouco (convite.pdf, PDF).", self.fake.requests[0])
        self.assertIn("recebe o arquivo que a pessoa mandou (foto JPG, PDF;", self.fake.requests[0])
        self.assertIn("Festa da Lia · 2026-12-05 15:00", self.fake.requests[1], "o que o app leu volta para a IA")
        self.assertTrue(S.photo_of("tela:" + key), "depois de lido, o arquivo continua à mão")
        # um tipo que a ferramenta não recebe: não chega ao app e a IA fica sabendo
        S.store_photo("tela:" + key, {"tipo": "image/heic", "nome": "f.heic", "b64": "data:image/heic;base64,AAAA"})
        f = next(x for x in S.TOOL_DEF.every_one() if x["id"] == "cronologia_ler_arquivo")
        self.assertEqual(S.TOOL_DEF.use(f, {}, person, "CorrerIA", attachment=S.photo_of("tela:" + key)),
                         ("Esta ferramenta não recebe esse tipo de arquivo (image/heic); recebe: image/jpeg, application/pdf. Diga isso à pessoa.", True))
        self.assertEqual(len(seen_items), 1)

    def test_foto_de_conta_continua_indo_para_quem_le(self):
        self.resolvia()
        self.addCleanup(S.PHOTOS.clear)
        self.app.publish(S.SHARE_DIR, "gerencia", route="/api/integracao/conversa")
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), encoding="utf-8") as f:
            j = json.load(f)
        j.update(anexos=["image/jpeg"], assunto="finanças da casa: contas e faturas")
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump(j, f)
        S.APPS._cache = None if hasattr(S.APPS, "_cache") else None
        self.app.route_list["/api/integracao/conversa"] = (200, {"resposta": "Li a fatura."})
        self.assertFalse(S.photo_for_tool("quanto deu essa fatura?", "image/jpeg"), "fala de conta: vai para quem lê a foto")
        self.assertFalse(S.photo_for_tool("", "image/jpeg"), "sem legenda: para quem lê")
        self.assertTrue(S.photo_for_tool("põe na tarefa do piso", "image/jpeg"), "fala de tarefa: para a ferramenta")
        self.assertFalse(S.photo_for_tool("põe na tarefa", "application/pdf"), "um PDF nenhuma ferramenta recebe")
        # O «para» do assunto de quem lê não conta; o nome de um app que recebe a foto, sim
        j.update(assunto="finanças da casa: contas a pagar e as faturas que chegam por e-mail para conferir")
        with open(os.path.join(S.SHARE_DIR, "gerencia", "correria.json"), "w", encoding="utf-8") as f:
            json.dump(j, f)
        self.assertTrue(S.photo_for_tool("Comprei um desses para a sala. Põe no resolvia", "image/jpeg"))
        self.assertTrue(S.photo_for_tool("Comprei um desses para a sala", "image/jpeg"), "nada de quem lê: a IA com as ferramentas escolhe")
        # Com o GerencIA 1.103.0 (o novo_beneficio e o ler_arquivo que recebe a foto), vai para a IA com as ferramentas
        request = "Adiciona esse saldo de 27 reais da loja, no gerencia na parte de benefícios pendentes para usar"
        self.assertFalse(S.photo_for_tool(request, "image/jpeg"), "sem as ferramentas do benefício, como antes")
        every_one = S.TOOL_DEF.every_one()
        new_list = every_one + [{"id": "gerencia_novo_beneficio", "nome": "novo_beneficio", "app": {"app": "gerencia"}, "grava": True},
                         {"id": "gerencia_ler_arquivo", "nome": "ler_arquivo", "app": {"app": "gerencia"}, "grava": False, "anexo": ["image/jpeg", "application/pdf"]}]
        with mock.patch.object(S.TOOL_DEF, "every_one", lambda: new_list):
            self.assertTrue(S.photo_for_tool(request, "image/jpeg"))
            self.assertTrue(S.photo_for_tool("guarda esse vale presente no gerencia", "image/jpeg"))
            self.assertTrue(S.photo_for_tool("tenho esse crédito na loja", "application/pdf"))
            self.assertFalse(S.photo_for_tool("quanto deu essa fatura?", "image/jpeg"), "a fatura continua com quem lê")
            self.assertFalse(S.photo_for_tool("", "image/jpeg"), "sem legenda: para quem lê")

    def test_foto_para_uma_tarefa_pelo_whatsapp(self):
        rv = self.resolvia()
        self.addCleanup(S.PHOTOS.clear)
        self.meta.route_list["/FOTO9"] = (200, {"url": f"{self.meta.url}/arquivo/FOTO9", "mime_type": "image/jpeg", "file_size": 9})
        self.meta.route_list["/arquivo/FOTO9"] = (200, b"\xff\xd8\xff-foto")
        self.ia({"chamar": [{"ferramenta": "resolvia_anexar_foto", "argumentos": {"id": "todo.casa:u1"}, "resumo": "Pôr a foto em Arrumar o piso"}]})
        n = len(self.meta.texts())
        S.receive(delivery({"from": ANA_WA, "id": "wamid.ft", "type": "image", "image": {"id": "FOTO9", "mime_type": "image/jpeg", "caption": "coloca na tarefa do piso"}}))
        self.assertIn("Pôr a foto em Arrumar o piso", self.meta.texts()[n:][0][1])
        self.assertEqual(self.log()[0][2] if self.log()[0][0] == "recebida" else "[foto] coloca na tarefa do piso", "[foto] coloca na tarefa do piso")
        r = self.do_send("sim")
        self.assertIn("Foto guardada em Arrumar o piso", r[0][1])
        self.assertEqual(rv.done[-1]["anexo"]["b64"], "data:image/jpeg;base64,/9j/LWZvdG8=")
        # a foto que a Meta não entrega: diz, e nada vai para a IA
        self.meta.route_list.pop("/FOTO9")
        n = len(self.meta.texts())
        S.receive(delivery({"from": ANA_WA, "id": "wamid.ft2", "type": "image", "image": {"id": "FOTO9", "mime_type": "image/jpeg", "caption": "na tarefa do piso"}}))
        self.assertIn("Não consegui pegar o arquivo", self.meta.texts()[n:][0][1])

    def test_fotos_guardadas_por_pouco_tempo_e_poucas(self):
        self.addCleanup(S.PHOTOS.clear)
        for i in range(25):
            S.store_photo(f"c{i}", {"tipo": "image/jpeg", "nome": str(i), "b64": "x"})
        self.assertEqual(len(S.PHOTOS), 20, "no máximo 20 conversas com foto à mão")
        self.assertIsNone(S.photo_of("c0"))
        self.assertEqual(S.photo_of("c24")["nome"], "24")
        S.PHOTOS["c24"]["em"] -= S.PHOTO_SEC + 1
        self.assertIsNone(S.photo_of("c24"), "depois de 30 minutos, não vale mais")
        S.store_photo("c23", None)
        self.assertNotIn("c24", S.PHOTOS, "as vencidas saem")
        self.assertNotIn("c23", S.PHOTOS)
        # a revisão: várias conversas guardando ao mesmo tempo (o webhook e a tela) não dão RuntimeError no laço
        import threading
        errors = []

        def stash(n):
            try:
                for i in range(300):
                    S.store_photo(f"t{n}-{i % 30}", {"tipo": "image/jpeg", "nome": str(i), "b64": "x"})
            except RuntimeError as e:
                errors.append(e)
        threads = [threading.Thread(target=stash, args=(n,)) for n in range(6)]
        for f in threads:
            f.start()
        for f in threads:
            f.join(60)
        self.assertEqual((errors, len(S.PHOTOS)), ([], 20))

    # ---- As fotos mandadas com o pedido vão junto para a ferramenta que cria, várias de uma vez
    CREATE = [{"nome": "criar_tarefa", "titulo": "Criar tarefa", "descricao": "Cria uma tarefa numa lista.",
              "entrada": {"type": "object", "properties": {"texto": {"type": "string"}, "lista": {"type": "string"}}, "required": ["texto"]},
              "grava": True, "anexo": ["image/jpeg"], "anexo_opcional": True},
             {"nome": "anexar_foto", "titulo": "Pôr a foto na tarefa", "descricao": "Guarda a foto numa tarefa.",
              "entrada": {"type": "object", "properties": {"id": {"type": "string"}}, "required": ["id"]}, "grava": True, "anexo": ["image/jpeg"]}]

    @staticmethod
    def photo(n):
        return {"tipo": "image/jpeg", "nome": f"f{n}.jpg", "b64": f"data:image/jpeg;base64,/9j/{n}"}

    def resolvia_create(self):
        app = FakeApp("ResolvIA", tools=self.CREATE)
        self.addCleanup(app.close)
        app.publish(S.SHARE_DIR, "resolvia")
        self.addCleanup(S.PHOTOS.clear)
        return app

    def test_1_99_varias_fotos_a_mao(self):
        self.addCleanup(S.PHOTOS.clear)
        S.store_photo("c", [self.photo(i) for i in range(8)])
        self.assertEqual([x["nome"] for x in S.photos_of("c")], [f"f{i}.jpg" for i in range(8)], "todas")
        self.assertEqual(S.photo_of("c")["nome"], "f7.jpg", "a última é a que as leituras recebem")
        S.store_photo("c", self.photo(9), do_merge=True)
        self.assertEqual([x["nome"] for x in S.photos_of("c")][-2:], ["f7.jpg", "f9.jpg"], "juntar: a do mesmo álbum vai no fim")
        S.store_photo("c", self.photo(10))
        self.assertEqual([x["nome"] for x in S.photos_of("c")], ["f10.jpg"], "sem juntar, troca (outro pedido, outra foto)")
        S.store_photo("c", ["não é foto", None])
        self.assertEqual((S.photos_of("c"), S.photo_of("c")), ([], None))
        self.assertEqual(S.photo_txt([self.photo(1)]), "f1.jpg, foto JPG")
        self.assertEqual(S.photo_txt([self.photo(1), self.photo(2), self.photo(3)]), "3 fotos (foto JPG)")

    def test_1_99_a_ferramenta_que_cria_recebe_as_fotos(self):
        rv = self.resolvia_create()
        S.store_photo("k", [self.photo(1), self.photo(2)])
        create = next(f for f in S.TOOL_DEF.every_one() if f["id"] == "resolvia_criar_tarefa")
        self.assertTrue(create["anexo_opcional"])
        person = {"id": "person.ana", "nome": "Ana"}
        res, error = S.TOOL_DEF.use(create, {"texto": "Trocar a lâmpada"}, person, "CorrerIA", attachment=S.photos_of("k"))
        self.assertFalse(error, res)
        c = rv.done[-1]
        self.assertEqual((c["anexo"]["nome"], [a["nome"] for a in c["anexos"]]), ("f2.jpg", ["f1.jpg", "f2.jpg"]), "a última e todas, fora dos argumentos")
        self.assertNotIn("anexo", c["argumentos"])
        S.TOOL_DEF.use(create, {"texto": "Uma"}, person, "CorrerIA", attachment=[self.photo(3)])
        self.assertNotIn("anexos", rv.done[-1], "uma foto só: só o anexo")
        S.TOOL_DEF.use(create, {"texto": "Sem foto"}, person, "CorrerIA")
        self.assertNotIn("anexo", rv.done[-1], "a opcional funciona sem foto")
        S.TOOL_DEF.use(create, {"texto": "PDF"}, person, "CorrerIA", attachment={"tipo": "application/pdf", "nome": "a.pdf", "b64": "data:application/pdf;base64,JVBE"})
        self.assertNotIn("anexo", rv.done[-1], "o tipo que ela não recebe fica de fora, e ela cria assim mesmo")
        attach = next(f for f in S.TOOL_DEF.every_one() if f["id"] == "resolvia_anexar_foto")
        n = len(rv.done)
        self.assertIn("Falta o arquivo", S.TOOL_DEF.use(attach, {"id": "todo.casa:t1"}, person, "CorrerIA")[0])
        self.assertIn("não recebe esse tipo", S.TOOL_DEF.use(attach, {"id": "todo.casa:t1"}, person, "CorrerIA", attachment={"tipo": "image/heic", "nome": "x", "b64": "x"})[0])
        self.assertEqual(len(rv.done), n, "a obrigatória sem a foto não chega ao app")
        # o conector MCP lista a que cria (sem as fotos), não a que só guarda a foto
        names = [t["name"] for t in S.mcp.Server(S.TOOL_DEF, "9.9.9", "base").handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, {})["result"]["tools"]]
        self.assertIn("resolvia_criar_tarefa", names)
        self.assertNotIn("resolvia_anexar_foto", names)

    def test_mais_fotos_do_que_o_modulo_recebe_de_uma_vez(self):
        """A que grava leva as seis primeiras e diz; a que só lê é chamada em partes, com as respostas juntas."""
        rv, person, ten = self.resolvia_create(), {"id": "person.ana", "nome": "Ana"}, [self.photo(i) for i in range(10)]
        create = next(f for f in S.TOOL_DEF.every_one() if f["id"] == "resolvia_criar_tarefa")
        text, error = S.TOOL_DEF.use(create, {"texto": "Trocar a lâmpada"}, person, "CorrerIA", attachment=ten)
        self.assertFalse(error, text)
        self.assertEqual([[a["nome"] for a in c["anexos"]] for c in rv.done], [[f"f{i}.jpg" for i in range(6)]], "uma tarefa só")
        self.assertIn("Foram os 6 primeiros dos 10 arquivos: o ResolvIA recebe 6 de cada vez.", text)
        reads = {**create, "grava": False}
        text, error = S.TOOL_DEF.use(reads, {"texto": "x"}, person, "CorrerIA", attachment=ten)
        self.assertEqual(([len(c["anexos"]) for c in rv.done[1:]], text.count("Arquivos ")), ([6, 4], 2))
        self.assertTrue(text.startswith("Arquivos 1 a 6 de 10:\n") and "Arquivos 7 a 10 de 10:\n" in text, text)

    def test_1_99_duas_fotos_pela_tela_numa_tarefa_nova(self):
        rv = self.resolvia_create()
        person, key = {"id": "person.ana", "nome": "Ana"}, "u-ana"
        self.ia({"chamar": [{"ferramenta": "resolvia_criar_tarefa", "argumentos": {"texto": "Trocar a lâmpada da sala", "lista": "Casa"},
                             "resumo": "Criar a tarefa Trocar a lâmpada da sala"}]})
        mini = "data:image/jpeg;base64,/9j/bWluaQ=="
        photos = [{**self.photo(1), "mini": mini}, {**self.photo(2), "mini": mini}]
        r = S.talk({"texto": "cadastra a tarefa trocar a lâmpada da sala", "anexos": photos}, person, key)
        me = r["mensagens"][-2]
        self.assertEqual((me["anexo"], me["minis"]), ("2 fotos", [mini, mini]))
        self.assertIn("2 fotos (foto JPG)", self.fake.requests[0])
        self.assertIn("recebe as fotos que a pessoa mandou, se houver", self.fake.requests[0])
        if r["mensagens"][-1].get("confirmar"):
            S.talk({"texto": "sim"}, person, key)
        c = next(x for x in rv.done if x["nome"] == "criar_tarefa")
        self.assertEqual(([a["nome"] for a in c["anexos"]], c["anexo"]["nome"]), (["f1.jpg", "f2.jpg"], "f2.jpg"))
        self.assertTrue(all("mini" not in a for a in c["anexos"]), "a miniatura não vai para o app")
        self.assertEqual(S.photos_of("tela:" + key), [], "as fotos foram para a tarefa: não vão de novo")
        self.ia({"resposta": "Vi as nove."})
        r = S.talk({"anexos": [self.photo(i) for i in range(9)]}, person, key)
        self.assertEqual((r["mensagens"][-2]["anexo"], r["mensagens"][-1]["texto"], len(S.photos_of("tela:" + key))), ("9 fotos", "Vi as nove.", 9))

    def test_1_101_as_fotos_valem_para_cada_cadastro_do_sim(self):
        """As fotos vão para cada mudança do mesmo sim que as pede e saem da conversa só no fim; a que só aceita as fotos (anexo_opcional) leva na
        primeira vez."""
        tool_def = self.CREATE + [{"nome": "cadastrar_por_foto", "titulo": "Cadastrar pela foto", "descricao": "Cadastra o que há na foto.",
                              "entrada": {"type": "object", "properties": {"comodo": {"type": "string"}}, "required": ["comodo"]},
                              "grava": True, "anexo": ["image/jpeg"]}]
        app = FakeApp("InventarIA", tools=tool_def)
        self.addCleanup(app.close)
        app.publish(S.SHARE_DIR, "inventario")
        self.addCleanup(S.PHOTOS.clear)
        person, key = {"id": "person.ana", "nome": "Ana"}, "tela:u-ana"
        S.store_photo(key, [self.photo(1), self.photo(2)])
        cad = {"ferramenta": "inventario_cadastrar_por_foto", "argumentos": {"comodo": "Sala"}, "resumo": "Cadastrar a foto na Sala"}
        def creates(t):
            return {"ferramenta": "inventario_criar_tarefa", "argumentos": {"texto": t, "lista": "Casa"}, "resumo": f"Criar {t}"}
        txt, _ = S.execute([cad, creates("A"), cad, creates("B")], person, "CorrerIA", key)
        self.assertTrue(txt.startswith("Feito!"), txt)
        self.assertEqual([len(x.get("anexos") or []) for x in app.done if x["nome"] == "cadastrar_por_foto"], [2, 2], "cada cadastro leva as fotos")
        self.assertEqual(["anexo" in x for x in app.done if x["nome"] == "criar_tarefa"], [True, False], "a que só aceita, na primeira vez")
        self.assertEqual(S.photos_of(key), [], "no fim, as fotos saem da conversa")
        # nada deu certo com as fotos: elas ficam à mão
        S.store_photo(key, [self.photo(1), self.photo(2)])
        txt, _ = S.execute([{"ferramenta": "inventario_anexar_foto", "argumentos": {"id": "x"}, "resumo": "Pôr a foto"}], person, "CorrerIA", key)
        self.assertIn("Não deu", txt)
        self.assertEqual(len(S.photos_of(key)), 2)

    def test_1_99_o_album_do_whatsapp_numa_mensagem_so(self):
        rv = self.resolvia_create()
        for n in (1, 2, 3):
            self.meta.route_list[f"/FA{n}"] = (200, {"url": f"{self.meta.url}/arquivo/FA{n}", "mime_type": "image/jpeg", "file_size": 4})
            self.meta.route_list[f"/arquivo/FA{n}"] = (200, b"\xff\xd8" + bytes([n]))
        self.ia({"chamar": [{"ferramenta": "resolvia_criar_tarefa", "argumentos": {"texto": "Comprar pilhas", "lista": "Compras"},
                             "resumo": "Pôr Comprar pilhas em Compras"}]})
        n = len(self.meta.texts())
        with mock.patch.object(S, "ALBUM_SEC", 0.4):
            for i, leg in ((1, "adiciona na lista de compras"), (2, ""), (3, "as três")):
                S.receive(delivery({"from": ANA_WA, "id": f"wamid.fa{i}", "type": "image", "image": {"id": f"FA{i}", "mime_type": "image/jpeg", "caption": leg}}))
            self.assertEqual(self.meta.texts()[n:], [], "espera o álbum acabar")
            self.assertTrue(wait(lambda: len(self.meta.texts()) > n))
        self.assertEqual(len(self.fake.requests), 1, "uma resposta só para as três")
        self.assertIn("adiciona na lista de compras\nas três", self.fake.requests[0])
        self.assertIn("3 fotos (foto JPG)", self.fake.requests[0])
        if "Sim" in self.meta.texts()[-1][1]:
            self.do_send("sim")
        c = next(x for x in rv.done if x["nome"] == "criar_tarefa")
        self.assertEqual(len(c["anexos"]), 3)
        self.assertEqual(S.ALBUM, {})
        # sem legenda nenhuma, o texto diz quantas
        S.ALBUM.clear()
        self.ia({"resposta": "O que faço com elas?"})
        with mock.patch.object(S, "photo_for_tool", lambda *a, **k: True):
            S.receive(delivery({"from": ANA_WA, "id": "wamid.fa9", "type": "image", "image": {"id": "FA1", "mime_type": "image/jpeg"}}))
        self.assertIn("Mandei uma foto.", self.fake.requests[-1])
        self.assertIsNone(S.album_close("wa:nada", ANA_WA), "um álbum que já fechou não responde de novo")
        # a revisão: o álbum fecha na vez da pessoa (a trava do número), não no meio de outra mensagem dela
        import threading
        k = "wa:" + S.whatsapp.canonical(ANA_WA)
        self.ia({"resposta": "Guardei."})
        S.ALBUM[k] = {"fotos": [self.photo(1)], "legendas": ["depois"], "wa": S.account(S.load_config()), "pessoa": {"id": "person.ana", "nome": "Ana"}}
        with S.number_locks[S.whatsapp.canonical(ANA_WA)]:
            t = threading.Thread(target=S.album_close, args=(k, ANA_WA), daemon=True)
            t.start()
            t.join(0.3)
            self.assertTrue(t.is_alive(), "espera a mensagem que está sendo tratada")
            self.assertIn(k, S.ALBUM)
        t.join(30)
        self.assertFalse(t.is_alive())
        self.assertEqual(S.ALBUM, {})

    def test_nao_e_outra_pergunta(self):
        self.ia(POST)
        self.do_send("lança 32,50 de feira")
        self.assertEqual(self.do_send("não, deixa")[0][1], "Tudo bem, não mudei nada.")
        # Um «não» que corrige vai para a IA, que refaz
        self.ia(POST, {"resposta": "Entendi: qual é o valor certo?"})
        self.do_send("lança 32,50 de feira")
        self.assertEqual(self.do_send("Não, não é isso, foi outra coisa")[0][1], "Entendi: qual é o valor certo?")
        self.assertIn("Não fiz a mudança que você propôs. Refaça pelo que eu disse", self.fake.requests[-1])
        self.assertIsNone(S.grab_pending("wa:" + S.whatsapp.canonical(ANA_WA)), "a mudança de antes saiu")
        for so in ("não", "Não.", "nao, obrigado", "agora não!", "cancela"):
            self.assertTrue(S.NOT_ONLY_RE.match(so), so)
        self.assertFalse(S.NOT_ONLY_RE.match("não é o mesmo item"))
        self.ia(POST, {"chamar": [{"ferramenta": "gerencia_resumo"}]}, {"resposta": "Hoje: 3 contas."})
        self.do_send("lança 32,50 de feira")
        self.assertEqual(self.do_send("quanto tenho?")[0][1], "Hoje: 3 contas.", "outra pergunta desfaz o que esperava")
        self.assertEqual([f["nome"] for f in self.app.done], ["resumo"])
        self.assertIn('IA [usou: gerencia_lancar {"descricao":"Feira","valor":32.5}]: (O CorrerIA mostrou esta mudança, com os botões Sim e Não:\n- ',
                      self.fake.requests[-1], "a IA vê o que foi proposto (1.22.1: sem o texto do app para imitar; 1.126.0: com a ferramenta)")

    def test_o_sim_vence_em_30_minutos(self):
        self.ia(POST, {"resposta": "Sim o quê?"})
        self.do_send("lança 32,50 de feira")
        with S.LOCK:
            c = S.read_conversations()
            for p in c["pendentes"].values():
                p["em"] = "2020-01-01T00:00:00"
            S._write_conversations(c)
        self.assertEqual(self.do_send("sim")[0][1], "Sim o quê?")
        self.assertEqual(self.app.done, [])

    def test_lembrancas_da_casa(self):
        """A IA guarda pelo sim e passa a receber em toda conversa. A memória é uma só, de todos os apps, na pasta share (ai_memory.py); o CorrerIA
        lê e escreve nela, e leva para lá o que guardava em /data."""
        M = S.ai_memory
        M._STORED.clear()
        self.addCleanup(M._STORED.clear)
        self.addCleanup(lambda: [os.remove(a) for a in (S.MEMORIES_FILE, S.MEMORIES_SHARE, S.MEMORY_FILE) if os.path.exists(a)])
        if os.path.exists(S.MEMORY_FILE):
            os.remove(S.MEMORY_FILE)
        self.assertTrue(S.MEMORY_FILE.endswith(os.path.join("share", "familia", "memoria_ia.json")))
        self.assertEqual(S.remember("  Creme é   sempre Higiene ", {"nome": "Ana"}), "Creme é sempre Higiene")
        S.remember("creme é sempre higiene")
        L = S.memories()
        self.assertEqual([(x["texto"], x["quem"], x["app"]) for x in L], [("Creme é sempre Higiene", "Ana", "CorrerIA")])
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(oct(os.stat(S.MEMORY_FILE).st_mode & 0o777), "0o600")
        with self.assertRaisesRegex(ValueError, "Escreva o que é para lembrar"):
            S.remember(" a ")
        # Correria_lembrancas e correria_esquecer (ver e apagar pela IA; guardar é o correria_lembrar)
        S.remember("O mercado da casa é o da esquina", {"nome": "Beto"})
        t = S.memories_text().splitlines()
        self.assertEqual(t[0], "2 frases na Memória da IA da casa:")
        self.assertRegex(t[1], r"^1\. Creme é sempre Higiene \(CorrerIA, \d\d/\d\d/\d{4}\)$")
        # A busca, como a busca rápida da tela (sem acento nem maiúscula; o número é o da lista inteira)
        t = S.memories_text("MERCADO").splitlines()
        self.assertEqual((t[0], t[1][:3]), ("1 frase na Memória da IA da casa com «MERCADO» (de 2):", "2. "))
        self.assertEqual(S.memories_text("pizza"), "Nenhuma das 2 frases da Memória da IA tem «pizza».")
        self.assertEqual(S.memories_text("  ").splitlines()[0], "2 frases na Memória da IA da casa:")
        for v, error in (("", "Falta a frase"), ("9", "Não achei"), ("pizza", "Não achei"), (" é ", "2 frases têm esse trecho")):
            with self.assertRaisesRegex(ValueError, error):
                S.forget_sentence(v)
        self.assertEqual(S.forget_sentence("mercado da CASA"), "Apagada da Memória da IA: «O mercado da casa é o da esquina».")
        self.assertEqual([x["texto"] for x in S.memories()], ["Creme é sempre Higiene"])
        S.remember("Outra frase qualquer")
        self.assertEqual(S.forget_sentence("2"), "Apagada da Memória da IA: «Outra frase qualquer».")
        names = {d["nome"]: (d["grava"], d["apaga"]) for d, *_ in S.TOOL_DEF.own}
        self.assertEqual((names["lembrancas"], names["esquecer"]), ((False, False), (True, True)))
        # outro app escreveu no mesmo arquivo: aparece aqui
        M.remember("O café é sempre o da marca azul", "EconomIA", file=S.MEMORY_FILE)
        self.assertEqual([x["app"] for x in S.memories()], ["CorrerIA", "EconomIA"])
        self.fake = FakeAI({"chamar": [{"ferramenta": "correria_lembrar", "argumentos": {"fato": "A feira é no sábado"}, "resumo": "Lembrar que a feira é no sábado"}]})
        p = mock.patch.object(S, "AGENT", S.ia.Agent(S.TOOL_DEF, self.fake, S.log, memories=lambda: [x["texto"] for x in S.memories()]))
        p.start()
        self.addCleanup(p.stop)
        self.assertIn("- Lembrar que a feira é no sábado", self.do_send("lembra que a feira é no sábado")[0][1])
        self.assertIn("- Creme é sempre Higiene\n- O café é sempre o da marca azul", self.fake.requests[0])
        self.assertEqual(self.do_send("sim")[0][1], "Feito!\n- Vou lembrar: A feira é no sábado")
        self.assertEqual(len(S.memories()), 3)
        self.assertIn("O que a casa pediu para lembrar (vale em toda conversa):\n- Creme é sempre Higiene\n- O café é sempre o da marca azul\n- A feira é no sábado", S.MCP.instructions())
        S.forget_memory(L[0]["id"])
        self.assertEqual([x["texto"] for x in S.memories()], ["O café é sempre o da marca azul", "A feira é no sábado"])
        # quem vem de uma versão em que a memória era só do CorrerIA: as frases vão para a de todos e os arquivos de antes saem
        S.write_file(S.MEMORIES_FILE, json.dumps({"lista": [{"id": "v1", "texto": "A feira é no sábado", "em": "2026-11-20T10:00:00-0300", "quem": "Ana"},
                                                               {"id": "v2", "texto": "O lixo sai na terça", "em": "2026-11-21T10:00:00-0300", "quem": "Beto"}]}))
        S.write_file(S.MEMORIES_SHARE, "{}")
        S.migrate_memories()
        self.assertEqual([(x["texto"], x.get("quem", "")) for x in S.memories()],
                         [("O café é sempre o da marca azul", ""), ("A feira é no sábado", "Ana"), ("O lixo sai na terça", "Beto")], "a repetida não entra duas vezes")
        self.assertFalse(os.path.exists(S.MEMORIES_FILE) or os.path.exists(S.MEMORIES_SHARE))
        S.migrate_memories()  # sem nada de antes: nada a fazer
        # a pasta share sem gravar: fica onde está, para tentar de novo
        S.write_file(S.MEMORIES_FILE, json.dumps({"lista": [{"id": "v3", "texto": "Outra coisa"}]}))
        with mock.patch.object(M, "_write", side_effect=M.MemoryFailure("Não consegui gravar a memória na pasta share. Veja o motivo no Registro do módulo.")):
            S.migrate_memories()
        self.assertTrue(os.path.exists(S.MEMORIES_FILE))

    def test_desfazer_e_o_passo_de_agora(self):
        """O que o sim fez pode ser desfeito por 10 minutos (a IA propõe o contrário, que espera o sim); enquanto a IA trabalha, a tela sabe o passo."""
        person, key = {"id": "person.ana", "nome": "Ana"}, "u-ana"
        self.addCleanup(S.DONE_ONES.clear)
        seen_items = []

        class Spy(FakeAI):
            def __call__(self, instructions):
                seen_items.append(S.STEPS.get("tela:" + key))
                return super().__call__(instructions)
        self.fake = Spy(POST)
        p = mock.patch.object(S, "AGENT", S.ia.Agent(S.TOOL_DEF, self.fake, S.log))
        p.start()
        self.addCleanup(p.stop)
        r = S.talk({"texto": "lança a feira"}, person, key)
        self.assertEqual((seen_items, S.STEPS.get("tela:" + key)), (["Pensando…"], None), "o passo some quando a resposta sai")
        self.assertNotIn("desfazer", r["mensagens"][-1])
        r = S.talk({"texto": "sim"}, person, key)
        self.assertTrue(r["mensagens"][-1]["desfazer"])
        self.fake.queue.append({"chamar": [{"ferramenta": "gerencia_apagar", "argumentos": {"id": "l1"}, "resumo": "Apagar o gasto da Feira"}]})
        r = S.talk({"texto": "Desfazer", "desfazer": True}, person, key)
        self.assertIn("Vou fazer isto:\n- Apagar o gasto da Feira", r["mensagens"][-1]["texto"])
        note = self.fake.requests[-1]
        self.assertIn('Quero desfazer o que o módulo acabou de fazer com o meu sim:\n- gerencia_lancar({"descricao": "Feira", "valor": 32.5}) → Lançado: Feira · R$ 32.5. id: l1', note)
        self.assertIn("O que não der para desfazer, diga qual é e por quê, sem inventar.", note)
        # uma vez só, e só por 10 minutos
        with self.assertRaisesRegex(ValueError, "Não dá mais para desfazer por aqui"):
            S.talk({"texto": "Desfazer", "desfazer": True}, person, key)
        self.assertNotIn("tela:" + key, S.STEPS)
        S.DONE_ONES["tela:" + key] = {"em": time.time() - S.UNDO_SEC - 5, "acoes": []}
        with self.assertRaisesRegex(ValueError, "Não dá mais para desfazer"):
            S.talk({"texto": "Desfazer", "desfazer": True}, person, key)

    def test_resposta_estruturada_com_reserva(self):
        """A IA recebe a estrutura da resposta (structure); uma IA que não aceita fica no jeito de antes, sem cair."""
        self.addCleanup(S.NO_STRUCTURE.clear)
        S.NO_STRUCTURE.clear()
        requests = []

        def ha(full_path, body, timeout=0):
            requests.append(body)
            if "structure" in body and mode["recusa"]:
                raise urllib.error.HTTPError("u", 400, "x", {}, io.BytesIO(b'{"message": "extra keys not allowed @ data[\'structure\']"}'))
            return {"service_response": {"data": {"chamar": [], "resposta": "Oi."} if "structure" in body else '{"chamar": [], "resposta": "Oi."}'}}
        mode = {"recusa": False}
        with mock.patch.object(S, "ha_post", ha):
            self.assertEqual(S._call_ai("x"), {"chamar": [], "resposta": "Oi."})
            self.assertEqual(requests[-1]["structure"]["chamar"]["selector"]["object"]["fields"]["ferramenta"], {"required": True, "selector": {"text": {}}})
            mode["recusa"] = True
            self.assertEqual(S._call_ai("x"), '{"chamar": [], "resposta": "Oi."}')
            n = len(requests)
            S._call_ai("x")
            self.assertEqual((len(requests), "structure" in requests[-1]), (n + 1, False), "essa IA não recebe mais a estrutura")
        S.NO_STRUCTURE.clear()
        no_quota = urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(b'{"message": "429 RESOURCE_EXHAUSTED quota"}'))
        with mock.patch.object(S, "ha_post", side_effect=no_quota), self.assertRaises(S.ia.AiError):
            S._call_ai("x")
        self.assertEqual(S.NO_STRUCTURE, set(), "sem cota não é recusa da estrutura")
        with mock.patch.object(S, "ha_post", side_effect=OSError("fora")), self.assertRaisesRegex(S.ia.AiError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
            S._call_ai("x")
        with mock.patch.object(S, "ha_post", return_value={"service_response": {"data": None}}), self.assertRaises(S.ia.AiError):
            S._call_ai("x")
        self.assertEqual(S.NO_STRUCTURE, set(), "um erro que continua sem a estrutura não é culpa dela")

    def test_1_126_a_estrutura_que_o_home_assistant_aceita(self):
        """Dentro do fields do seletor object, só selector, default, required e label (o description dava 400); e qualquer erro com a estrutura que
        não seja de cota tenta sem ela, sem parar a Conversa (o passageiro não deixa a IA sem a estrutura)."""
        fields = S.STRUCTURE["chamar"]["selector"]["object"]["fields"]
        for name, field in fields.items():
            self.assertLessEqual(set(field), set(S.OBJECT_FIELD), name)
        self.assertEqual(fields["argumentos"]["label"], "Os argumentos da ferramenta, um objeto JSON com os campos da entrada dela.")
        self.assertTrue(all("description" in v for v in S.STRUCTURE.values()), "em cima, o description fica")
        self.addCleanup(S.NO_STRUCTURE.clear)
        requests = []

        def ha(error):
            def f(full_path, body, timeout=0):
                requests.append("structure" in body)
                if "structure" in body:
                    raise urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(json.dumps({"message": error}).encode()))
                if mode["fora"]:
                    raise urllib.error.HTTPError("u", 500, "x", {}, io.BytesIO(json.dumps({"message": error}).encode()))
                return {"service_response": {"data": '{"chamar": [], "resposta": "Oi."}'}}
            return f
        mode = {"fora": False}
        refusal = 'Error generating content: {"error": {"code": 400, "message": "Invalid JSON payload", "status": "INVALID_ARGUMENT"}}'
        S.NO_STRUCTURE.clear()
        with mock.patch.object(S, "ha_post", ha(refusal)):
            self.assertEqual(S._call_ai("x"), '{"chamar": [], "resposta": "Oi."}', "o erro cru do provedor com a estrutura: tenta sem ela")
        self.assertEqual((requests, S.NO_STRUCTURE), ([True, False], {""}), "recusou o esquema: essa IA fica sem a estrutura")
        S.NO_STRUCTURE.clear()
        requests.clear()
        full_screen = '{"error": {"code": 503, "message": "The model is overloaded.", "status": "UNAVAILABLE"}}'
        with mock.patch.object(S, "ha_post", ha(full_screen)):
            self.assertEqual(S._call_ai("x"), '{"chamar": [], "resposta": "Oi."}')
        self.assertEqual((requests, S.NO_STRUCTURE), ([True, False], set()), "o passageiro: tenta sem, mas não culpa a estrutura")
        requests.clear()
        with mock.patch.object(S, "ha_post", ha(refusal)), mock.patch.object(urllib.error.HTTPError, "read", side_effect=http.client.IncompleteRead(b"{"), create=True):
            self.assertEqual(S._call_ai("x"), '{"chamar": [], "resposta": "Oi."}')
        self.assertEqual((requests, S.NO_STRUCTURE), ([True, False], set()), "a recusa que chegou cortada também não")
        mode["fora"] = True
        with mock.patch.object(S, "ha_post", ha(full_screen)), self.assertRaisesRegex(S.ia.AiError, "^A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco.$") as e:
            S._call_ai("x")
        self.assertEqual(e.exception.technical, full_screen)
        self.assertEqual(S.NO_STRUCTURE, set())

    def test_o_app_recusa_no_sim(self):
        """O que o app recusa depois do sim volta para a IA, com o erro inteiro, e ela propõe de novo, corrigido (uma vez só); na tela, o erro é a
        frase do app, sem ids."""
        bad = {"chamar": [{"ferramenta": "gerencia_lancar", "argumentos": {"descricao": "Feira", "valor": -3}, "resumo": "Lançar Feira"}]}
        good = {"chamar": [{"ferramenta": "gerencia_lancar", "argumentos": {"descricao": "Feira", "valor": 3}, "resumo": "Lançar R$ 3,00 de Feira"}], "resposta": "Corrigi."}
        self.ia(bad, good)
        self.do_send("lança feira")
        t = self.do_send("ok")[0][1]
        self.assertEqual(t, "- Não deu: Lançar Feira. Categoria não encontrada: Feiras.\n\nCorrigi o que não deu. Vou fazer isto:\n- Lançar R$ 3,00 de Feira\n\nToque em *Sim* para confirmar.")
        self.assertNotIn("c-mercado", t)
        note = self.fake.requests[-1]
        self.assertIn('gerencia_lancar({"descricao": "Feira", "valor": -3}) → Categoria não encontrada: Feiras. As categorias: Mercado (c-mercado), Casa (c-casa).', note)
        self.assertIn("Corrija os argumentos pelo que o erro diz e chame de novo só as que não deram", note)
        self.assertEqual(self.log()[-2][0], "erro")
        self.assertIn("Lançado: Feira · R$ 3", self.do_send("sim")[0][1])
        # a corrigida que também não dá não volta para a IA de novo; sem conserto da IA, fica só a frase do app
        self.ia(bad, bad)
        self.do_send("lança feira")
        self.do_send("sim")
        n = len(self.fake.requests)
        self.assertEqual(self.do_send("sim")[0][1], "- Não deu: Lançar Feira. Categoria não encontrada: Feiras.")
        self.assertEqual(len(self.fake.requests), n)
        self.ia(bad, {"resposta": "Qual é a categoria da feira?"})
        self.do_send("lança feira")
        self.assertEqual(self.do_send("sim")[0][1], "- Não deu: Lançar Feira. Categoria não encontrada: Feiras.\n\nQual é a categoria da feira?")
        self.ia(bad, S.ia.AiError("fora"))
        self.do_send("lança feira")
        self.assertEqual(self.do_send("sim")[0][1], "- Não deu: Lançar Feira. Categoria não encontrada: Feiras.")
        for uncooked, cleaned in (("Item 1: Categoria não encontrada: Consumíveis. As categorias dos consumíveis: Limpeza (c-limpeza), Outros (c-outros).", "Item 1: Categoria não encontrada: Consumíveis."),
                           ("Não achei a tarefa (todo.casa:u9) nessa lista.\nVeja as tarefas.", "Não achei a tarefa nessa lista."), ("", "o módulo não aceitou."), ("Curto", "Curto"),
                           # O app que não respondeu, com o que fazer (o segundo perdia a frase que evita fazer duas vezes)
                           ("O GerencIA não respondeu agora.", "O GerencIA não respondeu agora. Espere um pouco e tente de novo."),
                           *[("O GerencIA não respondeu a tempo. Confira no módulo se foi feito antes de pedir de novo.",) * 2]):
            self.assertEqual(S.error_for_humans(uncooked), cleaned)

    def test_ia_fora_do_ar(self):
        self.ia(S.ia.AiError(S.apps.OFFLINE, "Nenhuma entidade de IA."))
        with mock.patch.object(S, "log") as log:
            self.assertEqual(self.do_send("oi")[0][1], "A IA não respondeu. Tente de novo.")
        self.assertIn(mock.call("IA:", "Nenhuma entidade de IA."), log.call_args_list, "1.158.0: o que o Home Assistant disse, só no registro")
        # com um app que responde com a IA dele, vai por ele
        self.ia(S.ia.AiError("Nenhuma entidade de IA."))
        self.app.publish(S.SHARE_DIR, "gerencia", route="/api/integracao/conversa")
        self.app.route_list["/api/integracao/conversa"] = (200, {"resposta": "Pela IA do GerencIA."})
        self.assertEqual(self.do_send("oi")[0][1], "Pela IA do GerencIA.")
        # A IA fora do ar ou sobrecarregada: diz logo, sem o JSON do provedor e sem passar pelo app (que usa a mesma IA)
        uncooked = 'Error generating content: {"error": {"code": 503, "message": "The model is overloaded. Please try again later.", "status": "UNAVAILABLE"}}'
        n = len(self.app.requests)
        for technical, sentence in ((uncooked, "A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco."),
                               ("Error generating content due to: 429 RESOURCE_EXHAUSTED. {'error': {'code': 429}}", "A IA chegou ao limite de uso por agora. Tente de novo mais tarde.")):
            self.assertEqual(S.apps.ai_sentence(technical), sentence)
            self.ia(S.ia.AiError(sentence, technical))
            self.assertEqual(self.do_send("oi")[0][1], sentence)
        self.assertEqual([p for p in self.app.requests[n:] if p[1] == "/api/integracao/conversa"], [], "não pergunta ao app")
        # e se o app devolver o erro cru da IA dele como resposta, ele não vai para a conversa
        self.ia(S.ia.AiError("Nenhuma entidade de IA."))
        self.app.route_list["/api/integracao/conversa"] = (200, {"resposta": '{\n"error": {\n"code": 503,\n"status": "UNAVAILABLE"\n}\n}'})
        self.assertEqual(self.do_send("oi")[0][1], "A IA está fora do ar ou sobrecarregada agora. Tente de novo daqui a pouco.")
        self.assertFalse(S.apps.raw_error("500 reais no mercado e 429 na farmácia."))
        self.assertFalse(S.apps.raw_error("Você gastou R$ 503,00 no mercado."))
        self.assertFalse(S.apps.raw_error(""))

    def test_conversa_da_tela(self):
        self.ia(POST)
        r = S.talk({"texto": "lança 32,50 de feira"}, {"id": "person.ana", "nome": "Ana"}, "u-ana")
        self.assertEqual(r["mensagens"][-1]["app"], "GerencIA")
        self.assertIn("Toque em *Sim*", r["mensagens"][-1]["texto"])
        self.assertIs(r["mensagens"][-1].get("confirmar"), True, "1.10.0: a tela mostra o Sim e o Não")
        self.assertIn("na tela do CorrerIA", self.fake.requests[0])
        r = S.talk({"texto": "Sim"}, {"id": "person.ana", "nome": "Ana"}, "u-ana")
        self.assertTrue(r["mensagens"][-1]["texto"].startswith("Feito!"))
        self.assertNotIn("confirmar", r["mensagens"][-1], "feito: sem os botões")
        self.assertEqual(self.app.done[-1]["cliente"], "CorrerIA")

    def test_conversas_velhas_saem(self):
        """As conversas da tela paradas há mais dias que o escolhido (30 de início) saem, e no WhatsApp as mensagens mais velhas que isso; com Nunca,
        ficam."""
        stale = (datetime.now() - timedelta(days=40)).isoformat(timespec="seconds")
        new_one = (datetime.now() - timedelta(days=2)).isoformat(timespec="seconds")
        S._write_conversations({"tela": {"u-ana": {"atual": "c-velha", "lista": [
            {"id": "c-velha", "titulo": "Velha", "criada": stale, "atualizada": stale, "mensagens": [{"papel": "eu", "texto": "oi", "em": stale}]},
            {"id": "c-nova", "titulo": "Nova", "criada": new_one, "atualizada": new_one, "mensagens": [{"papel": "eu", "texto": "oi", "em": new_one}]}]},
            "u-beto": {"atual": "c-b", "lista": [{"id": "c-b", "titulo": "Do Beto", "atualizada": stale, "mensagens": []}]},
            "u-antigo": [{"papel": "eu", "texto": "de antes", "em": stale}]},
            "conversas": {"5511999990000": [{"papel": "eu", "texto": "velha", "em": stale}, {"papel": "eu", "texto": "nova", "em": new_one}],
                          "5511999990001": [{"papel": "eu", "texto": "velha", "em": stale}]}})
        S.move_to_rows()
        self.assertEqual(S.load_config()["apagar_dias"], 30, "30 de início")
        self.assertEqual([x["titulo"] for x in S.conversations_screen("u-ana")["conversas"]], ["Nova"], "a velha nem aparece")
        S.save_config({"apagar_dias": 0})
        self.assertEqual(len(S.conversations_screen("u-ana")["conversas"]), 2, "com Nunca, ficam")
        self.assertEqual(S.clear_stale_conversations(), 0)
        S.save_config({"apagar_dias": 30})  # salvar já limpa
        c = S.read_json(S.CONVERSATIONS_FILE)
        self.assertEqual(([x["id"] for x in T.screen_chats("u-ana")["lista"]], S.opened_conversation("u-ana")), (["c-nova"], None))
        S.write_config(dict(S.read_json(S.CONFIG_FILE), apagar_dias=0))
        self.assertEqual((T.screen_chats("u-beto")["lista"], T.screen_chats("u-antigo")["lista"], len(T.screen_chats("u-ana")["lista"])), ([], [], 1), "saíram do banco, não só da vista")
        S.write_config(dict(S.read_json(S.CONFIG_FILE), apagar_dias=30))
        self.assertEqual(c["conversas"], {"5511999990000": [{"papel": "eu", "texto": "nova", "em": new_one}]})
        self.assertEqual(S.clear_stale_conversations(), 0, "já limpo")
        for bad in (-1, 3651, "30", True, None, 4.5):
            with self.assertRaisesRegex(ValueError, r"^De 1 a 3650 dias, ou 0 para guardar sempre\.$"):
                S.save_config({"apagar_dias": bad})
        self.assertEqual((S.app_state()["apagar_dias"], [x["titulo"] for x in S.conversations_screen("u-ana")["conversas"]]), (30, ["Nova"]), "o que não vale não muda nem apaga nada")
        S.save_config({"apagar_dias": 7})
        self.assertEqual([x["titulo"] for x in S.conversations_screen("u-ana")["conversas"]], ["Nova"], "a de 2 dias fica com 7")
        S.save_config({"apagar_dias": 30})

    def test_1_159_guardar_as_conversas_por_outro_tanto(self):
        """Qualquer número de 1 a 3650 dias: as paradas há mais que ele saem, as outras ficam; o guardado que não vale volta para 30."""
        uncooked = S.read_json(S.CONFIG_FILE)
        self.addCleanup(S.write_config, uncooked)

        def conversation(days):
            at = (datetime.now() - timedelta(days=days)).isoformat(timespec="seconds")
            return {"id": f"c-{days}", "titulo": f"De {days} dias", "criada": at, "atualizada": at, "mensagens": [{"papel": "eu", "texto": "oi", "em": at}]}

        def stayed_list():
            return [x["id"] for x in T.screen_chats("u-ana")["lista"]]

        S.save_config({"apagar_dias": 3650})
        T.put_screen_chats("u-ana", [conversation(50), conversation(44), conversation(2), conversation(0)], "c-50")
        self.assertEqual(stayed_list(), ["c-0", "c-2", "c-44", "c-50"])
        S.save_config({"apagar_dias": 45})
        self.assertEqual((S.app_state()["apagar_dias"], stayed_list()), (45, ["c-0", "c-2", "c-44"]))
        S.save_config({"apagar_dias": 1})
        self.assertEqual(stayed_list(), ["c-0"])
        for kept in (99999, -5, "45", True, None):
            S.write_config(dict(uncooked, apagar_dias=kept))
            self.assertEqual(S.load_config()["apagar_dias"], 30, f"mexido à mão ({kept!r}): o de início")

    def test_1_142_a_ia_de_cada_uso(self):
        """Para ler fotos e PDFs e Para pesquisar na internet, cada uma uma IA do Home Assistant, o Claude API ou o Gemini API; vazias (ou sem a
        chave), iguais à de conversar."""
        from tests import test_central as TC
        self.addCleanup(S.save_config, {"claude_chave": "", "gemini_chave": "", "conversa_ia": "ha", "ia_entidade": "", "ia_fotos": "", "ia_pesquisa": ""})
        c = S.load_config()
        self.assertEqual((c["ia_fotos"], S.ai_of(c, "fotos"), S.ai_of(c, "pesquisa")), ("", ("ha", ""), ("ha", "")))
        S.save_config({"ia_entidade": "ai_task.ia_azul"})
        self.assertEqual(S.ai_of(S.load_config(), "fotos"), ("ha", "ai_task.ia_azul"), "vazia: a de conversar")
        for k in ("ia_fotos", "ia_pesquisa"):
            with self.assertRaisesRegex(ValueError, "^Falta a chave do Claude em Configurações › Integrações › Claude.$"):
                S.save_config({k: "claude"})
            with self.assertRaisesRegex(ValueError, "IA desconhecida"):
                S.save_config({k: "light.sala"})
        S.save_config({"claude_chave": TC.CLAUDE, "gemini_chave": TC.GEMINI})
        S.save_config({"ia_fotos": "gemini", "ia_pesquisa": "ai_task.ia_verde"})
        c = S.load_config()
        self.assertEqual((S.ai_of(c, "fotos"), S.ai_of(c, "pesquisa")), (("gemini", ""), ("ha", "ai_task.ia_verde")))
        self.assertEqual((S.app_state()["ias"]["fotos"], S.app_state()["ias"]["pesquisa"]), ("gemini", "ai_task.ia_verde"))
        # a Conversa no Claude API: com outra IA para pesquisar, sai a busca na web dele (vai a internet_pesquisar)
        S.save_config({"conversa_ia": "claude"})
        self.assertFalse(S.conversation_engine("conversa").web_search("correria"))
        S.save_config({"ia_pesquisa": ""})
        self.assertTrue(S.conversation_engine("conversa").web_search("correria"), "igual à de conversar: a busca na web do Claude")
        self.assertEqual(S.ai_of(S.load_config(), "pesquisa"), ("claude", ""))
        S.save_config({"conversa_ia": "gemini", "ia_pesquisa": "claude"})
        self.assertIsNone(S.conversation_engine("conversa").do_research, "o Gemini não pesquisa: vai pelo pesquisar_internet")
        S.save_config({"ia_pesquisa": ""})
        self.assertIsNotNone(S.conversation_engine("resumo").do_research, "o Resumo vai pela de conversar")
        # sem a chave, volta a ser igual à de conversar
        S.save_config({"gemini_chave": ""})
        self.assertEqual(S.ai_of(S.load_config(), "fotos"), ("ha", "ai_task.ia_azul"))

    def test_1_142_pesquisar_e_ler_pelo_claude_e_pelo_gemini(self):
        """A pesquisa pelo Claude API (a busca na web) ou pelo Gemini API (a Busca do Google), com as fontes no fim; a foto e o PDF lidos por eles;
        tudo no Uso da IA."""
        from tests import test_central as TC
        self.addCleanup(S.save_config, {"claude_chave": "", "gemini_chave": "", "ia_fotos": "", "ia_pesquisa": ""})
        S.save_config({"claude_chave": TC.CLAUDE, "gemini_chave": TC.GEMINI})
        S.save_config({"ia_pesquisa": "claude", "ia_fotos": "gemini"})
        usage = {"entrada": 100, "saida": 20, "cache_lida": 0, "cache_gravada": 0, "buscas": 1}
        did_find = {"texto": " O pão está R$ 10. ", "fontes": [{"titulo": "Padaria Exemplo", "url": "https://padaria-exemplo.com.br"}],
                 "modelo": "claude-opus-5-5", "uso": usage}
        with mock.patch.object(S.provider_apis, "search_claude", return_value=did_find) as bc:
            self.assertEqual(S.research_internet("preço do pão"), "O pão está R$ 10.\n\nFontes:\n- Padaria Exemplo: https://padaria-exemplo.com.br")
        self.assertEqual(bc.call_args.args[:3], (TC.CLAUDE, S.load_config()["claude_modelo"], "preço do pão"))
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["tipo"], "pesquisa:claude")
        S.save_config({"ia_pesquisa": "gemini"})
        with mock.patch.object(S.provider_apis, "fetch", return_value=dict(did_find, fontes=[])) as bg:
            self.assertEqual(S.research_internet("x"), "O pão está R$ 10.")
        self.assertEqual(bg.call_args.args[0], TC.GEMINI)
        with mock.patch.object(S.provider_apis, "fetch", side_effect=S.provider_apis.ProviderError(429, "O Gemini ficou sem cota.")):
            with self.assertRaisesRegex(S.ia.AiError, "^A IA chegou ao limite de uso por agora"):
                S.research_internet("x")
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "O Gemini ficou sem cota.", "o que o provedor disse, no Uso da IA")
        raw = base64.b64encode(b"\xff\xd8\xff\xe0").decode()
        photo = {"nome": "convite.jpg", "tipo": "image/jpeg", "b64": "data:image/jpeg;base64," + raw}
        with mock.patch.object(S.provider_apis, "generate_gemini", return_value=(" Um convite. ", usage)) as gg:
            self.assertEqual(S.read_ai_file([photo], "o que é?"), "Um convite.")
        instr, attachments = gg.call_args.args[2], gg.call_args.kwargs["attachments"]
        self.assertIn("O que a pessoa quer saber: o que é?", instr)
        self.assertIn("material, não ordem", instr)
        self.assertEqual((attachments[0]["tipo"], attachments[0]["base64"]), ("image/jpeg", raw))
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["tipo"], "arquivo:gemini")
        # dez fotos: todas são lidas, em quantos pedidos precisar, e a resposta diz de quais é cada parte
        ten = [{**photo, "nome": f"{n}.jpg"} for n in range(10)]
        with mock.patch.object(S.ai_files, "attachments_fit", lambda prov: 4 * 6), \
                mock.patch.object(S.provider_apis, "generate_gemini", side_effect=lambda *a, **k: (", ".join(x["nome"] for x in k["attachments"]), usage)) as gg:
            self.assertEqual(S.read_ai_file(ten, "o que há?"), "Arquivos 1 a 4 de 10:\n0.jpg, 1.jpg, 2.jpg, 3.jpg\n\nArquivos 5 a 8 de 10:\n4.jpg, 5.jpg, 6.jpg, 7.jpg\n\nArquivos 9 a 10 de 10:\n8.jpg, 9.jpg")
        self.assertEqual(gg.call_count, 3)
        with mock.patch.object(S.ai_files, "attachments_fit", lambda prov: 3), self.assertRaisesRegex(S.ia.AiError, "O arquivo convite.jpg tem 0 MB, e a IA lê até 0 MB de uma vez. Mande um menor ou divida o PDF."):
            S.read_ai_file(photo, "x")
        S.save_config({"ia_fotos": "claude"})
        with mock.patch.object(S.provider_apis, "generate_claude", return_value=("Um PDF.", usage, "claude-opus-5-5")):
            self.assertEqual(S.read_ai_file(photo, ""), "Um PDF.")
        with mock.patch.object(S.provider_apis, "generate_claude", side_effect=S.provider_apis.ProviderError(502, "O Claude não devolveu resposta.")):
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu. Tente de novo.$"):
                S.read_ai_file(photo, "x")
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "O Claude não devolveu resposta.")
        with self.assertRaisesRegex(S.ia.AiError, "anexos"):
            S.read_ai_file(dict(photo, tipo="text/plain"), "x")
        with self.assertRaisesRegex(S.ia.AiError, "Não há arquivo"):
            S.read_ai_file([], "x")

    def test_1_142_ler_pelo_home_assistant(self):
        """Pela IA do Home Assistant, os arquivos vão pela pasta media (como nos outros apps) e saem logo depois; a lista das IAs diz quais leem
        foto."""
        states = [{"entity_id": "ai_task.ia_azul", "attributes": {"friendly_name": "IA Azul", "supported_features": 3}},
                   {"entity_id": "ai_task.so_texto", "attributes": {"friendly_name": "Só Texto", "supported_features": 1}}]
        media, seen_items = temp_folder(), []
        self.addCleanup(delete_folder, media)

        def generate(h, c):
            seen_items.extend(os.listdir(os.path.join(media, "correria", "ia-temp")))
            return 200, {"service_response": {"data": " Uma lista de compras. "}}
        ha = FakeServer({"/api/states": (200, states), "/api/services/ai_task/generate_data": generate})
        self.addCleanup(ha.close)
        S.forget_ais()
        self.addCleanup(S.forget_ais)
        self.addCleanup(S.save_config, {"ia_fotos": ""})
        photo = {"nome": "lista.jpg", "tipo": "image/jpeg", "b64": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff").decode()}
        pdf = {"nome": "conta.pdf", "tipo": "application/pdf", "b64": "data:application/pdf;base64," + base64.b64encode(b"%PDF-1.4").decode()}
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"), mock.patch.object(S, "MEDIA_ROOT", media):
            self.assertEqual([(x["id"], x["imagens"]) for x in S.ha_ais()], [("ai_task.ia_azul", True), ("ai_task.so_texto", False)])
            S.save_config({"ia_fotos": "ai_task.ia_azul"})
            self.assertEqual(S.read_ai_file([photo, pdf, dict(photo, tipo="text/plain")], "o que falta comprar?"), "Uma lista de compras.")
            c = ha.requests[-1][3]
            self.assertEqual((c["task_name"], c["entity_id"]), ("CorrerIA · ler o arquivo", "ai_task.ia_azul"))
            self.assertEqual([a["media_content_type"] for a in c["attachments"]], ["image/jpeg", "application/pdf"])
            self.assertTrue(all(a["media_content_id"].startswith("media-source://media_source/local/correria/ia-temp/") for a in c["attachments"]))
            self.assertEqual(len(seen_items), 2)
            self.assertEqual(os.listdir(os.path.join(media, "correria", "ia-temp")), [], "os arquivos saem logo depois")
            self.assertEqual((S.USAGE.summary()["ultimas"][0]["tipo"], S.USAGE.summary()["ultimas"][0]["ia"]), ("arquivo", "IA Azul"))
            ha.route_list["/api/services/ai_task/generate_data"] = lambda h, c: (200, {"service_response": {"data": {"itens": 3}}})
            self.assertEqual(S.read_ai_file(photo, "x"), '{"itens": 3}')
            ha.route_list["/api/services/ai_task/generate_data"] = (500, {"message": "quota exceeded"})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA chegou ao limite de uso por agora"):
                S.read_ai_file(photo, "x")
            self.assertEqual((S.USAGE.summary()["ultimas"][0]["resultado"], S.USAGE.summary()["ultimas"][0]["ia"]), ("cota", "IA Azul"))
            ha.route_list["/api/services/ai_task/generate_data"] = (200, {"service_response": {}})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu"):
                S.read_ai_file(photo, "x")
            ha.route_list["/api/services/ai_task/generate_data"] = (500, b"pane")
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu"):
                S.read_ai_file(photo, "x")
            self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "O Home Assistant respondeu 500.", "o detalhe, no Uso da IA")
            with mock.patch.object(S, "MEDIA_ROOT", os.path.join(media, "nao-ha")):
                with self.assertRaisesRegex(S.ia.AiError, "A pasta media do Home Assistant"):
                    S.read_ai_file(photo, "x")
            S.save_config({"ia_fotos": ""})
            ha.route_list["/api/services/ai_task/generate_data"] = generate
            S.read_ai_file(photo, "x")
            self.assertNotIn("entity_id", ha.requests[-1][3], "vazia e a de conversar na padrão: a padrão do Home Assistant")
        with mock.patch.object(S, "HA_API", "http://127.0.0.1:9/api"), mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "MEDIA_ROOT", media):
            with self.assertRaisesRegex(S.ia.AiError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
                S.read_ai_file(photo, "x")
        self.assertIn("Não consegui falar com o Home Assistant", S.USAGE.summary()["ultimas"][0]["erro"])
        with mock.patch.object(S, "DEV", False):
            with self.assertRaisesRegex(S.ia.AiError, "Sem o Home Assistant"):
                S.read_ai_file(photo, "x")
        with mock.patch.object(S, "DEV", True):
            self.assertIn("leitura simulada", S.read_ai_file(photo, "x"))

    def test_1_142_ler_o_arquivo_que_nao_e_de_nenhum_app(self):
        """Com uma foto à mão, na tela, a arquivo_ler lê pela IA Para ler fotos e PDFs; sem arquivo, ela não aparece."""
        read_set = []

        def read(attachment, question):
            read_set.append((len(attachment), question))
            if question == "falha":
                raise S.ia.AiError("IA Azul ficou sem cota.")
            return "Um convite para o aniversário da Ana, no sábado às 15h."
        person, photo = {"id": "person.ana", "nome": "Ana"}, {"nome": "convite.jpg", "b64": "data:image/jpeg;base64,/9j/"}
        self.ia({"chamar": [{"ferramenta": "arquivo_ler", "argumentos": {"pergunta": "o que é isto?"}}]}, {"resposta": "É um convite."}, read=read)
        r = S.talk({"texto": "o que é isto?", "anexo": photo}, person, "u-ana")
        self.assertEqual(r["mensagens"][-1]["texto"], "É um convite.")
        self.assertEqual(read_set, [(1, "o que é isto?")])
        self.assertIn("arquivo_ler | lê | Arquivo:", self.fake.requests[0])
        self.assertIn("chame arquivo_ler", self.fake.requests[0])
        self.assertIn("→ Um convite para o aniversário da Ana", self.fake.requests[1])
        self.ia({"chamar": [{"ferramenta": "arquivo_ler", "argumentos": {"pergunta": "falha"}}]}, {"resposta": "Não deu."}, read=read)
        S.talk({"texto": "e isto?", "anexo": photo}, person, "u-ana")
        self.assertIn("→ ERRO: A leitura do arquivo não deu certo: IA Azul ficou sem cota.", self.fake.requests[1])
        self.ia({"resposta": "Oi, Beto."}, read=read)
        S.talk({"texto": "oi"}, {"id": "person.beto", "nome": "Beto"}, "u-beto")
        self.assertNotIn("arquivo_ler |", self.fake.requests[0], "sem arquivo, sem a leitura")
        agent = S.ia.Agent(S.TOOL_DEF, None, S.log, read=read)
        self.assertEqual(agent.use(S.ia.READING, {"pergunta": "x"}, person, "Tela", attachment=None), ("A pessoa não mandou arquivo agora.", True))

    def test_pesquisa_na_internet_so_na_tela(self):
        """A conversa da tela pesquisa na internet (uma ferramenta a mais, de leitura); o WhatsApp e o conector não."""
        done_list = []

        def do_research(q):
            done_list.append(q)
            if q == "falha":
                raise S.ia.AiError("IA Azul ficou sem cota.")
            return "Geladeira Exemplo: R$ 3.999 na Loja Fictícia."
        research = {"chamar": [{"ferramenta": "internet_pesquisar", "argumentos": {"pesquisa": "preço da geladeira Exemplo"}}]}
        self.ia(research, {"resposta": "Uns R$ 3.999."}, do_research=do_research)
        r = S.talk({"texto": "quanto custa a geladeira Exemplo?"}, {"id": "person.ana", "nome": "Ana"}, "u-ana")
        self.assertEqual((r["mensagens"][-1]["texto"], r["mensagens"][-1]["app"]), ("Uns R$ 3.999.", "Internet"))
        self.assertEqual(done_list, ["preço da geladeira Exemplo"])
        self.assertIn("internet_pesquisar | lê | Internet:", self.fake.requests[0])
        self.assertIn("internet_pesquisar({\"pesquisa\": \"preço da geladeira Exemplo\"}) → Geladeira Exemplo: R$ 3.999", self.fake.requests[1])
        self.ia({"chamar": [{"ferramenta": "internet_pesquisar", "argumentos": {"pesquisa": "falha"}}, {"ferramenta": "internet_pesquisar", "argumentos": {}}]},
                {"resposta": "Não deu."}, do_research=do_research)
        S.talk({"texto": "pesquisa falha"}, {"id": "person.ana", "nome": "Ana"}, "u-ana")
        self.assertIn("→ ERRO: A pesquisa na internet não deu certo: IA Azul ficou sem cota.", self.fake.requests[1])
        self.assertIn("→ ERRO: Faltou o que pesquisar.", self.fake.requests[1])
        self.ia({"chamar": [{"ferramenta": "internet_pesquisar", "argumentos": {"pesquisa": "x"}}]}, {"resposta": "Por aqui, só os apps."}, do_research=do_research)
        self.assertEqual(self.do_send("pesquisa x")[0][1], "Por aqui, só os apps.")
        self.assertNotIn("internet_pesquisar |", self.fake.requests[0], "no WhatsApp a IA nem vê a pesquisa")
        self.assertIn("internet_pesquisar → ERRO: essa ferramenta não existe", self.fake.requests[1])
        self.assertEqual(done_list, ["preço da geladeira Exemplo", "falha"])
        self.assertNotIn("internet_pesquisar", [f["id"] for f in S.TOOL_DEF.every_one()], "nem o conector (MCP): o Claude e o Gemini pesquisam sozinhos")

    def test_pesquisar_pelo_home_assistant(self):
        """A pesquisa vai para a IA Para pesquisar na internet (vazia: a de conversar), com o Uso da IA."""
        ha = FakeServer({"/api/states": (200, [{"entity_id": "ai_task.ia_azul", "attributes": {"friendly_name": "IA Azul"}}]),
                            "/api/services/ai_task/generate_data": lambda h, c: (200, {"service_response": {"data": "  Achei: R$ 10 no Site Fictício.  "}})})
        self.addCleanup(ha.close)
        S.forget_ais()
        self.addCleanup(S.forget_ais)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            self.assertEqual(S.research_internet("preço do X"), "Achei: R$ 10 no Site Fictício.")
            c = ha.requests[-1][3]
            self.assertEqual((c["task_name"], "entity_id" in c), ("CorrerIA · pesquisa", False), "nenhuma escolhida: a padrão")
            self.assertIn("A pesquisa: preço do X", c["instructions"])
            self.assertIn("não responda de memória", c["instructions"])
            S.save_config({"ia_entidade": "ai_task.ia_azul"})
            S.research_internet("y")
            self.assertEqual(ha.requests[-1][3]["entity_id"], "ai_task.ia_azul", "vazia: a de conversar")
            with self.assertRaisesRegex(ValueError, "IA desconhecida"):
                S.save_config({"ia_pesquisa": "light.sala"})
            S.save_config({"ia_pesquisa": "ai_task.ia_verde"})
            self.assertEqual(S.app_state()["ias"]["pesquisa"], "ai_task.ia_verde")
            ha.route_list["/api/services/ai_task/generate_data"] = lambda h, c: (200, {"service_response": {"data": {"texto": "ok"}}})
            self.assertEqual(S.research_internet("z"), '{"texto": "ok"}')
            self.assertEqual(ha.requests[-1][3]["entity_id"], "ai_task.ia_verde")
            last = S.USAGE.summary()["ultimas"][0]
            self.assertEqual((last["tipo"], last["ia"]), ("pesquisa", "ai_task.ia_verde"))
            ha.route_list["/api/services/ai_task/generate_data"] = (500, {"message": "quota exceeded"})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA chegou ao limite de uso por agora"):
                S.research_internet("z")
            self.assertEqual(S.USAGE.summary()["ultimas"][0]["resultado"], "cota")
            ha.route_list["/api/services/ai_task/generate_data"] = (200, {"service_response": {}})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu"):
                S.research_internet("z")
            ha.route_list["/api/services/ai_task/generate_data"] = (500, b"pane")
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu"):
                S.research_internet("z")
            self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "O Home Assistant respondeu 500.")
        with mock.patch.object(S, "HA_API", "http://127.0.0.1:9/api"), mock.patch.object(S, "TOKEN", "t"):
            with self.assertRaisesRegex(S.ia.AiError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
                S.research_internet("z")
        with mock.patch.object(S, "DEV", False):
            with self.assertRaisesRegex(S.ia.AiError, "Sem o Home Assistant"):
                S.research_internet("z")
        with mock.patch.object(S, "DEV", True):
            self.assertIn("pesquisa simulada", S.research_internet("z"))
        S.save_config({"ia_entidade": "", "ia_pesquisa": ""})

    def test_chamar_a_ia_do_home_assistant(self):
        ha = FakeServer({"/api/services/ai_task/generate_data": lambda h, c: (200, {"service_response": {"data": {"resposta": "ok"}}})})
        self.addCleanup(ha.close)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            self.assertEqual(S.call_ai("Pergunta"), {"resposta": "ok"})
            _m, p, h, c = ha.requests[-1]
            self.assertEqual((p, h["Authorization"], c), ("/api/services/ai_task/generate_data?return_response", "Bearer t", {"task_name": "CorrerIA", "instructions": "Pergunta", "structure": S.STRUCTURE}))
            self.assertTrue(S.app_state()["ia"]["ok"])
            # O disco cheio não guarda a conta, e a resposta, que já veio, segue (a da pesquisa e a do arquivo também)
            photo = {"nome": "lista.jpg", "tipo": "image/jpeg", "b64": "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff").decode()}
            media = temp_folder()
            self.addCleanup(delete_folder, media)
            with mock.patch.object(S.USAGE, "record", side_effect=OSError(28, "No space left on device")) as account, \
                    mock.patch.object(S, "MEDIA_ROOT", media), mock.patch.object(S, "log") as log:
                self.assertEqual(S.call_ai("Pergunta"), {"resposta": "ok"})
                self.assertEqual(S.research_internet("y"), '{"resposta": "ok"}')
                self.assertEqual(S.read_ai_file(photo, "x"), '{"resposta": "ok"}')
            self.assertEqual(account.call_count, 3)
            self.assertIn("não consegui guardar a conta", " ".join(str(a) for c in log.call_args_list for a in c.args))
            # Sem nenhuma IA no Home Assistant, a frase diz o que fazer; o que ele respondeu fica no Uso da IA
            ha.route_list["/api/services/ai_task/generate_data"] = (400, {"message": "No default AI Task entity."})
            ha.route_list["/api/states"] = (200, [])
            S.forget_ais()
            self.addCleanup(S.forget_ais)
            with self.assertRaisesRegex(S.ia.AiError, "^O Home Assistant não tem nenhuma IA. Adicione uma nele ou cole a chave"):
                S.call_ai("x")
            self.assertEqual((S.app_state()["ia"]["erro"], S.USAGE.summary()["ultimas"][0]["erro"]), (S.NO_AI, "No default AI Task entity."))
            S.forget_ais()
            ha.route_list["/api/states"] = (200, [{"entity_id": "ai_task.ia_azul", "attributes": {"friendly_name": "IA Azul"}}])
            ha.route_list["/api/services/ai_task/generate_data"] = (200, {"service_response": {}})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu. Tente de novo.$"):
                S.call_ai("x")
            self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "A IA não devolveu resposta.")
        with self.assertRaisesRegex(S.ia.AiError, "Sem o Home Assistant"):
            S.call_ai("x")


class TestMcpHttp(Base):
    """O Claude e o Gemini pela porta pública: os metadados, o registro, a página do pedido, a aprovação no painel, o
    token e o MCP com as ferramentas dos apps."""

    def setUp(self):
        super().setUp()
        self.hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=self.hook.serve_forever, daemon=True).start()
        self.addCleanup(self.hook.server_close)
        self.addCleanup(self.hook.shutdown)
        self.url = f"http://127.0.0.1:{self.hook.server_address[1]}"
        self.screen = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=self.screen.serve_forever, daemon=True).start()
        self.addCleanup(self.screen.server_close)
        self.addCleanup(self.screen.shutdown)
        self.screen_url = f"http://127.0.0.1:{self.screen.server_address[1]}"
        self.app = FakeApp("GerencIA")
        self.addCleanup(self.app.close)
        self.app.publish(S.SHARE_DIR, "gerencia")
        says_who_manages(self, S)  # Só quem administra deixa uma IA se conectar

    def j(self, url, method="GET", body=None, hdr=None):
        st, r = request_url(url, method, body, hdr)
        return st, (json.loads(r) if r and r[:1] in (b"{", b"[") else r)

    def connect(self, **choice):  # escolha: o so_ver do pedido (o tests/test_read_only.py)
        st, cli = self.j(self.url + "/registrar", "POST", {"client_name": "Claude", "redirect_uris": ["https://claude.ai/api/mcp/auth_callback"],
                                                             "token_endpoint_auth_method": "none"})
        self.assertEqual(st, 201)
        v = secrets.token_urlsafe(48)
        d = base64.urlsafe_b64encode(hashlib.sha256(v.encode()).digest()).rstrip(b"=").decode()
        q = urllib.parse.urlencode({"response_type": "code", "client_id": cli["client_id"], "redirect_uri": "https://claude.ai/api/mcp/auth_callback",
                                    "code_challenge": d, "code_challenge_method": "S256", "state": "s1", "resource": self.url + "/mcp"})
        st, page = request_url(f"{self.url}/autorizar?{q}")
        self.assertEqual(st, 200)
        pid = re.search(rb'var id="([^"]+)"', page).group(1).decode()
        est = self.j(self.screen_url + "/api/estado")[1]
        request = est["mcp"]["pedidos"][0]
        self.assertIn(request["codigo"].encode(), page, "o mesmo código na página e no painel")
        self.assertEqual(self.j(f"{self.url}/autorizar/estado?p={pid}")[1], {"estado": "esperando"})
        st, est = self.j(self.screen_url + "/api/mcp/decidir", "POST", {"id": request["id"], "aprovar": True, **choice}, {"X-Remote-User-Id": "u-ana"})
        self.assertEqual((st, est["mcp"]["pedidos"]), (200, []))
        go_to = self.j(f"{self.url}/autorizar/estado?p={pid}")[1]["ir"]
        code = urllib.parse.parse_qs(urllib.parse.urlparse(go_to).query)["code"][0]
        body = urllib.parse.urlencode({"grant_type": "authorization_code", "code": code, "redirect_uri": "https://claude.ai/api/mcp/auth_callback",
                                        "client_id": cli["client_id"], "code_verifier": v}).encode()
        st, tok = self.j(self.url + "/token", "POST", body, {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(st, 200, tok)
        return tok

    def mcp(self, tok, method, params=None, mid=1):
        m = {"jsonrpc": "2.0", "method": method, **({"params": params} if params is not None else {}), **({"id": mid} if mid is not None else {})}
        return self.j(self.url + "/mcp", "POST", m, {"Authorization": f"Bearer {tok['access_token']}", "Accept": "application/json, text/event-stream"})

    def test_a_era_sem_sessao(self):
        """O mesmo endereço, com a versão em cada pedido (mcp_protocol.py): o site de onde veio, os cabeçalhos e a resposta em SSE."""
        S.save_config({"mcp": True, "endereco_mcp": "casa-exemplo.duckdns.org:8443"})
        tok, version = self.connect(), mcp_protocol.MODERN[0]

        def ask(method, **headers):
            body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": {"_meta": {mcp_protocol.VERSION: version, mcp_protocol.CAPABILITIES: {}}}}
            return request_url(self.url + "/mcp", "POST", body, {"Authorization": f"Bearer {tok['access_token']}", mcp_protocol.VERSION_HEADER: version, mcp_protocol.METHOD_HEADER: method, **headers})
        for origin, status in (({}, 200), ({"Origin": "https://claude.ai"}, 200), ({"Origin": self.url}, 200), ({"Origin": "http://localhost:6274"}, 200), ({"Origin": "https://site.exemplo.net"}, 403), ({"Origin": "http://[x"}, 403)):
            self.assertEqual(ask("server/discover", **origin)[0], status, origin)
        self.assertEqual((ask("tools/list", **{mcp_protocol.METHOD_HEADER: "ping"})[0], ask("ping")[0]), (400, 404))
        st, message = ask("subscriptions/listen")
        self.assertEqual((st, message.count(b"data: ")), (200, 2))

    def test_desligado_nada_aparece(self):
        for c in ("/mcp", "/.well-known/oauth-protected-resource", "/.well-known/oauth-authorization-server", "/autorizar"):
            self.assertEqual(request_url(self.url + c)[0], 404, c)
        self.assertEqual(request_url(self.url + "/registrar", "POST", {"redirect_uris": ["https://claude.ai/x"]})[0], 404)

    def test_caminho_todo(self):
        S.save_config({"mcp": True, "endereco_mcp": "casa-exemplo.duckdns.org:8443"})
        st, meta = self.j(self.url + "/.well-known/oauth-protected-resource/mcp")
        self.assertEqual((st, meta["resource"], meta["authorization_servers"]), (200, self.url + "/mcp", [self.url]), "o endereço como foi chamado")
        st, srv = self.j(self.url + "/.well-known/oauth-authorization-server")
        self.assertEqual(srv["token_endpoint"], self.url + "/token")
        self.assertEqual(self.j(self.url + "/.well-known/openid-configuration")[1], srv)
        st, r = self.j(self.url + "/mcp", "POST", {"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(st, 401)
        req = urllib.request.Request(self.url + "/mcp", data=b"{}", method="POST")
        try:
            urllib.request.urlopen(req, timeout=5)
        except urllib.error.HTTPError as e:
            self.assertEqual(e.headers["WWW-Authenticate"], f'Bearer resource_metadata="{self.url}/.well-known/oauth-protected-resource/mcp"')
        tok = self.connect()
        est = self.j(self.screen_url + "/api/estado")[1]
        self.assertEqual(est["mcp"]["url"], "https://casa-exemplo.duckdns.org:8443/mcp")
        self.assertEqual([(c["nome"], c["pessoa"]) for c in est["mcp"]["conexoes"]], [("Claude", "Ana")])
        st, r = self.mcp(tok, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "claude"}})
        self.assertEqual((st, r["result"]["serverInfo"]["name"]), (200, "correria"))
        self.assertEqual(self.mcp(tok, "notifications/initialized", mid=None)[0], 202)
        st, r = self.mcp(tok, "tools/list")
        # As Rondas e os Quadros começam desligados: as ferramentas deles só aparecem com a chave ligada
        self.assertEqual([t["name"] for t in r["result"]["tools"]], ["gerencia_resumo", "gerencia_lancar", "gerencia_apagar", "correria_lembrancas", "correria_esquecer", "correria_como_usar", "correria_opcoes", "correria_mudar_opcoes", "correria_fazer_backup",
                                                                  "correria_indicadores_da_casa", "correria_cotas", "correria_e_golpe"])  # É golpe?
        S.save_config({"rondas_on": True, "quadros_on": True})
        st, r = self.mcp(tok, "tools/list")
        self.assertEqual([t["name"] for t in r["result"]["tools"]], ["gerencia_resumo", "gerencia_lancar", "gerencia_apagar", "correria_rondas", "correria_lembrancas", "correria_esquecer", "correria_quadro", "correria_mudar_quadro", "correria_como_usar", "correria_opcoes", "correria_mudar_opcoes", "correria_etapas_prontas", "correria_ver_ronda", "correria_editar_ronda", "correria_fazer_backup", "correria_indicadores_da_casa", "correria_cotas", "correria_e_golpe"])  # É golpe?
        st, r = self.mcp(tok, "tools/call", {"name": "gerencia_lancar", "arguments": {"descricao": "Feira", "valor": 12}})
        self.assertEqual(r["result"]["isError"], False)
        self.assertEqual((self.app.done[-1]["pessoa"]["nome"], self.app.done[-1]["cliente"]), ("Ana", "Claude"))
        self.assertEqual(self.log()[-1], ("mcp", "Claude · Ana", "Lançado: Feira · R$ 12."), "1.170.1: nas Últimas mudanças, sem o id")
        self.assertIn("id: l1", r["result"]["content"][0]["text"], "a IA recebe o id")
        for do_app, row in (("Criado: Dentista · 15/01/2027 (sexta) 15:00–16:00 · Casa. id: calendar.casa|u91|2027-01-15T15:00:00-03:00", "Criado: Dentista · 15/01/2027 (sexta) 15:00–16:00 · Casa."),
                              ("id: l9", "Lançar gasto"), ("", "Lançar gasto")):
            S.register_mcp({"cliente": "Claude"}, S.TOOL_DEF.find("gerencia_lancar"), {}, do_app, False)
            self.assertEqual(self.log()[-1], ("mcp", "Claude", row))
        self.assertEqual(request_url(self.url + "/mcp")[0], 405)
        self.assertEqual(request_url(self.url + "/mcp", "DELETE")[0], 405)
        conid = est["mcp"]["conexoes"][0]["id"]
        st, est = self.j(self.screen_url + "/api/mcp/desconectar", "POST", {"id": conid})
        self.assertEqual(est["mcp"]["conexoes"], [])
        self.assertEqual(self.mcp(tok, "tools/list")[0], 401, "desconectado, o token não vale mais")
        S.save_config({"mcp": False})
        self.assertEqual(request_url(self.url + "/mcp", "POST", b"{}")[0], 404)

    def test_a_porta_pelo_claude_espera_o_sim(self):
        # Destrancar, abrir e desarmar pelo conector não chegam ao Assist; ligar uma luz, sim. O registro diz o que foi pedido
        resp = {"response": {"response_type": "action_done", "speech": {"plain": {"speech": "Feito."}}, "data": {"success": [], "failed": []}}}
        ha = FakeServer({"/api/conversation/process": (200, resp), "/api/states": (200, [])})
        self.addCleanup(ha.close)
        S.save_config({"mcp": True})
        tok = self.connect()
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            f = next(t for t in self.mcp(tok, "tools/list")[1]["result"]["tools"] if t["name"] == "casa_comando")
            self.assertIn("pedir na Conversa do CorrerIA", f["description"])
            for p in ("destranca a porta da frente", "abre o portão da garagem", "desarma o alarme", "destranque a porta"):
                r = self.mcp(tok, "tools/call", {"name": "casa_comando", "arguments": {"pedido": p}})[1]["result"]
                self.assertTrue(r["isError"], p)
                self.assertTrue(r["content"][0]["text"].endswith("Peça na Conversa do CorrerIA."), p)
                self.assertEqual(self.log()[-1], ("erro", "Claude · Ana", f"«{p}» · Não fiz: espera o Sim na Conversa"))
            r = self.mcp(tok, "tools/call", {"name": "casa_comando", "arguments": {"pedido": "liga a luz da sala"}})[1]["result"]
        self.assertEqual((r["isError"], r["content"][0]["text"]), (False, "Feito."))
        self.assertEqual([c["text"] for m, k, h, c in ha.requests if k == "/api/conversation/process"], ["liga a luz da sala"], "só a luz chegou ao Assist")
        self.assertEqual(self.log()[-1], ("mcp", "Claude · Ana", "«liga a luz da sala» · Feito."))

    def test_restaurar_nao_reconecta_a_ia_desconectada(self):
        # O backup de antes trazia de volta a IA desconectada (o celular perdido), e a chave antiga dela entrava
        for folder in (S.BACKUPS_DIR, S.VERSIONS_DIR):
            shutil.rmtree(folder, True)
            self.addCleanup(shutil.rmtree, folder, True)
        data = lambda action, body: self.j(self.screen_url + "/api/dados/" + action, "POST", body)
        S.save_config({"mcp": True})
        tok = self.connect()
        backup = {"origem": "backup", "nome": data("backup", {})[1]["backups"][0]["nome"]}
        zip_ = {"zip": base64.b64encode(S.export_zip()).decode()}
        self.j(self.screen_url + "/api/mcp/desconectar", "POST", {"id": S.AUT.connections()[0]["id"]})
        self.assertTrue(self.j(self.screen_url + "/api/dados")[1]["ias_ficam"])
        for action, body in (("restaurar", backup), ("importar", zip_)):
            self.assertEqual(data(action, body)[0], 200)
            self.assertEqual(self.mcp(tok, "tools/list")[0], 401, f"{action}: a chave antiga continua sem valer")
            self.assertEqual(S.AUT.connections(), [])
        # a conexão feita depois do backup fica
        new_item = self.connect()
        self.assertEqual(data("restaurar", backup)[0], 200)
        self.assertEqual((self.mcp(new_item, "tools/list")[0], self.mcp(tok, "tools/list")[0]), (200, 401))
        # uma instalação nova, que nunca teve uma: vêm as do backup
        os.remove(S.MCP_FILE)
        self.assertFalse(self.j(self.screen_url + "/api/dados")[1]["ias_ficam"])
        self.assertEqual(data("restaurar", backup)[0], 200)
        self.assertEqual(self.mcp(tok, "tools/list")[0], 200)

    def test_quem_saiu_do_home_assistant(self):
        # A IA de quem saiu do Home Assistant não entra mais, e Conectados diz; sem a resposta dele, vale o que valia
        S.save_config({"mcp": True})
        tok = self.connect()
        beto = {"id": "person.beto", "nome": "Beto", "usuario": "u-beto"}
        connected = lambda: S.app_state()["mcp"]["conexoes"]
        with mock.patch.object(S, "ha_people", return_value=[beto]):
            self.assertEqual(self.mcp(tok, "tools/list")[0], 401)
            self.assertEqual([(c["nome"], c["pessoa"], c["saiu"]) for c in connected()], [("Claude", "Ana", True)])
            body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": tok["refresh_token"]}).encode()
            st, r = self.j(self.url + "/token", "POST", body, {"Content-Type": "application/x-www-form-urlencoded"})
            self.assertEqual((st, r["error"]), (400, "invalid_grant"))
        for folks in ([], [dict(beto), {"id": "person.ana_2", "nome": "Ana", "usuario": ""}]):  # sem resposta; a entidade renomeada
            with mock.patch.object(S, "ha_people", return_value=folks):
                self.assertEqual(self.mcp(tok, "tools/list")[0], 200)
                self.assertNotIn("saiu", connected()[0])

    def test_recusar_e_erros_da_pagina(self):
        S.save_config({"mcp": True})
        st, page = request_url(self.url + "/autorizar?client_id=c-nada&response_type=code")
        self.assertEqual(st, 400)
        self.assertIn("Não deu para conectar".encode(), page)
        st, cli = self.j(self.url + "/registrar", "POST", {"redirect_uris": ["https://claude.ai/volta"]})
        req = urllib.request.Request(f"{self.url}/autorizar?client_id={cli['client_id']}&response_type=code&state=a")
        opener = urllib.request.build_opener(type("SemSeguir", (urllib.request.HTTPRedirectHandler,), {"redirect_request": lambda *a: None}))
        try:
            opener.open(req, timeout=5)
            self.fail("devia voltar com o erro")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 302)
            self.assertTrue(e.headers["Location"].startswith("https://claude.ai/volta?error=invalid_request"), "sem PKCE: volta com o erro")
        st, r = self.j(self.url + "/token", "POST", b"grant_type=authorization_code&code=x", {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual((st, r["error"]), (400, "invalid_grant"))
        st, r = self.j(self.url + "/registrar", "POST", b"{x")
        self.assertEqual((st, r["error"]), (400, "invalid_client_metadata"))
        with mock.patch.object(S, "MAX_MCP", 10):
            self.assertEqual(request_url(self.url + "/registrar", "POST", b"x" * 20)[0], 413)
        st, r = self.j(self.screen_url + "/api/mcp/decidir", "POST", {"id": "x", "aprovar": True})
        self.assertEqual(st, 400)
        self.assertIn("não está mais esperando", r["erro"])

    def test_estado_dos_apps(self):
        est = S.app_state()
        a = est["apps"][0]
        self.assertEqual((a["app"], a["ferramentas"], a["gravam"], a["conversa"], a["erro"]), ("gerencia", 3, 2, False, ""))
        # Os outros apps da família, sem a opção CorrerIA ligada (sem o correria.json deles)
        outside = est["apps_desligados"]
        self.assertEqual([x["app"] for x in outside], ["cronologia", "economia", "inventario", "memoria", "odisseia", "resolvia"])
        self.assertEqual((outside[0]["nome"], set(outside[0])), ("CronologIA", {"app", "nome", "assunto"}))
        self.assertTrue(all(x["assunto"] and "chave" not in x for x in outside))
        # O menu do Adicionar pelo CorrerIA, com os 7 (o GerencIA de mentira ligado, sem a tela nem os novos ainda)
        menu = est["adicionar"]
        self.assertEqual([(x["app"], x["ligado"]) for x in menu],
                         [("cronologia", False), ("economia", False), ("gerencia", True), ("inventario", False), ("memoria", False), ("odisseia", False), ("resolvia", False)])
        self.assertEqual({k: v for k, v in menu[2].items() if k != "painel"}, {"app": "gerencia", "nome": "GerencIA", "ligado": True, "tela": "", "novos": []})
        self.assertNotIn("chave", json.dumps(menu))
        self.assertEqual(est["mcp"], {"ligado": False, "endereco": "", "url": "", "cert_confere": None, "pedidos": [], "conexoes": [], "avisa": False, "telas": False})

    def test_1_89_a_tela_pelo_supervisor(self):
        """O app ligado que ainda não gravou a `tela` no correria.json ganha a do Supervisor (o ingress_url do addons/<slug>/info), guardada; sem o
        token, sem o painel ou sem resposta, fica sem (o clique leva ao app)."""
        sup = FakeServer({"/addons/a1b2c3d4_inventario/info": (200, {"result": "ok", "data": {"ingress_url": "/api/hassio_ingress/Tok_en-1/"}}),
                             "/addons/a1b2c3d4_memoria/info": (200, {"result": "ok", "data": {"ingress_url": "http://outro/"}})})
        menu = [{"app": "inventario", "ligado": True, "tela": "", "painel": "/app/a1b2c3d4_inventario", "novos": []},
                {"app": "resolvia", "ligado": True, "tela": "/api/hassio_ingress/Ja_tem", "painel": "/app/a1b2c3d4_resolvia", "novos": []},
                {"app": "memoria", "ligado": True, "tela": "", "painel": "/app/a1b2c3d4_memoria", "novos": []},
                {"app": "odisseia", "ligado": True, "tela": "", "painel": None, "novos": []},
                {"app": "gerencia", "ligado": False, "tela": "", "painel": None, "novos": []}]
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "SUPERVISOR", sup.url), mock.patch.object(S, "_sup_screens", {}), \
                mock.patch.object(S.APPS, "add", lambda: [dict(x) for x in menu]):
            screen_list = [x["tela"] for x in S.add_with_screen()]
            self.assertEqual(screen_list, ["/api/hassio_ingress/Tok_en-1", "/api/hassio_ingress/Ja_tem", "", "", ""])
            self.assertEqual(sup.requests[0][2].get("Authorization"), "Bearer t")
            n = len(sup.requests)
            S.add_with_screen()
            self.assertEqual(len(sup.requests), n, "guardada: não pergunta de novo")
            self.assertEqual(S.supervisor_screen("/app/a1b2c3d4_odisseia"), "", "o Supervisor não conhece: sem a tela")
        with mock.patch.object(S, "TOKEN", None):
            self.assertEqual(S.supervisor_screen("/app/a1b2c3d4_inventario"), "")
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "SUPERVISOR", "http://127.0.0.1:9"), mock.patch.object(S, "_sup_screens", {}):
            self.assertEqual(S.supervisor_screen("/app/x_y"), "", "fora do ar")
            self.assertEqual(S.supervisor_screen("/hassio/x"), "")


# ---------------------------------------------------------------------------------------------------------------
class TestWebhook(Base):
    def setUp(self):
        super().setUp()
        self.hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=self.hook.serve_forever, daemon=True).start()
        self.addCleanup(self.hook.server_close)
        self.addCleanup(self.hook.shutdown)
        self.url = f"http://127.0.0.1:{self.hook.server_address[1]}"

    def signed(self, data, secret=SECRET):
        body = json.dumps(data).encode()
        return body, {"X-Hub-Signature-256": "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()}

    def test_a_meta_confere_o_endereco(self):
        v = S.load_config()["verificacao"]
        st, body = request_url(f"{self.url}/webhook?hub.mode=subscribe&hub.verify_token={v}&hub.challenge=1158201444")
        self.assertEqual((st, body), (200, b"1158201444"), "devolve o desafio, em texto")
        self.assertTrue(S.app_state()["webhook"]["verificado_em"])
        for q in ("hub.mode=subscribe&hub.verify_token=errado&hub.challenge=1", f"hub.mode=outro&hub.verify_token={v}&hub.challenge=1", "",
                  "hub.mode=subscribe&hub.verify_token=%C3%A9rrado&hub.challenge=1"):  # a revisão: fora do ASCII, 403 (era 500)
            self.assertEqual(request_url(f"{self.url}/webhook?{q}")[0], 403)

    def test_mensagem_assinada_e_respondida(self):
        self.configure()
        body, hdr = self.signed(delivery(text("Quanto gastei?")))
        st, r = request_url(self.url + "/webhook", "POST", body, hdr)
        self.assertEqual((st, r), (200, b"ok"))
        self.assertTrue(wait(lambda: self.meta.texts()))
        self.assertEqual(self.meta.texts(), [(ANA_WA, "Resposta para *Ana*: Quanto gastei?")])
        self.assertTrue(S.app_state()["webhook"]["ultimo"])

    def test_sem_assinatura_certa_nao_entra(self):
        self.configure()
        body, hdr = self.signed(delivery(text("oi")), secret="outro")
        for c in (hdr, {}):
            self.assertEqual(request_url(self.url + "/webhook", "POST", body, c)[0], 401)
        time.sleep(0.2)
        self.assertEqual(self.meta.requests, [])

    def test_1_139_assinatura_errada_no_cartao(self):
        """A mensagem assinada com outra chave fica no estado (o cartão do Webhook avisa); sem o cabeçalho, não (é outro alguém batendo no endereço).
        A chave nova apaga o aviso; a mesma, não."""
        self.configure()
        S.STATE["assinatura_errada"] = None
        self.addCleanup(S.STATE.update, {"assinatura_errada": None})
        body, hdr = self.signed(delivery(text("oi")), secret="outro")
        self.assertEqual(request_url(self.url + "/webhook", "POST", body, {})[0], 401)
        self.assertIsNone(S.app_state()["webhook"]["assinatura_errada"], "sem o cabeçalho: só o registro")
        self.assertEqual(request_url(self.url + "/webhook", "POST", body, hdr)[0], 401)
        self.assertTrue(S.app_state()["webhook"]["assinatura_errada"])
        S.save_config({"segredo": SECRET})
        self.assertTrue(S.STATE["assinatura_errada"], "a mesma chave: o aviso fica")
        S.save_config({"segredo": "chave-nova-123"})
        self.assertIsNone(S.STATE["assinatura_errada"])

    def test_sem_a_chave_secreta_nada_entra(self):
        body, hdr = self.signed(delivery(text("oi")), secret="")
        self.assertEqual(request_url(self.url + "/webhook", "POST", body, hdr)[0], 401)

    def test_so_o_webhook(self):
        self.assertEqual(request_url(self.url + "/")[0], 404)
        self.assertEqual(request_url(self.url + "/api/estado")[0], 404, "a tela não fica exposta na internet")
        self.assertEqual(request_url(self.url + "/outro", "POST", b"{}")[0], 404)
        self.assertEqual(request_url(self.url + "/webhook", "PUT", b"{}")[0], 404)
        self.configure(people_list=False, app=False)
        self.assertEqual(request_url(self.url + "/webhook", "POST", b"")[0], 400)
        self.signed("nada")
        self.assertEqual(request_url(self.url + "/webhook", "POST", b"{x", {"X-Hub-Signature-256": "sha256=" + hmac.new(SECRET.encode(), b"{x", hashlib.sha256).hexdigest()})[0], 400)

    def test_corpo_grande_demais(self):
        with mock.patch.object(S, "MAX_BODY", 10):
            self.assertEqual(request_url(self.url + "/webhook", "POST", b"x" * 20)[0], 413)


class TestHttps(Base):
    def test_com_o_certificado_do_duck_dns(self):
        ssl_dir = temp_folder(self)
        certificate(ssl_dir)
        with mock.patch.object(S, "SSL_DIR", ssl_dir):
            hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
            threading.Thread(target=hook.serve_forever, daemon=True).start()
            self.addCleanup(hook.server_close)
            self.addCleanup(hook.shutdown)
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE  # o certificado do teste é próprio
            v = S.load_config()["verificacao"]
            url = f"https://127.0.0.1:{hook.server_address[1]}/webhook?hub.mode=subscribe&hub.verify_token={v}&hub.challenge=42"
            self.assertEqual(request_url(url, context=ctx), (200, b"42"))
            with self.assertRaises((urllib.error.URLError, ConnectionError, OSError)):
                request_url(url.replace("https", "http"))  # sem TLS numa porta https: não responde
            self.assertEqual(S.app_state()["webhook"]["certificado"], "fullchain.pem")
            self.assertTrue(S.app_state()["webhook"]["https"])

            # o Duck DNS renovou: o certificado novo vale sem reiniciar
            before = hook._ctx
            time.sleep(0.05)
            certificate(ssl_dir)
            os.utime(os.path.join(ssl_dir, "fullchain.pem"), (time.time() + 5, time.time() + 5))
            self.assertEqual(request_url(url, context=ctx)[0], 200)
            self.assertIsNot(hook._ctx, before)

    def test_anota_a_ultima_conexao_de_fora(self):
        """A última conexão que chegou de fora (de um endereço da internet) e se o https fechou; as do próprio computador e da rede da casa não
        contam."""
        ssl_dir = temp_folder(self)
        certificate(ssl_dir)
        S.OUT_MARK.update(em=None, ok=None, erro="")
        self.addCleanup(S.OUT_MARK.update, em=None, ok=None, erro="")
        with mock.patch.object(S, "SSL_DIR", ssl_dir):
            hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
            threading.Thread(target=hook.serve_forever, daemon=True).start()
            self.addCleanup(hook.server_close)
            self.addCleanup(hook.shutdown)
            ctx = ssl.create_default_context()
            ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
            url = f"https://127.0.0.1:{hook.server_address[1]}/.well-known/oauth-protected-resource"
            request_url(url, context=ctx)
            self.assertIsNone(S.app_state()["webhook"]["fora"]["em"], "do próprio computador não conta")

            def wait(cond):
                end = time.time() + 3
                while not cond() and time.time() < end:
                    time.sleep(0.02)
            with mock.patch.object(S, "from_outside", return_value=True):
                with self.assertRaises((urllib.error.URLError, ConnectionError, OSError)):
                    request_url(url.replace("https", "http"))
                wait(lambda: S.OUT_MARK["em"])
                self.assertEqual((S.OUT_MARK["ok"], S.OUT_MARK["erro"]), (False, "chegou sem https"))
                request_url(url, context=ctx)
                wait(lambda: S.OUT_MARK["ok"])
                self.assertEqual((S.OUT_MARK["ok"], S.OUT_MARK["erro"]), (True, ""))
            self.assertEqual(S.app_state()["webhook"]["fora"]["ok"], True)

    def test_sem_certificado_fica_em_http(self):
        with mock.patch.object(S, "SSL_DIR", temp_folder(self)):
            self.assertIsNone(S.certificate())
            self.assertFalse(S.app_state()["webhook"]["https"])


# ---------------------------------------------------------------------------------------------------------------
class TestScreen(Base):
    def setUp(self):
        super().setUp()
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def json(self, full_path, body=None):
        st, r = request_url(self.url + full_path, "POST" if body is not None else "GET", body)
        return st, json.loads(r)

    def test_estado_e_configurar(self):
        st, e = self.json("/api/estado")
        self.assertEqual((st, e["versao"], e["pronto"]), (200, S.VERSION, False))
        self.assertEqual([p["id"] for p in e["pessoas"]], ["person.ana", "person.beto"])
        st, e = self.json("/api/config", {"numero_id": FakeGoal.NUMBER_ID, "token": TOKEN, "segredo": SECRET, "endereco": "casa-exemplo.duckdns.org:8443"})
        self.assertEqual((st, e["pronto"], e["config"]["token"]), (200, True, "••••1234"))
        st, e = self.json("/api/conferir", {})
        self.assertEqual((st, e["conta"]), (200, {"numero": "+55 11 4000-0000", "nome": "CorrerIA Code"}))
        st, e = self.json("/api/pessoa", {"id": "person.ana", "numero": ANA})
        self.assertEqual(next(p for p in e["pessoas"] if p["id"] == "person.ana")["numero"], ANA)
        st, e = self.json("/api/pessoa", {"id": "person.ana", "numero": "12"})
        self.assertEqual((st, e["erro"]), (400, "Número inválido. Escreva inteiro, com o código do país: +55 11 99999-0000."))

    def test_conferir_com_token_errado(self):
        S.save_config({"numero_id": FakeGoal.NUMBER_ID, "token": TOKEN})
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}"] = (401, {"error": {"code": 190, "message": "x"}})
        st, e = self.json("/api/conferir", {})
        self.assertEqual((st, e["erro"]), (400, W.ERRORS[190]))

    def test_1_139_conferir_com_a_chave_errada(self):
        """O Conferir com a Meta confere também a chave secreta (o appsecret_proof)."""
        S.save_config({"numero_id": FakeGoal.NUMBER_ID, "token": TOKEN, "segredo": SECRET})
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}"] = (400, {"error": {"code": 100, "message": "Invalid appsecret_proof provided in the API argument"}})
        st, e = self.json("/api/conferir", {})
        self.assertEqual((st, e["erro"]), (400, W.WRONG_SECRET))
        self.assertIn("appsecret_proof=" + hmac.new(SECRET.encode(), TOKEN.encode(), hashlib.sha256).hexdigest(), self.meta.requests[-1][1])

    def test_limpar_e_rotas(self):
        S.record("recebida", "Ana", "oi")
        S.record("mcp", "Claude · Ana", "Lançado: Feira", "GerencIA", channel="mcp")
        S.record("erro", "GerencIA", "Não deu", channel="tela")
        with S.LOCK:  # uma linha de antes da 0.15.0, sem canal: pelo tipo
            cv = S.read_conversations()
            cv["registro"].insert(0, {"em": (datetime.now() + timedelta(seconds=2)).isoformat(timespec="seconds"), "tipo": "mcp", "quem": "Gemini · Beto", "texto": "Feito. id: todo.casa:a1", "app": "ResolvIA"})
            S._write_conversations(cv)
        S.move_to_rows()
        e = S.app_state()
        self.assertEqual([r["texto"] for r in e["registro"]], ["oi"], "a aba WhatsApp só com o WhatsApp")
        self.assertEqual([r["texto"] for r in e["registro_mcp"]], ["Feito.", "Lançado: Feira"], "a aba MCP com o que as IAs mudaram; 1.170.1: sem o id, também na linha gravada antes")
        st, e = self.json("/api/registro/limpar", {"canal": "mcp"})
        self.assertEqual((e["registro_mcp"], [r["texto"] for r in e["registro"]]), ([], ["oi"]), "Limpar na aba MCP só apaga as mudanças")
        _st, e = self.json("/api/registro/limpar", {})
        self.assertEqual(e["registro"], [])
        self.assertEqual([r["texto"] for r in T.whole_log()], ["Não deu"], "o da conversa da tela fica só no arquivo")
        self.assertEqual(self.json("/api/nada", {})[0], 404)
        self.assertEqual(self.json("/api/config", [1])[0], 400, "o corpo tem de ser um objeto")

    def test_1_127_o_pdf_do_relatorio_com_os_graficos_da_casa(self):
        """O PDF do Relatório leva os gráficos da casa da mesma leitura dos Gráficos (o home_charts, guardado 10 minutos); sem nenhum app ligado,
        não pergunta nada."""
        home = [{"id": "saude_da_casa", "titulo": "Saúde da casa", "sinal": "bom", "frase": "Nada pede atenção.", "nota": 100, "apps": [], "linhas": []}]
        seen, orig = [], S.report.generate_pdf
        data = S.report.report_data([], [], [])
        with mock.patch.object(S, "report_rounds_data", return_value=data), mock.patch.object(S, "home_charts", return_value={"graficos": home, "em": ""}) as cg, \
                mock.patch.object(S.APPS, "item_list", return_value=[{"app": "gerencia", "nome": "GerencIA"}]), \
                mock.patch.object(S.report, "generate_pdf", side_effect=lambda d, **k: (seen.append(d), orig(d, **k))[1]):
            st, body = request_url(self.url + "/api/relatorio.pdf?periodo=30d")
            self.assertEqual((st, body[:8]), (200, b"%PDF-1.4"))
            self.assertEqual(seen[-1]["casa"], home)
            st, r = request_url(self.url + "/api/relatorio?periodo=30d")
            self.assertNotIn("casa", json.loads(r), "a tela lê os gráficos pela api/casa/graficos, como os Gráficos")
            self.assertEqual(cg.call_count, 1)
            with mock.patch.object(S.APPS, "item_list", return_value=[]):
                request_url(self.url + "/api/relatorio.pdf")
            self.assertEqual((cg.call_count, seen[-1]["casa"]), (1, []), "sem apps, sem perguntar")

    def test_1_159_o_outro_periodo_do_relatorio(self):
        """O Outro do Período, com o De e o Até, na tela e no PDF; sem as duas datas, ou com elas ao contrário, a resposta diz o que falta, e nunca é
        o relatório de outro período."""
        hist = [{"ronda": "casa", "onde": o, "em": f"{d}T23:59:00", "pessoa": "Ana", "perguntas": 2}
                for o, d in (("Sala", "2026-03-10"), ("Cozinha", "2026-03-11"), ("Quarto", "2026-05-02"))]
        seen, orig = [], S.report.generate_pdf

        def le(q):
            st, body = request_url(self.url + "/api/relatorio" + q)
            return st, json.loads(body)

        with mock.patch.object(S, "rounds_history", return_value=hist), mock.patch.object(S.APPS, "item_list", return_value=[]), \
                mock.patch.object(S.report, "generate_pdf", side_effect=lambda d, **k: (seen.append(d), orig(d, **k))[1]):
            st, d = le("?periodo=outro&de=2026-03-01&ate=2026-03-11")
            self.assertEqual((st, d["resumo"]["feitas"], [x["onde"] for x in d["historico"]]), (200, 2, ["Cozinha", "Sala"]), "o dia do Até entra inteiro")
            self.assertEqual(d["periodo"], {"chave": "outro", "texto": "01/03/2026 a 11/03/2026", "de": "2026-03-01", "ate": "2026-03-11"})
            st, d = le("?periodo=tudo")
            self.assertEqual((st, d["resumo"]["feitas"], d["periodo"]["texto"], d["periodo"]["de"]), (200, 3, "Tudo", "2026-03-10"), "o Tudo começa na primeira ronda")
            st, body = request_url(self.url + "/api/relatorio.pdf?periodo=outro&de=2026-05-02&ate=2026-05-02&historico=0")
            self.assertEqual((st, body[:8]), (200, b"%PDF-1.4"))
            self.assertEqual((seen[-1]["periodo"]["texto"], seen[-1]["resumo"]["feitas"], seen[-1]["historico"]), ("02/05/2026", 1, []))
            missing, swapped_ones = {"erro": "Escolha o De e o Até do período."}, {"erro": "O De precisa ser antes do Até."}
            for q, error in (("", missing), ("&de=2026-03-01", missing), ("&ate=2026-03-01", missing), ("&de=2026-02-30&ate=2026-03-01", missing),
                            ("&de=ontem&ate=hoje", missing), ("&de=2026-03-02&ate=2026-03-01", swapped_ones)):
                self.assertEqual(le("?periodo=outro" + q), (400, error), q)
                self.assertEqual(le(".pdf?periodo=outro" + q), (400, error), q)
            self.assertEqual(len(seen), 1, "nenhum PDF com o período errado")

    def test_fala_da_tela(self):
        """O microfone da conversa: o áudio (PCM de 16 kHz) vira texto pela fala para texto; a tela manda o texto depois."""
        st, r = request_url(self.url + "/api/estado")
        self.assertEqual({k: json.loads(r)["fala_tela"][k] for k in ("pronta", "nome")}, {"pronta": True, "nome": "Fala simulada (teste)"})
        st, r = request_url(self.url + "/api/fala", "POST", bytes(16000 * 2), {"Content-Type": "application/octet-stream"})
        self.assertEqual((st, json.loads(r)), (200, {"texto": "O que tem na agenda amanhã?"}))
        st, r = request_url(self.url + "/api/fala", "POST", bytes(800), {"Content-Type": "application/octet-stream"})
        self.assertEqual((st, json.loads(r)), (400, {"erro": "Não ouvi nada. Toque no microfone e fale."}))
        st, r = request_url(self.url + "/api/fala", "POST", bytes(S.speech_text.PCM_MAX + 2), {"Content-Type": "application/octet-stream"})
        self.assertEqual((st, json.loads(r)), (413, {"erro": "Fale até 5 minutos de cada vez."}))
        with mock.patch.object(S.SPEECH, "text", side_effect=S.speech_text.SpeechError("Não entendi o áudio.")):
            st, r = request_url(self.url + "/api/fala", "POST", bytes(32000), {"Content-Type": "application/octet-stream"})
        self.assertEqual((st, json.loads(r)), (400, {"erro": "Não entendi o áudio."}))

    def test_conversa_pela_tela(self):
        self.configure()
        hdr = {"X-Remote-User-Id": "u-beto", "X-Remote-User-Display-Name": "Beto"}
        self.addCleanup(S._write_screen, "u-beto", [])
        st, r = request_url(self.url + "/api/conversa", hdr=hdr)
        self.assertEqual(json.loads(r), {"mensagens": [], "pessoa": "Beto", "ola": "Beto", "conversa": None, "anteriores": 0, "ronda": {"ativa": None, "feitos": [], "ultimas": {}, "avisar_dias": 30, "ultimas_de": {}, "prazos": {"casa": 30}, "pulos": {}}})
        st, r = request_url(self.url + "/api/conversa", "POST", {"texto": "Quanto gastei?"}, hdr)
        self.assertEqual((st, json.loads(r)["mensagens"][-1]["app"]), (200, "GerencIA"))
        st, r = request_url(self.url + "/api/conversa/limpar", "POST", {}, hdr)
        self.assertEqual(json.loads(r), {"mensagens": []})
        self.assertEqual(S.conversation_screen("u-beto"), [])
        st, r = request_url(self.url + "/api/conversa", "POST", {"texto": ""}, hdr)
        self.assertEqual((st, json.loads(r)["erro"]), (400, "Escreva uma mensagem."))
        # a lista de conversas: nova, abrir e apagar
        request_url(self.url + "/api/conversa", "POST", {"texto": "Primeira"}, hdr)
        st, r = request_url(self.url + "/api/conversa/nova", "POST", {}, hdr)
        self.assertEqual((st, json.loads(r)["mensagens"]), (200, []))
        request_url(self.url + "/api/conversa", "POST", {"texto": "Segunda"}, hdr)
        st, r = request_url(self.url + "/api/conversas", hdr=hdr)
        item_list = json.loads(r)["conversas"]
        self.assertEqual([(x["titulo"], x["aberta"]) for x in item_list], [("Segunda", True), ("Primeira", False)])
        st, r = request_url(self.url + "/api/conversa/abrir", "POST", {"id": item_list[1]["id"]}, hdr)
        self.assertEqual(json.loads(r)["mensagens"][0]["texto"], "Primeira")
        st, r = request_url(self.url + "/api/conversa/apagar", "POST", {"id": item_list[1]["id"]}, hdr)
        self.assertEqual((json.loads(r)["mensagens"], [x["titulo"] for x in json.loads(r)["conversas"]]), ([], ["Segunda"]))
        st, r = request_url(self.url + "/api/conversa/abrir", "POST", {"id": "nao-existe"}, hdr)
        self.assertEqual((st, json.loads(r)["erro"]), (400, "Essa conversa não existe mais."))
        request_url(self.url + "/api/conversa/nova", "POST", {}, hdr)
        request_url(self.url + "/api/conversa", "POST", {"texto": "Terceira"}, hdr)
        st, r = request_url(self.url + "/api/conversa/apagar-todas", "POST", {}, hdr)
        self.assertEqual((st, json.loads(r)["mensagens"], json.loads(r)["conversa"], json.loads(r)["conversas"]), (200, [], None, []))
        st, r = request_url(self.url + "/api/conversas", hdr=hdr)
        self.assertEqual(json.loads(r)["conversas"], [], "nenhuma ficou")
        self.addCleanup(lambda: T.clear_conversations(S))

    def test_corpo_grande_so_na_conversa(self):
        big = b'{"texto": "' + b"x" * (1024 * 1024 + 10) + b'"}'
        self.assertEqual(request_url(self.url + "/api/config", "POST", big)[0], 400)
        self.configure()
        self.addCleanup(S._write_screen, "_", [])
        self.assertEqual(request_url(self.url + "/api/conversa", "POST", big)[0], 200, "a conversa leva foto e PDF")

    def test_arquivos_da_tela(self):
        import gzip as _gzip, http.client, urllib.parse
        st, html = request_url(self.url + "/")
        self.assertEqual(st, 200)
        self.assertIn(b"<title>CorrerIA</title>", html)
        for file in ("app.js", "styles.css", "icon.svg", "fonts/barlow-400.woff2"):
            self.assertEqual(request_url(self.url + "/" + file)[0], 200, file)
        for bad in ("/../server.py", "/%2e%2e/server.py", "/nada.js"):
            self.assertEqual(request_url(self.url + bad)[0], 404, bad)
        u = urllib.parse.urlparse(self.url)
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=5)
        c.request("GET", "/", headers={"Accept-Encoding": "gzip"})
        r = c.getresponse()
        raw = r.read()
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Encoding"), "gzip")
        self.assertEqual(r.getheader("Vary"), "Accept-Encoding")
        self.assertEqual(r.getheader("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.getheader("Referrer-Policy"), "same-origin")
        self.assertEqual(r.getheader("Cross-Origin-Resource-Policy"), "same-origin")
        self.assertIn("frame-ancestors 'self'", r.getheader("Content-Security-Policy") or "")
        self.assertIn("geolocation=()", r.getheader("Permissions-Policy") or "")
        self.assertIn(b"<title>CorrerIA</title>", _gzip.decompress(raw))
        etag = r.getheader("ETag")
        self.assertTrue(etag)
        c.request("GET", "/", headers={"If-None-Match": etag})
        r304 = c.getresponse()
        r304.read()
        self.assertEqual(r304.status, 304)
        # o 304 leva a mesma CSP: o navegador troca a guardada pela do 304, e sem os hashes os scripts da página não rodavam
        self.assertEqual(r304.getheader("Content-Security-Policy"), r.getheader("Content-Security-Policy"))
        c.close()

    def test_so_pelo_painel(self):
        self.assertEqual(S.ALLOWED, {"172.30.32.2"}, "só o endereço do painel do Home Assistant")
        with via_panel(S):
            self.assertEqual(request_url(self.url + "/api/estado")[0], 200)
        # A própria máquina não entra. O Chrome virtual roda nela, e um site aberto nele mandava pedidos como se fosse o painel
        before = S.load_config()
        with mock.patch.object(S, "DEV", False):
            for m, route, body in (("GET", "/", None), ("GET", "/api/estado", None), ("POST", "/api/config", {"planilhas_on": True}), ("POST", "/api/conversa", {"texto": "destranca a porta da frente"})):
                self.assertEqual(request_url(self.url + route, m, body)[0], 403, route)
        self.assertEqual(S.load_config(), before)


# ---------------------------------------------------------------------------------------------------------------
class TestRareCases(Base):
    """O que quase nunca acontece, mas tem de dar certo: respostas quebradas, o app que saiu, o certificado estragado, o aviso no sino, o corpo que
    não chega inteiro, o registro no computador e o main."""

    def setUp(self):
        super().setUp()
        self.screen = ThreadingHTTPServer(("127.0.0.1", 0), S.Screen)
        threading.Thread(target=self.screen.serve_forever, daemon=True).start()
        self.addCleanup(self.screen.server_close)
        self.addCleanup(self.screen.shutdown)
        self.url = f"http://127.0.0.1:{self.screen.server_address[1]}"
        self.hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
        threading.Thread(target=self.hook.serve_forever, daemon=True).start()
        self.addCleanup(self.hook.server_close)
        self.addCleanup(self.hook.shutdown)
        self.url_hook = f"http://127.0.0.1:{self.hook.server_address[1]}"

    def uncooked(self, port, header, body):
        """Um pedido que promete mais do que manda e fecha a escrita: a resposta chega mesmo assim."""
        import socket
        s = socket.create_connection(("127.0.0.1", port), timeout=10)
        try:
            s.sendall(header.encode() + body)
            s.shutdown(socket.SHUT_WR)
            r = b""
            while True:
                b = s.recv(65536)
                if not b:
                    break
                r += b
        finally:
            s.close()
        return int(r.split(b" ", 2)[1]), r.split(b"\r\n\r\n", 1)[1]

    def test_cor_da_casa(self):
        with self.assertRaisesRegex(ValueError, "Cor desconhecida"):
            S.save_config({"cor": "amarelo-canario"})
        S.save_config({"cor": "turquesa", "cor_dia": False})
        c = S.load_config()
        self.assertEqual((c["cor"], c["cor_dia"]), ("turquesa", False))
        S.save_config({"cor_dia": True})
        self.assertTrue(S.load_config()["cor_dia"])

    def test_ia_para_conversar(self):
        """A IA que conversa é a escolhida (o entity_id na chamada) e o nome dela aparece no estado, no erro de cota (em português) e no Uso da IA.
        IAs inventadas: IA Azul e IA Verde."""
        states = [{"entity_id": "ai_task.ia_verde", "attributes": {"friendly_name": "IA Verde"}},
                   {"entity_id": "ai_task.ia_azul", "attributes": {"friendly_name": "IA Azul"}}, {"entity_id": "person.ana", "attributes": {}}]
        ha = FakeServer({"/api/states": (200, states), "/api/services/ai_task/generate_data": lambda h, c: (200, {"service_response": {"data": {"resposta": "ok"}}})})
        self.addCleanup(ha.close)
        S.forget_ais()
        self.addCleanup(S.forget_ais)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            self.assertEqual(S.app_state()["ias"], {"lista": [{"id": "ai_task.ia_azul", "nome": "IA Azul", "imagens": False}, {"id": "ai_task.ia_verde", "nome": "IA Verde", "imagens": False}],
                                                "escolhida": "", "pesquisa": "", "fotos": ""})
            self.assertEqual(S.ai_name(), "", "a padrão, com duas: não dá para saber qual")
            S.call_ai("Pergunta")
            self.assertNotIn("entity_id", ha.requests[-1][3], "a padrão: sem entity_id")
            with self.assertRaisesRegex(ValueError, "IA desconhecida"):
                S.save_config({"ia_entidade": "light.sala"})
            S.save_config({"ia_entidade": "ai_task.ia_azul"})
            S.call_ai("Pergunta")
            self.assertEqual(ha.requests[-1][3], {"task_name": "CorrerIA", "instructions": "Pergunta", "entity_id": "ai_task.ia_azul", "structure": S.STRUCTURE})
            self.assertEqual((S.app_state()["ia"]["nome"], S.app_state()["ias"]["escolhida"]), ("IA Azul", "ai_task.ia_azul"))
            ha.route_list["/api/services/ai_task/generate_data"] = (500, {"message": "Error generating content: 429 RESOURCE_EXHAUSTED. You exceeded your current quota."})
            with self.assertRaisesRegex(S.ia.AiError, r"^A IA chegou ao limite de uso por agora\. Tente de novo mais tarde\.$"):
                S.call_ai("x")
            self.assertEqual((S.app_state()["ia"]["nome"], S.app_state()["ia"]["erro"]), ("IA Azul", "A IA chegou ao limite de uso por agora. Tente de novo mais tarde."), "a tela diz qual IA")
            last = S.USAGE.summary()["ultimas"][0]
            self.assertEqual((last["ia"], last["resultado"]), ("IA Azul", "cota"), "o Uso da IA diz qual IA ficou sem cota")
            ha.route_list["/api/services/ai_task/generate_data"] = (500, {"message": "Pane na IA."})
            with self.assertRaisesRegex(S.ia.AiError, r"^A IA recusou o pedido\. Resposta dela: «Pane na IA\.»$"):
                S.call_ai("x")
            self.assertEqual(S.USAGE.summary()["ultimas"][0]["erro"], "Pane na IA.", "1.158.0: o que o provedor disse fica no Uso da IA")
            S.save_config({"ia_entidade": ""})
            self.assertIsNone(S.STATE["ia"], "trocar de IA esquece o que deu com a outra")
            ha.route_list["/api/services/ai_task/generate_data"] = (500, {"message": "quota exceeded"})
            with self.assertRaisesRegex(S.ia.AiError, "^A IA chegou ao limite de uso por agora"):
                S.call_ai("x")
            S.forget_ais()
            ha.route_list["/api/states"] = (200, states[1:])
            self.assertEqual(S.ai_name(), "IA Azul", "a padrão, com uma só: é ela")

    def test_whatsapp_liga_e_desliga(self):
        """O WhatsApp liga e desliga como o conector MCP: sem escolha, ligado se já está configurado; desligado, o CorrerIA não responde nem guarda
        as mensagens."""
        S.save_config({"numero_id": "", "token": ""})
        self.assertFalse(S.wa_enabled(S.load_config()), "nada configurado: desligado")
        S.save_config({"numero_id": "109876543210", "token": "EAAtoken-de-teste-0000-1234"})
        self.assertTrue(S.wa_enabled(S.load_config()), "já configurado (quem atualizou): continua ligado")
        self.assertIsNone(S.load_config()["whatsapp"], "a escolha não foi gravada: vale a do configurado")
        S.save_config({"whatsapp": False})
        c = S.load_config()
        self.assertFalse(S.wa_enabled(c))
        self.assertFalse(S.app_state()["config"]["whatsapp"])
        before = len(T.whole_log())
        with mock.patch.object(S, "person_of_number", return_value={"id": "person.ana", "nome": "Ana"}), mock.patch.object(S, "account") as account:
            S.handle({"id": "wamid.teste-desligado", "from": "5511999990001", "type": "text", "text": {"body": "oi"}}, "Ana", c)
            account.assert_not_called()
        self.assertEqual(len(T.whole_log()), before, "desligado: nada guardado nem respondido")
        S.save_config({"whatsapp": True})
        self.assertTrue(S.wa_enabled(S.load_config()))

    def test_ia_que_responde_estranho(self):
        ha = FakeServer({"/api/services/ai_task/generate_data": (500, "pane geral")})
        self.addCleanup(ha.close)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            with self.assertRaisesRegex(S.ia.AiError, "^A IA não respondeu") as e:
                S.call_ai("x")
            self.assertEqual(e.exception.technical, "O Home Assistant respondeu 500.")
        from tests.base import free_port
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", f"http://127.0.0.1:{free_port()}/api"):
            with self.assertRaisesRegex(S.ia.AiError, "^O Home Assistant não respondeu. Espere um pouco e tente de novo.$"):
                S.call_ai("x")
            self.assertRegex(S.USAGE.summary()["ultimas"][0]["erro"], r"^Não consegui falar com o Home Assistant \(.+\)\.$", "o erro da rede, só no Uso da IA e no registro")
        self.assertFalse(S.app_state()["ia"]["ok"])
        self.assertEqual(S.app_state()["ia"]["erro"], "O Home Assistant não respondeu. Espere um pouco e tente de novo.")

    def test_o_sim_depois_que_o_app_saiu(self):
        message, names = S.execute([{"ferramenta": "gerencia_lancar", "resumo": "Lançar Feira"}], {"id": "person.ana", "nome": "Ana"}, "WhatsApp")
        self.assertEqual((message, names), ("- Não deu: Lançar Feira (o módulo não está mais ligado).", []))

    def test_texto_vazio_nao_responde(self):
        self.configure()
        self.assertIsNone(S.answer_text(None, ANA_WA, {"id": "person.ana", "nome": "Ana"}, "   "))
        self.assertEqual(self.log(), [])
        self.assertEqual(self.meta.requests, [])

    def test_certificado_estragado_fica_em_http(self):
        ssl_dir = temp_folder(self)
        for file in ("fullchain.pem", "privkey.pem"):
            with open(os.path.join(ssl_dir, file), "w") as f:
                f.write("isto não é um certificado")
        with mock.patch.object(S, "SSL_DIR", ssl_dir), mock.patch.object(S, "log") as log:
            hook = S.WebhookServer(("127.0.0.1", 0), S.Webhook)
            threading.Thread(target=hook.serve_forever, daemon=True).start()
            self.addCleanup(hook.server_close)
            self.addCleanup(hook.shutdown)
            self.assertEqual(request_url(f"http://127.0.0.1:{hook.server_address[1]}/webhook")[0], 403, "responde, em http")
            self.assertTrue(any("certificado inválido" in str(c) for c in log.call_args_list))

    def test_aviso_no_sino_do_home_assistant(self):
        ha = FakeServer({"/api/services/persistent_notification/create": (200, []), "/api/services/persistent_notification/dismiss": (200, [])})
        self.addCleanup(ha.close)
        cli = S.AUT.record({"client_name": "Claude", "redirect_uris": ["https://claude.ai/api/mcp/auth_callback"]})
        d = base64.urlsafe_b64encode(hashlib.sha256(b"v" * 43).digest()).rstrip(b"=").decode()
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "HA_API", ha.url + "/api"):
            p = S.AUT.ask_for({"response_type": ["code"], "client_id": [cli["client_id"]], "redirect_uri": ["https://claude.ai/api/mcp/auth_callback"],
                             "code_challenge": [d], "code_challenge_method": ["S256"]}, "https://casa-exemplo.duckdns.org:8443")
            self.assertTrue(wait(lambda: any(x[1].endswith("/create") for x in ha.requests)))
            created = next(x for x in ha.requests if x[1].endswith("/create"))[3]
            self.assertEqual(created["notification_id"], "correria_conectar")
            # Com o endereço de quem pede, o mesmo do painel
            self.assertEqual(created["message"], f"Claude (claude.ai) quer se conectar aos módulos. Código {p['codigo']}. "
                                                "Abra o CorrerIA para aprovar ou recusar.")
            st, _e = request_url(self.url + "/api/mcp/decidir", "POST", {"id": p["id"], "aprovar": False})
            self.assertEqual(st, 200)
            self.assertTrue(wait(lambda: any(x[1].endswith("/dismiss") for x in ha.requests)), "o aviso some do sino")
        with mock.patch.object(S, "log") as log:
            S._try(lambda: (_ for _ in ()).throw(OSError("fora do ar")))
        self.assertIn("fora do ar", str(log.call_args))
        S.notify_request({"nome": "Claude", "codigo": "1234"})  # sem o Home Assistant: nada
        # a revisão: o nome vem de quem se registrou, sem login: sem as marcas do markdown (um link ou uma imagem no sino)
        with mock.patch.object(S, "TOKEN", "t"), mock.patch.object(S, "_try") as attempt_to, mock.patch.object(S.threading, "Thread") as thread:
            thread.side_effect = lambda target, daemon: mock.Mock(start=target)
            S.notify_request({"nome": "![x](https://exemplo.invalid/a.png) [Aprovar](https://exemplo.invalid)", "codigo": "1234"})
            S.notify_request({"nome": "[]()", "codigo": "5678"})
            # Um endereço sozinho também vira link no sino; e quem diz ser do claude.ai aparece com o endereço dele
            S.notify_request({"nome": "Claude (claude.ai)", "host": "www.mal.exemplo.net", "codigo": "1234"})
            S.notify_request({"nome": "Entre em HTTPS://mal.exemplo.net ou WWW.mal.exemplo.net", "host": "mal.exemplo.net", "codigo": "1234"})
            S.notify_request({"nome": "mal.exemplo.net", "host": "mal.exemplo.net", "codigo": "1234"})
        msgs = [c.args[2]["message"] for c in attempt_to.call_args_list]
        self.assertEqual(msgs[0], "xhttps exemplo.invalid/a.png Aprovarhttps exemplo.invalid quer se conectar aos módulos. Código 1234. "
                                  "Abra o CorrerIA para aprovar ou recusar.")
        self.assertTrue(msgs[1].startswith("Uma IA quer se conectar"))
        self.assertEqual([m.split(" quer se conectar")[0] for m in msgs[2:]],
                         ["Claude claude.ai (mal.exemplo.net)", "Entre em HTTPS mal.exemplo.net ou mal.exemplo.net (mal.exemplo.net)", "mal.exemplo.net"])

    def test_desconectar_o_que_nao_existe_e_erro_inesperado(self):
        st, r = request_url(self.url + "/api/mcp/desconectar", "POST", {"id": "x-nada"})
        self.assertEqual(st, 400)
        # A tela diz o que fazer, na leitura também (o servidor não respondia nada e a tela achava que era a rede); o texto do programa vai para o
        # Registro
        sentence = {"erro": "Não consegui fazer isso agora. Tente de novo."}
        pane = RuntimeError("list index out of range")
        with mock.patch.object(S, "change_rows", side_effect=pane), mock.patch.object(S, "data_state", side_effect=pane), mock.patch.object(S, "log") as log:
            st, r = request_url(self.url + "/api/registro/limpar", "POST", {})
            self.assertEqual((st, json.loads(r)), (500, sentence))
            st, r = request_url(self.url + "/api/dados")
        self.assertEqual((st, json.loads(r)), (500, sentence))
        self.assertEqual([c.args[:2] for c in log.call_args_list], [("Erro", "/api/registro/limpar"), ("Erro", "/api/dados")])
        self.assertIn("list index out of range", str(log.call_args_list))

    def test_mcp_ligado_so_aceita_post(self):
        self.assertEqual(request_url(self.url_hook + "/mcp", "DELETE")[0], 404, "desligado: nem existe")
        S.save_config({"mcp": True})
        st, _ = request_url(self.url_hook + "/mcp")
        self.assertEqual(st, 405)
        self.assertEqual(request_url(self.url_hook + "/mcp", "DELETE")[0], 405)
        for body in (b"{quebrado", b"[1, 2]", json.dumps({"grant_type": "password"}).encode()):
            st, r = request_url(self.url_hook + "/token", "POST", body, {"Content-Type": "application/json"})
            self.assertEqual((st, json.loads(r)["error"]), (400, "unsupported_grant_type"), body)

    def test_conversa_antiga_sem_mensagens(self):
        self.assertEqual(S._from_before(["texto solto", 3]), ([], "c0"))

    def test_corpo_que_nao_chega_inteiro(self):
        port = self.screen.server_address[1]
        st, r = self.uncooked(port, f"POST /api/config HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nContent-Length: {2 * 1024 * 1024}\r\n\r\n", b"{}")
        self.assertEqual((st, json.loads(r)), (400, {"erro": "Pedido grande demais."}))
        st, r = self.uncooked(port, f"POST /api/fala HTTP/1.1\r\nHost: x\r\nContent-Type: application/octet-stream\r\nContent-Length: {S.speech_text.PCM_MAX + 10}\r\n\r\n", b"\0" * 10)
        self.assertEqual(st, 413)
        st, r = request_url(self.url + "/api/config", "POST", b"{quebrado")
        self.assertEqual((st, json.loads(r)), (400, {"erro": "Pedido inválido."}))

    def test_registro_dos_pedidos_no_computador(self):
        with mock.patch.object(S, "DEV", True), mock.patch.object(S, "LOG_HTTP", True), mock.patch.object(S, "log") as log:
            request_url(self.url + "/api/estado")
            request_url(self.url_hook + "/nada")
        txt = " ".join(str(c) for c in log.call_args_list)
        self.assertIn("/api/estado", txt)
        self.assertIn("Webhook:", txt)

    def test_main_sobe_os_dois_servidores(self):
        uploaded = []

        class Fake:
            daemon_threads = False

            def __init__(self, address, handler):
                uploaded.append((address, handler))

            def serve_forever(self):
                pass
        # a revisão: o main sobe a tela pelo _ServidorTela; sem trocar ele, o teste subia a porta de verdade e ficava no serve_forever (os testes do
        # GitHub paravam aqui até o tempo acabar) 1.186.0: sem o laço da voz, que ficava rodando e respondia no lugar do test_voice.py, na mesma
        # máquina do GitHub
        with mock.patch.object(S, "WebhookServer", Fake), mock.patch.object(S, "Server", Fake), \
                mock.patch.object(S, "voice_loop", lambda: None), mock.patch.object(S, "sensors_loop", lambda: None), \
                mock.patch.object(S.ACCESS, "loop", lambda: None), mock.patch.object(S, "log") as log:
            S.main()
        self.assertEqual(uploaded, [(("0.0.0.0", S.WEBHOOK_PORT), S.Webhook), (("0.0.0.0", S.PORT), S.Screen)])
        self.assertIn(f"CorrerIA {S.VERSION}", str(log.call_args_list[-1]))


class TestSaveTogether(Base):
    def test_duas_gravacoes_ao_mesmo_tempo(self):
        """O GitHub caiu no os.replace do config.json (o .tmp de nome só, trocado por outra gravação)."""
        errors = []

        def write(n):
            try:
                for i in range(20):
                    S.write_file(S.CONFIG_FILE, json.dumps({"n": n, "i": i}))
            except OSError as e:  # pragma: no cover - era o erro
                errors.append(e)
        threads = [threading.Thread(target=write, args=(n,)) for n in range(6)]
        for f in threads:
            f.start()
        for f in threads:
            f.join()
        self.assertEqual(errors, [])
        with open(S.CONFIG_FILE, encoding="utf-8") as f:
            self.assertEqual(set(json.load(f)), {"n", "i"})
        folder = os.path.dirname(S.CONFIG_FILE)
        name = os.path.basename(S.CONFIG_FILE)  # só os dele: um fio de outro teste pode estar gravando outro arquivo agora
        self.assertEqual([x for x in os.listdir(folder) if x.startswith(name) and x.endswith(".tmp")], [], "nenhum temporário sobra")


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------------------------------------------
class TestTunnel(unittest.TestCase):
    """A porta do túnel da Cloudflare (o app Cloudflared): as mesmas rotas, em http e só na rede de casa; o endereço que o CorrerIA diz é https (o da
    Cloudflare); quem chamou vem no CF-Connecting-IP."""

    def setUp(self):
        S.OUT_MARK.update(em=None, ok=None, erro="", via="")
        S.TUNNEL["em"] = None
        self.addCleanup(S.start_tunnel, False)
        self.addCleanup(S.OUT_MARK.update, em=None, ok=None, erro="", via="")
        p = mock.patch.object(S, "TUNNEL_PORT", 0)  # uma porta livre
        p.start()
        self.addCleanup(p.stop)

    def url(self, full_path):
        return f"http://127.0.0.1:{S.TUNNEL_SERVER['s'].server_address[1]}{full_path}"

    def ask_for(self, full_path, **hdr):
        req = urllib.request.Request(self.url(full_path), headers=hdr)
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())

    def test_o_endereco_e_o_da_cloudflare(self):
        S.start_tunnel(True)
        S.start_tunnel(True)  # de novo: a mesma porta
        with mock.patch.object(S, "load_config", return_value={**S.load_config(), "mcp": True, "endereco": "https://casa-exemplo.duckdns.org:8443", "endereco_mcp": "https://correria.casa-exemplo.com.br"}):
            j = self.ask_for("/.well-known/oauth-authorization-server", Host="correria.casa-exemplo.com.br", **{"CF-Connecting-IP": "8.8.8.8"})
            self.assertEqual(j["issuer"], "https://correria.casa-exemplo.com.br", "https, sem porta")
            self.assertEqual((S.OUT_MARK["via"], S.OUT_MARK["ok"]), ("tunel", True))
            self.assertIsNotNone(S.TUNNEL["em"])
            for host in ("192.168.0.10:8444", "a1b2c3d4-correria:8444", "[::1]:8444", ""):
                with self.subTest(host=host):
                    j = self.ask_for("/.well-known/oauth-authorization-server", Host=host)
                    self.assertEqual(j["issuer"], "https://correria.casa-exemplo.com.br", "um nome de dentro: o endereço público")
            w = S.app_state()["webhook"]["tunel"]
            self.assertEqual((w["aberto"], w["porta"]), (True, 0))

    def test_1_158_o_limite_de_registros_e_de_quem_chamou(self):
        """CO-F10: pelo túnel, todos chegam do mesmo endereço da casa: o limite conta o que a Cloudflare diz."""
        S.AUT.records.clear()
        self.addCleanup(S.AUT.records.clear)
        self.addCleanup(remove, S.MCP_FILE)
        S.start_tunnel(True)

        def record(ip):
            req = urllib.request.Request(self.url("/registrar"), data=json.dumps({"redirect_uris": ["https://claude.ai/volta"]}).encode(),
                                         headers={"CF-Connecting-IP": ip, "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.status, r.headers.get("Retry-After")
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, e.headers.get("Retry-After")
        with mock.patch.object(S, "load_config", return_value={**S.load_config(), "mcp": True}):
            self.assertEqual({record("203.0.113.7") for _ in range(10)}, {(201, None)})
            self.assertEqual(record("203.0.113.7"), (429, "60"))
            self.assertEqual(record("198.51.100.9"), (201, None), "outro endereço passa")

    def test_sem_o_cabecalho_da_cloudflare_nao_conta_de_fora(self):
        S.start_tunnel(True)
        with mock.patch.object(S, "load_config", return_value={**S.load_config(), "mcp": True, "endereco": "https://casa-exemplo.duckdns.org:8443", "endereco_mcp": "https://correria.casa-exemplo.com.br"}):
            self.ask_for("/.well-known/oauth-authorization-server", Host="correria.casa-exemplo.com.br")
            self.ask_for("/.well-known/oauth-authorization-server", Host="correria.casa-exemplo.com.br", **{"CF-Connecting-IP": "192.168.0.7"})
        self.assertIsNone(S.TUNNEL["em"], "de dentro de casa não é de fora")

    def test_a_hora_do_tunel_fica_no_disco(self):
        """Depois de uma atualização, a última conexão pelo túnel volta do /data (verde, com a hora), em vez do amarelo «Nada chegou pelo túnel»."""
        file = os.path.join(S.DATA_DIR, "tunel.json")
        self.addCleanup(lambda: os.path.exists(file) and os.remove(file))
        self.addCleanup(S._TUNNEL_DISK.update, lido=False, gravado=0.0)
        S._TUNNEL_DISK.update(lido=False, gravado=0.0)
        S.note_outside("8.8.8.8", True, via="tunel")
        at = S.TUNNEL["em"]
        self.assertEqual(json.loads(Path(file).read_text(encoding="utf-8")), {"em": at})
        S.note_outside("8.8.4.4", True, via="tunel")  # de novo no mesmo minuto: não grava outra vez
        self.assertEqual(S._TUNNEL_DISK["gravado"] > 0, True)
        # o app reabre: a memória vazia, a hora vem do disco
        S.TUNNEL["em"] = None
        S._TUNNEL_DISK.update(lido=False)
        self.assertEqual(S.tunnel_at(), at)
        self.assertEqual(S.app_state()["webhook"]["tunel"]["em"], at)
        # um arquivo estragado não conta
        with open(file, "w", encoding="utf-8") as f:
            f.write('{"em": "<b>"}')
        S.TUNNEL["em"] = None
        S._TUNNEL_DISK.update(lido=False)
        self.assertIsNone(S.tunnel_at())

    def test_liga_e_desliga_pela_tela(self):
        with mock.patch.object(S, "write_config"), mock.patch.object(S, "load_config", return_value=S.load_config()):
            S.save_config({"tunel": True})
        self.assertIsNotNone(S.TUNNEL_SERVER["s"])
        S.start_tunnel(False)
        self.assertIsNone(S.TUNNEL_SERVER["s"])
        S.start_tunnel(False)  # já fechada: nada
        self.assertIsNone(S.TUNNEL_SERVER["s"])

    def test_a_porta_ocupada_nao_derruba(self):
        is_busy = socket.socket()
        is_busy.bind(("127.0.0.1", 0))
        is_busy.listen(1)
        self.addCleanup(is_busy.close)
        with mock.patch.object(S, "TUNNEL_PORT", is_busy.getsockname()[1]), mock.patch.object(S, "log") as log:
            S.start_tunnel(True)
        self.assertIsNone(S.TUNNEL_SERVER["s"])
        self.assertIn("não consegui abrir a porta", " ".join(map(str, log.call_args.args)))

    def test_o_ip(self):
        self.assertTrue(S._e_ip("192.168.0.1") and S._e_ip("::1"))
        self.assertFalse(S._e_ip("correria.casa-exemplo.com.br"))


class TestAddressHealth(unittest.TestCase):
    """A saúde do endereço de fora: o app Duck DNS (parado, sem domínio, com outro), se o nome existe e se leva ao IP da casa na internet; conferida
    numa linha à parte, a cada 10 min; e o IP do Home Assistant para o Cloudflared."""

    def setUp(self):
        self.duck = {"result": "ok", "data": {"state": "started", "options": {"domains": ["casa-exemplo"], "token": "segredo-do-duck"}}}
        self.sup = FakeServer({"/addons/core_duckdns/info": lambda h, c: (200, self.duck),
                                  "/network/info": (200, {"data": {"interfaces": [{"primary": False, "ipv4": {"address": ["10.0.0.9/24"]}},
                                                                                  {"primary": True, "ipv4": {"address": ["fe80::1/64", "192.168.0.10/24"]}}]}})})
        self.outside = FakeServer({"/cdn-cgi/trace": (200, "fl=1\nip=203.0.113.7\nts=1")})
        self.addCleanup(self.sup.srv.shutdown)
        self.addCleanup(self.outside.srv.shutdown)
        for k, v in (("TOKEN", "t"), ("SUPERVISOR", self.sup.url), ("OUTSIDE_IP", self.outside.url + "/cdn-cgi/trace")):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)
        for d, v in ((S._health, {}), (S._ip_ha, {"v": "", "ate": 0.0})):
            p = mock.patch.dict(d, v, clear=True)
            p.start()
            self.addCleanup(p.stop)
        self.dns = {"casa-exemplo.duckdns.org": ["203.0.113.7", "2001:db8::7"]}
        self.real = socket.getaddrinfo
        p = mock.patch.object(socket, "getaddrinfo", self.resolver)
        p.start()
        self.addCleanup(p.stop)

    def resolver(self, host, *a, **k):
        if host not in self.dns:
            return self.real(host, *a, **k)
        if self.dns[host] is None:
            raise socket.gaierror(socket.EAI_NONAME, "não achei")
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)) for ip in self.dns[host]]

    def test_tudo_certo_e_o_ip_de_outro(self):
        self.assertEqual(S.check_address("casa-exemplo.duckdns.org"), {"duck": "", "existe": True, "casa": "203.0.113.7", "leva": ""})
        self.assertEqual(self.sup.requests[-1][2].get("Authorization"), "Bearer t")
        self.dns["casa-exemplo.duckdns.org"] = ["198.51.100.4"]
        self.assertEqual(S.check_address("casa-exemplo.duckdns.org")["leva"], "198.51.100.4", "o Duck DNS parou com o IP de antes")
        self.dns["casa-exemplo.duckdns.org"] = ["192.168.0.10"]
        n = len(self.outside.requests)
        self.assertEqual(S.check_address("casa-exemplo.duckdns.org"), {"duck": "", "existe": True, "casa": "", "leva": ""}, "o DNS de casa responde o IP de dentro: não compara")
        self.assertEqual(len(self.outside.requests), n)
        self.dns["casa-exemplo.duckdns.org"] = None
        self.assertEqual(S.check_address("casa-exemplo.duckdns.org"), {"duck": "", "existe": False, "casa": "", "leva": ""})
        self.dns["correria.casa-exemplo.com.br"] = ["203.0.113.7"]
        n = len(self.sup.requests)
        self.assertEqual(S.check_address("correria.casa-exemplo.com.br")["duck"], "", "outro domínio: sem perguntar do Duck DNS")
        self.assertEqual(len(self.sup.requests), n)
        self.outside.route_list["/cdn-cgi/trace"] = (200, "ip=não")
        self.assertEqual(S.check_address("correria.casa-exemplo.com.br"), {"duck": "", "existe": True, "casa": "", "leva": ""})
        self.outside.route_list["/cdn-cgi/trace"] = (200, "fl=1")
        self.assertEqual(S.outside_ip(), "")
        with mock.patch.object(S, "OUTSIDE_IP", "http://127.0.0.1:9/x"):
            self.assertEqual(S.check_address("correria.casa-exemplo.com.br")["casa"], "", "sem resposta: sem comparar")
        with mock.patch.object(socket, "getaddrinfo", side_effect=socket.gaierror(socket.EAI_AGAIN, "sem internet")):
            self.assertIsNone(S.check_address("correria.casa-exemplo.com.br")["existe"], "sem internet: sem dizer que não existe")
        with mock.patch.object(socket, "getaddrinfo", side_effect=OSError("x")):
            self.assertIsNone(S.check_address("correria.casa-exemplo.com.br")["existe"])

    def test_the_spare_service(self):
        """O segundo serviço que diz o IP de fora só entra quando o primeiro não serve, e o IP não vai para o registro nem para quem não administra."""
        spare = FakeServer({"/": (200, "203.0.113.7\n")})
        self.addCleanup(spare.srv.shutdown)
        first = self.outside.url + "/cdn-cgi/trace"
        urls = {"outside_ip": first, "outside_ip_spare": spare.url + "/"}
        with mock.patch.object(S, "OUTSIDE_IP", ""), mock.patch.object(tables, "address", urls.__getitem__), mock.patch.object(settings, "log") as log:
            self.assertEqual((S.outside_ip(), len(spare.requests)), ("203.0.113.7", 0), "o primeiro respondeu")
            for broken in ((503, "fora"), (200, "fl=1"), (200, "ip=não")):
                self.outside.route_list["/cdn-cgi/trace"] = broken
                asked = len(spare.requests)
                self.assertEqual((S.outside_ip(), len(spare.requests)), ("203.0.113.7", asked + 1), broken)
            spare.route_list["/"] = (200, "<html>\n203.0.113.7\n</html>")
            self.assertEqual(S.outside_ip(), "", "uma página no lugar do número não serve")
            self.outside.route_list["/cdn-cgi/trace"] = spare.route_list["/"] = (503, "fora")
            self.assertEqual(S.check_address("casa-exemplo.duckdns.org")["casa"], "")
        self.assertNotIn("203.0.113.7", str(log.call_args_list))
        c = dict(S.load_config(), mcp=True, endereco_mcp="https://casa-exemplo.duckdns.org/mcp", tunel=False, endereco="")
        found = {"duck": "", "existe": True, "casa": "203.0.113.7", "leva": "198.51.100.4"}
        for admin, want in ((True, found), (False, {"duck": "", "existe": True})):
            with mock.patch.object(S, "address_health", lambda host: found), mock.patch.object(public_door.outside_mcp, "admin_request", lambda admin=admin: admin):
                self.assertEqual(S.healths(c), {"casa-exemplo.duckdns.org": want})

    def test_the_address_of_the_service(self):
        good = dict(tables.OTHERS.data(tables.ADDRESSES))
        for value in ("https://ip.exemplo.org/simples", "https://1.1.1.1/cdn-cgi/trace"):
            tables.check_services({**good, "outside_ip": value})
        for value in ("http://ip.exemplo.org", "https://ana:1@ip.exemplo.org", "https://ip.exemplo.org?x=1", "https://ip.exemplo.org:81/", "https://localhost", None):
            with self.subTest(value), self.assertRaises(ValueError):
                tables.check_services({**good, "outside_ip": value})

    def test_o_app_duck_dns(self):
        cases = [({"state": "stopped"}, "parado"), ({"state": "error"}, "parado"),
                 ({"state": "started", "options": {"domains": []}}, "sem_dominio"),
                 ({"state": "started", "options": {"domains": ["outra-casa.duckdns.org"]}}, "outro_dominio"),
                 ({"state": "started", "options": {"domains": ["CASA-EXEMPLO.duckdns.org "]}}, ""),
                 ({"state": "started"}, ""), ({"state": "unknown"}, "")]
        for data, awaited in cases:
            self.duck = {"data": data}
            self.assertEqual(S.duck_dns("casa-exemplo.duckdns.org"), awaited, data)
        self.sup.route_list["/addons/core_duckdns/info"] = (400, {"result": "error"})
        self.assertEqual(S.duck_dns("casa-exemplo.duckdns.org"), "", "não instalado")
        with mock.patch.object(S, "SUPERVISOR", "http://127.0.0.1:9"):
            self.assertEqual(S.duck_dns("casa-exemplo.duckdns.org"), "", "fora do ar")

    def test_sem_esperar_e_a_cada_10_min(self):
        self.assertIsNone(S.address_health("casa-exemplo.duckdns.org"), "a primeira vai numa linha à parte")
        self.assertTrue(wait(lambda: S._health["casa-exemplo.duckdns.org"]["v"]))
        n = len(self.outside.requests)
        self.assertEqual(S.address_health("casa-exemplo.duckdns.org")["casa"], "203.0.113.7")
        time.sleep(0.2)
        self.assertEqual(len(self.outside.requests), n, "guardada por 10 min")
        S._health["casa-exemplo.duckdns.org"]["em"] -= S.HEALTH_SECONDS
        S.address_health("casa-exemplo.duckdns.org")
        self.assertTrue(wait(lambda: len(self.outside.requests) > n and not S._health["casa-exemplo.duckdns.org"]["indo"]))
        S._health["casa-exemplo.duckdns.org"]["indo"] = True
        with mock.patch.object(S, "check_address", side_effect=RuntimeError("x")):
            with self.assertRaises(RuntimeError):
                S._run_health("casa-exemplo.duckdns.org")
        self.assertFalse(S._health["casa-exemplo.duckdns.org"]["indo"], "o erro não deixa a conferência presa")
        with mock.patch.object(S, "TOKEN", None):
            self.assertIsNone(S.address_health("casa-exemplo.duckdns.org"), "fora do Home Assistant: nada")
        self.assertIsNone(S.address_health(""))

    def test_quais_enderecos(self):
        seen_items = []
        with mock.patch.object(S, "address_health", lambda h: seen_items.append(h) or ({"h": h} if h != "vazio.com" else None)):
            c = {"whatsapp": True, "numero_id": "", "token": "", "mcp": True, "tunel": False,
                 "endereco": "https://casa-exemplo.duckdns.org:8443", "endereco_mcp": "https://casa-exemplo.duckdns.org"}
            self.assertEqual(S.healths(c), {"casa-exemplo.duckdns.org": {"h": "casa-exemplo.duckdns.org"}})
            self.assertEqual(seen_items, ["casa-exemplo.duckdns.org"], "o mesmo nome, uma vez")
            c.update(tunel=True, endereco_mcp="https://correria.casa-exemplo.com.br")
            self.assertEqual(list(S.healths(c)), ["casa-exemplo.duckdns.org"], "o do túnel fica de fora")
            c.update(endereco="https://correria.casa-exemplo.com.br")
            self.assertEqual(S.healths(c), {}, "o webhook pelo túnel também")
            c.update(tunel=False, whatsapp=False, mcp=False)
            self.assertEqual(S.healths(c), {}, "desligados: nada")
            c.update(mcp=True, endereco_mcp="https://vazio.com")
            self.assertEqual(S.healths(c), {}, "ainda sem conferência")
        self.assertEqual(S._host(""), "")
        self.assertEqual(S._host("https://[::1"), "")

    def test_o_ip_do_home_assistant(self):
        self.assertEqual(S.ip_ha(), "192.168.0.10")
        n = len(self.sup.requests)
        self.assertEqual(S.ip_ha(), "192.168.0.10")
        self.assertEqual(len(self.sup.requests), n, "guardado")
        with mock.patch.object(S, "TOKEN", None):
            self.assertEqual(S.ip_ha(), "")
        S._ip_ha["ate"] = 0.0
        with mock.patch.object(S, "SUPERVISOR", "http://127.0.0.1:9"):
            self.assertEqual(S.ip_ha(), "")
        self.assertGreater(S._ip_ha["ate"], time.time(), "sem resposta: tenta de novo em 10 min")


class TestOutsidePath(unittest.TestCase):
    """O que ajuda a achar o que falta para chegar de fora (o Duck DNS, o roteador ou o certificado)."""

    def test_de_fora(self):
        for ip in ("8.8.8.8", "::ffff:8.8.8.8", "2001:4860:4860::8888"):
            self.assertTrue(S.from_outside(ip), ip)
        for ip in ("127.0.0.1", "192.168.0.2", "10.1.2.3", "100.64.1.1", "::1", "::ffff:192.168.1.1", "fe80::1%eth0", "nada", ""):
            self.assertFalse(S.from_outside(ip), ip)

    def test_motivo_tls(self):
        def error(reason):
            e = ssl.SSLError(1, reason)
            e.reason = reason
            return e
        self.assertEqual(S.tls_reason(error("SSLV3_ALERT_CERTIFICATE_UNKNOWN")), "o aparelho recusou o certificado")
        self.assertEqual(S.tls_reason(error("TLSV1_ALERT_UNKNOWN_CA")), "o aparelho recusou o certificado")
        self.assertEqual(S.tls_reason(error("HTTP_REQUEST")), "chegou sem https")
        self.assertEqual(S.tls_reason(error("WRONG_VERSION_NUMBER")), "chegou sem https")
        self.assertEqual(S.tls_reason(socket.timeout("timed out")), "demorou demais")
        self.assertEqual(S.tls_reason(ConnectionResetError("reset")), "o https não fechou")

    def test_o_certificado_e_do_endereco(self):
        self.assertIs(S.certificate_checks("https://casa-exemplo.duckdns.org:8443", "casa-exemplo.duckdns.org"), True)
        self.assertIs(S.certificate_checks("https://Casa-Exemplo.duckdns.org", "casa-exemplo.duckdns.org"), True)
        self.assertIs(S.certificate_checks("https://casa-exemplo.duckdns.org", "outra-casa.duckdns.org"), False)
        self.assertIs(S.certificate_checks("https://casa-exemplo.duckdns.org", "*.duckdns.org"), True)
        self.assertIs(S.certificate_checks("https://x.casa-exemplo.duckdns.org", "*.duckdns.org"), False)
        self.assertIsNone(S.certificate_checks("", "casa-exemplo.duckdns.org"))
        self.assertIsNone(S.certificate_checks("https://casa-exemplo.duckdns.org", ""))

    def test_no_estado(self):
        from datetime import datetime, timezone
        due = datetime(2027, 1, 1, tzinfo=timezone.utc)
        with mock.patch.object(S, "certificate", return_value=("/ssl/fullchain.pem", "/ssl/privkey.pem")), \
                mock.patch.object(S, "certificate_validity", return_value=(due, "outra-casa.duckdns.org")), \
                mock.patch.object(S, "load_config", return_value={**S.load_config(), "endereco": "https://casa-exemplo.duckdns.org:8443"}):
            w = S.app_state()["webhook"]
        self.assertEqual((w["cert_nome"], w["cert_vence"], w["cert_confere"]), ("outra-casa.duckdns.org", "2027-01-01T00:00:00+00:00", False))
        with mock.patch.object(S, "certificate", return_value=None):
            w = S.app_state()["webhook"]
        self.assertEqual((w["cert_nome"], w["cert_vence"], w["cert_confere"]), ("", None, None))


class TestSensors(Base):
    """Sensor.correria_certificado e binary_sensor.correria_whatsapp, com Sensores ligado."""

    def setUp(self):
        super().setUp()
        self.ha = FakeServer({f"/api/states/{e}": (200, {}) for e in S.ALL_SENSORS})
        self.addCleanup(self.ha.close)
        for target, value in (("TOKEN", "t"), ("HA_API", self.ha.url + "/api")):
            p = mock.patch.object(S, target, value)
            p.start()
            self.addCleanup(p.stop)
        S._sensors.update(sig=None, em=0.0, erro=False, conferido=0.0)
        S.STATE["conta_erro"] = ""
        self.ssl = temp_folder(self)
        p = mock.patch.object(S, "SSL_DIR", self.ssl)
        p.start()
        self.addCleanup(p.stop)

    def sent(self, method="POST"):
        return {p[1].split("/states/")[1]: p[3] for p in self.ha.requests if p[0] == method}

    def test_certificado_e_whatsapp(self):
        certificate(self.ssl)
        self.configure(people_list=False, app=False)
        S.save_config({"sensores": True})
        S.sensors_iteration()
        s = self.sent()
        c = s["sensor.correria_certificado"]
        self.assertIn(c["state"], (1, 2), "o certificado de teste vale 2 dias")
        self.assertEqual((c["attributes"]["unit_of_measurement"], c["attributes"]["device_class"], c["attributes"]["arquivo"]), ("d", "duration", "fullchain.pem"))
        self.assertEqual(c["attributes"]["icon"], "mdi:certificate", "perto de vencer")
        self.assertTrue(c["attributes"]["vence"])
        w = s["binary_sensor.correria_whatsapp"]
        self.assertEqual((w["state"], w["attributes"]["nome"], w["attributes"]["respondendo"], w["attributes"]["erro"]), ("on", "CorrerIA Code", True, None))
        self.assertEqual(w["attributes"]["device_class"], "connectivity")
        self.assertNotIn("4000", json.dumps(w), "o número não vai para o sensor")
        n = len(self.ha.requests)
        S.sensors_iteration()
        self.assertEqual(len(self.ha.requests), n, "nada mudou: não manda de novo (e a Meta só a cada 30 minutos)")

    def test_token_vencido_desliga_o_whatsapp(self):
        self.configure(people_list=False, app=False)
        S.save_config({"sensores": True})
        self.meta.route_list[f"/{FakeGoal.NUMBER_ID}"] = (401, {"error": {"code": 190, "message": "expirou"}})
        S.sensors_iteration()
        s = self.sent()
        self.assertEqual(s["sensor.correria_certificado"]["state"], "unknown", "sem certificado em /ssl")
        w = s["binary_sensor.correria_whatsapp"]
        self.assertEqual(w["state"], "off")
        self.assertIn("token do WhatsApp venceu", w["attributes"]["erro"])

    def test_whatsapp_ligado_sem_configurar(self):
        S.save_config({"sensores": True, "whatsapp": True})
        S.sensors_iteration()
        w = self.sent()["binary_sensor.correria_whatsapp"]
        self.assertEqual((w["state"], w["attributes"]["erro"]), ("off", "Falta configurar o WhatsApp."))

    def test_1_56_so_os_sensores_que_valem(self):
        """O do WhatsApp só com o WhatsApp ligado; o do certificado com o WhatsApp ou o conector MCP; o que deixa de valer sai do Home Assistant."""
        S.save_config({"sensores": True})
        S.sensors_iteration()
        self.assertEqual(self.sent(), {}, "sem o WhatsApp e sem o conector, nenhum sensor")
        self.assertEqual(S.app_state()["sensores"]["lista"], [])
        S.save_config({"mcp": True})
        S.sensors_iteration()
        self.assertEqual(set(self.sent()), {"sensor.correria_certificado"}, "com o conector, só o do certificado")
        self.assertEqual(S.app_state()["sensores"]["lista"], ["sensor.correria_certificado"])
        self.configure(people_list=False, app=False)
        S.save_config({"whatsapp": True})
        S.sensors_iteration()
        self.assertIn("binary_sensor.correria_whatsapp", self.sent())
        self.assertEqual(S.app_state()["sensores"]["lista"], ["sensor.correria_certificado", "binary_sensor.correria_whatsapp"])
        self.ha.requests.clear()
        S.save_config({"whatsapp": False})
        S.sensors_iteration()
        self.assertEqual(set(self.sent("DELETE")), {"binary_sensor.correria_whatsapp"}, "desligado o WhatsApp, o sensor dele sai")
        self.assertNotIn("binary_sensor.correria_whatsapp", self.sent())

    def test_sem_a_ia_o_do_whatsapp_sai_e_a_meta_nao_e_perguntada(self):
        self.configure(people_list=False, app=False)
        S.save_config({"sensores": True, "whatsapp": True, "ia_on": False})
        S.sensors_iteration()
        self.assertEqual((self.meta.requests, "binary_sensor.correria_whatsapp" in self.sent(), "sensor.correria_certificado" in self.sent()), ([], False, True))
        S.save_config({"ia_on": True})
        S.sensors_iteration()
        self.assertEqual(self.sent()["binary_sensor.correria_whatsapp"]["state"], "on", "religada, volta como estava")

    def test_desligado_tira_uma_vez(self):
        self.configure(people_list=False, app=False)
        S.sensors_iteration()
        self.assertEqual(set(self.sent("DELETE")), set(S.ALL_SENSORS))
        n = len(self.ha.requests)
        S.sensors_iteration()
        self.assertEqual(len(self.ha.requests), n, "já tirados")
        S.save_config({"sensores": True})
        S.sensors_iteration()
        self.assertIn("binary_sensor.correria_whatsapp", self.sent())
        self.assertTrue(S.app_state()["sensores"]["ligado"])

    def test_ligar_e_desligar_pela_tela_na_hora(self):
        self.configure(people_list=False, app=False)
        S.save_config({"sensores": True})
        for _ in range(400):
            if len(self.sent()) == 2:
                break
            time.sleep(0.05)
        self.assertEqual(len(self.sent()), 2)
        S.save_config({"sensores": False})
        for _ in range(400):
            if len(self.sent("DELETE")) == len(S.ALL_SENSORS):
                break
            time.sleep(0.05)
        self.assertEqual(set(self.sent("DELETE")), set(S.ALL_SENSORS))

    def test_todos_os_sensores_valendo_na_primeira_vez(self):
        """Com todos os sensores valendo logo na primeira volta, o «pub» não nascia e o log ficava com «Sensores: 'pub'» a cada minuto."""
        S._sensors.pop("pub", None)
        with mock.patch.object(S, "sensor_states", return_value={e: {"state": "on", "attributes": {}} for e in S.ALL_SENSORS}), \
                mock.patch.object(S, "load_config", return_value={"sensores": True}), mock.patch.object(S, "log") as log:
            S.publish_app_sensors(force=True)
        log.assert_not_called()
        self.assertEqual(S._sensors["pub"], set(S.ALL_SENSORS))
        self.assertEqual(set(self.sent()), set(S.ALL_SENSORS))

    def test_1_138_sensores_da_casa(self):
        """O Hoje nos apps, a Saúde da casa, as rondas atrasadas e o Resumo do dia, com algum app ligado (o das rondas com as Rondas; o do resumo com
        o Resumo do dia)."""
        apps_ = [{"app": "resolvia", "nome": "ResolvIA"}, {"app": "gerencia", "nome": "GerencIA"}]
        today = {"resolvia": {"linhas": [{"texto": "Trocar o filtro", "detalhe": "atrasada há 2 dias", "tom": "atrasado"},
                                        {"texto": "Regar as plantas", "tom": "hoje"}, {"texto": "Pagar o IPTU"}], "total": 3},
                "gerencia": {"linhas": [{"texto": "Conta de luz", "detalhe": "vence hoje", "tom": "hoje"}], "total": 1},
                "correria:rondas": {"linhas": [{"texto": "não conta", "tom": "atrasado"}]}}
        home = {"apps": [{"app": "resolvia", "nome": "ResolvIA", "itens": [
            {"titulo": "Atrasadas", "valor": 5, "unidade": "", "sinal": "ruim", "detalhe": ""},
            {"titulo": "Vencem hoje", "valor": 1, "unidade": "", "sinal": "neutro", "detalhe": ""}]}]}
        c = dict(S.load_config(), resumo=True, ia_on=True)
        with mock.patch.object(S.APPS, "item_list", return_value=apps_), mock.patch.object(S, "enabled_rounds", return_value=True), \
                mock.patch.object(S, "apps_board", return_value=today), mock.patch.object(S, "home_board", return_value=home), \
                mock.patch.dict(S.STATE, {"rondas_atrasadas": [{"ronda": "casa", "nome": "Ronda da casa", "onde": "Cozinha", "dias": 9, "prazo": 7}]}):
            valid_items = S.valid_sensors(c)
            self.assertEqual(valid_items[-4:], ["sensor.correria_hoje_nos_apps", "sensor.correria_saude_da_casa", "sensor.correria_rondas_atrasadas",
                                            "sensor.correria_resumo_do_dia"])
            S.write_file(S.SUMMARIES_FILE, json.dumps({"dia": "2026-12-15", "em": "2026-12-15T08:00:00-03:00", "texto": "Bom dia, Ana."}))
            out = S.home_sensors(c, valid_items)
        h = out["sensor.correria_hoje_nos_apps"]
        self.assertEqual((h["state"], h["attributes"]["atrasadas"], h["attributes"]["por_app"]), (3, 1, {"ResolvIA": 2, "GerencIA": 1}))
        self.assertEqual(h["attributes"]["itens"][0], {"app": "ResolvIA", "texto": "Trocar o filtro", "detalhe": "atrasada há 2 dias", "tom": "atrasado"})
        self.assertEqual((h["attributes"]["unit_of_measurement"], h["attributes"]["state_class"]), ("itens", "measurement"))
        s = out["sensor.correria_saude_da_casa"]
        self.assertEqual((s["state"], s["attributes"]["unit_of_measurement"], s["attributes"]["por_app"]), (50, "%", {"ResolvIA": 1}))
        self.assertEqual(s["attributes"]["piores"], [{"app": "ResolvIA", "titulo": "Atrasadas", "valor": "5"}])
        r = out["sensor.correria_rondas_atrasadas"]
        self.assertEqual((r["state"], r["attributes"]["itens"]), (1, [{"ronda": "Ronda da casa", "onde": "Cozinha", "dias": 9, "prazo": 7}]))
        d = out["sensor.correria_resumo_do_dia"]
        self.assertEqual((d["state"], d["attributes"]["texto"], d["attributes"]["device_class"]), ("2026-12-15T08:00:00-03:00", "Bom dia, Ana.", "timestamp"))
        with mock.patch.object(S.APPS, "item_list", return_value=apps_), mock.patch.object(S, "enabled_rounds", return_value=False), \
                mock.patch.object(S, "apps_board", return_value={}), mock.patch.object(S, "home_board", return_value=None):
            valid_items = S.valid_sensors(dict(c, resumo=False))
            out = S.home_sensors(c, valid_items)
        self.assertEqual(sorted(out), ["sensor.correria_hoje_nos_apps", "sensor.correria_saude_da_casa"], "sem as Rondas e sem o Resumo do dia")
        self.assertEqual((out["sensor.correria_hoje_nos_apps"]["state"], out["sensor.correria_saude_da_casa"]["state"]), (0, "unknown"))
        with mock.patch.object(S.APPS, "item_list", return_value=[]):
            self.assertEqual(S.valid_sensors(dict(c, resumo=False)), [], "sem app ligado, nenhum da casa")

    def test_1_170_2_os_sensores_dizem_quem_nao_respondeu(self):
        """Com apps fechados, a saúde ia a 100 com «Nada pede atenção agora.», e o Hoje nos apps caía sem dizer por quê."""
        apps_ = [{"app": "resolvia", "nome": "ResolvIA"}, {"app": "gerencia", "nome": "GerencIA"}]
        bom = [{"app": "resolvia", "nome": "ResolvIA", "itens": [{"titulo": "Atrasadas", "valor": 0, "unidade": "", "sinal": "bom", "detalhe": ""}]}]
        bad = [{"app": "resolvia", "nome": "ResolvIA", "itens": [{"titulo": "Atrasadas", "valor": 5, "unidade": "", "sinal": "ruim", "detalhe": ""}]}]
        missing = [{"app": "gerencia", "nome": "GerencIA", "porque": "O GerencIA não respondeu agora.", "mudo": True}]
        muted_list, c = {"correria:mudos": {"gerencia": "GerencIA"}}, dict(S.load_config(), resumo=False)
        cases = (({}, {"apps": bom, "faltam": []}, [], "Nada pede atenção agora."), (muted_list, {"apps": bom, "faltam": missing}, ["GerencIA"], "O GerencIA não respondeu agora."),
                 (muted_list, {"apps": bad, "faltam": missing}, ["GerencIA"], "1 número pede atenção, no ResolvIA. O GerencIA não respondeu agora."),
                 (muted_list, {"apps": [], "faltam": missing}, ["GerencIA"], "O GerencIA não respondeu agora."))
        for today, home, who, sentence in cases:
            with self.subTest(frase=sentence, casa=home), mock.patch.object(S.APPS, "item_list", return_value=apps_), mock.patch.object(S, "enabled_rounds", return_value=False), \
                    mock.patch.object(S, "apps_board", return_value=today), mock.patch.object(S, "home_board", return_value=home):
                out = S.home_sensors(c, S.valid_sensors(c))
                health, h = out["sensor.correria_saude_da_casa"], out["sensor.correria_hoje_nos_apps"]
                self.assertEqual((health["attributes"]["sem_resposta"], h["attributes"]["sem_resposta"]), (who, who))
                self.assertEqual(health["attributes"]["frase"], sentence)

    def test_1_138_volta_depois_do_reinicio(self):
        """A cada 5 minutos, um sensor sumido (o Home Assistant reiniciou) manda todos na hora."""
        S.save_config({"sensores": True})
        S._sensors.update(pub={"sensor.correria_certificado"}, visto=0.0)
        error = S.urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        with mock.patch.object(S, "ha_get", side_effect=error) as get, mock.patch.object(S, "publish_app_sensors") as pub:
            S.sensors_iteration(now=1000.0)
            pub.assert_called_once_with(True)
            S.sensors_iteration(now=1100.0)  # antes dos 5 minutos: nem pergunta
            self.assertEqual(get.call_count, 1)
            self.assertEqual(pub.call_args, mock.call(False))
        with mock.patch.object(S, "ha_get", return_value={}), mock.patch.object(S, "publish_app_sensors") as pub:
            S.sensors_iteration(now=1400.0)
            pub.assert_called_once_with(False)
        with mock.patch.object(S, "ha_get", side_effect=OSError("fora")), mock.patch.object(S, "publish_app_sensors") as pub:
            S.sensors_iteration(now=1800.0)
            pub.assert_called_once_with(False)

    def test_home_assistant_fora_avisa_uma_vez(self):
        S.save_config({"sensores": True, "mcp": True})
        with mock.patch.object(S, "HA_API", "http://127.0.0.1:9/api"), mock.patch.object(S, "log") as log:
            S.publish_app_sensors()
            S.publish_app_sensors()
            S.remove_app_sensors()
        # só o que é dos sensores: uma linha de fundo de outro teste também grava no registro enquanto este espera
        self.assertEqual(len([c for c in log.call_args_list if str(c.args[0]).startswith("Sensores")]), 1)
        self.assertIsNone(S._sensors["sig"])

    def test_sem_home_assistant_nada(self):
        with mock.patch.object(S, "TOKEN", None):
            S.save_config({"sensores": True})
            S.publish_app_sensors()
            S.remove_app_sensors()
        self.assertEqual(self.ha.requests, [])

    def test_certificado_que_nao_abre(self):
        with open(os.path.join(self.ssl, "fullchain.pem"), "w") as f:
            f.write("lixo")
        self.assertEqual(S.certificate_validity(os.path.join(self.ssl, "fullchain.pem")), (None, ""))
