"""CorrerIA: o que sai da Tela cheia com a visita, a volta à meia-noite, as ferramentas e a tela. O servidor é o de verdade; o painel da CronologIA é
de mentira. Nomes e valores inventados; CORRERIA_PRINTS=<pasta> guarda as fotos."""
import json
import os
import unittest
from datetime import datetime
import unittest.mock as mock

from tests.test_board import Base, Q, S, pedir_url
from tests.test_screen_read_only_connections import Tela166
from tests.test_screen_last_backup import CasaEmDia

AGENDA = {"cronologia": {"nome": "CronologIA", "total": 12, "linhas": [
    {"texto": "Remédio X", "detalhe": "08:00", "tipo": "remedio", "tom": "atrasado"}, {"texto": "Conta de luz", "detalhe": "R$ 120,00", "tipo": "conta"},
    {"texto": "Arrumar a cama", "tipo": "rotina"}, {"texto": "Aula do Davi", "detalhe": "15:00", "tipo": "compromisso"}]}}
LISTAS = [{"id": "saldo", "pronta": "saldo", "bloco": "esq_meio"}, {"id": "agenda", "pronta": "agenda", "bloco": "dir_meio"}, {"id": "luzes", "pronta": "luzes", "bloco": "dir_baixo"},
          {"id": "q1", "nome": "Cofre", "bloco": "dir_cima", "sensores": [{"id": "sensor.cofre"}], "some_visita": True}]
PAINEL = """<!doctype html><body style="margin:0"><button id="v" onclick="parent.postMessage({painel: 'visita'}, location.origin)">Visita</button>
<button id="c" onclick="parent.postMessage({painel: 'conversa'}, location.origin)">Conversa</button>
<script>window.__c = []; window.__b = null;
addEventListener('message', (e) => { if (e.data && e.data.conversa) __c.push(e.data.conversa); if (e.data && e.data.blocos) window.__b = e.data.blocos; });
parent.postMessage({painel: 'pronto', blocos: 9, placar: false, tem: {}}, location.origin);</script></body>"""


class Regras(unittest.TestCase):
    def test_o_que_some_em_cada_quadro(self):
        self.assertLessEqual(Q.SOME_VISITA, set(Q.MODELO), "todos existem")
        dinheiro = {m[0] for m in Q.MODELOS_DO_QUADRO if m[3] == "gerencia"} - {"cambio"}
        self.assertLessEqual(dinheiro, Q.SOME_VISITA, "um quadro novo do GerencIA entra na lista (menos o Câmbio)")
        self.assertEqual([Q.some_visita(x) for x in ({"pronta": "saldo"}, {"pronta": "luzes"}, {"nome": "Rede"}, {"pronta": "saldo", "some_visita": False}, {"some_visita": True})],
                         [True, False, False, False, True])
        # só o que a pessoa mudou fica guardado
        q = Q.limpar({"listas": [{"pronta": "saldo", "some_visita": True}, {"pronta": "faturas", "some_visita": False}, *LISTAS[1:]]})
        self.assertEqual({l["id"]: l["some_visita"] for l in q["listas"] if "some_visita" in l}, {"faturas": False, "q1": True})
        v = Q.com_visita(q)
        self.assertEqual({l["id"]: l["ligada"] for l in v["listas"] if l["id"] in ("saldo", "faturas", "agenda", "luzes", "q1", "aseguir")},
                         {"saldo": False, "faturas": True, "agenda": True, "luzes": True, "q1": False, "aseguir": True})
        self.assertTrue(all(l["ligada"] for l in q["listas"] if l["id"] in ("saldo", "q1")), "o guardado não muda")
        with self.assertRaisesRegex(ValueError, "Esconder com visita"):
            Q.conferir({"listas": [{"pronta": "saldo", "some_visita": "sim"}]})

    def test_a_agenda_sem_os_remedios_e_as_contas(self):
        r = Q.agora_com_visita(AGENDA)["cronologia"]
        self.assertEqual(([x["texto"] for x in r["linhas"]], r["total"]), (["Arrumar a cama", "Aula do Davi"], 10))
        self.assertEqual(len(AGENDA["cronologia"]["linhas"]), 4, "a leitura guardada fica inteira")
        self.assertEqual((Q.agora_com_visita(None), Q.agora_com_visita({"gerencia": {}})), (None, {"gerencia": {}}))


class NoServidor(Base):
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        self.cronologia("1.252.0")
        for nome, valor in (("quadro_apps", lambda *a, **k: dict(AGENDA)), ("quadro_desligado", lambda *a, **k: False),
                            ("quadro_estados", lambda: ([{"entity_id": "sensor.cofre", "state": "7", "attributes": {}}, {"entity_id": "light.sala", "state": "on", "attributes": {"friendly_name": "Sala"}}], {}))):
            p = mock.patch.object(S, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        S.salvar_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": LISTAS}})

    def cronologia(self, versao):
        with open(os.path.join(S.SHARE_DIR, "cronologia", "integracao.json"), "w", encoding="utf-8") as f:
            json.dump({"app": "cronologia", "nome": "CronologIA", "versao": versao, "tela": "/api/hassio_ingress/AbC123_-xyz"}, f)

    def quadros(self):
        r = json.loads(pedir_url(self.url + "/api/quadro", cab=self.CAB)[1])
        return r["visita"], {p["id"]: p for p in r["paginas"]}

    def test_liga_esconde_e_volta_a_meia_noite(self):
        self.assertEqual(S.estado()["visita"], {"ligada": False, "agora": False, "pode": True})
        with self.assertRaisesRegex(ValueError, "Ligue antes a Visita em casa"):
            S.salvar_config({"visita": True})
        S.salvar_config({"visita_on": True})
        v, p = self.quadros()
        self.assertEqual((v, "q1" in p, [x["nome"] for x in p["agenda"]["linhas"]][:2]), (False, True, ["Remédio X", "Conta de luz"]))
        S.salvar_config({"visita": True})
        v, p = self.quadros()
        self.assertEqual((v, "q1" in p, "saldo" in p, "luzes" in p, "aseguir" in p), (True, False, False, True, True))
        self.assertEqual([x["nome"] for x in p["agenda"]["linhas"]], ["Arrumar a cama", "Aula do Davi"])
        self.assertTrue(S.estado()["visita"]["agora"])
        with mock.patch.object(S, "datetime", mock.Mock(wraps=datetime, now=lambda *a: datetime(2099, 1, 1, 0, 1))):
            self.assertFalse(S.visita_agora(S.ler_config()), "passou da meia-noite")
        S.salvar_config({"visita": False})
        self.assertFalse(self.quadros()[0])
        for ruim in ({"visita": "sim"}, {"visita_on": 1}):
            with self.assertRaisesRegex(ValueError, "Ligado ou desligado"):
                S.salvar_config(ruim)
        # desligar a opção também acaba com a visita
        S.salvar_config({"visita": True})
        S.salvar_config({"visita_on": False})
        self.assertFalse(S.estado()["visita"]["agora"])
        self.cronologia("1.251.0")
        self.assertFalse(S.estado()["visita"]["pode"], "o botão é da CronologIA 1.252.0")

    def test_as_ferramentas(self):
        with self.assertRaisesRegex(ValueError, "Ligue antes a Visita em casa"):
            S.mudar_opcoes({"com_visita": True})
        r = S.mudar_opcoes({"visita_em_casa": True, "com_visita": True})
        self.assertIn("a Visita em casa ligada; com visita: o dinheiro, os remédios e as contas saíram da Tela cheia até a meia-noite", r)
        o = json.loads(S.texto_opcoes())
        self.assertEqual((o["visita_em_casa"], o["com_visita"]), (True, True))
        self.assertIn("sem visita", S.mudar_opcoes({"com_visita": False}))
        q, txt = Q.mudar(S.ler_config()["quadro"], {"lista": "Luzes acesas", "some_com_visita": True}, [])
        self.assertIn("«Luzes acesas» sai com a visita", txt)
        self.assertTrue(next(l for l in q["listas"] if l["id"] == "luzes")["some_visita"])
        self.assertIn("«Luzes acesas» fica com a visita", Q.mudar(q, {"lista": "Luzes acesas", "some_com_visita": False}, [])[1])
        with self.assertRaisesRegex(ValueError, "Falta a lista"):
            Q.mudar(q, {"some_com_visita": True}, [])


class NaTela(Tela166):
    foto, cabe = CasaEmDia.foto, CasaEmDia.cabe
    cronologia = NoServidor.cronologia

    def setUp(self):
        super().setUp()
        self.publicar_app()
        os.makedirs(os.path.join(S.SHARE_DIR, "cronologia"), exist_ok=True)
        self.cronologia("1.252.0")
        for nome, valor in (("quadro_apps", lambda *a, **k: dict(AGENDA)), ("quadro_desligado", lambda *a, **k: False)):
            p = mock.patch.object(S, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        S.salvar_config({"cheia": True, "quadros_on": True, "quadro": {"ligado": True, "listas": LISTAS[:3]}})

    def painel(self):
        return next(f for f in self.pg.frames if "painel=1" in f.url)

    def test_a_chave_o_botao_e_o_quadro(self):
        self.abrir(largura=1440, altura=900)
        self.pg.route("**/api/hassio_ingress/**", lambda r: r.fulfill(body=PAINEL, content_type="text/html"))
        self.pg.add_init_script("Element.prototype.requestFullscreen = function () { return Promise.resolve(); };")
        self.recarregar()
        # desligada de início: o painel não recebe nada da visita
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_selector("body.cheia #painel", state="attached")
        self.pg.wait_for_function("() => document.querySelector('#painel').contentWindow.__b")
        fr = self.painel()
        self.assertNotIn("visita", fr.evaluate("__c.at(-1)"))
        self.pg.evaluate("document.querySelector('#painel').contentDocument.querySelector('#v').click()")
        self.pg.wait_for_timeout(300)
        self.assertFalse(S.ler_config()["visita"])
        self.pg.keyboard.press("Escape")
        self.pg.wait_for_selector("body:not(.cheia)")
        self.ir("opcoes", "opcoes")
        sw = self.pg.locator("#visita-op .sw")
        self.assertEqual((sw.get_attribute("aria-checked"), sw.get_attribute("aria-label")), ("false", "Visita em casa"))
        sw.click()
        self.pg.wait_for_selector('#visita-op .sw[aria-checked="true"]')
        self.assertTrue(S.ler_config()["visita_on"])
        self.ate("#tela-cheia")
        self.foto("181-opcoes-1440")
        # a janela do quadro: o Saldo já sai; as Luzes, só se a pessoa quiser
        self.ir("quadros")
        for pid, antes in (("saldo", "true"), ("luzes", "false")):
            self.pg.click(f'[data-a="qd-editar"][data-v="{pid}"]')
            self.pg.wait_for_selector("#qd-visita")
            self.assertEqual(self.pg.get_attribute("#qd-visita .sw", "aria-checked"), antes, pid)
            if pid == "luzes":
                self.pg.click("#qd-visita .sw")
                self.pg.wait_for_selector('#qd-visita .sw[aria-checked="true"]')
                self.ate("#qd-visita")
                self.foto("181-quadro-1440")
                self.pg.click('#qd-acoes [data-a="qd-salvar"]')
            else:
                self.pg.keyboard.press("Escape")
            self.pg.wait_for_selector("#qd-visita", state="detached")
        self.assertTrue(next(l for l in S.ler_config()["quadro"]["listas"] if l["id"] == "luzes")["some_visita"])
        # na Tela cheia: o toque esconde, a Conversa recolhe, e outro toque traz de volta
        self.pg.click('#lado [data-a="lado-ir"] >> nth=0')
        self.recarregar()
        self.pg.click('[data-a="cheia"]')
        self.pg.wait_for_function("() => { const w = document.querySelector('#painel') && document.querySelector('#painel').contentWindow; return w && w.__b && w.__b.dir_meio; }")
        fr = self.painel()
        self.assertFalse(fr.evaluate("__c.at(-1).visita"))
        fr.click("#c")
        self.pg.wait_for_selector("body.cheia:not(.recolhida)", state="attached")
        self.pg.evaluate("document.querySelector('#painel').contentDocument.querySelector('#v').click()")
        fr.wait_for_function("() => __c.at(-1).visita === true && __b.dir_meio && __b.dir_meio.linhas.length === 2 && !__b.dir_baixo")
        self.pg.wait_for_selector("body.cheia.recolhida", state="attached")
        self.assertEqual(fr.evaluate("__b.dir_meio.linhas.map(l => l.nome)"), ["Arrumar a cama", "Aula do Davi"])
        self.assertIn("voltam à meia-noite", self.pg.locator("#toast, .toast").first.inner_text())
        # deu meia-noite (ou outra tela tocou): o painel fica sabendo na leitura seguinte
        S.salvar_config({"visita": False})
        fr.wait_for_function("() => __c.at(-1).visita === false", timeout=25000)

    def ate(self, sel):
        """Rola até o elemento que está na tela agora (ela se redesenha quando o estado chega) e espera a animação dela acabar."""
        self.pg.wait_for_function("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); return !!e; }", arg=sel)
        self.pg.wait_for_timeout(350)

    def test_no_celular_cabe(self):
        S.salvar_config({"visita_on": True})
        for larg in (390, 320):
            with self.subTest(largura=larg):
                self.abrir(largura=larg, altura=800)
                self.ir("opcoes", "opcoes")
                self.ate("#visita-op")
                self.cabe()
                self.foto(f"181-opcoes-{larg}")

    def test_com_a_cronologia_de_antes_nao_aparece(self):
        self.cronologia("1.251.0")
        self.abrir(largura=1280, altura=860)
        self.ir("opcoes", "opcoes")
        self.pg.wait_for_selector("#cheia-chave")
        self.assertEqual(self.pg.locator("#visita-op").count(), 0)


for _n in [n for n in dir(Tela166) if n.startswith("test_")]:  # só o preparo dela; os testes rodam lá
    setattr(NaTela, _n, None)
del Tela166
del Base
