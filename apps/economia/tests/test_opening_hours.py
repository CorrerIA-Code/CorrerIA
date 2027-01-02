"""O horário das lojas: o que se lê do mapa, do Google e do que a pessoa escreve, e a mesma resposta no servidor e na tela para «está aberta agora?»."""
import json
import unittest
from datetime import datetime

from page_functions import on_screen
from support import Scenario, category

WEEK = dict.fromkeys(("seg", "ter", "qua", "qui", "sex"), "08:00-20:00")
SHOP = {**WEEK, "sab": "08:00-12:00,13:30-18:00", "dom": ""}
HOLIDAY = {"2026-11-02": "Finados"}  # uma segunda
LUNCH = {"2026-10-31 12:30": "Fechada, abre às 13h30", "2026-10-31 11:59": "Aberta, fecha às 12h", "2026-10-31 18:00": "Fechada"}  # o domingo fechado, e a segunda é feriado sem horário
TIMES = {"2026-10-28 08:00": "Aberta, fecha às 20h", "2026-10-28 07:59": "Fechada, abre às 8h", "2026-10-28 20:00": "Fechada, abre amanhã às 8h", "2026-11-07 19:00": "Fechada, abre segunda às 8h", **LUNCH,
         "2026-11-02 10:00": "Hoje é feriado: confira o horário"}
BAR, ALWAYS = {d: "18:00-02:00" for d in ("dom", "seg", "ter", "qua", "qui", "sex", "sab")}, {d: "00:00-24:00" for d in ("dom", "seg", "ter", "qua", "qui", "sex", "sab", "fer")}
# o texto de um pedaço de tela que ainda não foi desenhado
WRITTEN = "function said(t){ return t && t.strings ? t.strings.map((s, i) => s + said(t.values[i])).join('') : Array.isArray(t) ? t.map(said).join('') : t == null ? '' : String(t); }"
SAID = {"8h às 20h": "08:00-20:00", "das 8h às 20h": "08:00-20:00", "8 a 20": "08:00-20:00", "8:30-12h e 13h30-18h": "08:30-12:00,13:30-18:00", "08:00 - 22:00": "08:00-22:00", "Fechada": "", "não abre": "", "24 horas": "00:00-24:00",
        "18h às 2h": "18:00-02:00", "até 22h": None, "8h às 30h": None, "8h75 às 20h": None, "8h às 20h menos hoje": None, "": None}


class OpeningHours(Scenario):
    def test_o_horario_do_mapa(self):
        read = self.S.opening_hours.from_map
        self.assertEqual(read("Mo-Fr 08:00-20:00; Sa 08:00-12:00,13:30-18:00; Su off"), SHOP)
        self.assertEqual(read("Mo-Fr 08:00-20:00, Sa 08:00-12:00, Sa 13:30-18:00"), SHOP, "o dia que o mapa não diz é fechado")
        self.assertEqual(read("24/7"), ALWAYS)
        self.assertEqual(read("Mo-Sa 08:00-20:00; PH off")["fer"], "")
        self.assertEqual(read("08:00-20:00").get("fer"), None, "o feriado só quando está escrito")
        self.assertEqual(read("Mo-Su 18:00-26:00"), BAR)
        for doubt in ("Jan-Mar 08:00-20:00", "sunrise-sunset", "Mo-Fr 08:00-20:00+", 'Mo-Fr 08:00-20:00 "com hora marcada"', "Mo-Fr 08:75-20:00", "", None, "aberta"):
            self.assertEqual(read(doubt), {}, doubt)

    def test_o_horario_do_google(self):
        read = self.S.opening_hours.from_google
        self.assertEqual(read([{"open": {"day": 0, "hour": 0, "minute": 0}}]), ALWAYS)
        rows = [{"open": {"day": d, "hour": 8, "minute": 0}, "close": {"day": d, "hour": 20, "minute": 0}} for d in range(1, 6)]
        rows += [{"open": {"day": 6, "hour": 8}, "close": {"day": 6, "hour": 12}}, {"open": {"day": 6, "hour": 13, "minute": 30}, "close": {"day": 6, "hour": 18}}]
        self.assertEqual(read(rows), SHOP)
        self.assertEqual(read([{"open": {"day": d, "hour": 18}, "close": {"day": (d + 1) % 7, "hour": 2}} for d in range(7)]), BAR)
        for bad in (None, [], "x", [{"open": {"day": 9, "hour": 8}, "close": {"hour": 9}}], [{"open": {"day": 1, "hour": 99}, "close": {"hour": 9}}]):
            self.assertEqual(read(bad), {})

    def test_o_que_a_pessoa_escreve(self):
        self.assertEqual({t: self.S.opening_hours.read_said(t) for t in SAID}, SAID)
        self.assertEqual(on_screen({"cfg": {}, "run": f"{json.dumps(list(SAID))}.map(readHours)"})[0], list(SAID.values()), "a tela lê igual")
        self.assertEqual(on_screen({"cfg": {}, "run": "['8h às 12h e 13h30 às 18h', '24 horas', 'Fechada'].map(t => hoursTxt(readHours(t)))"})[0], ["8h às 12h e 13h30 às 18h", "24 horas", "Fechada"])

    def test_aberta_agora_igual_no_servidor_e_na_tela(self):
        cases = [(SHOP, t, said) for t, said in TIMES.items()] + [(BAR, "2026-10-28 01:30", "Aberta, fecha às 2h"), (BAR, "2026-10-28 23:00", "Aberta, fecha às 2h"), (BAR, "2026-10-28 03:00", "Fechada, abre às 18h"),
                 (ALWAYS, "2026-10-28 03:00", "Aberta 24 horas"), ({}, "2026-10-28 10:00", ""), ({"seg": "08:00-20:00"}, "2026-10-28 10:00", ""), ({**SHOP, "fer": "09:00-13:00"}, "2026-11-02 12:15", "Aberta, fecha às 13h"),
                 ({**WEEK, "sex": "08:00-01:00"}, "2026-10-30 23:00", "Aberta, fecha à 1h")]
        here = []
        for hours, at, said in cases:
            moment = datetime.fromisoformat(at)
            state = self.S.opening_hours.state_at(hours, moment, lambda day: HOLIDAY.get(day, ""))
            self.assertEqual(self.S.opening_hours.state_txt(state, moment), said, (at, hours))
            here.append([state, said])
        run = "%s.map(([h, t]) => { var now = new Date(t.replace(' ', 'T')), st = stateAt(h, now); return [st, stateTxt(st, now)]; })" % json.dumps([[h, t] for h, t, _ in cases])
        self.assertEqual(on_screen({"cfg": {}, "api": {"feriados": HOLIDAY}, "run": run})[0], here)

    def test_quantos_minutos_faltam(self):
        state = self.S.opening_hours.state_at(SHOP, datetime(2026, 10, 28, 19, 20))
        self.assertEqual((state["aberta"], state["faltam"], state["dias"]), (True, 40, 0))

    def test_so_entra_o_que_e_horario(self):
        bad = {"seg": "08:00-20:00", "ter": "25:00-26:00", "qua": 5, "xyz": "", "qui": "<b>"}
        self.assertEqual(self.S.opening_hours.checked(bad), {"seg": "08:00-20:00"})
        kept = on_screen({"cfg": {"lojas": {"contato": {"merc-sol": {"fone": " 11 5555-0101 ", "horas": bad}, "merc-lua": {"fone": ""}, "x": None}}}, "run": "state.lojas.contato"})[0]
        self.assertEqual(kept, {"merc-sol": {"fone": "11 5555-0101", "horas": {"seg": "08:00-20:00"}}})


class StoreContact(Scenario):
    def setUp(self):
        super().setUp()
        self.config(lista=[], categorias=["mercados"], correria=True)
        self.offers({"versao": 2, "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8, {"fone": "(11) 5555-0101", "horas": dict.fromkeys(("dom", *WEEK, "sab"), "00:00-24:00")}), ("merc-lua", "Mercado Lua", 1)])], "lista": []})

    def use(self, **a):
        return self.S.use_tool("mudar_loja", a, "Claude")

    def test_o_telefone_do_mapa(self):
        said = self.S.store_contact.phone_txt
        self.assertEqual([said(t) for t in ("+55 11 5555-0101", "+55 (11) 95555-0101; +55 11 5555-0102", "11 5555 0101", "5555-0101", "0800 555 0101", "+351 912 345 678", "ver no site", "", None)],
                         ["(11) 5555-0101", "(11) 95555-0101", "(11) 5555-0101", "5555-0101", "08005550101", "+351912345678", None, None, None])
        self.assertEqual(self.S.store_contact.from_map({"phone": "+55 11 5555-0101", "contact:whatsapp": "+55 11 5555-0101", "opening_hours": "24/7"}), {"fone": "(11) 5555-0101", "horas": ALWAYS})
        self.assertEqual(self.S.store_contact.from_google({"internationalPhoneNumber": "+55 11 5555-0101"}), {"fone": "(11) 5555-0101"})

    def test_o_link_do_whatsapp(self):
        run = "['(11) 5555-0101', '5511955550101', '5555-0101', '0800 555 0101', '+351 912345678'].map(f => [callLink(f), chatLink({fone: f}, 'Olá!')])"
        self.assertEqual(on_screen({"cfg": {}, "run": run})[0], [["tel:+551155550101", "https://wa.me/551155550101?text=Ol%C3%A1!"], ["tel:+5511955550101", "https://wa.me/5511955550101?text=Ol%C3%A1!"],
                                                                 ["tel:55550101", ""], ["tel:08005550101", ""], ["tel:+351912345678", "https://wa.me/351912345678?text=Ol%C3%A1!"]])
        self.assertEqual(on_screen({"cfg": {}, "api": {"ddi": "351"}, "run": "wholePhone('912345678')"})[0], "351912345678", "no país da casa")

    def test_o_que_a_casa_escreve_vale_mais(self):
        self.assertIn("Mercado Sol (Mercado, 0,8 km): Aberta 24 horas (confira), telefone (11) 5555-0101", self.S.use_tool("lojas", {}, "Claude"))
        said = self.use(loja="Mercado Sol", telefone="11 95555-0199", horario_semana="8h às 20h", horario_domingo="fechada")
        self.assertIn("telefone (11) 95555-0199", said)
        self.assertNotIn("confira", said)
        kept = self.S.load_config()["lojas"]["contato"]
        self.assertEqual(kept, {"merc-sol": {"fone": "(11) 95555-0199", "horas": {**WEEK, "dom": ""}}})
        cfg, of = self.S.load_config(), self.S.read_json(self.S.OFFERS)
        row = of["categorias"][0]["lojas"][0]
        here = self.S.store_contact.of_store(cfg, "merc-sol", row)
        self.assertEqual(here["horas"]["sab"], "00:00-24:00", "o dia em que a casa não mexeu continua o do mapa")
        self.assertEqual(on_screen({"cfg": cfg, "of": of, "run": "contactOf('merc-sol')"})[0], here)
        self.use(loja="Mercado Sol", telefone="", horario_semana="", horario_domingo="")
        self.assertEqual(self.S.load_config()["lojas"]["contato"], {}, "vazio, volta o do mapa")

    def test_recusa_o_que_nao_entende(self):
        for a in ({"telefone": "liga lá"}, {"horario_sabado": "de tarde"}):
            with self.assertRaises(self.S.ToolError):
                self.use(loja="Mercado Lua", **a)

    def test_a_loja_posta_a_mao_guarda_pelo_nome(self):
        cfg = {"lojas": {"contato": {"nome:mercado lua": {"fone": "(11) 5555-0102"}}}}
        self.assertEqual(self.S.store_contact.of_store(cfg, "merc-lua", {}, "Mercado Lua")["fone"], "(11) 5555-0102")
        of = self.S.read_json(self.S.OFFERS)
        self.assertEqual(on_screen({"cfg": cfg, "of": of, "run": "contactOf('merc-lua').fone"})[0], "(11) 5555-0102")

    def test_no_roteiro_diz_quem_fecha_logo_e_escreve_o_pedido(self):
        now = self.S.dates.house_now()
        closes = f"{(now.hour + 1) % 24:02d}:{now.minute:02d}"
        hours = {d: f"{now.hour:02d}:00-{closes}" for d in (*WEEK, "dom", "sab", "fer")}
        of = {"versao": 2, "categorias": [category("mercados", [("merc-sol", "Mercado Sol", 0.8, {"horas": hours, "fone": "(11) 5555-0101"})])], "lista": [{"produto": "Café", "precos": {"merc-sol": 10}}]}
        cfg = {"lista": [{"produto": "Café", "qtd": 2, "recado": "o moído"}], "categorias": ["mercados"]}
        page = on_screen({"cfg": cfg, "of": of, "run": f"(renderItinerary(), [({WRITTEN})(hoursNotice(['merc-sol'])), orderText('merc-sol')])"})[0]
        self.assertRegex(page[0], r"Mercado Sol fecha em (59 minutos|1 h)\.")
        self.assertEqual(page[1], "Olá! Quero fazer um pedido:\n\n- 2 × Café (o moído)\n\nTem tudo? Quanto fica?")
        self.config(**cfg, correria=True)
        self.offers(of)
        self.assertIn("Agora: Mercado Sol, aberta, fecha às", self.S.use_tool("roteiro", {}, "Claude"))

    def test_os_feriados_vao_para_a_tela(self):
        days = self.S.store_contact.holidays_ahead()
        self.assertTrue(any(name == "Natal" and day.endswith("-12-25") for day, name in days.items()))
        self.assertEqual(self.S.store_contact.is_holiday("2026-12-25"), "Natal")
        self.assertEqual(self.S.store_contact.is_holiday("2026-12-26"), "")


if __name__ == "__main__":
    unittest.main()
