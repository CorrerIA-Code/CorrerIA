"""«Adicionar pelo CorrerIA», o servidor: o correria.json leva o `tela` (o endereço da tela no navegador, dentro do Home Assistant, do cabeçalho
X-Ingress-Path que o ingress manda a cada pedido da tela; guardado em /data/tela.txt) e os `novos` (o que dá para criar aqui pela janela de
cadastro, na ordem do +). A janela em si (?novo=<tipo>&janela=1) e o caminho /novo/<tipo> estão no tests/test_screen_new_item.py. Dados inventados."""
import json
import os
import re
import stat
import time
import unittest
import unittest.mock as mock

from tests.base import import_server, screen_source, Server

S = import_server()

NEW_ONES = [("despesa", "Despesa", "receipt"), ("receita", "Recebimento", "banknote"), ("aporte", "Aporte", "piggy-bank"),
         ("investimento", "Investimento", "trending-up"), ("fixo", "Fixo", "repeat"), ("banco", "Banco", "landmark"),
         ("beneficio", "Benefício", "gift"), ("oportunidade", "Oportunidade", "target"), ("categoria", "Categoria", "tag")]
ANA_SCREEN = "/api/hassio_ingress/AnaCasa_123-xyz"
NEW_SCREEN = "/api/hassio_ingress/BetoCasa_987-abc"


class TestCorreriaJson(unittest.TestCase):
    """O servidor de verdade num processo: os pedidos da tela com o cabeçalho do ingress e o arquivo que o CorrerIA lê."""

    def setUp(self):
        self.s = Server()
        self.addCleanup(self.s.stop)
        self.file = os.path.join(self.s.dirs["share"], "correria.json")
        self.screen_txt = os.path.join(self.s.dirs["data"], "tela.txt")

    def enable(self, correria=True, ia=True):
        _, _, d = self.s.get("/api/state")
        d["ajustes"].update(correria=correria, ia=ia)
        st, _, _ = self.s.put("/api/state", d)
        self.assertEqual(st, 200)

    def was_published(self):
        with open(self.file, encoding="utf-8") as f:
            return json.load(f)

    def from_screen(self, full_path, ingress):
        return self.s.get(full_path, header_map={"X-Ingress-Path": ingress})

    def test_novos_na_ordem_do_mais_e_sem_tela_antes_de_abrir(self):
        self.enable()
        p = self.was_published()
        self.assertEqual([(n["tipo"], n["nome"], n["ic"]) for n in p["novos"]], NEW_ONES, "o que o + cria, na ordem dele")
        self.assertNotIn("tela", p, "o app ainda não foi aberto pelo Home Assistant: sem a chave")
        self.assertFalse(os.path.exists(self.screen_txt))

    def test_os_novos_no_formato_do_contrato(self):
        self.enable()
        new_ones = self.was_published()["novos"]
        self.assertLessEqual(len(new_ones), 12)
        self.assertEqual(len({n["tipo"] for n in new_ones}), len(new_ones), "nenhum tipo repetido")
        for n in new_ones:
            self.assertRegex(n["tipo"], r"^[a-z_]{1,20}$")
            self.assertTrue(0 < len(n["nome"]) <= 30 and "\n" not in n["nome"])
            self.assertRegex(n["ic"], r"^[a-z0-9-]{1,30}$")

    def test_nenhum_novo_depende_de_uma_opcao(self):
        self.enable(ia=False)
        without_ai = self.was_published()["novos"]
        _, _, d = self.s.get("/api/state")
        d["ajustes"].update(ia=True, bens=False, dicas=False, integracao=False)
        self.assertEqual(self.s.put("/api/state", d)[0], 200)
        self.assertEqual(self.was_published()["novos"], without_ai, "Despesa, Recebimento, Aporte… não somem com a IA, os Bens ou o CronologIA")
        self.assertEqual(len(without_ai), len(NEW_ONES))

    def test_o_endereco_da_tela_vem_do_ingress(self):
        self.enable()
        st, _, _ = self.from_screen("/api/rev", ANA_SCREEN + "/")
        self.assertEqual(st, 200)
        self.assertEqual(self.was_published()["tela"], ANA_SCREEN, "sem a barra do fim")
        with open(self.screen_txt, encoding="utf-8") as f:
            self.assertEqual(f.read(), ANA_SCREEN, "guardado para depois de reiniciar")
        if os.name != "nt":  # o Windows não guarda o 600
            self.assertEqual(stat.S_IMODE(os.stat(self.screen_txt).st_mode), 0o600)
        p = self.was_published()
        self.assertEqual((p["chave"], p["ferramentas"], len(p["novos"])), (p["chave"], "/api/integracao/ferramentas", len(NEW_ONES)), "o resto continua")

    def test_so_grava_de_novo_quando_muda(self):
        self.enable()
        self.from_screen("/api/state", ANA_SCREEN)
        # o que o ligar ainda grava em segundo plano termina antes da conta (no GitHub, uma gravação chegou 1 ms depois)
        before, end = None, time.time() + 3
        while time.time() < end and before != os.stat(self.file).st_mtime_ns:
            before = os.stat(self.file).st_mtime_ns
            time.sleep(0.2)
        self.from_screen("/api/rev", ANA_SCREEN)
        self.from_screen("/", ANA_SCREEN)
        self.assertEqual(os.stat(self.file).st_mtime_ns, before, "o mesmo endereço: nada a gravar")
        self.from_screen("/api/rev", NEW_SCREEN)
        self.assertEqual(self.was_published()["tela"], NEW_SCREEN, "o token do ingress mudou: o CorrerIA fica sabendo")
        with open(self.screen_txt, encoding="utf-8") as f:
            self.assertEqual(f.read(), NEW_SCREEN)

    def test_cabecalho_que_nao_e_do_ingress_nao_conta(self):
        self.enable()
        for bad in ("/api/hassio_ingress/curto", "/api/hassio_ingress/../../etc/passwd", "/outra/coisa/AnaCasa_123",
                     "https://exemplo.com/api/hassio_ingress/AnaCasa_123", "/api/hassio_ingress/Ana Casa 123", ""):
            self.from_screen("/api/rev", bad)
        self.assertNotIn("tela", self.was_published())
        self.assertFalse(os.path.exists(self.screen_txt))

    def test_os_outros_apps_nao_mudam_o_endereco(self):
        """As rotas das integrações chegam pela rede dos apps, não pelo ingress: um cabeçalho ali não vale."""
        self.enable(ia=False)
        self.from_screen("/api/rev", ANA_SCREEN)
        hdr = {"Authorization": f"Bearer {self.was_published()['chave']}", "X-App": "CorrerIA", "X-Ingress-Path": NEW_SCREEN}
        st, _, _ = self.s.get("/api/integracao/ferramentas", header_map=hdr)
        self.assertEqual(st, 200)
        self.assertEqual(self.was_published()["tela"], ANA_SCREEN)

    def test_desligado_guarda_e_publica_ao_ligar(self):
        self.enable(False)
        self.from_screen("/api/rev", ANA_SCREEN)
        self.assertFalse(os.path.exists(self.file), "CorrerIA desligado: sem o arquivo")
        with open(self.screen_txt, encoding="utf-8") as f:
            self.assertEqual(f.read(), ANA_SCREEN, "o endereço fica guardado")
        self.enable(True, ia=False)
        p = self.was_published()
        self.assertEqual((p["tela"], [n["tipo"] for n in p["novos"]]), (ANA_SCREEN, [n[0] for n in NEW_ONES]))
        self.enable(False)
        self.assertFalse(os.path.exists(self.file))


class TestAfterRestart(unittest.TestCase):
    """O endereço guardado em /data/tela.txt vale depois de reiniciar (o _screen_read, na subida do servidor)."""

    def setUp(self):
        self.addCleanup(lambda: os.path.exists(S.SCREEN_PATH) and os.remove(S.SCREEN_PATH))
        self.addCleanup(S.SCREEN.update, v=S.SCREEN["v"])

    def write_out(self, t):
        with open(S.SCREEN_PATH, "w", encoding="utf-8") as f:
            f.write(t)

    def test_le_o_guardado(self):
        self.write_out(ANA_SCREEN + "\n")
        self.assertEqual(S._screen_read(), ANA_SCREEN)

    def test_sem_arquivo_ou_estragado(self):
        if os.path.exists(S.SCREEN_PATH):
            os.remove(S.SCREEN_PATH)
        self.assertEqual(S._screen_read(), "")
        self.write_out("/api/outra-coisa/123456789")
        self.assertEqual(S._screen_read(), "", "o que não é um endereço do ingress fica de fora")

    def test_o_cabecalho_novo_do_home_assistant(self):
        """O X-Forwarded-Prefix (só ele no Home Assistant 2027.12) vale quando o X-Ingress-Path não vem."""
        before = S.SCREEN["v"]
        self.addCleanup(lambda: S.SCREEN.update(v=before))
        S.SCREEN["v"] = ""
        self.assertTrue(S.note_screen({"X-Forwarded-Prefix": ANA_SCREEN + "/"}))
        self.assertEqual(S.SCREEN["v"], ANA_SCREEN)
        self.assertFalse(S.note_screen({"X-Ingress-Path": ANA_SCREEN, "X-Forwarded-Prefix": NEW_SCREEN}), "com os dois, o de sempre")
        self.assertFalse(S.note_screen({"X-Forwarded-Prefix": "/outro"}))

    def test_nao_consegue_guardar_e_segue(self):
        """Sem conseguir gravar o tela.txt (a pasta virou outra coisa), o pedido da tela segue e o endereço vale até reiniciar."""
        notices = []
        orig_log, orig_file = S.log, S.SCREEN_PATH
        S.log = lambda *a: notices.append(" ".join(map(str, a)))
        S.SCREEN_PATH = os.path.join(S.DATA_DIR, "nao-existe", "tela.txt")
        try:
            S.SCREEN["v"] = ""
            self.assertTrue(S.note_screen({"X-Ingress-Path": ANA_SCREEN}))
            self.assertEqual(S.SCREEN["v"], ANA_SCREEN)
            self.assertFalse(S.note_screen({"X-Ingress-Path": ANA_SCREEN}), "o mesmo de novo: nada")
        finally:
            S.log, S.SCREEN_PATH = orig_log, orig_file
        self.assertTrue(any(a.startswith("Não guardei o endereço da tela") for a in notices), notices)

    def test_correria_json_que_falha_nao_derruba_o_pedido(self):
        notices = []
        orig_log, orig_pub = S.log, S.publish_to_correria
        S.log = lambda *a: notices.append(" ".join(map(str, a)))

        def line_break(d=None):
            raise RuntimeError("disco cheio")
        S.publish_to_correria = line_break
        try:
            with S.LOCK:
                d = S.load()
                d["ajustes"]["correria"] = True
                S.save(d, version=False)
            S.SCREEN["v"] = ""
            self.assertTrue(S.note_screen({"X-Ingress-Path": NEW_SCREEN}))
        finally:
            S.log, S.publish_to_correria = orig_log, orig_pub
            with S.LOCK:
                d = S.load()
                d["ajustes"]["correria"] = False
                S.save(d, version=False)
        self.assertIn("CorrerIA: não gravei o endereço da tela: disco cheio", notices)


class TestScreenKinds(unittest.TestCase):
    def test_os_mesmos_tipos_no_app_js(self):
        """O NOVOS do app.js (como cada janela abre) tem os tipos do correria.json, na mesma ordem (o tests/test_screen_new_item.py
        abre cada um)."""
        source = screen_source()
        block = source.split("const NEW_ONES = {", 1)[1].split("\n};", 1)[0]
        self.assertEqual(re.findall(r"^  ([a-z_]+): \[", block, re.M), [n["tipo"] for n in S.NEW_ONES] + [S.NEW_HOURS["tipo"]])


class TestPublishCurrentState(unittest.TestCase):
    """A rotina lia o estado, demorava e gravava o
    arquivo com o de antes por cima do que o Salvar tinha acabado de gravar; quem publica lê o que está gravado na hora."""

    def write(self, **aj):
        d = S.empty()
        d["ajustes"].update(aj)
        S.save(d, version=False)
        return S.load()

    def test_a_rotina_com_o_estado_de_antes_nao_apaga_o_arquivo(self):
        self.addCleanup(lambda: (self.write(), S.publish_to_correria(), S.publish_integration()))
        stale = self.write(correria=False, integracao=False)
        S.publish_to_correria(stale)
        S.publish_integration(stale)
        self.assertFalse(os.path.exists(S.CORRERIA.share_file))
        new_item = self.write(correria=True, integracao=True)  # o Salvar da tela, enquanto a rotina ainda está com o de antes
        S.publish_to_correria(new_item)
        S.publish_to_correria(stale)  # a rotina, que tinha lido antes do Salvar
        S.publish_integration(stale)
        self.assertTrue(os.path.isfile(S.CORRERIA.share_file), "o correria.json fica")
        self.assertTrue(os.path.isfile(S.CONNECTION.share_file), "o integracao.json também")

    def test_a_taxa_de_um_bem_mudada_pela_conversa_vai_na_hora(self):
        """Esperava a rotina, até 15 minutos, e o InventarIA mostrava outro Valor de hoje; e o tipo de bem criado lá era recusado («Tipo de bem não
        encontrado»)."""
        self.addCleanup(lambda: (self.write(), S.publish_to_correria(), S.publish_integration()))
        S.publish_integration(self.write(correria=True, integracao=True))
        from_over_there = {"ok": True, "todas": [{"id": "instrumentos", "nome": "Instrumentos", "taxa": 10}, {"id": "veiculos", "nome": "Carros", "taxa": 15}]}
        uses = lambda **a: S.use_tool({"nome": "depreciacao", "argumentos": a})["texto"]  # noqa: E731
        with mock.patch.object(S, "assets_state", return_value=from_over_there):
            with self.assertRaisesRegex(S.ToolError, r"Barcos. Os de agora: .*Carros \(15% ao ano\).*Instrumentos \(10% ao ano\)"):
                uses(categoria="Barcos", taxa=5)
            self.assertEqual(uses(categoria="Instrumentos", taxa=4), "Instrumentos: perde 4% por ano.")
            self.assertEqual(uses(categoria="Carros", taxa=12), "Carros: perde 12% por ano.")
        with open(S.CONNECTION.share_file, encoding="utf-8") as f:
            dep = json.load(f)["depreciacao"]
        self.assertEqual((dep["instrumentos"], dep["veiculos"]), (4, 12))
        with mock.patch.object(S, "assets_state", return_value={"ok": False, "motivo": "O InventarIA não respondeu."}):
            self.assertEqual(uses(categoria="veículos", taxa=15), "Veículos: perde 15% por ano.", "sem ele, os de costume")


if __name__ == "__main__":
    unittest.main()
