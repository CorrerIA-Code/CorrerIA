"""O modelo de IA que saiu, na tela e no celular; O mais novo, que troca sozinho pelo do mesmo tipo; e a etiqueta Melhor custo-benefício. Sem rede: o
Google e a Anthropic de mentira do test_central.py. A hora é sempre dita pelo teste. Pessoas e modelos novos inventados."""
import contextlib
import json
import os
import time
import unittest
from datetime import date, datetime
import unittest.mock as mock

from tests.base import temp_folder, with_official_prices
from tests.test_central import CLAUDE_LIST, GEMINI_LIST, claude_model, gemini_model
from tests.test_model_list import Home, MD, P, S
from tests.test_server import request_url

from ai import starting_models as SM  # noqa: E402
from data import tables  # noqa: E402

TODAY = datetime(2026, 12, 25, 12, 0).timestamp()
FLASH_4, XENON = gemini_model("gemini-4-flash"), gemini_model("gemini-xenon")
SONNET_57 = claude_model("claude-sonnet-5-7", "sonnet", "2026-12-24")
strip_nbsp = lambda t: t.replace("\u00a0", " ")  # noqa: E731


class TestVersion(unittest.TestCase):
    def test_o_tipo_e_o_numero(self):
        for i, v in {"claude-opus-5-6": ("opus", [5, 6]), "claude-haiku-4-5-20251001": ("haiku", [4, 5]), "claude-3-5-sonnet-20241022": ("sonnet", [3, 5])}.items():
            self.assertEqual(MD.version("claude", i), v)
        for i, v in {"gemini-3.8-flash": ("flash", [3, 8]), "gemini-3.5-flash-lite": ("flash-lite", [3, 5]), "gemini-helium": ("helium", [4]), "gemini-4-helium": ("helium", [4]),
                     "gemini-xenon": ("xenon", []), "gemini-5": ("", [5])}.items():
            self.assertEqual(MD.version("gemini", i), v)

    def test_os_nomes_juntos_e_o_dinheiro(self):
        self.assertEqual([MD.do_merge(x) for x in (["A"], ["A", "B"], ["A", "B", "C"])], ["o A", "o A e o B", "o A, o B e o C"])
        self.assertEqual([strip_nbsp(MD.dollar(v)) for v in (2.0, 0.75, 12.5)], ["US$ 2", "US$ 0,75", "US$ 12,50"])
        self.assertEqual([MD.short(n) for n in ("Claude Opus 5.6", "Gemini 3.8 Flash", "Xenon")], ["Opus 5.6", "3.8 Flash", "Xenon"])


class ItemList(unittest.TestCase):
    """O modelos.json, sem o servidor."""

    def setUp(self):
        self.time, self.logs = TODAY, []
        self.file = os.path.join(temp_folder(self), "modelos.json")
        self.m = self.new_one()

    def new_one(self):
        return MD.Models(self.file, lambda *a: self.logs.append(" ".join(str(x) for x in a)), now=lambda: self.time)

    def le(self, prov, *more, less=(), another=False):
        base = [m for m in (GEMINI_LIST if prov == "gemini" else CLAUDE_LIST) if str(m.get("name") or m.get("id")).removeprefix("models/") not in less]
        self.assertTrue(self.m.stash(prov, list(more) + base, other_key=another))

    def sentences(self, prov="gemini", current="gemini-helium", **k):
        return [strip_nbsp(t) for t in self.m.rows(prov, current, **k)]


class TestNewItems(ItemList):
    def test_a_primeira_leitura_nao_conta(self):
        self.assertEqual(self.sentences(), [])
        self.le("gemini")
        self.le("gemini")
        self.assertEqual(self.sentences(), [])

    def test_um_nome_novo_e_uma_frase_so(self):
        self.le("gemini")
        self.le("gemini", FLASH_4)
        self.assertEqual(self.sentences(), ["Saiu o Gemini 4 Flash."])
        self.le("gemini", FLASH_4, XENON)
        self.assertEqual(self.sentences(), ["Saíram o Gemini 4 Flash e o Gemini Xenon."])
        self.le("gemini", FLASH_4, XENON, gemini_model("gemini-krypton", displayName="Gemini Krypton Max"))
        self.assertEqual(self.sentences(), ["Saíram o Gemini 4 Flash, o Gemini Xenon e o Gemini Krypton Max."])
        self.assertEqual(self.m.rows("claude", "claude-opus-5-6"), [], "o do outro provedor é à parte")

    def test_o_que_a_tela_nao_oferece_nao_conta(self):
        self.le("gemini")
        self.le("gemini", *[gemini_model(i) for i in ("gemini-5-flash-preview", "gemini-5-pro-exp", "gemini-5-flash-image", "gemini-5-flash-tts", "gemini-5-flash-live",
                                                      "gemini-5-flash-001", "gemini-2.9-flash")],
                gemini_model("gemini-embedding-3", supportedGenerationMethods=["embedContent"], thinking=False))
        self.assertEqual(self.sentences(), [])
        self.le("claude")
        self.le("claude", claude_model("claude-haiku-6", "haiku", "2026-12-24", serve=False), claude_model("claude-opus-6", "opus", "2026-12-24", lifecycle="deprecated"))
        self.assertEqual(self.sentences("claude", "claude-opus-5-6"), [])

    def test_o_de_antes_que_volta_nao_e_novo(self):
        self.le("claude")
        self.le("claude", less=("claude-opus-5-6",))
        self.assertEqual([x["id"] for x in self.m.item_list("claude")][1], "claude-opus-5-5", "o 5.6 saiu, e o 5.5 voltou para a lista")
        self.assertEqual(self.sentences("claude", "claude-opus-5-5"), [])
        self.le("claude")
        self.assertEqual(self.sentences("claude", "claude-opus-5-5"), [], "e o 5.6, de volta, já era conhecido")

    def test_o_que_o_provedor_ja_servia_nao_e_novo(self):
        """O Haiku 4.5 já respondia, mas não servia aqui; passou a servir."""
        self.le("claude", less=("claude-haiku-5-5",))
        old = claude_model("claude-haiku-4-5-20251001", "haiku", "2025-10-01")
        self.assertTrue(self.m.stash("claude", [old if m["id"] == old["id"] else m for m in CLAUDE_LIST if m["id"] != "claude-haiku-5-5"]))
        self.assertIn(old["id"], [x["id"] for x in self.m.item_list("claude")])
        self.assertEqual(self.sentences("claude", "claude-opus-5-6"), [])

    def test_outra_chave_nao_conta_nada(self):
        self.le("gemini")
        self.le("gemini", XENON, another=True)
        self.assertEqual(self.sentences(), [])
        self.le("gemini", XENON, FLASH_4)
        self.assertEqual(self.sentences(), ["Saiu o Gemini 4 Flash."], "o seguinte, com a mesma chave, conta")

    def test_a_lista_guardada_por_uma_versao_de_antes(self):
        self.le("gemini")
        with open(self.file, encoding="utf-8") as f:
            d = json.load(f)
        del d["gemini"]["tipos"]
        with open(self.file, "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.le("gemini", FLASH_4)
        self.assertEqual(self.sentences(), ["Saiu o Gemini 4 Flash."])

    def test_some_ao_ver_e_nao_volta(self):
        self.le("gemini")
        self.le("gemini", FLASH_4)
        self.m = self.new_one()  # o app abriu de novo
        self.assertEqual(self.sentences(), ["Saiu o Gemini 4 Flash."])
        self.m.saw("gemini")
        self.assertEqual(self.sentences(), [])
        self.le("gemini", FLASH_4)
        self.m = self.new_one()
        self.assertEqual(self.sentences(), [])
        with mock.patch.object(MD.C, "_write_json") as wrote:
            self.m.saw("gemini")
        wrote.assert_not_called()

    def test_saiu_da_lista_antes_de_alguem_ver(self):
        self.le("gemini")
        self.le("gemini", XENON)
        self.le("gemini")
        self.assertEqual(self.sentences(), [])

    def test_o_celular_conta_uma_vez_e_a_tela_ate_ver(self):
        self.le("gemini")
        self.le("gemini", FLASH_4)
        self.assertEqual(self.sentences(to_be_notified=True), ["Saiu o Gemini 4 Flash."])
        self.m.did_notify("gemini")
        self.assertEqual((self.sentences(to_be_notified=True), self.sentences()), ([], ["Saiu o Gemini 4 Flash."]))
        self.le("gemini", FLASH_4, XENON)
        self.assertEqual((self.sentences(to_be_notified=True), self.sentences()), (["Saiu o Gemini Xenon."], ["Saíram o Gemini 4 Flash e o Gemini Xenon."]))
        self.m = self.new_one()
        self.m.did_notify("gemini")
        self.assertEqual(self.sentences(to_be_notified=True), [])

    def test_o_arquivo_estragado(self):
        for crooked in ({"novos": 3, "troca": [], "tentou": "x", "tipos": 7}, {"novos": [1, {"id": "gpt"}, {"id": "gemini-xenon", "avisado": "sim"}], "troca": {"de": "x", "para": "gemini-xenon"}, "tentou": {"id": 3}, "tipos": {"flash": "3"}}):
            self.le("gemini", XENON)
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            d["gemini"].update(crooked)
            with open(self.file, "w", encoding="utf-8") as f:
                json.dump(d, f)
            self.assertIn(self.sentences(), ([], ["Saiu o Gemini Xenon."]))
            self.assertTrue(self.m.can_try("gemini", "gemini-xenon"))
            self.le("gemini", XENON)
            os.remove(self.file)


class TestTheNewest(ItemList):
    def test_o_do_mesmo_tipo_e_so_ele(self):
        self.assertEqual(self.m.newest("gemini", "gemini-3.8-flash"), "gemini-3.8-flash", "sem lista")
        self.le("gemini", FLASH_4, gemini_model("gemini-5-helium"), gemini_model("gemini-5-pro"))
        for src, to in {"gemini-3.8-flash": "gemini-4-flash", "gemini-3.6-flash": "gemini-4-flash", "gemini-3.5-flash-lite": "gemini-3.5-flash-lite", "gemini-helium": "gemini-5-helium",
                         "gemini-4-carbon": "gemini-4-carbon", "gemini-9-flash": "gemini-9-flash"}.items():
            self.assertEqual(self.m.newest("gemini", src), to, src)
        self.le("claude", SONNET_57)
        for src, to in {"claude-sonnet-5-6": "claude-sonnet-5-7", "claude-opus-5-5": "claude-opus-5-6", "claude-opus-5-6": "claude-opus-5-6", "claude-haiku-4-5-20251001": "claude-haiku-5-5"}.items():
            self.assertEqual(self.m.newest("claude", src), to, src)

    def test_o_que_nao_respondeu_espera_o_dia_seguinte(self):
        self.assertTrue(self.m.can_try("gemini", "gemini-4-flash"))
        self.m.did_not_answer("gemini", "gemini-4-flash")
        self.assertFalse(self.new_one().can_try("gemini", "gemini-4-flash"), "também depois de abrir de novo")
        self.assertTrue(self.m.can_try("gemini", "gemini-4.1-flash"), "outro que saiu não espera")
        self.time += 21 * 3600
        self.assertTrue(self.m.can_try("gemini", "gemini-4-flash"))

    def entered(self, price_values=None, seen=False):
        """O Sonnet 5.7 no lugar do 5.6, com estes preços na tabela do app."""
        with with_official_prices({"claude-sonnet-5-7": price_values} if price_values else {}):
            return self.sentences("claude", "claude-sonnet-5-7", day=date(2026, 12, 25))

    def test_a_frase_diz_o_preco_de_antes_e_o_de_depois(self):
        self.le("claude")
        self.le("claude", SONNET_57)
        self.m.rose("claude", "claude-sonnet-5-6", "claude-sonnet-5-7")
        self.assertEqual(self.entered((3.0, 15.0)), ["O Claude Sonnet 5.7 entrou no lugar do Sonnet 5.6. O preço por milhão de tokens mudou: para ler, de US$ 2 para US$ 3 e para responder, de US$ 10 para US$ 15."])
        self.assertEqual(self.entered((2.0, 12.5)), ["O Claude Sonnet 5.7 entrou no lugar do Sonnet 5.6. O preço por milhão de tokens mudou: para responder, de US$ 10 para US$ 12,50."])
        self.assertEqual(self.entered((2.0, 10.0)), ["Saiu o Claude Sonnet 5.7, que já entrou no lugar do Sonnet 5.6."], "uma linha só com o que saiu")
        self.assertEqual(self.entered(), ["O Claude Sonnet 5.7 entrou no lugar do Sonnet 5.6. Confira o preço no site da Anthropic."])
        self.m.did_notify("claude")
        self.assertEqual(self.sentences("claude", "claude-sonnet-5-7", to_be_notified=True), [], "o celular já contou")
        self.assertEqual(self.sentences("claude", "claude-opus-5-6"), ["Saiu o Claude Sonnet 5.7."], "a pessoa já escolheu outro: só o que saiu")

    def test_o_preco_que_chega_com_uma_versao_do_app(self):
        self.le("gemini")
        self.le("gemini", FLASH_4)
        self.m.rose("gemini", "gemini-3.8-flash", "gemini-4-flash")
        day = {"day": date(2026, 12, 25)}
        self.assertEqual(self.sentences(current="gemini-4-flash", **day), ["O Gemini 4 Flash entrou no lugar do 3.8 Flash. Confira o preço no site do Google."])
        self.m.saw("gemini")
        self.assertEqual(self.sentences(current="gemini-4-flash", **day), [])
        with with_official_prices({"gemini-4-flash": (0.75, 3.75)}):
            self.assertEqual(self.sentences(current="gemini-4-flash", **day), [], "o mesmo preço: nada a dizer")
        with with_official_prices({"gemini-4-flash": (1.0, 5.0)}):
            self.assertEqual(self.sentences(current="gemini-4-flash", **day), ["O Gemini 4 Flash entrou no lugar do 3.8 Flash. O preço por milhão de tokens mudou: para ler, de US$ 0,75 para US$ 1 e para responder, de US$ 3,75 para US$ 5."])
            self.assertEqual(self.sentences(current="gemini-helium", **day), [])
            self.m.saw("gemini")
            self.assertEqual(self.sentences(current="gemini-4-flash", **day), [], "visto de vez")

    def test_escolher_outro_tira_a_troca(self):
        self.le("claude")
        self.m.rose("claude", "claude-sonnet-5-5", "claude-sonnet-5-6")
        self.m.chose("claude")
        self.assertNotIn("troca", self.m._part("claude"))


class TestRecommended(unittest.TestCase):
    """A regra está na tabela starting-models e no docs/rules/central.md."""

    def test_um_por_provedor_e_o_do_gemini_muda_em_2027(self):
        self.assertEqual([SM.recommended("claude", d) for d in (date(2026, 12, 25), date(2027, 6, 1))], ["claude-sonnet-5-6"] * 2)
        self.assertEqual([SM.recommended("gemini", d) for d in (date(2026, 12, 31), date(2027, 1, 1), date(2028, 1, 1))], ["gemini-3.8-flash", "gemini-helium", "gemini-helium"])
        self.assertEqual(SM.recommended("gemini", date(1970, 1, 1)), "gemini-3.8-flash", "o relógio do aparelho atrasado")
        self.assertIn(SM.recommended("gemini"), ("gemini-3.8-flash", "gemini-helium"))

    def test_o_indicado_esta_na_tabela_de_precos_e_nas_opcoes(self):
        for prov, queue in SM.RECOMMENDED.items():
            self.assertEqual([d for d, _ in queue], sorted(d for d, _ in queue))
            for _, m in queue:
                self.assertIsNotNone(P.price(m), m)
                self.assertIn(m, dict(MD.RECURRINGS[prov]))

    def test_no_gemini_a_virada_e_o_dia_em_que_os_dois_custam_o_mesmo(self):
        day = SM.RECOMMENDED["gemini"][1][0]
        self.assertEqual(P.price("gemini-3.8-flash", day), P.price("gemini-helium", day))
        self.assertLess(P.price("gemini-3.8-flash", date(2026, 12, 31)), P.price("gemini-helium", date(2026, 12, 31)))

    def test_a_new_table_is_used_at_once_and_a_bad_one_never(self):
        table = tables.OTHERS.data(SM.TABLE)
        self.addCleanup(SM.use_table, table)
        new = {**table, "padrao": {**table["padrao"], "claude": "claude-sonnet-9"}, "indicados": {**table["indicados"], "claude": [{"desde": "2027-05-01", "modelo": "claude-haiku-9"}]}}
        with mock.patch.object(tables.OTHERS, "data", lambda name: new):
            tables.OTHERS.changed(SM.TABLE)
        self.assertEqual((MD.default_model("claude"), SM.recommended("claude", date(2027, 6, 1)), SM.recommended("openrouter")), ("claude-sonnet-9", "claude-haiku-9", ""))
        for bad in ([], {}, {**table, "padrao": {}}, {**table, "padrao": {**table["padrao"], "gemini": "claude-opus-5-6"}}, {**table, "indicados": {**table["indicados"], "chatgpt": []}},
                    {**table, "indicados": {**table["indicados"], "claude": [{"desde": "ontem", "modelo": "claude-opus-5-6"}]}}, {**table, "indicados": {**table["indicados"], "claude": [{"desde": "2027-01-01", "modelo": "claude-opus/../x"}]}},
                    {**table, "indicados": {**table["indicados"], "claude": table["indicados"]["claude"] * 2}}):
            with self.assertRaises(ValueError):
                SM.check_table(bad)

    def test_o_padrao_de_uma_chave_nova_nao_muda(self):
        self.assertEqual((SM.DEFAULT["claude"], SM.DEFAULT["gemini"]), ("claude-opus-5-6", "gemini-helium"))


@contextlib.contextmanager
def on_the_day(year, month, d):
    """O provider_apis.py e o starting_models.py neste dia."""
    class Day(date):
        @classmethod
        def today(cls):
            return cls(year, month, d)
    with mock.patch.object(P, "date", Day), mock.patch.object(SM, "date", Day):
        yield


class TestAtHome(Home):
    """O servidor: a etiqueta, a linha, O mais novo e o aviso no celular."""
    FOLKS = [{"id": "person.ana", "nome": "Ana", "usuario": "u-ana", "celulares": ["mobile_app_aparelho_exemplo"]}, {"id": "person.beto", "nome": "Beto", "usuario": "u-beto", "celulares": ["mobile_app_celular_do_beto"]},
             {"id": "person.caio", "nome": "Caio", "usuario": "u-caio", "celulares": []}]

    def home(self, gemini="gemini-3.8-flash", claude="claude-sonnet-5-6", **more):
        self.from_1_158(gemini, claude)
        S.write_config(dict(S.load_config(), **more))
        S.check_models(on_enable=True)

    def ha(self):
        """O Home Assistant de mentira, com os três da casa; self.idos: os avisos que foram ao celular."""
        self.sent_posts, self.refusal = [], False

        def post(route, body):
            if self.refusal:
                raise OSError("502")
            self.sent_posts.append((route.rsplit("/", 1)[-1], body["title"], strip_nbsp(body["message"]), body["data"]["tag"], body["data"].get("clickAction")))
        for k, v in (("TOKEN", "t"), ("ha_post", post), ("people_with_phone", lambda force=False: self.FOLKS), ("ha_people", lambda: self.FOLKS), ("shortcut", lambda host=None: "/app/abc_correria")):
            p = mock.patch.object(S, k, v)
            p.start()
            self.addCleanup(p.stop)

    def leaves(self, *more):
        """O provedor passou a servir mais estes, e o app leu a lista de novo."""
        for m in more:
            (self.f.claude_models if m.get("type") == "model" else self.f.google_models).insert(0, m)
            if "name" in m:  # o Google responde a um pedido em cada modelo
                self.answers(m)
        S.check_models(on_enable=True)

    def answers(self, m):
        self.f.google.route_list.setdefault(f"/{m['name']}:generateContent", self.f.google.route_list["/models/gemini-helium:generateContent"])

    def card(self, prov):
        return S.app_state()["central"][prov]

    def rows(self, prov):
        return [strip_nbsp(t) for t in self.card(prov).get("linhas", [])]

    # ----------
    def test_a_etiqueta_de_cada_provedor_no_dia(self):
        self.home()
        owner = lambda prov: [m["id"] for m in self.card(prov)["modelos"] if m.get("indicado")]  # noqa: E731
        with on_the_day(2026, 12, 31):
            self.assertEqual((owner("claude"), owner("gemini")), (["claude-sonnet-5-6"], ["gemini-3.8-flash"]))
        with on_the_day(2027, 1, 1):
            self.assertEqual((owner("claude"), owner("gemini")), (["claude-sonnet-5-6"], ["gemini-helium"]))
        self.f.claude_models[0] = claude_model("claude-sonnet-5-6-20261215", "sonnet", "2026-12-15")
        S.write_config(dict(S.load_config(), claude_modelo="claude-opus-5-6"))
        S.check_models(on_enable=True)
        self.assertEqual(owner("claude"), ["claude-sonnet-5-6-20261215"], "o mesmo modelo com a data no id")
        self.f.google_models[:] = [m for m in GEMINI_LIST if m["name"] != "models/gemini-3.8-flash"]
        S.write_config(dict(S.load_config(), gemini_modelo="gemini-4-neon"))
        S.check_models(on_enable=True)
        with on_the_day(2026, 12, 31):
            self.assertEqual(owner("gemini"), [], "o indicado saiu do ar: ninguém leva a etiqueta")

    # ----------
    def test_a_linha_na_tela_ate_abrir_a_lista(self):
        self.home()
        self.assertEqual(self.rows("gemini"), [])
        self.leaves(FLASH_4, SONNET_57)
        self.assertEqual((self.rows("gemini"), self.rows("claude")), (["Saiu o Gemini 4 Flash."], ["Saiu o Claude Sonnet 5.7."]))
        self.assertEqual(S.load_config()["gemini_modelo"], "gemini-3.8-flash", "com O mais novo desligado, nada troca")
        st, e = self.post("central/vistos", {"provedor": "gemini"})
        self.assertEqual((st, "linhas" in e["central"]["gemini"], "linhas" in e["central"]["claude"]), (200, False, True))
        self.assertEqual(self.post("central/vistos", {"provedor": "gpt"})[0], 400)

    def test_outra_chave_no_salvar_e_testar(self):
        self.home()
        self.f.google_models.insert(0, XENON)
        S.write_config(dict(S.load_config(), gemini_chave="AIza" + "z" * 35))  # a chave de antes era outra
        self.save("gemini")
        self.assertEqual(self.rows("gemini"), [])
        self.f.google_models.insert(0, FLASH_4)
        self.save("gemini")
        self.assertEqual(self.rows("gemini"), ["Saiu o Gemini 4 Flash."], "a mesma chave, testada de novo")

    # ---------- O mais novo
    def test_ligar_desligar_e_apagar_a_chave(self):
        self.home(claude="claude-opus-5-5")
        self.assertEqual((self.card("claude")["novo"], self.card("claude")["mais_novo"]), (False, "claude-opus-5-6"))
        st, e = self.post("central/modelo", {"provedor": "claude", "modelo": "novo"})
        c = e["central"]["claude"]
        self.assertEqual((st, c["modelo"], c["novo"], c["mais_novo"]), (200, "claude-opus-5-6", True, "claude-opus-5-6"), "já entra no mais novo")
        self.assertEqual(len(self.f.requests("claude", "/v1/messages")), 1, "com o teste, como na troca à mão")
        self.assertEqual(self.post("central/modelo", {"provedor": "gemini", "modelo": "novo"})[1]["central"]["gemini"]["modelo"], "gemini-3.8-flash")
        self.assertEqual(self.f.requests("google", "/models/gemini-3.8-flash:generateContent"), [], "o mesmo modelo não gasta")
        e = self.post("central/modelo", {"provedor": "claude", "modelo": "claude-opus-5-6"})[1]
        self.assertEqual((e["central"]["claude"]["novo"], e["central"]["gemini"]["novo"]), (False, True), "escolher um modelo desliga")
        self.assertEqual(self.post("central/chave", {"provedor": "gemini", "chave": ""})[0], 200)
        self.assertFalse(S.load_config()["gemini_novo"])
        self.assertEqual(self.post("central/modelo", {"provedor": "gemini", "modelo": "novo"}), (400, {"erro": S.missing_key("gemini")}))

    def test_so_com_a_chave(self):
        self.from_1_158()
        S.write_config(dict(S.load_config(), gemini_chave="", gemini_novo=True, claude_novo=True))
        self.assertEqual((S.load_config()["gemini_novo"], S.load_config()["claude_novo"]), (False, True))

    def test_ligar_com_o_mais_novo_que_nao_responde(self):
        self.home(claude="claude-opus-5-5")
        self.f.claude.route_list["/v1/messages"] = (404, {"error": {"type": "not_found_error"}})
        st, r = self.post("central/modelo", {"provedor": "claude", "modelo": "novo"})
        self.assertEqual((st, r["erro"]), (400, "O Claude Opus 5.6 não funcionou com esta chave. Continua o Claude Opus 5.5."))
        self.assertEqual((S.load_config()["claude_modelo"], S.load_config()["claude_novo"]), ("claude-opus-5-5", False))

    def test_saiu_um_do_mesmo_tipo_e_entra_sozinho(self):
        self.home(gemini_novo=True, claude_novo=True)
        self.leaves(FLASH_4, XENON, claude_model("claude-opus-5-7", "opus", "2026-12-24"))
        self.assertEqual((S.load_config()["gemini_modelo"], S.load_config()["claude_modelo"]), ("gemini-4-flash", "claude-sonnet-5-6"), "Flash com Flash; o Opus novo não mexe em quem usa o Sonnet")
        self.assertTrue(S.load_config()["gemini_novo"], "e continua ligado")
        self.assertEqual(self.rows("gemini"), ["O Gemini 4 Flash entrou no lugar do 3.8 Flash. Confira o preço no site do Google.", "Saiu o Gemini Xenon."])
        self.assertEqual(self.rows("claude"), ["Saiu o Claude Opus 5.7."])
        self.assertIn("Modelos: o Gemini 4 Flash entrou no lugar do Gemini 3.8 Flash (O mais novo).", self.logs)
        self.assertEqual({i["modelo"] for i in self.public_item["ia"]}, {"gemini-4-flash", "claude-sonnet-5-6"}, "os outros apps já sabem")
        S.check_models(on_enable=True)
        self.assertEqual(len(self.f.requests("google", "/models/gemini-4-flash:generateContent")), 1, "um teste só")

    def test_nao_respondeu_fica_o_de_antes_e_tenta_noutro_dia(self):
        self.home(gemini_novo=True)
        route = "/models/gemini-4-flash:generateContent"
        self.f.google.route_list[route] = (404, {"error": {"status": "NOT_FOUND"}})
        hour = [time.time()]
        with mock.patch.object(S.MODELS, "now", lambda: hour[0]):
            self.leaves(FLASH_4)
            self.assertEqual((S.load_config()["gemini_modelo"], len(self.f.requests("google", route))), ("gemini-3.8-flash", 1))
            self.assertEqual(self.rows("gemini"), ["Saiu o Gemini 4 Flash."])
            self.assertTrue(any("o Gemini 4 Flash não respondeu ao teste, e fica o Gemini 3.8 Flash" in x for x in self.logs))
            hour[0] += 13 * 3600
            S.check_models()
            self.assertEqual(len(self.f.requests("google", route)), 1, "no mesmo dia, não insiste")
            hour[0] += 13 * 3600
            self.f.google.route_list[route] = self.f.google.route_list["/models/gemini-helium:generateContent"]
            S.check_models()
        self.assertEqual((S.load_config()["gemini_modelo"], len(self.f.requests("google", route))), ("gemini-4-flash", 2))
        self.assertNotIn("tentou", S.MODELS._part("gemini"))

    def test_a_pessoa_muda_enquanto_o_app_testa(self):
        for swap in ({"gemini_modelo": "gemini-4-neon"}, {"gemini_novo": False}, {"gemini_chave": ""}):
            self.home(gemini_novo=True)
            testar = S.testar_modelo

            def slowly(*a):
                r = testar(*a)
                S.save_config(swap)
                return r
            with mock.patch.object(S, "testar_modelo", slowly):
                self.leaves(FLASH_4)
            self.assertNotEqual(S.load_config()["gemini_modelo"], "gemini-4-flash", swap)
            self.assertNotIn("troca", S.MODELS._part("gemini"))
            self.f.google_models.remove(FLASH_4)
            os.path.exists(S.MODELS.file) and os.remove(S.MODELS.file)

    def test_o_escolhido_saiu_do_ar_e_o_do_mesmo_tipo_entra(self):
        """Sem O mais novo, quem entra no lugar de um Gemini é o padrão (o Helium), como na 1.159.0."""
        for new_item, enters in ((True, "gemini-4-flash"), (False, "gemini-helium")):
            self.home(gemini_novo=new_item)
            self.f.google_models[:] = [FLASH_4] + [m for m in GEMINI_LIST if m["name"] != "models/gemini-3.8-flash"]
            self.answers(FLASH_4)
            self.f.google.route_list["/models/gemini-3.8-flash"] = (404, {})
            S.check_models(on_enable=True)
            self.assertEqual(S.load_config()["gemini_modelo"], enters)
            self.f.google_models[:] = GEMINI_LIST
            os.remove(S.MODELS.file)

    # ----------
    def test_o_aviso_vai_uma_vez_numa_mensagem_so(self):
        self.ha()
        self.home(modelo_aviso=True, modelo_para=["person.ana", "person.beto", "person.caio"])
        self.assertEqual(self.sent_posts, [], "a primeira leitura da lista não avisa")
        self.leaves(FLASH_4, SONNET_57)
        text = "Saiu o Gemini 4 Flash. Saiu o Claude Sonnet 5.7."
        self.assertEqual(self.sent_posts, [(cel, "CorrerIA · ✨ Modelo novo de IA", text, "correria-modelo", "/app/abc_correria/modelos/gemini") for cel in ("mobile_app_aparelho_exemplo", "mobile_app_celular_do_beto")])
        S.MODELS = MD.Models(S.MODELS.file, S.log)  # o app abriu de novo
        S.check_models(on_enable=True)
        self.assertEqual(len(self.sent_posts), 2, "a mesma coisa não avisa duas vezes")
        self.assertEqual(self.rows("gemini"), ["Saiu o Gemini 4 Flash."], "e a linha fica na tela até alguém ver")

    def test_o_que_entrou_sozinho_vai_no_aviso_com_o_preco(self):
        self.ha()
        self.home(modelo_aviso=True, modelo_para=["person.ana"], claude_novo=True)
        with with_official_prices({"claude-sonnet-5-7": (3.0, 15.0)}):
            self.leaves(SONNET_57)
        self.assertEqual([x[2] for x in self.sent_posts], ["O Claude Sonnet 5.7 entrou no lugar do Sonnet 5.6. O preço por milhão de tokens mudou: para ler, de US$ 2 para US$ 3 e para responder, de US$ 10 para US$ 15."])
        self.assertEqual(self.sent_posts[0][4], "/app/abc_correria/modelos/claude")

    def test_desligado_ou_sem_quem_recebe_conta_como_avisado(self):
        self.ha()
        for who, new_item in (({"modelo_aviso": False, "modelo_para": ["person.ana"]}, FLASH_4), ({"modelo_aviso": True, "modelo_para": []}, XENON), ({"modelo_aviso": True, "modelo_para": ["person.caio"]}, SONNET_57)):
            self.home(**who) if new_item is FLASH_4 else S.save_config(who)
            self.leaves(new_item)
        self.assertEqual(self.sent_posts, [])
        S.save_config({"modelo_aviso": True, "modelo_para": ["person.ana"]})
        S.check_models(on_enable=True)
        self.assertEqual(self.sent_posts, [], "ligar depois não conta o que passou")

    def test_o_home_assistant_fora_do_ar_fica_para_a_hora_seguinte(self):
        self.ha()
        self.home(modelo_aviso=True, modelo_para=["person.ana"])
        self.refusal = True
        self.leaves(FLASH_4)
        with mock.patch.object(S, "people_with_phone", side_effect=OSError("502")):
            S.check_models()
        self.assertEqual(self.sent_posts, [])
        self.refusal = False
        S.check_models()
        self.assertEqual([x[2] for x in self.sent_posts], ["Saiu o Gemini 4 Flash."], "sem ler a lista de novo")

    def test_testar_no_meu_celular(self):
        self.ha()
        self.assertEqual(self.on_phone("u-ana"), (200, {"ok": True, "celulares": 1}))
        self.assertEqual(self.sent_posts, [("mobile_app_aparelho_exemplo", "CorrerIA · ✨ Modelo novo de IA", "Teste: é assim que chega o aviso de modelo novo.", "correria-modelo-teste", "/app/abc_correria/modelos")])
        self.assertEqual(self.on_phone("u-caio"), (400, {"erro": "Nenhum celular seu recebe os avisos."}))
        self.assertEqual(self.on_phone("u-ninguem"), (400, {"erro": "Você não é uma pessoa da casa no Home Assistant."}))
        self.refusal = True
        self.assertEqual(self.on_phone("u-ana"), (400, {"erro": "O Home Assistant não aceitou o aviso."}))

    def on_phone(self, user_id):
        st, r = request_url(self.url + "/api/modelo/testar", "POST", {}, {"X-Remote-User-Id": user_id, "X-Remote-User-Display-Name": "Ana Exemplo"})
        return st, json.loads(r)

    # ---------- as opções: a tela, o CorrerIA e o backup
    LEFT = {"on": False, "conta": ["luzes", "ar", "aberturas", "tv", "chuva"], "para": [], "fora": []}
    WAKE = {"on": False, "hora": "21:00", "folga": 30, "para": []}

    def test_as_chaves_e_quem_recebe(self):
        self.assertEqual(S.app_state()["avisos"], {"parado": True, "modelo": False, "para": [], "urgente": False, "saiu": self.LEFT, "chegada": {"on": False}, "desp": self.WAKE}, "os do celular começam desligados")
        st, e = self.post("config", {"modelo_aviso": True, "modelo_para": ["person.ana", "person.ana"]})
        self.assertEqual((st, e["avisos"]), (200, {"parado": True, "modelo": True, "para": ["person.ana"], "urgente": False, "saiu": self.LEFT, "chegada": {"on": False}, "desp": self.WAKE}))
        self.assertEqual(self.post("config", {"modelo_aviso": 1}), (400, {"erro": "Ligado ou desligado."}))
        for bad in ("person.ana", ["ana"], [3], ["person.ana"] * 31):
            self.assertEqual(self.post("config", {"modelo_para": bad}), (400, {"erro": "Quem recebe: escolha pessoas da casa."}))

    def test_o_correria_mostra_e_muda(self):
        self.ha()
        self.assertFalse([k for k in json.loads(S.options_text()) if ("claude" in k or "gemini" in k) and k != "telas_dentro_do_claude"], "sem as chaves, nada dos modelos")
        self.home(claude="claude-opus-5-5")
        o = json.loads(S.options_text())
        self.assertEqual({k: o[k] for k in ("aviso_modelo_novo", "modelo_novo_para", "claude_modelo", "claude_mais_novo", "gemini_modelo", "gemini_mais_novo")},
                         {"aviso_modelo_novo": False, "modelo_novo_para": [], "claude_modelo": "Claude Opus 5.5", "claude_mais_novo": False, "gemini_modelo": "Gemini 3.8 Flash", "gemini_mais_novo": False})
        t = S.change_options({"aviso_modelo_novo": True, "modelo_novo_para": ["Ana"], "claude_mais_novo": True})
        c = S.load_config()
        self.assertEqual((c["modelo_aviso"], c["modelo_para"], c["claude_novo"], c["claude_modelo"]), (True, ["person.ana"], True, "claude-opus-5-6"), t)
        self.assertEqual(json.loads(S.options_text())["modelo_novo_para"], ["Ana"])
        S.change_options({"claude_mais_novo": False})
        self.assertEqual((S.load_config()["claude_novo"], S.load_config()["claude_modelo"]), (False, "claude-opus-5-6"), "desligar deixa o modelo que está")

    def test_o_correria_nao_liga_o_que_nao_responde(self):
        self.home(claude="claude-opus-5-5")
        self.f.claude.route_list["/v1/messages"] = (404, {"error": {"type": "not_found_error"}})
        with self.assertRaisesRegex(Exception, "Continua o Claude Opus 5.5"):
            S.change_options({"claude_mais_novo": True, "aviso_app_parado": False})
        self.assertTrue(S.load_config()["avisa_parado"], "nada muda pela metade")
        with self.assertRaisesRegex(Exception, "claude_mais_novo: true ou false"):
            S.change_options({"claude_mais_novo": "sim"})
        S.save_config({"gemini_chave": ""})
        with self.assertRaises(Exception) as e:
            S.change_options({"gemini_mais_novo": True})
        self.assertEqual(str(e.exception), S.missing_key("gemini"))

    def test_o_backup_leva_e_o_restaurar_traz(self):
        self.home(modelo_aviso=True, modelo_para=["person.beto"], claude_novo=True, avisa_parado=False)
        S.make_backup()
        name = S.backups.list_items(S.BACKUPS_DIR)[0]["nome"]
        S.save_config({"modelo_aviso": False, "modelo_para": [], "claude_novo": False, "avisa_parado": True})
        S.restore_data("backup", name)
        c = S.load_config()
        self.assertEqual((c["modelo_aviso"], c["modelo_para"], c["claude_novo"], c["avisa_parado"]), (True, ["person.beto"], True, False))


if __name__ == "__main__":
    unittest.main()
