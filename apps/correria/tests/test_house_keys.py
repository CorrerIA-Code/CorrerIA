"""CorrerIA: as chaves das IAs, do YouTube e do WhatsApp e as contas do Google, do Gemini Notebook e do Outlook são da casa toda: gravar, trocar,
conectar e apagar, só quem administra. O servidor confere antes de gravar qualquer parte; a tela mostra o estado e a dica no lugar dos campos e
dos botões. Usar, testar e as opções continuam de todos. A casa inventada: a Ana administra, o Beto não; o Google e a Microsoft são de mentira
(fake_google.py)."""
import json
import os
import unittest
import unittest.mock as mock

from tests import test_screen_states as TE
from tests.base import HOME_ADM, says_who_manages
from tests.fake_google import APPLICATION, CID, SECRET, InServer
from tests.test_rounds import Base as RBase, S
from integrations import outside_mcp  # noqa: E402

HINT = "Só quem administra muda as chaves e as contas da casa."
DONT_KNOW = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
CLAUDE, GEMINI, YOUTUBE = "sk-ant-api03-inventada-" + "c" * 30, "AIza" + "g" * 35, "AIza" + "y" * 35
WPP = {"numero_id": "109876543210", "token": "token-inventado-1234", "segredo": "chave-inventada-abcd"}
PHOTOS = os.environ.get("FOTOS_DA_TELA")


class OnHomeServer(InServer, RBase):
    def setUp(self):
        super().setUp()
        self.connect_google(S)  # e o Home Assistant de mentira diz quem administra
        self.nb = S.notebook.Notebook(os.path.join(self.dir, "notebook.json"), self.dir, lambda *a: None, is_enabled=lambda: True)
        for where, name, new_item in ((S, "NB", self.nb), (S.youtube, "testar_chave", lambda v: v), (S.provider_apis, "list_items", lambda *a: []),
                                 (S.provider_apis, "testar_gemini", lambda *a: None), (S.provider_apis, "list_gemini", lambda *a: [])):
            p = mock.patch.object(where, name, new_item)
            p.start()
            self.addCleanup(p.stop)
        self.how("u-ana")
        self.assertEqual(self.j("/api/config", {"planilhas_on": True, "notebook_on": True, "whatsapp": True})[0], 200)
        self.site.base = "site"  # o Outlook só existe no site do CorrerIA
        self.calendars.take()
        self.calendars.do_change({"qual": "outlook", "on": True})

    def how(self, who):
        self.HDR = {"X-Remote-User-Id": who, "X-Remote-User-Display-Name": who[2:].capitalize()}

    def kept(self):
        """O config.json e os arquivos das contas, inteiros."""
        out = {}
        for file in (S.CONFIG_FILE, *(os.path.join(self.dir, x) for x in ("google.json", "microsoft.json", "notebook.json"))):
            if os.path.exists(file):
                with open(file, encoding="utf-8") as f:
                    out[os.path.basename(file)] = json.load(f)
        return out

    def all_enters(self):
        """A Ana põe todas as chaves e entra nas contas."""
        self.how("u-ana")
        client = {"client_id": CID, "client_secret": SECRET}
        for route, body in (("config", WPP), ("central/chave", {"provedor": "claude", "chave": CLAUDE}), ("central/chave", {"provedor": "gemini", "chave": GEMINI}),
                            ("youtube/chave", {"chave": YOUTUBE}), ("notebook/cliente", client), ("google/outro", {"on": True}), ("google/cliente", client),
                            ("outlook/cliente", {"client_id": APPLICATION})):
            st, r = self.j("/api/" + route, body)
            self.assertEqual(st, 200, (route, r))
        url = self.j("/api/google/login", {})[1]["url"]
        self.assertEqual(self.j("/api/google/concluir", {"endereco": self.g.consent(url)})[0], 200)

    REQUESTS = (("central/chave", {"provedor": "claude", "chave": CLAUDE[:-1] + "x"}), ("central/chave", {"provedor": "gemini", "chave": ""}), ("central/chave", {}),
               ("youtube/chave", {"chave": YOUTUBE[:-1] + "x"}), ("youtube/chave", {"chave": ""}),
               ("google/cliente", {"client_id": "9" + CID, "client_secret": SECRET}), ("google/outro", {"on": False}), ("google/esquecer", {}), ("google/login", {}),
               ("google/concluir", {"endereco": "http://127.0.0.1/?code=x"}), ("google/sair", {}),
               ("notebook/cliente", {"client_id": "9" + CID, "client_secret": SECRET}), ("notebook/esquecer", {}), ("notebook/login", {}),
               ("notebook/concluir", {"endereco": "http://127.0.0.1/?code=x"}), ("notebook/desconectar", {}),
               ("outlook/cliente", {"client_id": APPLICATION[:-1] + "5"}), ("outlook/esquecer", {}), ("outlook/login", {}), ("outlook/cancelar", {}), ("outlook/sair", {}),
               ("config", {"token": "outro-token-inventado"}), ("config", {"segredo": "outra-chave-inventada"}), ("config", {"numero_id": "5555555555"}), ("config", {"numero_id": ""}),
               ("config", {"claude_chave": ""}), ("config", {"gemini_chave": GEMINI[:-1] + "x"}), ("config", {"chatgpt_chave": ""}), ("config", {"youtube_chave": ""}),
               # os mistos: nem a parte que é de todos fica gravada
               ("config", {"cor": "rosa", "token": "outro-token-inventado"}), ("config", {"apagar_dias": 7, "claude_chave": ""}))

    def test_so_quem_administra_muda(self):
        self.all_enters()
        before = self.kept()
        self.assertEqual((before["config.json"]["token"], before["config.json"]["claude_chave"], self.account.is_connected()), (WPP["token"], CLAUDE, True))
        for who in ("u-beto", "u-que-saiu"):
            self.how(who)
            for route, body in self.REQUESTS:
                with self.subTest(quem=who, rota=route, corpo=body):
                    self.assertEqual((self.j("/api/" + route, body), self.kept()), ((403, {"erro": HINT}), before))
        # sem a resposta do Home Assistant, ninguém muda na dúvida
        self.how("u-ana")
        says_who_manages(self, S, OSError("caiu"))
        for route, body in self.REQUESTS:
            with self.subTest(rota=route, corpo=body):
                self.assertEqual((self.j("/api/" + route, body), self.kept()), ((503, {"erro": DONT_KNOW}), before))
        # quem administra tira tudo
        says_who_manages(self, S)
        for route, body in (("google/sair", {}), ("google/esquecer", {}), ("notebook/desconectar", {}), ("notebook/esquecer", {}), ("outlook/sair", {}), ("outlook/esquecer", {}),
                            ("youtube/chave", {"chave": ""}), ("central/chave", {"provedor": "claude", "chave": ""}), ("config", {"numero_id": "", "gemini_chave": ""})):
            self.assertEqual(self.j("/api/" + route, body)[0], 200, route)
        c = S.load_config()
        self.assertEqual((c["claude_chave"], c["gemini_chave"], c["youtube_chave"], c["numero_id"], self.account.is_connected()), ("", "", "", "", False))

    def test_o_codigo_do_outlook_so_volta_para_quem_administra(self):
        self.all_enters()
        request = {"codigo": "ABCD-1234", "pagina": "https://exemplo.com/entrar"}
        with mock.patch.object(S.MICROSOFT, "request", request), mock.patch.dict(S._admin_of, clear=True):
            for who, code in (("u-beto", ""), ("u-ana", "ABCD-1234")):
                self.how(who)
                self.assertEqual(self.j("/api/estado")[1]["outlook"]["codigo"], code, who)

    def test_o_home_assistant_que_nao_respondeu_e_perguntado_de_novo_logo(self):
        """O Home Assistant ligando: a Ana ficava um minuto sem ver o código, como quem não administra."""
        self.all_enters()
        self.how("u-ana")
        S._admin_of.clear()
        clock, is_up = [1000.0], []

        def ask(*_, **__):
            if not is_up:
                raise OSError("ligando")
            return HOME_ADM
        with mock.patch.object(S.MICROSOFT, "request", {"codigo": "ABCD-1234", "pagina": "https://exemplo.com/entrar"}), \
                mock.patch.object(S.ws_ha, "ask", ask), mock.patch.object(outside_mcp, "time", mock.Mock(monotonic=lambda: clock[0])):
            seen = []
            for clock[0], up in ((1000.0, False), (1004.9, True), (1005.0, True)):
                is_up[:] = [up] * up
                seen.append(self.j("/api/estado")[1]["outlook"]["codigo"])
        self.assertEqual(seen, ["", "", "ABCD-1234"], "não pergunta a cada pedido, e em 5 segundos pergunta de novo")

    def test_o_resto_continua_de_todos(self):
        self.all_enters()
        self.how("u-beto")
        with mock.patch.object(S, "refuse_data", side_effect=lambda p, u, src=S.refuse_data: self.assertIsNone(src(p, u), p)):
            for body in ({"cor": "rosa"}, {"whatsapp": True, "ligado": True}, {"token": "", "segredo": " "}, {"numero_id": WPP["numero_id"], "endereco": "https://casa-exemplo.duckdns.org"},
                          {"central_apps": False}, {"conversa_ia": "claude"}, {"planilhas_on": True}):
                self.assertEqual(self.j("/api/config", body)[0], 200, body)
            for route, body in (("google/quando", {"cada": 10}), ("google/atualizar", {}), ("agendas/mudar", {"qual": "google_agenda", "on": False}), ("emails/mudar", {"on": False}),
                                ("notebook/enviar", {"item": "resumo", "on": True})):
                self.assertEqual(self.j("/api/" + route, body)[0], 200, route)
            with mock.patch.object(S, "check_account") as check:
                self.assertEqual(self.j("/api/conferir", {})[0], 200, "conferir a chave guardada")
            check.assert_called_once()
            e = self.j("/api/estado")[1]
        self.assertEqual((e["config"]["token"], e["central"]["claude"]["chave"], e["google"]["conta"]["conectado"]), ("••••1234", "••••cccc", True), "e todos veem o estado")
        c = S.load_config()
        self.assertEqual((c["cor"], c["token"], c["segredo"], c["numero_id"]), ("rosa", WPP["token"], WPP["segredo"], WPP["numero_id"]))


class OnScreen(TE.Base):
    CARDS = ("ch-claude", "ch-gemini", "ch-chatgpt", "youtube", "notebook", "google", "outlook", "whatsapp", "telegram")
    TOUCH = ("ch-salvar", "ch-apagar", "yt-chave-salvar", "yt-chave-apagar", "nb-cliente", "nb-login", "nb-concluir", "nb-esquecer", "nb-desconectar", "google-cliente", "google-outro",
             "google-login", "google-concluir", "google-esquecer", "google-sair", "outlook-cliente", "outlook-login", "outlook-cancelar", "outlook-esquecer", "outlook-sair",
             "telegram-save", "telegram-link", "telegram-unlink", "dados-pedir")

    def home(self, with_):
        """O /api/estado com todas as chaves e contas (com) ou sem nenhuma, tudo ligado."""
        end = lambda x: x if with_ else ""  # noqa: E731

        def do_change(e):
            e["config"].update(whatsapp=True, numero_id=end("109876543210"), token=end("••••1234"), segredo=end("••••abcd"))
            e.update(pronto=with_, conta={"numero": "+55 11 90000-0000", "nome": "Casa"} if with_ else None)
            for k in ("claude", "gemini", "chatgpt"):
                e["central"][k].update(chave=end("••••" + k[:4]), modelos=[{"id": e["central"][k]["modelo"], "nome": "Modelo inventado"}] if with_ else [])
            e["cheia"], e["youtube"] = True, dict(e.get("youtube") or {}, ligado=True, chave=end("••••yyyy"))
            e["telegram"].update(on=True, token=end("••••tttt"), bot={"name": "Casa de Exemplo", "username": "casa_exemplo_bot", "url": "https://t.me/casa_exemplo_bot"} if with_ else None,
                                 people=[{"id": "person.ana", "name": "Ana", "account": "Ana Exemplo", "gone": False}, {"id": "person.beto", "name": "Beto", "account": "", "gone": False}])
            e["notebook"] = {"ligado": True, "cliente": end("••••.com"), "conectado": with_, "notebook": {"id": "nb1", "nome": "Casa"} if with_ else {}, "fontes": 3, "enviar": {}, "ultimos": []}
            e["google"].update(ligado=True, conta={"cliente": end("••••tado"), "conectado": with_, "email": end("a…@exemplo.com"), "vencido": "", "do_notebook": False, "tem_notebook": with_})
            e["agendas"] = {"disponivel": True, **{k: {"on": k == "outlook", "falta": "", "erro": "", "itens": []} for k in ("google_agenda", "google_tarefas", "outlook")}}
            e["outlook"] = {"cliente": end("••••4444"), "conectado": with_, "vencido": "", "email": end("a…@exemplo.com"), "codigo": "", "pagina": "", "erro": ""}
        return do_change

    def at_home(self, user_id, with_, width=390):
        home = TE.HomeAssistantBoard.HOME.replace("darkMode: false }", f"darkMode: false }}, user: {json.dumps(user_id)}").replace("width:390px", f"width:{width}px")

        def before(pg):
            pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=home, content_type="text/html"))
            self.replace("**/api/estado", self.home(with_), pg)
        self.open_(waits=None, width=width, before=before)
        self.pg.goto(self.url + "casa-falsa.html")
        fr = self.pg.frame_locator("#app")
        fr.locator('#sidebar [data-v="mais"]' if width >= 1000 else "[data-a='mais']").first.click()
        fr.locator(".more-list [data-a='opcoes']").click()
        return fr, next(f for f in self.pg.frames if f != self.pg.main_frame)

    def card_list(self, fr, app, photo=""):
        """{cartão: (o texto, os campos, os botões de mexer, quantas dicas)}, passando por todas as abas das Configurações."""
        out = {}
        for i in range(fr.locator(".tab-row [data-v]").count()):
            fr.locator(".tab-row [data-v]").nth(i).click()
            out.update(app.evaluate("""([ids, mexer, dica]) => Object.fromEntries(ids.map(id => [id, document.getElementById(id)]).filter(x => x[1]).map(([id, c]) => [id, [c.innerText,
                [...c.querySelectorAll('input')].map(x => x.id), [...c.querySelectorAll('[data-a]')].map(x => x.dataset.a).filter(a => mexer.includes(a)),
                [...c.querySelectorAll('.tip-text')].filter(x => x.textContent === dica).length]]))""", [list(self.CARDS), list(self.TOUCH), HINT]))
            self.assertTrue(app.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada sobra para o lado")
            if PHOTOS and photo:
                for c in self.CARDS:
                    if fr.locator("#" + c).count():
                        fr.locator("#" + c).screenshot(path=os.path.join(PHOTOS, f"chaves-{c}-{photo}.png"))
        return out

    def test_quem_nao_administra_ve_o_estado_e_a_dica(self):
        for with_, width in ((True, 320), (True, 1280), (False, 390)):
            with self.subTest(com=with_, largura=width):
                fr, app = self.at_home({"id": "u-beto", "is_admin": False}, with_, width)
                v = self.card_list(fr, app, f"{with_}-{width}")
                self.assertEqual(sorted(v), sorted(self.CARDS))
                for c, (text, fields, touch, tips) in v.items():
                    self.assertEqual((fields, touch, tips), ([], [], 1), c)
                for c, t in (("ch-claude", "Chave ••••clau · funcionando"), ("youtube", "Chave ••••yyyy · funcionando"), ("notebook", "Conectado · Casa"), ("google", "Conectado"),
                             ("outlook", "Conectado"), ("whatsapp", "+55 11 90000-0000"), ("telegram", "Ana Exemplo no Telegram")) if with_ else (("notebook", "Falta entrar com o Google"), ("google", "Falta entrar com o Google"), ("outlook", "Falta entrar com o Outlook"), ("whatsapp", "Falta configurar")):
                    self.assertIn(t, v[c][0], c)

    def test_quem_administra_ve_tudo(self):
        for with_ in (True, False):
            with self.subTest(com=with_):
                fr, app = self.at_home({"id": "u-ana", "is_admin": True}, with_)
                v = self.card_list(fr, app)
                self.assertEqual({c: x[3] for c, x in v.items()}, dict.fromkeys(self.CARDS, 0))
                self.assertEqual(v["whatsapp"][1], ["f-number", "f-token", "f-secret"])
                self.assertEqual(v["telegram"][1:3], [["f-telegram-token"], ["dados-pedir", "telegram-save", "telegram-unlink", "telegram-link"] if with_ else ["telegram-save"]])
                self.assertEqual(v["ch-claude"][2], ["ch-apagar", "ch-salvar"] if with_ else ["ch-salvar"])
                self.assertEqual([v[c][2] for c in ("notebook", "google", "outlook")], [["nb-desconectar"], ["google-sair"], ["outlook-sair"]] if with_ else [["nb-cliente"], ["google-cliente"], ["outlook-cliente"]])

    def test_a_opcao_de_todos_nao_leva_a_chave(self):
        """O salvar sozinho de outra opção, na tela de quem não administra: só ela vai no pedido."""
        for sel in ('#whatsapp [data-a="ligado"]', '#whatsapp [data-a="conferir"]'):
            fr, _ = self.at_home({"id": "u-beto", "is_admin": False}, True)
            fr.locator('.tab-row [data-v="whatsapp"]').click()
            with self.pg.expect_request(lambda r: r.method == "POST") as request:
                fr.locator(sel).click()
            self.assertFalse({"token", "segredo", "numero_id"} & set(json.loads(request.value.post_data or "{}")), sel)


if __name__ == "__main__":
    unittest.main()
