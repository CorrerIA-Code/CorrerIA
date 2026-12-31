"""Os jogos grátis das lojas, pela GamerPower: o que vem, as lojas marcadas, o que o Grátis na Epic já mostra, de quanto em quanto se olha, o aviso e a
ferramenta. A GamerPower é de mentira, com a forma da resposta de verdade; os jogos são inventados."""
import json
import unittest
import unittest.mock as mock

from tests import support
from tests.support import S, ask_for
from tests.fakes import FakeServer, closed_port

from integrations import gamerpower as G  # noqa: E402
from services import free_games as F  # noqa: E402
from services import prices, stores  # noqa: E402
from datetime import datetime  # noqa: E402


def game(i, title, platforms="PC, Steam", end="2026-11-30 23:59:00", **more):
    page = f"https://www.gamerpower.com/open/jogo-{i}"
    return dict({"id": i, "title": title, "worth": "$9.99", "thumbnail": "https://www.gamerpower.com/offers/1/a.jpg", "image": "x", "description": "x", "instructions": "x", "open_giveaway_url": page,
                 "published_date": "2026-11-20 10:00:00", "type": "Game", "platforms": platforms, "end_date": end, "users": 10, "status": "Active", "gamerpower_url": page.replace("/open", ""), "open_giveaway": page}, **more)


class FakeGamerPower(FakeServer):
    def __init__(self):
        self.reply = (200, [game(1, "Rio Lua (Steam) Key Giveaway"), game(2, "Casa Sol (Epic Games) Giveaway", "PC, Epic Games Store", "2026-11-26 23:59:00"), game(3, "Vento (GOG) Giveaway", "PC, GOG, DRM-Free", "N/A")])
        super().__init__({"/giveaways": lambda h, body: self.reply})

    @property
    def asked(self):
        return [path for _, path, _, _ in self.requests]


class Base(unittest.TestCase):
    def setUp(self):
        support.clear()
        support.pin_today(self)  # 2026-11-24, 10:00
        self.api = FakeGamerPower()
        self.addCleanup(self.api.close)
        self.put(S, "GAMERPOWER_API", self.api.url)
        stores._write_json(F.STATE_FILE, {})

    def put(self, target, name, value):
        p = mock.patch.object(target, name, value)
        p.start()
        self.addCleanup(p.stop)

    def options(self, **o):
        d = S.read()
        d["ajustes"].update(o)
        S.save_titles(d)

    def on(self, *chosen, **o):
        self.options(free_games=True, free_stores=list(chosen), **o)

    def names(self):
        return [(g["nome"], g["onde"]) for g in F.state(S.read())["itens"]]


class TestRead(Base):
    def test_full_games_with_store_and_deadline(self):
        games, others = G.fetch(["steam", "epic", "gog"], self.api.url)
        self.assertEqual((self.api.asked, others), (["/giveaways?type=game"], []), "a escolha da casa não sai daqui")
        self.assertEqual([(g["nome"], g["lojas"], g["ate"]) for g in games], [("Casa Sol", ["epic"], "2026-11-26"), ("Rio Lua", ["steam"], "2026-11-30"), ("Vento", ["gog"], "")])
        self.assertEqual(games[0]["link"], "https://www.gamerpower.com/open/jogo-2")

    def test_what_does_not_count(self):
        self.api.reply = (200, [game(1, "Moedas", type="DLC"), game(2, "Acabou", status="Expired"), game(3, "Outra loja", "PC"), game(4, "Link", open_giveaway_url="http://x", gamerpower_url="javascript:x"), "x", None,
                                game("5", "Número"), game(6, " (Steam) Giveaway"), game(7, "Jogo Giveaway Simulator", "PC, Steam, Playstation 5")])
        self.assertEqual([(g["nome"], g["lojas"]) for g in G.fetch(["steam", "playstation"], self.api.url)[0]], [("Jogo Giveaway Simulator", ["steam", "playstation"])])

    def test_a_store_it_does_not_know_comes_with_its_name(self):
        self.api.reply = (200, [game(1, "Rio Lua", "PC, Steam, Feira dos Jogos"), game(2, "Casa Sol", "VR, DRM-Free, Feira  dos Jogos"), game(3, "Vento", "PC, <img src=x>, " + "x" * 40), game(4, "Mar", "PC, Estudios Azuis")])
        games, others = G.fetch(["Feira dos Jogos"], self.api.url)
        self.assertEqual(others, ["Estudios Azuis", "Feira dos Jogos"])
        self.assertEqual([(g["nome"], g["lojas"], G.label(g, ["Feira dos Jogos"])) for g in games], [("Casa Sol", ["Feira dos Jogos"], "Feira dos Jogos, até 30/11"), ("Rio Lua", ["steam", "Feira dos Jogos"], "Feira dos Jogos, até 30/11")])
        self.assertEqual(G.chosen_stores(["Feira dos Jogos", "gog", "Epic Games Store", "PC", 3, "<b>"]), ["epic", "gog", "Feira dos Jogos"])

    def test_none_now_and_down(self):
        self.api.reply = (201, {"status": 0, "status_message": "No active giveaways available at the moment, please try again later."})
        self.assertEqual(G.fetch(["gog"], self.api.url), ([], []))
        for reply in ((500, {}), (404, {"status": 0}), (200, {"x": 1}), (200, "torto")):
            self.api.reply = reply
            with self.assertRaisesRegex(G.GamerPowerError, "não respondeu"):
                G.fetch(["gog"], self.api.url)
        with self.assertRaises(G.GamerPowerError):
            G.fetch(["gog"], f"http://127.0.0.1:{closed_port()}", timeout=2)


class TestService(Base):
    def test_off_or_no_store_nothing_leaves(self):
        for o in ({}, {"free_games": True}, {"free_stores": ["steam"]}, {"free_games": True, "free_stores": ["steam"], "tipos": {"filme": True, "serie": True, "jogo": False, "livro": True}}):
            self.options(**{"free_games": False, "free_stores": [], **o})
            F.refresh()
            self.assertFalse(F.is_due(datetime(2026, 11, 24, 10), S.read()))
        self.assertEqual((self.api.asked, F.state(S.read())), ([], {"itens": [], "erro": "", "lojas": [[k, name] for k, (name, _) in G.STORES.items()], "outras": []}))

    def test_every_six_hours_and_after_an_error(self):
        self.on("steam", "gog")
        self.assertTrue(F.is_due(datetime(2026, 11, 24, 10), S.read()))
        F.refresh()
        self.assertEqual(self.names(), [("Rio Lua", "Steam, até 30/11"), ("Vento", "GOG")])
        self.assertEqual([F.is_due(datetime(2026, 11, 24, h), S.read()) for h in (15, 16)], [False, True])
        self.options(free_stores=["steam"])
        self.assertEqual(self.names(), [("Rio Lua", "Steam, até 30/11")], "a loja desmarcada some já")
        self.assertTrue(F.is_due(datetime(2026, 11, 24, 10), S.read()), "outra escolha: olha já")
        self.api.reply = (500, {})
        F.refresh()
        st = F.state(S.read())
        self.assertEqual((len(st["itens"]), st["erro"]), (1, G.SILENT), "ficam os de antes")
        self.assertEqual([F.is_due(datetime(2026, 11, 24, 10, m), S.read()) for m in (30, 59)] + [F.is_due(datetime(2026, 11, 24, 11), S.read())], [False, False, True])
        self.put(S, "now_iso", lambda: "2026-12-01T10:00:00")
        self.assertEqual(self.names(), [], "o prazo passou")

    def test_not_twice_with_the_epic_list(self):
        self.on("epic", "steam")
        F.refresh()
        self.assertEqual([n for n, _ in self.names()], ["Casa Sol", "Rio Lua"])
        p = stores.prices_read()
        p["gratis"] = {"itens": [{"id": "1", "nome": "Casa Sol", "ate": "2026-11-26T16:00", "link": "https://store.epicgames.com/x"}]}
        stores._write_json(stores.PRICES_FILE, p)
        self.addCleanup(lambda: stores._write_json(stores.PRICES_FILE, {}))
        self.assertEqual(len(self.names()), 2, "com o Grátis na Epic desligado, aparece aqui")
        self.options(gratis=True)
        self.assertEqual([n for n, _ in self.names()], ["Rio Lua"])

    def test_the_notice_follows_the_news_one(self):
        self.on("steam", novidades=True, nov_aviso=True, nov_para=["person.ana"])
        with mock.patch.object(prices, "notify_to") as send:
            F.refresh()
            send.assert_not_called()  # a primeira olhada não avisa de tudo
            self.api.reply = (200, [*self.api.reply[1], game(9, "Mar (Steam) Giveaway")])
            F.refresh()
            self.assertEqual(send.call_args.args[:3], ("nov_para", "nov_aviso", {"title": "Jogo grátis", "message": "• Mar: Steam, até 30/11"}))
            F.refresh()
            self.assertIsNone(send.call_args.args[2], "o mesmo jogo, uma vez só")
            send.reset_mock()
            self.options(free_stores=["steam", "epic"])
            F.refresh()
            send.assert_not_called()  # marcou outra loja
            self.options(novidades=False)
            F.refresh()
            send.assert_not_called()
        self.assertEqual(G.notice([{"nome": str(i), "lojas": ["gog"], "ate": ""} for i in range(7)], ["gog"])["message"].split("\n")[-1], "• e mais 2")

    def test_the_notice_no_phone_got_goes_out_again(self):
        self.on("steam", novidades=True, nov_aviso=True, nov_para=["person.ana"])
        S.NOTICES.sent.clear()
        F.refresh()
        self.api.reply = (200, [*self.api.reply[1], game(9, "Mar (Steam) Giveaway")])
        with mock.patch.object(S.NOTICES, "submit", return_value=0):  # o Home Assistant reiniciando
            F.refresh()
        F.refresh()
        self.assertEqual([msg for _, _, msg, _ in S.NOTICES.sent], ["• Mar: Steam, até 30/11"])
        F.refresh()
        self.assertEqual(len(S.NOTICES.sent), 1, "uma vez só")

    def test_a_new_store_enters_the_list_and_stays(self):
        self.api.reply = (200, [game(1, "Rio Lua", "PC, Feira dos Jogos"), game(2, "Vento", "PC, GOG")])
        self.on("gog")
        F.refresh()
        self.assertEqual((F.state(S.read())["outras"], self.names()), (["Feira dos Jogos"], [("Vento", "GOG, até 30/11")]))
        self.on("gog", "Feira dos Jogos")
        self.api.reply = (200, [game(2, "Vento", "PC, GOG")])
        F.refresh()
        self.assertEqual(F.state(S.read())["outras"], ["Feira dos Jogos"], "a marcada não some da tela num dia sem jogos")

    def test_the_address_comes_from_the_table_and_only_from_its_site(self):
        self.put(S, "GAMERPOWER_API", None)
        self.put(F.tables, "address", {"gamerpower": self.api.url}.get)
        self.on("steam")
        F.refresh()
        self.assertEqual(self.names(), [("Rio Lua", "Steam, até 30/11")])

    def test_no_table_takes_the_steam_key_to_another_site(self):
        check, good = F.tables.TABLES.valid["service-addresses"], F.tables.TABLES.data("service-addresses")
        check(good)
        for name in ("steam", "gamerpower"):
            for bad in ("https://steampowered.com.exemplo.org", "http://api.steampowered.com", "", None):
                with self.assertRaises(ValueError):
                    check({**good, name: bad})

    def test_the_loop_looks(self):
        self.on("steam")
        with mock.patch.object(F, "refresh") as refresh:
            stores.stores_round(datetime(2026, 11, 24, 10))
        refresh.assert_called_once()


class TestScreenAndTool(Base):
    def test_the_options(self):
        base = support.Server.do_upload()
        with mock.patch.object(F, "refresh"):
            self.assertEqual(ask_for(base, "POST", "/api/ajustes", {"free_games": True, "free_stores": ["steam", "gog"]})[0], 200)
            for bad in (["gog", "steam"], ["<x>"], "steam"):
                self.assertEqual(ask_for(base, "POST", "/api/ajustes", {"free_stores": bad})[0], 400)
        F.refresh()
        self.assertEqual([g["nome"] for g in ask_for(base, "GET", "/api/estado")[1]["free"]["itens"]], ["Rio Lua", "Vento"])

    def tool(self, name, **args):
        return S.use_tool({"nome": name, "argumentos": args, "cliente": "Claude"})["texto"]

    def test_the_tool(self):
        with mock.patch.object(F, "refresh"):
            self.assertIn("lojas dos jogos grátis: Steam, GOG", self.tool("mudar_opcoes", jogos_gratis=True, lojas_dos_gratis=["gog", "steam"]))
        op = json.loads(self.tool("opcoes"))
        self.assertEqual((op["jogos_gratis"], op["lojas_dos_gratis"]), (True, ["steam", "gog"]))
        F.refresh()
        self.assertEqual(self.tool("precos"), "Jogos grátis nas lojas marcadas (GamerPower.com): Rio Lua (Steam, até 30/11) https://www.gamerpower.com/open/jogo-1; Vento (GOG) https://www.gamerpower.com/open/jogo-3")
        self.options(free_stores=[])
        with self.assertRaisesRegex(Exception, "Jogos grátis estão desligados"):
            self.tool("precos")


if __name__ == "__main__":
    unittest.main()
