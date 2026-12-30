"""A tela da 1.168.0, com o servidor de verdade: o Mapa da Tela cheia no alto da tela Quadros e o quadro pronto «InventarIA: por fazer». Quadros,
notas e novidades inventados."""
import json
import os
import unittest
from http.server import ThreadingHTTPServer
import unittest.mock as mock

from tests.screen_ruler import Ruler
from tests.test_screen_states import Base, S

COLS = ["esq", "meio", "dir"]
ROWS = ["cima", "meio", "baixo"]


def publish(app, name, version, file="integracao.json", **more):
    os.makedirs(os.path.join(S.SHARE_DIR, app), exist_ok=True)
    with open(os.path.join(S.SHARE_DIR, app, file), "w", encoding="utf-8") as f:
        json.dump({"app": app, "nome": name, "versao": version, "tela": "/api/hassio_ingress/AbC123_-xyz", **more}, f)


class CityMap(Base):
    """CO-R01: com os blocos da Tela cheia (a CronologIA 1.145.0 ou mais nova desenha o painel)."""
    @classmethod
    def setUpClass(cls):
        # com a fila do servidor do app: a régua abre três larguras juntas, e a de 5 do Python recusa conexão no Windows
        with mock.patch.object(ThreadingHTTPServer, "request_queue_size", S.Server.request_queue_size):
            super().setUpClass()

    def board(self, *all_lists, swaps=None):
        """Os quadros da casa: (id, o nome, o pronto, o bloco[, ligada])."""
        S.save_config({"quadro": {"ligado": True, "listas": [{"id": l[0], "nome": l[1], "pronta": l[2], "bloco": l[3], "ligada": l[4] if len(l) > 4 else True} for l in all_lists]}})

    def go_to_boards(self):
        """Pelo Mais do alto (no celular) ou pela barra do lado (no computador)."""
        self.pg.locator('#sidebar [data-a="lado-ir"][data-v="mais"], .header-bts [data-a="mais"]').locator("visible=true").first.click()
        self.pg.click('.more-list [data-a="tela-quadros"]')
        self.pg.wait_for_selector("#board-lists")

    def map_data(self):
        """{bloco: (a coluna, a primeira e a última linha onde está o desenho dele, os nomes)}, medido na tela."""
        j = self.pg.evaluate("""() => { const m = document.querySelector('.board-map'), M = m.getBoundingClientRect(), vao = parseFloat(getComputedStyle(m).columnGap);
            const l = (M.width - 2 * vao) / 3 + vao, a = (M.height - 2 * vao) / 3 + vao;
            return [...m.children].map(b => { const r = b.getBoundingClientRect();
                return [b.dataset.v, Math.round((r.left - M.left) / l), Math.round((r.top - M.top) / a), Math.round((r.bottom - M.top) / a) - 1, [...b.children].map(s => s.textContent)]; }); }""")
        return {b: (COLS[c], src, until, names) for b, c, src, until, names in j}

    def test_cada_lugar_com_o_nome_do_que_esta_nele(self):
        """Os quadros de início: três lugares na esquerda; no meio, as Tarefas do dia ficam com o Centro, vazio; a folha do
        MemorIA ocupa a coluna da direita inteira, como na Tela cheia."""
        publish("cronologia", "CronologIA", "1.145.0")
        for wid in (390, 320, 1280):
            self.open_(width=wid)
            self.go_to_boards()
            self.assertEqual(self.map_data(), {
                "esq_cima": ("esq", 0, 0, ["A seguir"]), "esq_meio": ("esq", 1, 1, ["Depois"]), "esq_baixo": ("esq", 2, 2, ["Tempo", "Energia agora", "Energia por cômodo"]),
                "meio_cima": ("meio", 0, 1, ["Tarefas do dia"]), "meio_baixo": ("meio", 2, 2, ["Placar"]), "dir_cima": ("dir", 0, 2, ["Folha do MemorIA"])}, wid)
            self.assertEqual(self.pg.locator(".board-place").evaluate_all("bs => bs.map(b => b.getAttribute('aria-label'))"),
                             ["Superior esquerdo: A seguir", "No alto, no meio e Centro: Tarefas do dia", "Superior direito, Meio direito e Inferior direito: Folha do MemorIA",
                              "Meio esquerdo: Depois", "Inferior esquerdo: Tempo, Energia agora e Energia por cômodo", "Embaixo, no meio: Placar"], "na ordem das linhas")
            # o primeiro cartão, na largura toda; nada passa da tela, e cada lugar dá para tocar
            cx = self.pg.evaluate("""() => { const q = s => document.querySelector(s).getBoundingClientRect(), m = q('#qd-mapa'), l = q('#board-lists');
                return { largura: Math.round(m.width - l.width), alto: Math.round(m.top - l.top), passa: document.documentElement.scrollWidth > innerWidth,
                    menor: Math.min(...[...document.querySelectorAll('.board-place')].map(b => Math.min(b.getBoundingClientRect().height, b.getBoundingClientRect().width))) }; }""")
            self.assertEqual((cx["largura"], cx["alto"], cx["passa"]), (0, 0, False), wid)
            self.assertGreaterEqual(cx["menor"], 60, wid)
            if wid == 320:  # o nome que não cabe acaba em «…», sem quebrar no meio; um nome só usa duas linhas
                end = self.pg.evaluate("""() => [...document.querySelectorAll('.board-place > span')].filter(s => s.scrollWidth > s.clientWidth).map(s => [s.textContent, getComputedStyle(s).textOverflow])""")
                self.assertEqual(end, [["Energia por cômodo", "ellipsis"]])
                self.contrast(".board-place > span")
            self.pg.close()
        # «Acontecendo agora» a 320 px: duas linhas, sem partir a palavra
        self.board(("agora", "Acontecendo agora", "agora", "meio_meio"), *((i, i, i, "esq_cima", False) for i in ("tempo", "energia", "comodos", "aseguir", "depois", "tarefasdia", "folha", "placar")))
        self.open_(width=320)
        self.go_to_boards()
        self.assertEqual(self.pg.evaluate("""async () => { await document.fonts.ready;  // com a letra reserva, mais larga, a palavra se partia
            const n = [...document.querySelector('.board-place[data-v="meio_meio"] > span').childNodes].find(x => x.nodeType === 3), r = document.createRange();
            return n.textContent.split(' ').map(p => { const i = n.textContent.indexOf(p); r.setStart(n, i); r.setEnd(n, i + p.length); return [p, r.getClientRects().length]; }); }"""),
                         [["Acontecendo", 1], ["agora", 1]])

    def test_o_lugar_vazio_fica_com_o_vizinho(self):
        """A folha do MemorIA primeiro (ela enche a coluna), senão o de cima, ou o de baixo quando não há nenhum em cima; numa
        coluna sem nada, os três lugares vazios, que também levam ao cartão."""
        publish("cronologia", "CronologIA", "1.145.0")
        cases = [
            ([("aseguir", "A seguir", "aseguir", "esq_meio"), ("placar", "Placar", "placar", "meio_cima"), ("folha", "Folha do MemorIA", "folha", "meio_baixo")],
             {"esq_meio": ("esq", 0, 2, 1), "meio_cima": ("meio", 0, 0, 1), "meio_baixo": ("meio", 1, 2, 1), "dir_cima": ("dir", 0, 0, 0), "dir_meio": ("dir", 1, 1, 0), "dir_baixo": ("dir", 2, 2, 0)}),
            ([("folha", "Folha do MemorIA", "folha", "esq_cima"), ("q1", "Luzes", "luzes", "esq_baixo"), ("q2", "Portas", "aberturas", "meio_meio"), ("q3", "Tarefas", "tarefas", "meio_baixo"), ("q4", "Baterias", "baterias", "dir_baixo")],
             {"esq_cima": ("esq", 0, 1, 1), "esq_baixo": ("esq", 2, 2, 1), "meio_meio": ("meio", 0, 1, 1), "meio_baixo": ("meio", 2, 2, 1), "dir_baixo": ("dir", 0, 2, 1)})]
        self.open_()
        for all_lists, wants in cases:
            outside = [(i, i, i, "esq_cima", False) for i in ("tempo", "energia", "comodos", "aseguir", "depois", "tarefasdia", "agora", "folha", "placar") if i not in {l[0] for l in all_lists}]
            self.board(*all_lists, *outside)
            self.reload()
            self.pg.wait_for_selector("#ch-txt")
            self.go_to_boards()
            self.assertEqual({b: (*v[:3], len(v[3])) for b, v in self.map_data().items()}, wants)
        self.assertEqual(self.pg.locator(".board-place.empty-text").count(), 0)

    def test_as_chaves_e_os_que_nao_cabem(self):
        """O desenho acompanha a chave de cada quadro e o app desligado; com mais de três nomes num lugar, dois e «mais N»."""
        publish("cronologia", "CronologIA", "1.145.0")
        self.board(("tempo", "Tempo", "tempo", "esq_cima"), ("energia", "Energia agora", "energia", "esq_cima"), ("comodos", "Energia por cômodo", "comodos", "esq_cima"),
                    ("clima", "Clima da casa", "clima", "esq_cima"), ("folha", "Folha do MemorIA", "folha", "dir_cima"), ("contas", "Contas", "contas", "dir_baixo"),
                    *((i, i, i, "meio_cima", False) for i in ("aseguir", "depois", "tarefasdia", "agora", "placar")))
        def without_gerencia(e):
            next(m for m in e["quadro"]["modelos"] if m["tipo"] == "contas").update(disponivel=False, porque="Módulo desligado: o GerencIA sem o CorrerIA ligado.")
        self.open_(before=lambda pg: self.replace("**/api/estado", without_gerencia, pg))
        self.go_to_boards()
        self.assertEqual(self.map_data()["esq_cima"], ("esq", 0, 2, ["Tempo", "Energia agora", "Energia por cômodo", "Clima da casa"]), "três lugares cabem nove nomes")
        self.assertEqual(self.map_data()["dir_cima"][:3], ("dir", 0, 2), "o quadro de um app que não está ligado aqui não conta")
        self.assertEqual([self.map_data()[b][3] for b in ("meio_cima", "meio_meio", "meio_baixo")], [[], [], []])
        self.pg.click('[data-a="qd-lista"][data-v="placar"]')
        self.pg.wait_for_selector('.board-place[data-v="meio_cima"]:not(.empty-text)')
        self.assertEqual(self.map_data()["meio_cima"], ("meio", 0, 2, ["Placar"]))
        q = S.load_config()["quadro"]
        S.save_config({"quadro": dict(q, listas=[dict(l, bloco="esq_baixo", ligada=True) if l["id"] == "depois" else dict(l, bloco="esq_meio", ligada=True) if l["id"] == "aseguir" else l for l in q["listas"]])})
        self.reload()
        self.pg.wait_for_selector("#ch-txt")
        self.go_to_boards()
        self.assertEqual(self.map_data()["esq_cima"], ("esq", 0, 0, ["Tempo", "Energia agora", "mais 2"]))
        self.assertEqual(self.pg.get_attribute('.board-place[data-v="esq_cima"]', "aria-label"), "Superior esquerdo: Tempo, Energia agora, Energia por cômodo e Clima da casa")
        self.contrast(".board-place-more")

    def test_o_toque_leva_ao_cartao(self):
        """O cartão do lugar abre (se estava fechado), vem para o alto da tela e fica com o foco no título; pelo teclado, as
        setas andam no desenho e o Tab segue."""
        publish("cronologia", "CronologIA", "1.145.0")
        for wid in (390, 1280):
            self.open_(width=wid)
            self.go_to_boards()
            self.pg.click("#qd-meio_cima > .rot")
            self.pg.wait_for_selector("#qd-meio_cima.folded")
            self.pg.evaluate("scrollTo(0, 0)")
            self.pg.click('.board-place[data-v="meio_cima"]')
            self.pg.wait_for_selector("#qd-meio_cima:not(.folded) .board-list")
            self.assertEqual(self.pg.evaluate("[document.activeElement.className, document.activeElement.parentElement.id]"), ["rot", "qd-meio_cima"])
            self.assertAlmostEqual(self.pg.evaluate("document.querySelector('#qd-meio_cima').getBoundingClientRect().top"), 12, delta=1, msg="logo abaixo do alto da tela")
            self.assertNotIn("qd-bloco-meio_cima", self.pg.evaluate("localStorage.getItem('correria-fechadas')"), "o aparelho lembra que ele abriu")
            self.pg.close()
        self.open_(width=1280)
        self.go_to_boards()
        self.pg.focus('.board-place[data-v="esq_cima"]')
        advances = lambda *ts: [(self.pg.keyboard.press(t), self.pg.evaluate("document.activeElement.dataset.v"))[1] for t in ts]  # noqa: E731
        self.assertEqual(advances("ArrowRight", "ArrowRight", "ArrowRight", "ArrowLeft", "ArrowDown", "ArrowLeft", "ArrowUp", "ArrowUp", "ArrowUp"),
                         ["meio_cima", "dir_cima", "dir_cima", "meio_cima", "meio_baixo", "esq_baixo", "esq_meio", "esq_cima", "esq_cima"], "ao vizinho na direção da seta")
        self.assertEqual(advances("ArrowDown", "ArrowRight"), ["esq_meio", "meio_cima"], "o que ocupa a linha do lado")
        self.assertEqual(self.pg.evaluate("document.documentElement.dataset.focus"), "teclado", "com o contorno do foco")
        self.pg.keyboard.press("Tab")
        self.assertFalse(self.pg.evaluate("!!document.activeElement.closest('.board-map')"), "o Tab não passa por cada lugar")
        self.pg.focus('.board-place[data-v="dir_cima"]')
        self.pg.keyboard.press("Enter")
        self.assertEqual(self.pg.evaluate("document.activeElement.parentElement.id"), "qd-dir_cima")

    def test_dobra_como_os_outros_e_some_ao_procurar(self):
        """O Fechar tudo e o Abrir tudo contam com o Mapa; procurando um quadro, só os cartões dos quadros."""
        publish("cronologia", "CronologIA", "1.145.0")
        self.open_()
        self.go_to_boards()
        self.assertEqual(self.pg.get_attribute("#qd-mapa > .rot", "aria-expanded"), "true")
        self.pg.click(".fold-all-button")
        self.pg.wait_for_selector("#qd-mapa.folded")
        self.assertEqual(self.pg.locator("#board-lists > .card:not(.folded)").count(), 0)
        self.pg.click("#qd-mapa > .rot")
        self.pg.wait_for_selector("#qd-mapa:not(.folded) .board-place")
        self.pg.wait_for_selector(".fold-all-button:has-text('Fechar tudo')")  # com o Mapa aberto, há o que fechar
        self.pg.click(".fold-all-button")
        self.pg.wait_for_selector("#qd-mapa.folded")
        self.pg.wait_for_selector(".fold-all-button:has-text('Abrir tudo')")
        self.pg.click(".fold-all-button")
        self.pg.wait_for_selector("#qd-mapa:not(.folded)")
        self.pg.fill("#search-quadros", "placar")
        self.assertFalse(self.pg.is_visible("#qd-mapa"))
        self.pg.fill("#search-quadros", "")
        self.assertTrue(self.pg.is_visible("#qd-mapa"))

    def test_a_regua_com_nomes_de_60_letras(self):
        """A régua da família na tela Quadros com o mapa (a de tests/test_screen_ruler.py não tem a Tela cheia): 320, 390 e 1280 px, nos dois temas."""
        publish("cronologia", "CronologIA", "1.145.0")
        self.board(("tempo", "Tempo", "tempo", "esq_cima"), ("energia", "Energia agora", "energia", "esq_cima"), ("clima", "Clima da casa", "clima", "esq_cima"), ("luzes", "Luzes", "luzes", "esq_cima"),
                    ("depois", "Depois", "depois", "esq_meio"), ("aseguir", "A seguir", "aseguir", "esq_baixo"), ("tarefasdia", "Tarefas do dia", "tarefasdia", "meio_cima"), ("placar", "Placar", "placar", "meio_baixo"),
                    *((i, i, i, "dir_cima", False) for i in ("comodos", "agora", "folha")))
        def screen(pg):
            pg.evaluate("() => { const C = window.CORRERIA_TESTE; C.S.tela = 'quadros'; C.render(); scrollTo(0, 0); }")
            pg.wait_for_selector(".board-place")
        errors = Ruler(self.url, [("Quadros com o Mapa", screen)], is_ready="#app .header-bts, #sidebar", outside=["Ana", "Beto"], error=False).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))

    def test_sem_a_tela_cheia_nao_ha_mapa(self):
        self.open_()  # sem a CronologIA, sem o painel: um cartão só, o dos Gráficos
        self.go_to_boards()
        self.assertEqual((self.pg.locator("#qd-mapa").count(), self.pg.locator("#quadro").count()), (0, 1))


class ToDo(Base):
    """CO-R50: o quadro pronto do InventarIA, na lista do Novo quadro e nos Gráficos."""
    NOW = {"linhas": [{"texto": "Mercado Sol", "detalhe": "nota por lançar · 24/12/2026", "tipo": "nota"}, {"texto": "Farmácia Lua", "detalhe": "nota por lançar", "tipo": "nota"},
                        {"texto": "Televisão", "detalhe": "novidade: som novo", "tipo": "novidade"}], "total": 3, "notas_por_lancar": 2, "novidades_para_ler": 1}

    def inventaria(self, version="1.215.0", **features):
        publish("inventario", "InventarIA", version, "correria.json", url=self.app.url, chave="chave-" + "x" * 30, rota="/api/integracao/conversa", **({"recursos": features} if features else {}))

    def new_board(self):
        self.boards()
        self.pg.click('[data-aqui="qd-nova"]')
        self.pg.wait_for_selector("#qd-editor #qd-pronto")

    def test_no_novo_quadro_e_nos_graficos(self):
        self.inventaria()
        self.open_()
        self.new_board()
        op = '#qd-pronto [data-a="qd-modelo"][data-v="por_fazer"]'
        group = self.pg.evaluate("s => { const b = document.querySelector(s); return b.closest('.rounds-app').querySelector('.rounds-app-h').innerText.trim(); }", op)
        self.assertEqual(group.split("\n")[0], "Compras", "no grupo do InventarIA, como os outros dele")
        self.assertEqual(self.pg.locator(op).inner_text().split("\n"), ["InventarIA: por fazer", "As notas por lançar e as novidades para ler."])
        self.pg.click(op)
        self.pg.click('#window [data-a="qd-salvar"]')
        self.notice("Quadro salvo")
        self.assertIn("por_fazer", [l["pronta"] for l in S.load_config()["quadro"]["listas"]])
        self.assertEqual(self.text('.board-list[data-qd="por_fazer"] .board-opener b'), "InventarIA: por fazer")
        # nos Gráficos, os dois números com os nomes; em dia, uma frase só
        for says, wants in ((self.NOW, ["2", "Notas por lançar", "Mercado Sol e Farmácia Lua", "1", "Novidades", "Televisão"]), ({"linhas": [], "total": 0}, ["Notas e novidades", "Em dia"])):
            S._now_cache.update(t=0.0, v=None)
            with mock.patch.object(S, "apps_board", lambda d=says: {"inventario": S.clear_now(d)}):
                self.reload()
                self.pg.wait_for_selector("#ch-txt")
                self.pg.click('.header-bts [data-a="mais"]')
                self.pg.click('.more-list [data-a="tela-agora"]')
                self.sees("#ag-por_fazer", "InventarIA: por fazer", *wants)
                self.assertEqual(sorted(t for t in self.pg.inner_text("#ag-por_fazer").split("\n") if t.strip()), sorted(["InventarIA: por fazer", *wants]))
                top_edge = self.pg.locator("#ag-por_fazer .vis-n-g").evaluate_all("ns => ns.map(n => Math.round(n.getBoundingClientRect().top))")
                self.assertEqual(len(set(top_edge)), 1, "os dois números na mesma altura, a 390 px")
                if len(top_edge) == 2:  # Também com um nome de duas linhas, e sem sobra embaixo
                    m = self.pg.evaluate("""() => { const q = [...document.querySelectorAll('#ag-por_fazer .vis-n')], cx = e => e.getBoundingClientRect();
                      q[0].querySelector('.vis-n-t > span').textContent = 'Notas do mercado e da farmácia por lançar';
                      const n = q.map(x => cx(x.querySelector('.vis-n-g')).top), c = q.map(x => cx(x)), r = document.createRange(); r.selectNodeContents(q[0].querySelector('.vis-n-t > span'));
                      return { linhas: Math.round(r.getBoundingClientRect().height / 18), dif: Math.abs(n[0] - n[1]), altura: Math.abs(c[0].height - c[1].height),
                        em_cima: Math.round(cx(q[0].querySelector('.vis-n-t')).top - c[0].top), embaixo: Math.round(Math.min(...q.map((x, i) => c[i].bottom - cx(x.querySelector('.vis-n-c')).bottom))) }; }""")
                    self.assertGreaterEqual(m["linhas"], 2, m)
                    self.assertLess(m["dif"], 1, m)
                    self.assertLess(m["altura"], 1, m)
                    self.assertLessEqual(abs(m["em_cima"] - m["embaixo"]), 2, m)

    def test_sem_os_numeros_nao_ha_o_que_escolher(self):
        for version, features in (("1.214.9", {}), ("1.222.0", {"areas": False, "consumiveis": False, "novidades": False})):
            self.inventaria(version, **features)
            self.open_()
            self.new_board()
            self.assertEqual(self.pg.locator('#qd-pronto [data-v="por_fazer"]').count(), 0, version)
            self.assertEqual(self.pg.locator('#qd-pronto [data-a="qd-modelo"][data-v="garantias"]').count(), 1, "os outros dele seguem na lista")
            self.pg.close()


if __name__ == "__main__":
    unittest.main()
