"""CorrerIA: as chaves das IAs, do YouTube e do WhatsApp e as contas do Google, do Gemini Notebook e do Outlook são da casa toda: gravar, trocar,
conectar e apagar, só quem administra. O servidor confere antes de gravar qualquer parte; a tela mostra o estado e a dica no lugar dos campos e
dos botões. Usar, testar e as opções continuam de todos. A casa inventada: a Ana administra, o Beto não; o Google e a Microsoft são de mentira
(fake_google.py)."""
import json
import os
import unittest
import unittest.mock as mock

from tests import test_screen_states as TE
from tests.base import diz_quem_administra
from tests.fake_google import APLICATIVO, CID, SEGREDO, NoServidor
from tests.test_rounds import Base as RBase, S

DICA = "Só quem administra muda as chaves e as contas da casa."
NAO_SEI = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
CLAUDE, GEMINI, YOUTUBE = "sk-ant-api03-inventada-" + "c" * 30, "AIza" + "g" * 35, "AIza" + "y" * 35
WPP = {"numero_id": "109876543210", "token": "token-inventado-1234", "segredo": "chave-inventada-abcd"}
FOTOS = os.environ.get("FOTOS_DA_TELA")


class NoServidorDaCasa(NoServidor, RBase):
    def setUp(self):
        super().setUp()
        self.ligar_google(S)  # e o Home Assistant de mentira diz quem administra
        self.nb = S.notebook.Notebook(os.path.join(self.dir, "notebook.json"), self.dir, lambda *a: None, ligado=lambda: True)
        for onde, nome, novo in ((S, "NB", self.nb), (S.youtube, "testar_chave", lambda v: v), (S.provider_apis, "listar", lambda *a: []),
                                 (S.provider_apis, "testar_gemini", lambda *a: None), (S.provider_apis, "listar_gemini", lambda *a: [])):
            p = mock.patch.object(onde, nome, novo)
            p.start()
            self.addCleanup(p.stop)
        self.como("u-ana")
        self.assertEqual(self.j("/api/config", {"planilhas_on": True, "notebook_on": True, "whatsapp": True})[0], 200)
        self.site.base = "site"  # o Outlook só existe no site do CorrerIA
        self.agendas.levar()
        self.agendas.mudar({"qual": "outlook", "on": True})

    def como(self, quem):
        self.CAB = {"X-Remote-User-Id": quem, "X-Remote-User-Display-Name": quem[2:].capitalize()}

    def guardado(self):
        """O config.json e os arquivos das contas, inteiros."""
        out = {}
        for arq in (S.CONFIG_ARQ, *(os.path.join(self.dir, x) for x in ("google.json", "microsoft.json", "notebook.json"))):
            if os.path.exists(arq):
                with open(arq, encoding="utf-8") as f:
                    out[os.path.basename(arq)] = json.load(f)
        return out

    def entra_tudo(self):
        """A Ana põe todas as chaves e entra nas contas."""
        self.como("u-ana")
        cliente = {"client_id": CID, "client_secret": SEGREDO}
        for rota, corpo in (("config", WPP), ("central/chave", {"provedor": "claude", "chave": CLAUDE}), ("central/chave", {"provedor": "gemini", "chave": GEMINI}),
                            ("youtube/chave", {"chave": YOUTUBE}), ("notebook/cliente", cliente), ("google/outro", {"on": True}), ("google/cliente", cliente),
                            ("outlook/cliente", {"client_id": APLICATIVO})):
            st, r = self.j("/api/" + rota, corpo)
            self.assertEqual(st, 200, (rota, r))
        url = self.j("/api/google/login", {})[1]["url"]
        self.assertEqual(self.j("/api/google/concluir", {"endereco": self.g.consentir(url)})[0], 200)

    PEDIDOS = (("central/chave", {"provedor": "claude", "chave": CLAUDE[:-1] + "x"}), ("central/chave", {"provedor": "gemini", "chave": ""}), ("central/chave", {}),
               ("youtube/chave", {"chave": YOUTUBE[:-1] + "x"}), ("youtube/chave", {"chave": ""}),
               ("google/cliente", {"client_id": "9" + CID, "client_secret": SEGREDO}), ("google/outro", {"on": False}), ("google/esquecer", {}), ("google/login", {}),
               ("google/concluir", {"endereco": "http://127.0.0.1/?code=x"}), ("google/sair", {}),
               ("notebook/cliente", {"client_id": "9" + CID, "client_secret": SEGREDO}), ("notebook/esquecer", {}), ("notebook/login", {}),
               ("notebook/concluir", {"endereco": "http://127.0.0.1/?code=x"}), ("notebook/desconectar", {}),
               ("outlook/cliente", {"client_id": APLICATIVO[:-1] + "5"}), ("outlook/esquecer", {}), ("outlook/login", {}), ("outlook/cancelar", {}), ("outlook/sair", {}),
               ("config", {"token": "outro-token-inventado"}), ("config", {"segredo": "outra-chave-inventada"}), ("config", {"numero_id": "5555555555"}), ("config", {"numero_id": ""}),
               ("config", {"claude_chave": ""}), ("config", {"gemini_chave": GEMINI[:-1] + "x"}), ("config", {"chatgpt_chave": ""}), ("config", {"youtube_chave": ""}),
               # os mistos: nem a parte que é de todos fica gravada
               ("config", {"cor": "rosa", "token": "outro-token-inventado"}), ("config", {"apagar_dias": 7, "claude_chave": ""}))

    def test_so_quem_administra_muda(self):
        self.entra_tudo()
        antes = self.guardado()
        self.assertEqual((antes["config.json"]["token"], antes["config.json"]["claude_chave"], self.conta.conectado()), (WPP["token"], CLAUDE, True))
        for quem in ("u-beto", "u-que-saiu"):
            self.como(quem)
            for rota, corpo in self.PEDIDOS:
                with self.subTest(quem=quem, rota=rota, corpo=corpo):
                    self.assertEqual((self.j("/api/" + rota, corpo), self.guardado()), ((403, {"erro": DICA}), antes))
        # sem a resposta do Home Assistant, ninguém muda na dúvida
        self.como("u-ana")
        diz_quem_administra(self, S, OSError("caiu"))
        for rota, corpo in self.PEDIDOS:
            with self.subTest(rota=rota, corpo=corpo):
                self.assertEqual((self.j("/api/" + rota, corpo), self.guardado()), ((503, {"erro": NAO_SEI}), antes))
        # quem administra tira tudo
        diz_quem_administra(self, S)
        for rota, corpo in (("google/sair", {}), ("google/esquecer", {}), ("notebook/desconectar", {}), ("notebook/esquecer", {}), ("outlook/sair", {}), ("outlook/esquecer", {}),
                            ("youtube/chave", {"chave": ""}), ("central/chave", {"provedor": "claude", "chave": ""}), ("config", {"numero_id": "", "gemini_chave": ""})):
            self.assertEqual(self.j("/api/" + rota, corpo)[0], 200, rota)
        c = S.ler_config()
        self.assertEqual((c["claude_chave"], c["gemini_chave"], c["youtube_chave"], c["numero_id"], self.conta.conectado()), ("", "", "", "", False))

    def test_o_codigo_do_outlook_so_volta_para_quem_administra(self):
        self.entra_tudo()
        pedido = {"codigo": "ABCD-1234", "pagina": "https://exemplo.com/entrar"}
        with mock.patch.object(S.MICROSOFT, "pedido", pedido), mock.patch.dict(S._admin_de, clear=True):
            for quem, codigo in (("u-beto", ""), ("u-ana", "ABCD-1234")):
                self.como(quem)
                self.assertEqual(self.j("/api/estado")[1]["outlook"]["codigo"], codigo, quem)

    def test_o_resto_continua_de_todos(self):
        self.entra_tudo()
        self.como("u-beto")
        with mock.patch.object(S, "recusa_dados", side_effect=lambda p, u, de=S.recusa_dados: self.assertIsNone(de(p, u), p)):
            for corpo in ({"cor": "rosa"}, {"whatsapp": True, "ligado": True}, {"token": "", "segredo": " "}, {"numero_id": WPP["numero_id"], "endereco": "https://casa-exemplo.duckdns.org"},
                          {"central_apps": False}, {"conversa_ia": "claude"}, {"planilhas_on": True}):
                self.assertEqual(self.j("/api/config", corpo)[0], 200, corpo)
            for rota, corpo in (("google/quando", {"cada": 10}), ("google/atualizar", {}), ("agendas/mudar", {"qual": "google_agenda", "on": False}), ("emails/mudar", {"on": False}),
                                ("notebook/enviar", {"item": "resumo", "on": True})):
                self.assertEqual(self.j("/api/" + rota, corpo)[0], 200, rota)
            with mock.patch.object(S, "conferir_conta") as conferir:
                self.assertEqual(self.j("/api/conferir", {})[0], 200, "conferir a chave guardada")
            conferir.assert_called_once()
            e = self.j("/api/estado")[1]
        self.assertEqual((e["config"]["token"], e["central"]["claude"]["chave"], e["google"]["conta"]["conectado"]), ("••••1234", "••••cccc", True), "e todos veem o estado")
        c = S.ler_config()
        self.assertEqual((c["cor"], c["token"], c["segredo"], c["numero_id"]), ("rosa", WPP["token"], WPP["segredo"], WPP["numero_id"]))


class NaTela(TE.Base):
    CARTOES = ("ch-claude", "ch-gemini", "ch-chatgpt", "youtube", "notebook", "google", "outlook", "whatsapp", "telegram")
    MEXER = ("ch-salvar", "ch-apagar", "yt-chave-salvar", "yt-chave-apagar", "nb-cliente", "nb-login", "nb-concluir", "nb-esquecer", "nb-desconectar", "google-cliente", "google-outro",
             "google-login", "google-concluir", "google-esquecer", "google-sair", "outlook-cliente", "outlook-login", "outlook-cancelar", "outlook-esquecer", "outlook-sair",
             "telegram-save", "telegram-link", "telegram-unlink", "dados-pedir")

    def casa(self, com):
        """O /api/estado com todas as chaves e contas (com) ou sem nenhuma, tudo ligado."""
        fim = lambda x: x if com else ""  # noqa: E731

        def mudar(e):
            e["config"].update(whatsapp=True, numero_id=fim("109876543210"), token=fim("••••1234"), segredo=fim("••••abcd"))
            e.update(pronto=com, conta={"numero": "+55 11 90000-0000", "nome": "Casa"} if com else None)
            for k in ("claude", "gemini", "chatgpt"):
                e["central"][k].update(chave=fim("••••" + k[:4]), modelos=[{"id": e["central"][k]["modelo"], "nome": "Modelo inventado"}] if com else [])
            e["cheia"], e["youtube"] = True, dict(e.get("youtube") or {}, ligado=True, chave=fim("••••yyyy"))
            e["telegram"].update(on=True, token=fim("••••tttt"), bot={"name": "Casa de Exemplo", "username": "casa_exemplo_bot", "url": "https://t.me/casa_exemplo_bot"} if com else None,
                                 people=[{"id": "person.ana", "name": "Ana", "account": "Ana Exemplo", "gone": False}, {"id": "person.beto", "name": "Beto", "account": "", "gone": False}])
            e["notebook"] = {"ligado": True, "cliente": fim("••••.com"), "conectado": com, "notebook": {"id": "nb1", "nome": "Casa"} if com else {}, "fontes": 3, "enviar": {}, "ultimos": []}
            e["google"].update(ligado=True, conta={"cliente": fim("••••tado"), "conectado": com, "email": fim("a…@exemplo.com"), "vencido": "", "do_notebook": False, "tem_notebook": com})
            e["agendas"] = {"disponivel": True, **{k: {"on": k == "outlook", "falta": "", "erro": "", "itens": []} for k in ("google_agenda", "google_tarefas", "outlook")}}
            e["outlook"] = {"cliente": fim("••••4444"), "conectado": com, "vencido": "", "email": fim("a…@exemplo.com"), "codigo": "", "pagina": "", "erro": ""}
        return mudar

    def na_casa(self, usuario, com, largura=390):
        casa = TE.QuadroDoHomeAssistant.CASA.replace("darkMode: false }", f"darkMode: false }}, user: {json.dumps(usuario)}").replace("width:390px", f"width:{largura}px")

        def antes(pg):
            pg.route("**/casa-falsa.html", lambda r: r.fulfill(body=casa, content_type="text/html"))
            self.trocar("**/api/estado", self.casa(com), pg)
        self.abrir(espera=None, largura=largura, antes=antes)
        self.pg.goto(self.url + "casa-falsa.html")
        fr = self.pg.frame_locator("#app")
        fr.locator('#lado [data-v="mais"]' if largura >= 1000 else "[data-a='mais']").first.click()
        fr.locator(".mais-menu [data-a='opcoes']").click()
        return fr, next(f for f in self.pg.frames if f != self.pg.main_frame)

    def cartoes(self, fr, app, foto=""):
        """{cartão: (o texto, os campos, os botões de mexer, quantas dicas)}, passando por todas as abas das Configurações."""
        out = {}
        for i in range(fr.locator(".abas [data-v]").count()):
            fr.locator(".abas [data-v]").nth(i).click()
            out.update(app.evaluate("""([ids, mexer, dica]) => Object.fromEntries(ids.map(id => [id, document.getElementById(id)]).filter(x => x[1]).map(([id, c]) => [id, [c.innerText,
                [...c.querySelectorAll('input')].map(x => x.id), [...c.querySelectorAll('[data-a]')].map(x => x.dataset.a).filter(a => mexer.includes(a)),
                [...c.querySelectorAll('.dica')].filter(x => x.textContent === dica).length]]))""", [list(self.CARTOES), list(self.MEXER), DICA]))
            self.assertTrue(app.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada sobra para o lado")
            if FOTOS and foto:
                for c in self.CARTOES:
                    if fr.locator("#" + c).count():
                        fr.locator("#" + c).screenshot(path=os.path.join(FOTOS, f"chaves-{c}-{foto}.png"))
        return out

    def test_quem_nao_administra_ve_o_estado_e_a_dica(self):
        for com, largura in ((True, 320), (True, 1280), (False, 390)):
            with self.subTest(com=com, largura=largura):
                fr, app = self.na_casa({"id": "u-beto", "is_admin": False}, com, largura)
                v = self.cartoes(fr, app, f"{com}-{largura}")
                self.assertEqual(sorted(v), sorted(self.CARTOES))
                for c, (texto, campos, mexer, dicas) in v.items():
                    self.assertEqual((campos, mexer, dicas), ([], [], 1), c)
                for c, t in (("ch-claude", "Chave ••••clau · funcionando"), ("youtube", "Chave ••••yyyy · funcionando"), ("notebook", "Conectado · Casa"), ("google", "Conectado"),
                             ("outlook", "Conectado"), ("whatsapp", "+55 11 90000-0000"), ("telegram", "Ana Exemplo no Telegram")) if com else (("notebook", "Falta entrar com o Google"), ("google", "Falta entrar com o Google"), ("outlook", "Falta entrar com o Outlook"), ("whatsapp", "Falta configurar")):
                    self.assertIn(t, v[c][0], c)

    def test_quem_administra_ve_tudo(self):
        for com in (True, False):
            with self.subTest(com=com):
                fr, app = self.na_casa({"id": "u-ana", "is_admin": True}, com)
                v = self.cartoes(fr, app)
                self.assertEqual({c: x[3] for c, x in v.items()}, dict.fromkeys(self.CARTOES, 0))
                self.assertEqual(v["whatsapp"][1], ["f-numero", "f-token", "f-segredo"])
                self.assertEqual(v["telegram"][1:3], [["f-telegram-token"], ["dados-pedir", "telegram-save", "telegram-unlink", "telegram-link"] if com else ["telegram-save"]])
                self.assertEqual(v["ch-claude"][2], ["ch-apagar", "ch-salvar"] if com else ["ch-salvar"])
                self.assertEqual([v[c][2] for c in ("notebook", "google", "outlook")], [["nb-desconectar"], ["google-sair"], ["outlook-sair"]] if com else [["nb-cliente"], ["google-cliente"], ["outlook-cliente"]])

    def test_a_opcao_de_todos_nao_leva_a_chave(self):
        """O salvar sozinho de outra opção, na tela de quem não administra: só ela vai no pedido."""
        for sel in ('#whatsapp [data-a="ligado"]', '#whatsapp [data-a="conferir"]'):
            fr, _ = self.na_casa({"id": "u-beto", "is_admin": False}, True)
            fr.locator('.abas [data-v="whatsapp"]').click()
            with self.pg.expect_request(lambda r: r.method == "POST") as pedido:
                fr.locator(sel).click()
            self.assertFalse({"token", "segredo", "numero_id"} & set(json.loads(pedido.value.post_data or "{}")), sel)


if __name__ == "__main__":
    unittest.main()
