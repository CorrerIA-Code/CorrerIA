"""As opções do campo Modelo vêm do Google e da Anthropic (model_list.py): quem entra na lista e em que ordem, o modelo que saiu do ar, a chave nova, a
casa que já usava, sem internet, com a lista pela metade e com o arquivo estragado; o teste do modelo antes de gravar; o jeito de chamar cada um e
o custo dos que não estão na tabela. Sem rede: um Google e uma Anthropic de mentira. Dados inventados."""
import json
import os
import threading
import time
import unittest
from datetime import date, datetime, timedelta
import unittest.mock as mock

from tests import test_central as TC
from tests.base import import_server, temp_folder, insistent_swap
from tests.test_central import CLAUDE, GEMINI, CLAUDE_LIST, GEMINI_LIST, claude_model, gemini_model
from tests.test_server import request_url

S = import_server()
from ai import central as C  # noqa: E402
from ai import model_list as MD  # noqa: E402
from ai import provider_apis as P  # noqa: E402
from ai import starting_models as SM  # noqa: E402
from integrations import sensors  # noqa: E402
from shared import safe_files  # noqa: E402
from shared.live_tables import bundled  # noqa: E402

ids = lambda item_list: [x["id"] for x in item_list]  # noqa: E731
compares = lambda item_list: {x["id"]: x["compara"] for x in item_list if x.get("compara")}  # noqa: E731


class TestChoice(unittest.TestCase):
    """Do que cada um manda, o que vai para o campo Modelo."""

    def test_do_claude_o_mais_novo_de_cada_linha(self):
        item_list, served = MD.from_claude(CLAUDE_LIST)
        self.assertEqual(ids(item_list), ["claude-fable-5-2", "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"])
        self.assertEqual(item_list[1], {"id": "claude-opus-5-6", "nome": "Claude Opus 5.6", "linha": "opus", "criado": "2026-12-11T00:00:00Z"})
        self.assertIn("claude-opus-5-5", served)
        self.assertIn("claude-opus-4-1", served, "de saída, ainda responde")
        self.assertNotIn("claude-opus-3", served, "este já saiu")

    def test_do_claude_so_o_que_faz_o_que_os_apps_pedem(self):
        new_item = claude_model("claude-opus-6", "opus", "2027-03-01")
        for missing in ("effort", "structured_outputs", "image_input", "pdf_input"):
            without = dict(new_item, capabilities={k: v for k, v in new_item["capabilities"].items() if k != missing})
            self.assertNotIn("claude-opus-6", ids(MD.from_claude([without] + CLAUDE_LIST)[0]), f"sem {missing}")
        only_top = dict(new_item, capabilities=dict(new_item["capabilities"], effort={"supported": True, "high": {"supported": True}}))
        self.assertNotIn("claude-opus-6", ids(MD.from_claude([only_top])[0]), "sem o esforço medium")
        self.assertIn("claude-opus-6", ids(MD.from_claude([dict(new_item, capabilities=None)] + CLAUDE_LIST)[0]), "sem dizer o que faz, aceita: o teste do modelo confere")
        self.assertIn("claude-opus-5-6", ids(MD.from_claude([dict(new_item, lifecycle="deprecated")] + CLAUDE_LIST)[0]))

    def test_do_claude_linha_nova_e_sem_linha(self):
        new_one = [claude_model("claude-nova-1", "nova", "2027-01-10"), claude_model("claude-lince-1", None, "2027-01-09"), claude_model("claude-lince-2", None, "2027-01-11")]
        item_list = MD.from_claude(new_one + CLAUDE_LIST)[0]
        self.assertEqual(ids(item_list)[4:], ["claude-lince-2", "claude-nova-1", "claude-lince-1"], "as linhas novas no fim; sem linha, cada um por si")
        self.assertEqual(compares(MD.compare("claude", item_list)), {}, "com uma linha que o app não conhece, nenhuma comparação")

    def test_do_gemini_um_por_familia_sem_os_de_uso_especial(self):
        item_list, served = MD.from_gemini(GEMINI_LIST)
        self.assertEqual(ids(item_list), ["gemini-helium", "gemini-4-neon", "gemini-4-carbon", "gemini-3.8-flash", "gemini-3.5-flash-lite"])
        self.assertIn("gemini-3.6-flash", served, "o anterior da família ainda responde")
        self.assertNotIn("gemma-3-27b-it", served)

    def test_do_gemini_o_que_o_app_nao_conhece(self):
        new_ones = [gemini_model("gemini-xenon", displayName="  Gemini   Xenon "), gemini_model("gemini-3.10-flash"), gemini_model("gemini-5-neon"), gemini_model("gemini-5", displayName=None)]
        item_list = MD.from_gemini(new_ones + GEMINI_LIST)[0]
        self.assertEqual(ids(item_list), ["gemini-5-neon", "gemini-5", "gemini-3.10-flash", "gemini-xenon", "gemini-helium", "gemini-4-carbon", "gemini-3.5-flash-lite"],
                         "os novos primeiro; o 3.10 é maior que o 3.8")
        self.assertEqual({x["id"]: x["nome"] for x in item_list}["gemini-xenon"], "Gemini Xenon")
        self.assertEqual({x["id"]: x["nome"] for x in item_list}["gemini-5"], "Gemini 5", "sem o nome, o tirado do id")
        self.assertEqual(compares(MD.compare("gemini", item_list)), {}, "com um que o app não conhece, nenhuma comparação")

    def test_do_gemini_o_helium_uma_vez_e_sem_o_omni(self):
        """O que o Google manda desde 24/12: o Helium com o número e sem ele, e os Omni, que são de uso especial. A lista fica com as cinco famílias
        que o app conhece, e o mais capaz e o mais barato voltam a aparecer."""
        today = [gemini_model("gemini-4-helium"), gemini_model("gemini-omni-1.1-flash"), gemini_model("gemini-omni-1.2-flash")] + GEMINI_LIST
        right = ["gemini-helium", "gemini-4-neon", "gemini-4-carbon", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
        for item_list in (today, today[::-1]):
            self.assertEqual(ids(MD.from_gemini(item_list)[0]), right)
            self.assertEqual(compares(MD.compare("gemini", MD.from_gemini(item_list)[0])), {"gemini-4-carbon": "o mais capaz", "gemini-3.5-flash-lite": "o mais barato"})
        self.assertIn("gemini-4-helium", MD.from_gemini(today)[1], "quem já escolheu esse continua com ele")
        self.assertEqual(ids(MD.from_gemini([gemini_model("gemini-4-helium")])[0]), ["gemini-4-helium"], "sozinho, vale")
        self.assertEqual(ids(MD.from_gemini(today + [gemini_model("gemini-5-helium")])[0])[:2], ["gemini-5-helium", "gemini-4-neon"], "o próximo Helium entra no lugar")
        self.assertEqual(MD.from_gemini([gemini_model("gemini-omni"), gemini_model("gemini-5-omni-flash"), gemini_model("gemini-omni2-flash")])[0], [])

    def test_do_gemini_fora_da_lista(self):
        outside = ("gemini-4-neon-image", "gemini-4-nano-banana", "gemini-4-neon-tts", "gemini-4-neon-live", "gemini-4-neon-live-translate", "gemini-4-neon-native-audio",
                "gemini-embedding-2", "gemini-4-robotics-er", "gemini-4-computer-use", "gemini-5-neon-preview", "gemini-5-neon-preview-12-2026", "gemini-exp-1206", "gemini-flash-latest",
                "gemini-5-neon-customtools", "gemini-5-neon-001", "gemini-4-argon", "gemini-4-hydrogen", "gemini-2.5-flash", "gemini-2-flash", "gemini-2.0-flash-lite")
        self.assertEqual(MD.from_gemini([gemini_model(i) for i in outside])[0], [])
        self.assertEqual(ids(MD.from_gemini([gemini_model("gemini-5-delivery"), gemini_model("gemini-5-explorer")])[0]), ["gemini-5-delivery", "gemini-5-explorer"],
                         "a palavra inteira, não um pedaço dela")
        bad = [{}, {"name": 3}, {"name": "models/GEMINI-9"}, {"name": "models/gemini-9/../x"}, gemini_model("gemini-9-neon", thinking=False),
                 gemini_model("gemini-9-carbon", supportedGenerationMethods=None), gemini_model("gemini-9-" + "x" * 90)]
        self.assertEqual(MD.from_gemini(bad)[0], [])

    def test_what_changes_in_the_gemini_list_comes_from_the_table(self):
        """O modelo que o Google troca: a tabela esconde o velho, diz qual é o mais barato e junta o que vem sem número."""
        data = bundled(SM.TABLE)
        self.addCleanup(SM.use_table, data)
        new = {**data, "gemini": {"escondidos": ["gemini-3*"], "etiquetas": {"gemini-4-carbon": "o mais barato"}, "sem_numero": {"gemini-xenon": "6.1"}}}
        SM.check_table(new)
        SM.use_table(new)
        self.assertEqual(ids(MD.from_gemini([gemini_model(i) for i in ("gemini-3.8-flash", "gemini-2.5-flash", "gemini-xenon", "gemini-6-xenon")])[0]), ["gemini-xenon", "gemini-2.5-flash"])
        self.assertEqual(compares(MD.compare("gemini", [{"id": i} for i, _ in P.GEMINI_MODELS])), {"gemini-4-carbon": "o mais barato"})
        for bad in (None, [], {}, {**new["gemini"], "escondidos": ["claude-*"]}, {**new["gemini"], "etiquetas": {"gemini-9": "x" * 41}}, {**new["gemini"], "sem_numero": {"gemini-xenon": 4}}):
            with self.subTest(gemini=bad), self.assertRaisesRegex(ValueError, "gemini"):
                SM.check_table({**data, "gemini": bad})

    def test_a_comparacao(self):
        c = lambda *x: compares(MD.compare("claude", [{"id": i} for i in x]))  # noqa: E731
        self.assertEqual(c("claude-fable-5-2", "claude-opus-5-6", "claude-haiku-5-5"), {"claude-fable-5-2": "o mais capaz", "claude-haiku-5-5": "o mais barato"})
        self.assertEqual(c("claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6"), {"claude-opus-5-6": "o mais capaz"}, "sem o Fable, o Opus mais novo")
        self.assertEqual(c("claude-sonnet-5-6", "claude-haiku-5-5"), {"claude-haiku-5-5": "o mais barato"})
        self.assertEqual(c("claude-opus-5-6"), {}, "um só não se compara")
        self.assertEqual(compares(MD.compare("gemini", [{"id": i} for i, _ in P.GEMINI_MODELS])), {"gemini-4-carbon": "o mais capaz", "gemini-3.5-flash-lite": "o mais barato"})

    def test_o_nome_tirado_do_id_e_a_linha(self):
        cases = {"claude-opus-5-5": "Claude Opus 5.5", "claude-haiku-4-5-20251001": "Claude Haiku 4.5", "claude-3-5-sonnet-20241022": "Claude 3.5 Sonnet",
                 "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite", "gemini-xenon": "Gemini Xenon", "gemini-2.5-flash": "Gemini 2.5 Flash"}
        for i, name in cases.items():
            self.assertEqual(MD.name_from_id(i), name)
        self.assertEqual([MD.row(i) for i in ("claude-opus-5-5", "claude-3-5-sonnet-20241022", "claude-3", "")], ["opus", "sonnet", "", ""])


class TestStored(unittest.TestCase):
    """O /data/modelos.json: a lista, o escolhido sempre nela, a hora e o arquivo que estragou."""

    def setUp(self):
        self.logs, self.time = [], time.time()
        self.file = os.path.join(temp_folder(self), "modelos.json")
        self.m = MD.Models(self.file, lambda *a: self.logs.append(" ".join(str(x) for x in a)), now=lambda: self.time)

    def test_sem_nada_guardado_valem_as_do_codigo(self):
        self.assertEqual(ids(self.m.item_list("claude")), [i for i, _ in P.CLAUDE_MODELS])
        self.assertEqual(ids(self.m.item_list("gemini", "gemini-helium")), [i for i, _ in P.GEMINI_MODELS])
        self.assertEqual(compares(self.m.item_list("claude")), {"claude-fable-5-2": "o mais capaz", "claude-haiku-5-5": "o mais barato"})
        self.assertTrue(self.m.stale("gemini"))
        self.assertEqual((self.m.successor("claude", "claude-opus-5-5"), self.m.default_value("claude"), self.m.default_value("gemini")), ("", "claude-opus-5-6", "gemini-helium"))

    def test_o_escolhido_sempre_aparece(self):
        self.m.stash("claude", CLAUDE_LIST)
        self.m.stash("gemini", GEMINI_LIST)
        self.assertEqual(ids(self.m.item_list("claude", "claude-opus-5-5")), ["claude-fable-5-2", "claude-opus-5-6", "claude-opus-5-5", "claude-sonnet-5-6", "claude-haiku-5-5"], "ao lado dos da linha dele")
        self.assertEqual(ids(self.m.item_list("claude", "claude-mythos-5-2"))[-1], "claude-mythos-5-2")
        old = self.m.item_list("gemini", "gemini-3.6-flash")
        self.assertEqual(old[-1], {"id": "gemini-3.6-flash", "nome": "Gemini 3.6 Flash"}, "no fim: não é um modelo novo")
        self.assertEqual(ids(self.m.item_list("gemini", "gemini-3.8-flash")).count("gemini-3.8-flash"), 1)

    def test_so_a_data_do_fim_do_id_e_o_mesmo_modelo(self):
        with_data = [dict(m, id="claude-haiku-5-5-20261107") if m["id"] == "claude-haiku-5-5" else m for m in CLAUDE_LIST]
        self.m.stash("claude", with_data)
        item_list = self.m.item_list("claude", "claude-haiku-5-5")
        self.assertEqual(ids(item_list)[-1], "claude-haiku-5-5", "uma opção só, com o id que a casa usa")
        self.assertEqual(len(item_list), 4)
        self.assertEqual((item_list[-1]["nome"], item_list[-1]["compara"]), ("Claude Haiku 5.5", "o mais barato"))
        self.assertEqual(ids(self.m.item_list("claude", "claude-opus-5-6"))[-1], "claude-haiku-5-5-20261107")

    def test_a_hora_da_lista(self):
        self.m.stash("gemini", GEMINI_LIST)
        self.assertFalse(self.m.stale("gemini"))
        self.time += 12 * 3600 - 60
        self.assertFalse(self.m.stale("gemini"))
        self.time += 120
        self.assertTrue(self.m.stale("gemini"), "mais de 12 horas")
        self.time -= 48 * 3600
        self.assertTrue(self.m.stale("gemini"), "guardada no futuro: o relógio mudou")
        self.assertTrue(self.m.stale("claude"))

    def test_o_arquivo_estragado(self):
        for bad in ("", "{quebrado", "[1, 2]", json.dumps({"claude": [1], "gemini": {"em": 3, "lista": "x", "servidos": {"a": 1}, "saiu": []}}),
                     json.dumps({"claude": {"em": "ontem", "lista": [3, {"id": "x"}, {"id": "claude-a", "nome": None}], "servidos": [1, "gemini-x"], "saiu": {"de": "claude-a"}}})):
            with open(self.file, "w", encoding="utf-8") as f:
                f.write(bad)
            self.assertEqual(ids(self.m.item_list("claude", "claude-opus-5-6")), [i for i, _ in P.CLAUDE_MODELS], bad)
            self.assertEqual(ids(self.m.item_list("gemini", "gemini-helium")), [i for i, _ in P.GEMINI_MODELS], bad)
            self.assertTrue(self.m.stale("claude") and self.m.stale("gemini"), bad)
            self.assertIsNone(self.m.has_left("claude", "claude-opus-5-6"))
        self.m.stash("claude", CLAUDE_LIST)  # e a lista nova conserta o arquivo
        self.assertFalse(self.m.stale("claude"))

    def test_a_lista_vazia_nao_apaga_a_de_antes(self):
        self.m.stash("claude", CLAUDE_LIST)
        for blank in ([], [claude_model("claude-opus-3", "opus", "2024-02-29", lifecycle="retired")], [{"id": None}]):
            self.assertFalse(self.m.stash("claude", blank))
        self.assertEqual(len(self.m.item_list("claude")), 4)
        self.assertIn("fica a de antes", self.logs[-1])

    def test_apagar_so_a_parte_de_um(self):
        self.m.stash("claude", CLAUDE_LIST)
        self.m.stash("gemini", [gemini_model("gemini-xenon")])
        self.m.delete("claude")
        with open(self.file, encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)), ["gemini"])
        self.assertEqual(ids(self.m.item_list("gemini")), ["gemini-xenon"])

    def test_quem_entra_no_lugar(self):
        self.m.stash("claude", CLAUDE_LIST)
        self.m.stash("gemini", GEMINI_LIST)
        self.assertEqual(self.m.successor("claude", "claude-haiku-4-5-20251001"), "claude-haiku-5-5", "o mais novo da mesma linha")
        self.assertEqual(self.m.successor("claude", "claude-nova-1"), "claude-opus-5-6", "linha que não existe mais: o padrão")
        self.assertEqual(self.m.successor("gemini", "gemini-3.6-flash"), "gemini-helium", "o padrão")
        self.assertEqual(self.m.successor("gemini", "gemini-helium"), "gemini-4-neon", "saiu o padrão: o primeiro que o app conhece")
        self.m.stash("gemini", [gemini_model("gemini-xenon")])
        self.assertEqual(self.m.successor("gemini", "gemini-helium"), "gemini-xenon")
        self.assertEqual(self.m.default_value("gemini"), "gemini-xenon", "o padrão que a chave não tem não serve")

    def test_a_new_key_starts_on_the_newest_of_the_line_that_stays(self):
        model = lambda i, line: TC.claude_model(i, line, "2027-01-01")  # noqa: E731
        self.m.stash("claude", [*CLAUDE_LIST, model("claude-opus-6", "opus"), model("claude-fable-7", "fable")])
        self.assertEqual(self.m.default_value("claude"), "claude-opus-6", "o Opus mais novo, e não o mais caro")
        self.m.stash("gemini", [*GEMINI_LIST, gemini_model("gemini-4.5-helium")])
        self.assertEqual(self.m.default_value("gemini"), "gemini-4.5-helium")
        leaves = lambda i: {"dia": "2027-03-01", "trocas": []} if i in ("claude-opus-6", "gemini-4.5-helium") else None  # noqa: E731
        with mock.patch.object(MD.model_lifecycle, "leaves", leaves):
            self.assertNotIn(self.m.default_value("claude"), ("claude-opus-6", ""), "o que já tem dia para sair não começa numa chave nova")
            self.assertIn(self.m.default_value("claude"), [i for i, _ in P.CLAUDE_MODELS])
            self.assertEqual(self.m.successor("claude", "claude-opus-5-6"), "claude-opus-6", "quem já está na linha segue a regra de antes")

    def test_the_list_says_who_thinks(self):
        self.assertTrue(self.m.thinks("gemini-helium"), "sem a lista, tenta")
        self.m.stash("gemini", [*GEMINI_LIST, {**gemini_model("gemini-simples"), "thinking": False}])
        self.assertEqual([self.m.thinks(i) for i in ("gemini-helium", "gemini-simples", "gemini-desconhecido")], [True, False, True])
        self.m.stash("gemini", [*GEMINI_LIST, gemini_model("gemini-simples")])
        self.assertTrue(self.m.thinks("gemini-simples"), "a lista nova vale")

    def test_o_disco_cheio_so_avisa(self):
        with mock.patch.object(C, "_write_json", side_effect=OSError("cheio")):
            self.m.stash("claude", CLAUDE_LIST)
        self.assertIn("não consegui guardar", self.logs[-1])


class TestRequests(unittest.TestCase):
    """O jeito de chamar cada modelo (provider_apis.py)."""

    def setUp(self):
        self.f = TC.Fakes()
        self.addCleanup(self.f.close)
        P.BASICS_ONLY.clear()
        self.disappeared = []
        for k, v in (("GEMINI_API", self.f.google.url), ("CLAUDE_API", self.f.claude.url), ("snooze", lambda s: None), ("on_disappear", self.disappeared.append)):
            p = mock.patch.object(P, k, v)
            p.start()
            self.addCleanup(p.stop)

    def test_as_listas_vem_em_paginas(self):
        self.f.mode["pagina"] = 4
        self.assertEqual(ids(P.list_claude(CLAUDE)), ids(CLAUDE_LIST))
        self.assertEqual([p[1] for p in self.f.requests("claude", "/v1/models")], ["/v1/models?limit=1000", "/v1/models?limit=1000&after_id=p1", "/v1/models?limit=1000&after_id=p2"])
        self.assertEqual([m["name"] for m in P.list_gemini(GEMINI)], [m["name"] for m in GEMINI_LIST])
        self.assertEqual(self.f.requests("google", "/models")[-1][1], "/models?pageSize=1000&pageToken=p4")
        self.assertTrue(all(GEMINI not in p[1] for p in self.f.google.requests), "a chave nunca no endereço")

    def test_lista_pela_metade_ou_sem_fim_e_erro(self):
        self.f.mode.update(pagina=4, quebra=1)
        for list_items in (lambda: P.list_claude(CLAUDE), lambda: P.list_gemini(GEMINI)):
            with self.assertRaises(P.ProviderError):
                list_items()
        self.f.mode.update(quebra=None, sem_fim=True)
        for list_items in (lambda: P.list_claude(CLAUDE), lambda: P.list_gemini(GEMINI)):
            with self.assertRaisesRegex(P.ProviderError, "não terminou de mandar"):
                list_items()
        with mock.patch.object(P, "gemini_request", return_value={"models": {"a": 1}}):
            self.assertEqual(P.list_gemini(GEMINI), [], "fora do formato: nada")

    def test_o_modelo_ainda_responde(self):
        self.f.claude.route_list["/v1/models/claude-haiku-4-5"] = (200, {"id": "claude-haiku-4-5-20251001", "lifecycle": "active"})
        self.f.claude.route_list["/v1/models/claude-opus-3"] = (200, {"id": "claude-opus-3", "lifecycle": "retired"})
        self.f.google.route_list["/models/gemini-3.6-flash"] = (200, {"name": "models/gemini-3.6-flash"})
        self.assertTrue(P.is_online("claude", CLAUDE, "claude-haiku-4-5"), "o apelido sem a data")
        self.assertFalse(P.is_online("claude", CLAUDE, "claude-opus-3"))
        self.assertFalse(P.is_online("claude", CLAUDE, "claude-opus-2"))
        self.assertTrue(P.is_online("gemini", GEMINI, "gemini-3.6-flash"))
        self.assertFalse(P.is_online("gemini", GEMINI, "gemini-1"))
        self.f.google.route_list["/models/gemini-1"] = (500, {})
        with self.assertRaises(P.ProviderError):
            P.is_online("gemini", GEMINI, "gemini-1")

    def test_o_esforco_do_gemini_e_o_texto_do_pdf(self):
        pdf = [{"nome": "nota.pdf", "tipo": "application/pdf", "base64": "JVBERi0xLjQ="}, {"nome": "foto.png", "tipo": "image/png", "base64": "iVBORw0KGgo="}]
        for name, value in (("thinks", lambda model: model != "gemini-sem-pensar"),):  # o que a lista do Google diz
            p = mock.patch.object(P.gemini_options, name, value)
            p.start()
            self.addCleanup(p.stop)
        average, layers = {"thinkingConfig": {"thinkingLevel": "medium"}}, {"contentLayers": ["PAGE_IMAGE", "PAGE_TEXT"]}
        for model, generation, text in (("gemini-helium", average, layers), ("gemini-xenon", average, layers), ("gemini-4-neon", average, layers), ("gemini-3.8-flash", average, None),
                                       ("gemini-3.5-flash-lite", None, None), ("gemini-2.5-flash", average, None), ("gemini-sem-pensar", None, layers)):
            P.generate_gemini(GEMINI, model, "Leia.", attachments=pdf)
            body = self.f.requests("google", f"/models/{model}:generateContent")[-1][3]
            parts = body["contents"][0]["parts"]
            self.assertEqual((body.get("generationConfig"), parts[0].get("documentMetadata")), (generation, text), model)
            self.assertEqual((parts[0]["inline_data"]["mime_type"], "documentMetadata" in parts[1], parts[2]), ("application/pdf", False, {"text": "Leia."}), model)
        P.generate_gemini(GEMINI, "gemini-helium", "Leia.", {"a": {"selector": {"text": {}}}})
        g = self.f.requests("google", TC.HELIUM)[-1][3]["generationConfig"]
        self.assertEqual((g["responseMimeType"], g["thinkingConfig"]), ("application/json", {"thinkingLevel": "medium"}), "junto do formato")

    def test_o_modelo_que_nao_aceita_os_opcionais(self):
        self.f.mode["gemini"] = "basico"
        self.assertEqual(P.generate_gemini(GEMINI, "gemini-helium", "Oi.")[0], "Olá, Ana.")
        self.assertEqual(P.fetch(GEMINI, "gemini-helium", "preço do café")["texto"], "Achei: R$ 10,00 na Loja Exemplo.")
        self.assertEqual(["thinkingConfig" in p[3].get("generationConfig", {}) for p in self.f.requests("google", TC.HELIUM)], [True, False, False], "o segundo pedido já vai sem")
        self.assertEqual(P.BASICS_ONLY, {("gemini-helium", "esforço")})
        P.BASICS_ONLY.clear()
        self.f.mode["gemini"] = 400  # nem sem eles: o erro é outro, e o modelo não fica marcado
        with self.assertRaisesRegex(P.ProviderError, "não aceitou o pedido"):
            P.generate_gemini(GEMINI, "gemini-helium", "Oi.")
        self.assertEqual(P.BASICS_ONLY, set())
        before = len(self.f.google.requests)
        with mock.patch.object(P, "gemini_request", side_effect=P.google_error(400, b'{"error": {"details": [{"reason": "API_KEY_INVALID"}]}}')) as g:
            with self.assertRaisesRegex(P.ProviderError, "recusou a chave"):
                P.generate_gemini(GEMINI, "gemini-helium", "Oi.")
        self.assertEqual((g.call_count, len(self.f.google.requests)), (1, before), "a chave que não vale não tenta de novo")

    def test_um_pdf_recusado_nao_tira_o_esforco_dos_outros(self):
        """Sem o esforço escrito, os Gemini novos gastam o máximo: um PDF que o Google recusa com o texto não pode tirar ele do resto."""
        pdf = [{"nome": "nota.pdf", "tipo": "application/pdf", "base64": "JVBERi0xLjQ="}]
        self.f.mode["gemini"] = "basico"
        self.assertEqual(P.generate_gemini(GEMINI, "gemini-helium", "Leia.", attachments=pdf)[0], "Olá, Ana.")
        self.f.mode["gemini"] = None
        P.generate_gemini(GEMINI, "gemini-helium", "Oi.")
        P.generate_gemini(GEMINI, "gemini-helium", "Leia.", attachments=pdf)
        self.assertEqual(["thinkingConfig" in p[3].get("generationConfig", {}) for p in self.f.requests("google", TC.HELIUM)], [True, False, True, False])

    def test_o_modelo_que_nao_existe_avisa_o_servidor(self):
        self.f.mode.update(gemini=404, claude=404)
        for f in (lambda: P.generate_gemini(GEMINI, "gemini-helium", "Oi."), lambda: P.generate_claude(CLAUDE, "claude-opus-5-6", "Oi.")):
            with self.assertRaises(P.ProviderError) as e:
                f()
            self.assertEqual((e.exception.status, e.exception.code), (502, 404))
        self.assertEqual(self.disappeared, ["gemini", "claude"])
        self.assertFalse(P.is_online("claude", CLAUDE, "claude-x"))
        self.assertEqual(len(self.disappeared), 2, "só um pedido de verdade manda ler a lista de novo")

    def test_o_formato_que_o_claude_nao_seguiu(self):
        structure = {"nome": {"selector": {"text": {}}}}
        self.f.mode["formato"] = 1
        data, usage, who = P.generate_claude(CLAUDE, "claude-opus-5-6", "Leia.", structure)
        self.assertEqual((data["nome"], who), ("Furadeira", "claude-opus-5-6"))
        self.assertEqual((usage["entrada"], usage["saida"]), (2000, 400), "as duas foram cobradas")
        self.assertAlmostEqual(usage["usd"], 2 * (1000 * 4 + 200 * 20) / 1e6)
        a, b = [p[3] for p in self.f.requests("claude", "/v1/messages")]
        self.assertEqual(a, b, "o mesmo pedido, sem a resposta que falhou")
        self.f.mode["formato"] = 2
        with self.assertRaisesRegex(P.ProviderError, "^O Claude respondeu fora do formato pedido.$") as e:
            P.generate_claude(CLAUDE, "claude-opus-5-6", "Leia.", structure)
        self.assertEqual((e.exception.status, e.exception.usage["entrada"]), (502, 2000))
        self.assertEqual(len(self.f.requests("claude", "/v1/messages")), 4, "não insiste")

    def test_a_resposta_que_nao_serve_ja_foi_cobrada(self):
        """Vazia ou fora do formato: a pessoa lê o que houve, e o erro leva o que já foi gasto."""
        structure = {"nome": {"selector": {"text": {}}}}

        def google(*parts):
            self.f.google.route_list["/models/gemini-helium:generateContent"] = 200, {
                "candidates": [{"content": {"parts": list(parts)}}], "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 10}}

        def claude(*blocks):
            self.f.claude.route_list["/v1/messages"] = 200, {"model": "claude-opus-5-6", "stop_reason": "end_turn", "content": list(blocks),
                                                       "usage": {"input_tokens": 50, "output_tokens": 10}}
        for who, response, func, fmt_kind, sentence in (
                (google, (), P.generate_gemini, (), "O Gemini não devolveu resposta."),
                (google, ({"text": "{nome: sem aspas}"},), P.generate_gemini, (structure,), "O Gemini respondeu fora do formato pedido."),
                (google, (), P.fetch, (), "O Gemini não devolveu resposta."),
                (google, ({"text": "Achei a furadeira."},), P.research_gemini, (structure,), "O Gemini respondeu fora do formato pedido."),
                (claude, (), P.generate_claude, (), "O Claude não devolveu resposta."),
                (claude, ({"type": "text", "text": "[1, 2]"},), P.generate_claude, (structure,), "O Claude respondeu fora do formato pedido."),
                (claude, (), P.search_claude, (), "O Claude não devolveu resposta.")):
            who(*response)
            key, model = (GEMINI, "gemini-helium") if who is google else (CLAUDE, "claude-opus-5-6")
            with self.subTest(funcao=func.__name__, formato=bool(fmt_kind)), self.assertRaises(P.ProviderError) as e:
                func(key, model, "Leia.", *fmt_kind)
            self.assertEqual((e.exception.status, str(e.exception), e.exception.usage["entrada"], e.exception.usage["saida"]), (502, sentence, 50, 10))

    def test_o_preco_de_cada_um(self):
        for m, _ in P.GEMINI_MODELS + P.CLAUDE_MODELS:
            self.assertIsNotNone(P.price(m), m)
        for m in ("claude-opus-5-5", "claude-opus-5", "claude-opus-4-8", "claude-sonnet-5-5", "claude-sonnet-5", "claude-fable-5-1"):  # os do fallback
            self.assertIsNotNone(P.price(m), m)
        self.assertEqual(P.price("claude-haiku-4-5-20251001"), P.price("claude-haiku-4-5"), "o id com a data")
        self.assertIsNone(P.price("claude-opus-5-7"), "parecido não é igual")
        self.assertIsNone(P.cost("gemini-xenon", {"entrada": 1000}))
        self.assertEqual(P.account("gemini-xenon", {"entrada": 1000}), (0.0, ["gemini-xenon"]))
        self.assertEqual(P.account("gemini-helium", {"entrada": 1000, "saida": 100}), (0.00225, []))

    def test_o_haiku_acima_de_100_mil_tokens(self):
        """Cada pedido por si, contando o que veio do cache: acima de 100 mil de entrada, ele inteiro sai pelo preço maior."""
        self.assertAlmostEqual(P.cost("claude-haiku-5-5", {"entrada": 100_000, "saida": 1000}), (100_000 * 0.10 + 1000 * 0.50) / 1e6)
        self.assertAlmostEqual(P.cost("claude-haiku-5-5", {"entrada": 1000, "cache_lida": 100_000, "saida": 1000}), (1000 * 0.50 + 100_000 * 0.05 + 1000 * 2.50) / 1e6)
        total = {}
        for _ in range(2):  # dois pedidos de 60 mil numa chamada (a busca longa): nenhum passou
            total = P._sum_up(total, {"model": "claude-haiku-5-5-20261107", "usage": {"input_tokens": 60_000, "output_tokens": 0}}, "claude-haiku-5-5")
        self.assertAlmostEqual(total["usd"], 120_000 * 0.10 / 1e6)
        self.assertEqual((total["entrada"], total["sem_preco"]), (120_000, []))


class Home(TC.Base):
    """O servidor do CorrerIA com o Google e a Anthropic de mentira."""

    def setUp(self):
        super().setUp()
        self.logs = []
        for target in (S, S.MODELS):
            p = mock.patch.object(target, "log", lambda *a: self.logs.append(" ".join(str(x) for x in a)))
            p.start()
            self.addCleanup(p.stop)

    def post(self, route, body):
        st, r = request_url(self.url + "/api/" + route, "POST", body)
        return st, json.loads(r or b"{}")

    def save(self, prov):
        st, r = self.post("central/chave", {"provedor": prov, "chave": GEMINI if prov == "gemini" else CLAUDE})
        self.assertEqual(st, 200, r)
        return r["central"][prov]

    def from_1_158(self, gemini="gemini-3.8-flash", claude="claude-opus-5-5"):
        """Uma casa que já usava as duas chaves, com o modelo de antes no config.json e sem o modelos.json."""
        S.write_config(dict(S.load_config(), gemini_chave=GEMINI, claude_chave=CLAUDE, gemini_modelo=gemini, claude_modelo=claude))


class TestHome(Home):
    def test_chave_nova_traz_a_lista_e_comeca_no_padrao(self):
        S.write_config(dict(S.load_config(), gemini_modelo="gemini-3.8-flash", claude_modelo="claude-opus-5-5"))  # a 1.158.0 gravava os dois, mesmo sem chave
        self.f.google_models.append(gemini_model("gemini-xenon"))
        g, c = self.save("gemini"), self.save("claude")
        self.assertEqual((g["modelo"], g["modelos"][0]), ("gemini-helium", {"id": "gemini-xenon", "nome": "Gemini Xenon"}))
        self.assertEqual((c["modelo"], [m["nome"] for m in c["modelos"]]), ("claude-opus-5-6", ["Claude Fable 5.2", "Claude Opus 5.6", "Claude Sonnet 5.6", "Claude Haiku 5.5"]))
        self.assertEqual(self.f.requests("claude", "/v1/messages"), [], "a lista já é o teste da chave: não gasta")
        with open(S.MODELS.file, encoding="utf-8") as f:
            kept = f.read()
        self.assertNotIn(GEMINI, kept)
        self.assertNotIn(CLAUDE, kept)
        self.assertNotIn("modelos.json", S.backups.FILES, "fora do backup")

    def test_quem_ja_usava_continua_no_modelo_que_tem(self):
        self.from_1_158()
        S.check_models(on_enable=True)
        e = S.app_state()
        self.assertEqual((e["central"]["gemini"]["modelo"], e["central"]["claude"]["modelo"]), ("gemini-3.8-flash", "claude-opus-5-5"))
        self.assertIn("claude-opus-5-5", ids(e["central"]["claude"]["modelos"]))
        self.assertIn("claude-opus-5-6", ids(e["central"]["claude"]["modelos"]), "e o novo já está na lista")
        self.assertNotIn("saiu", e["central"]["claude"])
        before = S.load_config()
        self.save("claude")  # a mesma chave de novo: não é uma chave nova
        self.assertEqual(S.load_config(), before)

    def test_o_config_aceita_qualquer_id_no_formato(self):
        for bom in ("gemini-xenon", "gemini-4.5-neon-lite"):
            S.write_config(dict(S.load_config(), gemini_modelo=bom))
            self.assertEqual(S.load_config()["gemini_modelo"], bom)
            self.assertEqual(S.app_state()["central"]["gemini"]["modelo"], bom)
        for bad in ("claude-opus-5-6", "gemini-", "gemini-X", "gemini-a/b", "gemini-a b", 3, None, ["gemini-a"], "gemini-" + "x" * 200):
            S.write_config(dict(S.load_config(), gemini_modelo=bad))
            self.assertEqual(S.load_config()["gemini_modelo"], "gemini-helium", bad)
        with self.assertRaisesRegex(ValueError, "Modelo desconhecido"):
            S.save_config({"gemini_modelo": "gemini-xenon"})

    def test_o_escolhido_que_saiu_do_ar(self):
        self.from_1_158()
        self.f.google_models[:] = [m for m in GEMINI_LIST if m["name"] != "models/gemini-3.8-flash"]
        self.f.claude_models[:] = [m for m in CLAUDE_LIST if m["id"] != "claude-opus-5-5"]
        S.check_models()
        c = S.load_config()
        self.assertEqual((c["gemini_modelo"], c["claude_modelo"]), ("gemini-helium", "claude-opus-5-6"))
        e = S.app_state()["central"]
        self.assertEqual(e["gemini"]["saiu"], {"de": "Gemini 3.8 Flash", "para": "Gemini Helium"})
        self.assertEqual(e["claude"]["saiu"], {"de": "Claude Opus 5.5", "para": "Claude Opus 5.6"})
        self.assertIn("Modelos: o Gemini 3.8 Flash saiu do ar, e o Gemini Helium entrou no lugar.", self.logs)
        self.assertEqual({i["modelo"] for i in self.public_item["ia"]}, {"gemini-helium", "claude-opus-5-6"}, "os outros apps já sabem")
        S.check_models(on_enable=True)
        self.assertIn("saiu", S.app_state()["central"]["gemini"], "o aviso fica até a pessoa escolher, mesmo com a lista lida de novo")
        self.assertEqual(self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-4-neon"})[0], 200)
        self.assertNotIn("saiu", S.app_state()["central"]["gemini"])
        self.assertIn("saiu", S.app_state()["central"]["claude"], "o do outro fica")
        self.assertEqual(self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-6"})[0], 200)
        self.assertNotIn("saiu", S.app_state()["central"]["claude"], "ficar com ele também é escolher")

    def test_o_aviso_do_que_saiu_vence(self):
        """Ficar com o que entrou não dispara nada na caixa de escolha: em 30 dias, a frase sai sozinha."""
        self.from_1_158()
        S.check_models()
        S.save_config({"gemini_modelo": "gemini-helium"})
        S.MODELS.replaced("gemini", "gemini-3.8-flash", "gemini-helium")
        for days, stays in ((0, True), (29, True), (31, False), (-1, False)):
            with mock.patch.object(S.MODELS, "now", lambda d=days: time.time() + d * 86400 + 5):
                self.assertEqual("saiu" in S.app_state()["central"]["gemini"], stays, days)
        S.save_config({"gemini_modelo": "gemini-4-neon"})
        S.MODELS.replaced("gemini", "gemini-3.8-flash", "gemini-helium")
        self.assertNotIn("saiu", S.app_state()["central"]["gemini"], "o que entrou no lugar não é mais o de agora")

    def test_na_duvida_nao_troca(self):
        self.from_1_158(claude="claude-haiku-4-5")
        self.f.claude.route_list["/v1/models/claude-haiku-4-5"] = (200, {"id": "claude-haiku-4-5-20251001", "lifecycle": "deprecated"})
        self.f.google_models[:] = GEMINI_LIST[:4] + [gemini_model("gemini-helium")]  # a lista veio pela metade
        self.f.google.route_list["/models/gemini-3.8-flash"] = (200, {"name": "models/gemini-3.8-flash"})
        S.check_models()
        self.assertEqual((S.load_config()["gemini_modelo"], S.load_config()["claude_modelo"]), ("gemini-3.8-flash", "claude-haiku-4-5"), "os dois ainda respondem")
        self.f.google.route_list["/models/gemini-3.8-flash"] = (500, {})
        S.check_models(on_enable=True)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "sem resposta, não troca")
        self.assertTrue(any("não consegui conferir o Gemini 3.8 Flash" in x for x in self.logs))
        self.f.google_models[:] = [gemini_model("gemini-3.8-flash")]
        S.renew_models("gemini", True)
        self.assertEqual((S.load_config()["gemini_modelo"], self.f.requests("google", "/models/gemini-3.8-flash:generateContent")), ("gemini-3.8-flash", []),
                         "só ele na lista: ninguém para entrar no lugar, e nada se gasta")

    def test_sem_internet_ao_ligar_e_com_a_chave_recusada(self):
        self.from_1_158()
        with mock.patch.object(P, "GEMINI_API", "http://127.0.0.1:9"), mock.patch.object(P, "CLAUDE_API", "http://127.0.0.1:9"):
            S.check_models(on_enable=True)
        e = S.app_state()["central"]
        self.assertEqual((e["gemini"]["modelo"], e["claude"]["modelo"]), ("gemini-3.8-flash", "claude-opus-5-5"))
        self.assertEqual(ids(e["gemini"]["modelos"]), [i for i, _ in P.GEMINI_MODELS], "as do código")
        self.assertTrue(any("não consegui ler a lista do Gemini" in x for x in self.logs) and any("a lista do Claude" in x for x in self.logs))
        self.assertTrue(S.MODELS.stale("gemini"), "a próxima volta tenta de novo")
        S.check_models()
        self.assertFalse(S.MODELS.stale("gemini"))
        before = S.app_state()["central"]["claude"]["modelos"]
        S.write_config(dict(S.load_config(), claude_chave=CLAUDE[:-4] + "zzzz"))  # a chave que não vale mais
        S.check_models(on_enable=True)
        self.assertEqual(S.app_state()["central"]["claude"]["modelos"], before, "fica a de antes")
        self.assertEqual(S.load_config()["claude_modelo"], "claude-opus-5-5")
        self.assertFalse([x for x in self.logs if CLAUDE in x or GEMINI in x or "zzzz" in x], "nenhuma chave no registro")

    def test_a_lista_vazia_do_google_nao_impede_a_chave(self):
        self.f.google_models[:] = []
        self.assertEqual(len(self.save("gemini")["modelos"]), 5)
        S.save_config({"gemini_chave": ""})
        self.f.mode["lista"] = 500
        g = self.save("gemini")  # o vetor provou a chave; a lista não veio
        self.assertEqual((g["chave"][-4:], g["modelo"], len(g["modelos"])), (GEMINI[-4:], "gemini-helium", 5))
        st, _r = self.post("central/chave", {"provedor": "claude", "chave": CLAUDE})
        self.assertEqual((st, S.load_config()["claude_chave"]), (400, ""), "no Claude, a lista é o teste da chave")

    def test_a_chave_apagada_leva_a_lista(self):
        self.save("gemini")
        self.save("claude")
        self.assertEqual(self.post("central/chave", {"provedor": "claude", "chave": ""})[0], 200)
        with open(S.MODELS.file, encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)), ["gemini"])

    def test_outra_chave_que_nao_tem_o_modelo(self):
        self.from_1_158(gemini="gemini-4-carbon")
        self.f.google_models[:] = [m for m in GEMINI_LIST if "carbon" not in m["name"]]
        g = self.save("gemini")
        self.assertEqual((g["modelo"], g["saiu"]), ("gemini-helium", {"de": "Gemini 4 Carbon", "para": "Gemini Helium"}))

    def test_de_hora_em_hora_so_a_lista_velha(self):
        self.from_1_158()
        S.check_models()
        n = len(self.f.requests("google", "/models"))
        S.check_models()
        self.assertEqual(len(self.f.requests("google", "/models")), n, "menos de 12 horas: não lê")
        with mock.patch.object(S.MODELS, "now", lambda: time.time() + 13 * 3600):
            S.check_models()
        self.assertEqual(len(self.f.requests("google", "/models")), n + 1)
        S.check_models(on_enable=True)
        self.assertEqual(len(self.f.requests("google", "/models")), n + 2, "ao ligar, sempre")

    def test_o_laco_chama_ao_ligar_e_de_hora_em_hora(self):
        class End(Exception):
            pass
        laps, calls, came = [], [], threading.Event()

        def snooze(s):
            laps.append(s)
            if len(laps) >= 121:
                raise End

        def check(on_enable):
            calls.append(on_enable)
            if len(calls) == 3:
                came.set()
        nothing_val = lambda *a, **k: None  # noqa: E731
        with mock.patch.multiple(S, sensors_iteration=nothing_val, notify_rounds=nothing_val, notify_summary=nothing_val, check_rounds=nothing_val, clear_stale_conversations=nothing_val, check_models=check), \
                mock.patch.object(S.time, "sleep", snooze), self.assertRaises(End):
            S.sensors_loop()
        self.assertTrue(came.wait(5))
        self.assertEqual(sorted(calls), [False, False, True], "numa volta à parte: as threads podem chegar fora de ordem")

    def test_o_404_le_a_lista_na_hora_uma_vez_por_minuto(self):
        self.from_1_158()
        self.f.google_models[:] = [m for m in GEMINI_LIST if m["name"] != "models/gemini-3.8-flash"]
        self.f.mode["gemini"] = 404
        generate = {"ia": "correria.gemini", "instructions": "Oi"}
        end = time.time() + 10
        with insistent_swap():
            self.assertEqual(self.central("gerar", generate)[0], 502)
            self.assertEqual(self.central("gerar", generate)[0], 502)
            while S.load_config()["gemini_modelo"] != "gemini-helium" and time.time() < end:
                time.sleep(0.02)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-helium")
        self.assertEqual(len(self.f.requests("google", "/models")), 1)
        self.f.mode["gemini"] = None
        self.assertEqual(self.central("gerar", generate)[1]["modelo"], "gemini-helium", "o pedido seguinte já vai no que entrou no lugar")

    def test_a_lista_ainda_mostra_o_que_nao_responde(self):
        """O modelo está na lista, e um pedido diz que ele não existe: dois pedidos pequenos decidem (ele e o que vai entrar)."""
        self.from_1_158()
        route_list, stale, new_item = self.f.google.route_list, "/models/gemini-3.8-flash:generateContent", "/models/gemini-helium:generateContent"
        answers, there_is_no = route_list[new_item], (404, {"error": {"status": "NOT_FOUND", "message": "is no longer available"}})
        S.renew_models("gemini", True)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "ele responde: fica")
        route_list[stale] = route_list[new_item] = there_is_no
        S.renew_models("gemini", True)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "nenhum dos dois responde: não pula de um para outro")
        route_list[new_item] = (500, {})
        S.renew_models("gemini", True)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "na dúvida, fica")
        self.assertTrue(any("não consegui conferir o Gemini 3.8 Flash" in x for x in self.logs))
        route_list[new_item] = answers
        S.check_models(on_enable=True)
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "sem um pedido que falhou, vale a lista, e nada se gasta")
        generate = {"ia": "correria.gemini", "instructions": "Oi"}
        self.assertEqual(S._REREAD_AT, {}, "os pedidos pequenos da conferência não gastam o minuto nem abrem outra leitura")
        end = time.time() + 10
        with insistent_swap():
            self.assertEqual(self.central("gerar", generate)[0], 502)
            while "saiu" not in S.app_state()["central"]["gemini"] and time.time() < end:
                time.sleep(0.02)
        self.assertEqual(S.app_state()["central"]["gemini"]["saiu"], {"de": "Gemini 3.8 Flash", "para": "Gemini Helium"})
        self.assertEqual(self.central("gerar", generate)[1]["modelo"], "gemini-helium", "o pedido seguinte já vai no que entrou no lugar")
        self.assertEqual(S.USAGE.summary()["hoje"]["tipos"]["teste:gemini"], 7, "os pedidos pequenos aparecem no Uso da IA: 1, 2, 2 e 2")

    def test_o_apelido_que_o_pedido_nao_acha(self):
        """Fora da lista, a Anthropic ainda diz que o modelo existe, e o pedido diz que não."""
        self.from_1_158(claude="claude-haiku-4-5")
        self.f.claude.route_list["/v1/models/claude-haiku-4-5"] = (200, {"id": "claude-haiku-4-5-20251001", "lifecycle": "deprecated"})
        messages = self.f.claude.route_list["/v1/messages"]
        self.f.claude.route_list["/v1/messages"] = lambda h, c: (404, {"error": {"type": "not_found_error", "message": "model"}}) if c["model"] == "claude-haiku-4-5" else messages(h, c)
        S.renew_models("claude")
        self.assertEqual(S.load_config()["claude_modelo"], "claude-haiku-4-5")
        S.renew_models("claude", True)
        self.assertEqual(S.load_config()["claude_modelo"], "claude-haiku-5-5", "o mais novo da mesma linha")

    def test_a_pessoa_muda_enquanto_a_lista_vem(self):
        self.from_1_158()
        S.check_models()
        self.f.google_models[:] = [m for m in GEMINI_LIST if m["name"] != "models/gemini-3.8-flash"]
        truth = P.is_online

        def is_online(*a):
            S.save_config({"gemini_modelo": "gemini-4-carbon"})  # enquanto o app confere, ela escolhe outro
            return truth(*a)
        with mock.patch.object(P, "is_online", is_online):
            S.renew_models("gemini")
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-4-carbon")
        self.assertNotIn("saiu", S.app_state()["central"]["gemini"])
        list_items = P.list_gemini

        def did_delete(key):
            r = list_items(key)
            S.save_config({"gemini_chave": ""})
            return r
        with mock.patch.object(P, "list_gemini", did_delete):
            S.renew_models("gemini")
        self.assertNotIn("gemini", safe_files.read_dict(S.MODELS.file), "a lista não volta depois de a chave sair")

    def test_uma_leitura_de_cada_vez(self):
        self.from_1_158()
        entered, release, read_items = threading.Event(), threading.Event(), []

        def list_items(key):
            read_items.append(key)
            entered.set()
            release.wait(5)
            return GEMINI_LIST
        with mock.patch.object(P, "list_gemini", list_items):
            t = threading.Thread(target=S.renew_models, args=("gemini",))
            t.start()
            entered.wait(5)
            S.renew_models("gemini")  # a outra já está lendo: volta na hora
            release.set()
            t.join(5)
        self.assertEqual(len(read_items), 1)
        self.assertFalse(S.MODELS.stale("gemini"))
        with mock.patch.object(P, "list_gemini", side_effect=TypeError("veio torto")):  # um erro que ninguém esperava: uma linha no registro
            S.renew_models("gemini")
        self.assertIn("Modelos: veio torto", self.logs)
        self.assertFalse(S._READING_MODELS["gemini"].locked(), "e a próxima leitura ainda acontece")

    def test_o_main_le_a_lista_dos_de_mentira(self):
        """O main começa o laço, e o laço lê a lista: num teste, dos servidores de mentira (o base.py tira os de verdade)."""
        self.from_1_158()

        class Fake:
            def __init__(self, *a):
                pass

            def serve_forever(self):
                pass
        with mock.patch.object(S, "WebhookServer", Fake), mock.patch.object(S, "Server", Fake), mock.patch.object(S, "notebook_loop", lambda: None), \
                mock.patch.object(S, "voice_loop", lambda: None), mock.patch.object(S.ACCESS, "loop", lambda: None), \
                mock.patch.object(sensors, "time", mock.Mock(time=time.time, sleep=mock.Mock(side_effect=SystemExit))):  # uma volta só: o laço que ficava
            S.main()  # rodando avisava as rondas de verdade no meio do test_rounds.py
            for t in threading.enumerate():
                if t.name.endswith("(sensors_loop)"):
                    t.join(30)
                    self.assertFalse(t.is_alive(), "o laço parou")
            end = time.time() + 10
            while time.time() < end and not (self.f.requests("google", "/models") and self.f.requests("claude", "/v1/models")):
                time.sleep(0.02)
        self.assertTrue(self.f.requests("google", "/models") and self.f.requests("claude", "/v1/models"))
        self.assertIn("127.0.0.1", os.environ["CORRERIA_GEMINI_API"] + os.environ["CORRERIA_CLAUDE_API"])
        end = time.time() + 10
        while time.time() < end and (S.MODELS.stale("gemini") or S.MODELS.stale("claude")):
            time.sleep(0.02)
        self.assertFalse(S.MODELS.stale("gemini"))


class TestModelField(Home):
    """A rota /api/central/modelo: um pedido de verdade no escolhido antes de gravar."""

    def test_testa_e_guarda(self):
        self.from_1_158()
        st, r = self.post("central/modelo", {"provedor": "claude", "modelo": "claude-fable-5-2"})
        self.assertEqual((st, r["central"]["claude"]["modelo"], S.load_config()["claude_modelo"]), (200, "claude-fable-5-2", "claude-fable-5-2"))
        _, _, _hdr, body = self.f.requests("claude", "/v1/messages")[-1]
        self.assertEqual((body["model"], body["fallbacks"], body["output_config"]["effort"], body["output_config"]["format"]["type"]), ("claude-fable-5-2", "default", "medium", "json_schema"),
                         "com o que os apps pedem")
        self.assertLess(len(json.dumps(body)), 700, "bem pequeno")
        st, r = self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-4-neon"})
        self.assertEqual((st, S.load_config()["gemini_modelo"]), (200, "gemini-4-neon"))
        g = self.f.requests("google", "/models/gemini-4-neon:generateContent")[-1][3]["generationConfig"]
        self.assertEqual((g["responseMimeType"], g["thinkingConfig"]), ("application/json", {"thinkingLevel": "medium"}))
        self.assertEqual(S.USAGE.summary()["hoje"]["tipos"], {"teste:claude": 1, "teste:gemini": 1}, "o teste gasta, e aparece no Uso da IA")
        self.assertGreater(S.COSTS.summary()["hoje"], 0)

    def test_nao_respondeu_continua_o_de_antes(self):
        self.from_1_158()
        self.f.mode.update(claude=400, gemini=403)  # a conta sem aquele modelo; a chave sem acesso
        st, r = self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-6"})
        self.assertEqual((st, r["erro"]), (400, "O Claude Opus 5.6 não funcionou com esta chave. Continua o Claude Opus 5.5."))
        st, r = self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-4-neon"})
        self.assertEqual((st, r["erro"]), (400, "O Google recusou a chave do Gemini: confira a chave em Configurações › Integrações › Gemini. Continua o Gemini 3.8 Flash."))
        self.assertEqual((S.load_config()["gemini_modelo"], S.load_config()["claude_modelo"]), ("gemini-3.8-flash", "claude-opus-5-5"))
        self.assertIn("estranho", S.USAGE.summary()["ultimas"][1]["erro"], "o porquê, no Uso da IA")
        self.assertTrue(any("o Claude Opus 5.6 não respondeu ao teste" in x for x in self.logs))

    def test_o_que_a_rota_recusa(self):
        self.assertEqual(self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-4-neon"}), (400, {"erro": "Falta a chave do Gemini em Configurações › Integrações › Gemini."}))
        self.from_1_158()
        for body, error in (({"provedor": "outro", "modelo": "x"}, "Provedor desconhecido."), ({}, "Provedor desconhecido."), ({"provedor": "gemini"}, "Modelo desconhecido."),
                            ({"provedor": "gemini", "modelo": "gemini-xenon"}, "Modelo desconhecido."), ({"provedor": "claude", "modelo": ["claude-opus-5-6"]}, "Modelo desconhecido.")):
            self.assertEqual(self.post("central/modelo", body), (400, {"erro": error}), body)
        self.assertEqual(self.f.requests("claude", "/v1/messages") + self.f.requests("google", "/models/gemini-xenon:generateContent"), [])

    def test_o_mesmo_modelo_nao_gasta(self):
        self.from_1_158()
        self.assertEqual(self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-5"})[0], 200)
        self.assertEqual(self.f.requests("claude", "/v1/messages"), [])

    def test_a_chave_sai_enquanto_testa(self):
        self.from_1_158()
        truth = P.testar_modelo

        def testar(*a):
            r = truth(*a)
            S.save_config({"claude_chave": ""})
            return r
        with mock.patch.object(P, "testar_modelo", testar):
            st, r = self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-6"})
        self.assertEqual((st, r["erro"]), (400, "A chave do Claude mudou. Escolha o modelo de novo."))
        self.assertEqual((S.load_config()["claude_chave"], S.load_config()["claude_modelo"]), ("", "claude-opus-5-5"))

    def test_dois_ao_mesmo_tempo(self):
        self.from_1_158()
        exits = []
        ts = [threading.Thread(target=lambda m=m: exits.append(self.post("central/modelo", {"provedor": "gemini", "modelo": m})[0]))
              for m in ("gemini-4-neon", "gemini-4-carbon", "gemini-helium")]
        ts.append(threading.Thread(target=lambda: S.check_models(on_enable=True)))
        with insistent_swap():
            [t.start() for t in ts]
            [t.join(20) for t in ts]
        self.assertEqual(exits, [200] * 3)
        c = S.load_config()
        self.assertIn(c["gemini_modelo"], ("gemini-4-neon", "gemini-4-carbon", "gemini-helium"))
        self.assertEqual((c["gemini_chave"], c["claude_modelo"]), (GEMINI, "claude-opus-5-5"), "nada mais mudou")
        self.assertEqual(next(i["modelo"] for i in self.public_item["ia"] if i["id"] == "correria.gemini"), c["gemini_modelo"])


class TestCost(Home):
    def test_o_que_nao_esta_na_tabela_de_precos(self):
        """Os tokens contam e o custo não vira zero calado: o app que pediu e o Uso da IA sabem que falta o preço."""
        self.f.google_models.append(gemini_model("gemini-xenon"))
        self.save("gemini")
        self.assertEqual(self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-xenon"})[0], 200)
        _st, r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Leia.", "structure": {"nome": {"selector": {"text": {}}}}})
        self.assertEqual((r["modelo"], r["uso"]), ("gemini-xenon", {"entrada": 50, "saida": 10, "custo_usd": 0.0, "precos_de": "2026-12", "sem_preco": True}))
        e = S.app_state()["custo_ia"]
        self.assertEqual((e["sem_preco"], e["mes"]), (["Gemini Xenon"], 0))
        t = next(x for x in e["tipos"] if x["tipo"] == "direta:economia:gemini")
        self.assertEqual((t["entrada"], t["saida"], t["chamadas"]), (50, 10, 1))
        self.post("central/modelo", {"provedor": "gemini", "modelo": "gemini-helium"})
        r = self.central("gerar", {"ia": "correria.gemini", "instructions": "Leia.", "structure": {"nome": {"selector": {"text": {}}}}})[1]
        self.assertNotIn("sem_preco", r["uso"])
        self.assertGreater(r["uso"]["custo_usd"], 0)

    def test_pelo_modelo_que_respondeu(self):
        """O fallback do servidor: o Fable não quis, e o Opus 4.8 respondeu. O custo e o nome são os dele."""
        self.from_1_158(claude="claude-fable-5-2")
        self.f.mode["respondeu"] = "claude-opus-4-8"
        r = self.central("gerar", {"ia": "correria.claude", "instructions": "Leia.", "structure": {"nome": {"selector": {"text": {}}}}})[1]
        self.assertEqual(r["modelo"], "claude-opus-4-8")
        self.assertAlmostEqual(r["uso"]["custo_usd"], (1000 * 5 + 200 * 25) / 1e6)
        self.assertEqual(S.USAGE.summary()["ultimas"][0]["ia"], "claude-opus-4-8")
        self.f.mode["respondeu"] = "claude-lince-9"
        self.central("gerar", {"ia": "correria.claude", "instructions": "Leia.", "structure": {"nome": {"selector": {"text": {}}}}})
        self.assertEqual(S.app_state()["custo_ia"]["sem_preco"], ["Claude Lince 9"])

    def test_o_erro_que_foi_cobrado_entra_no_custo(self):
        self.from_1_158()
        self.f.mode["formato"] = 2
        st, r = self.central("gerar", {"ia": "correria.claude", "instructions": "Leia.", "structure": {"nome": {"selector": {"text": {}}}}})
        self.assertEqual((st, r["erro"]), (502, "O Claude respondeu fora do formato pedido."))
        c = S.COSTS.summary()
        self.assertAlmostEqual(c["hoje"], round(2 * (1000 * 4 + 200 * 20) / 1e6, 4))
        self.assertEqual((c["tipos"][0]["entrada"], S.USAGE.summary()["hoje"]["erros"]), (2000, 1))
        self.f.mode["claude"] = 400
        self.central("gerar", {"ia": "correria.claude", "instructions": "Leia."})
        self.assertEqual(S.COSTS.summary()["tipos"][0]["chamadas"], 1, "o recusado sem gastar não conta no custo")

    def test_o_mes_e_os_meses_de_antes(self):
        c = C.Costs(os.path.join(temp_folder(self), "custo.json"))
        c.record("a", "gemini-xenon", {"entrada": 10}, now=datetime(2026, 12, 2))
        c.record("a", "gemini-argonio", {"entrada": 10}, now=datetime(2026, 12, 3))
        c.record("a", "gemini-velho", {"entrada": 10}, now=datetime(2026, 11, 3))
        c.record("a", "gemini-helium", {"entrada": 1000}, now=datetime(2026, 12, 3))
        r = c.summary(today=date(2026, 12, 5))
        self.assertEqual((r["sem_preco"], r["mes"]), (["gemini-argonio", "gemini-xenon"], 0.0015))
        self.assertEqual(c.summary(today=date(2026, 12, 5) + timedelta(days=60))["sem_preco"], [])


if __name__ == "__main__":
    unittest.main()
