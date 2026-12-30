"""Em todas as janelas com botão embaixo, ele fica preso no fim da janela, à vista em qualquer ponto da rolagem (a régua é o tests/window_footer.py, igual nos 8
apps). O servidor é o de verdade, com os apps de mentira das rondas; Garagem, Cristaleira e os quadros são inventados. PE_FOTOS=<pasta> guarda a
foto de cada janela."""
import re
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests import test_rounds as R
from tests.base import screen_source
from tests.window_footer import Foot
from tests.test_screen_states import Base, S

ANA = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}


def go_to(pg, screen):
    """Da Conversa a uma tela, pelo Mais (no computador, pelo lado, quando ela está lá)."""
    pg.goto(pg.url.split("?")[0].split("#")[0])
    pg.wait_for_selector("#ch-txt")
    on_side = pg.locator(f'#sidebar [data-a="lado-ir"][data-v="{screen}"]')
    if on_side.count() and on_side.is_visible():
        return on_side.click()
    pg.locator('#sidebar [data-a="lado-ir"][data-v="mais"], .header-bts [data-a="mais"]').locator("visible=true").first.click()
    pg.click(f'.more-list [data-a="tela-{screen}"]')
    return None


def new_round(pg):
    go_to(pg, "rondas")
    pg.click('#app [data-aqui="rd-editar"]')
    pg.wait_for_selector("#rounds-actions .btn")


def edit(round_):
    def opens(pg):
        go_to(pg, "rondas")
        pg.click(f'#ronda-{round_} [data-a="rd-editar"]')
        pg.wait_for_selector("#rounds-actions .btn")
    return opens


def request_end(round_):
    """O Apagar da ronda da pessoa ou o Voltar ao original da pronta, com a pergunta no lugar dos botões."""
    def opens(pg):
        edit(round_)(pg)
        pg.click('[data-a="dados-pedir"][data-v="rd-fim"]')
        pg.wait_for_selector("#rounds-actions .data-confirm")
    return opens


def refused(pg):
    """O Salvar que o servidor recusa: o porquê fica em cima dele, dentro do pé."""
    pg.route("**/api/rondas/editor", lambda r: r.fulfill(status=400, json={"erro": "Escreva a pergunta da etapa Contas."}) if r.request.method == "POST" else r.continue_())
    edit("casa")(pg)
    pg.click('[data-a="rd-salvar"]')
    pg.wait_for_selector("#rounds-actions .rounds-error")
    pg.unroute("**/api/rondas/editor")


def new_board(pg):
    go_to(pg, "quadros")
    pg.click('#app [data-aqui="qd-nova"]')
    pg.wait_for_selector("#qd-acoes .btn")


def board(pg):
    go_to(pg, "quadros")
    pg.click('.board-list:has-text("Cristaleira") .board-opener')
    pg.wait_for_selector("#qd-acoes .btn")


def delete_board(pg):
    board(pg)
    pg.click('#qd-acoes [data-a="dados-pedir"]')
    pg.wait_for_selector("#qd-acoes .data-confirm")


def order(screen):
    def opens(pg):
        go_to(pg, screen)
        pg.wait_for_selector(".order-end")
        pg.click(".order-end")
        pg.wait_for_selector("#window .charts-back")
    return opens


def outside_backup(pg):
    """Os passos do backup que está só em casa, com o quadro Casa em dia dizendo isso."""
    row = {"nome": "Último backup", "valor": "hoje · Só em casa", "tom": "atrasado", "backup": {"tipo": "casa", "lugar": "", "motivo": ""}}
    pg.route("**/api/agora*", lambda r: r.fulfill(json={"apps": [], "em_dia": [], "paginas": [{"id": "c1", "titulo": "Casa em dia", "estilo": "proprio", "vis": "estado", "linhas": [row]}]}))
    go_to(pg, "agora")
    pg.click('[data-a="backup-fora"]')
    pg.wait_for_selector("#window .instructions")
    pg.unroute("**/api/agora*")


def parcel(pg):
    """A encomenda que chegou, com o Guardar no InventarIA."""
    pg.route("**/api/encomendas/comodos", lambda r: r.fulfill(json={"comodos": [{"id": "Sala", "nome": "Sala"}, {"id": "Cozinha", "nome": "Cozinha"}]}))
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.enc = { itens: [{ id: 'e1', nome: 'Fone de ouvido', loja: 'Loja Sol' }] }; S.encG = { id: 'e1', comodo: '', comodos: [{ id: 'Sala', nome: 'Sala' }, { id: 'Cozinha', nome: 'Cozinha' }] }; S.form['enc-nome'] = 'Fone de ouvido'; S.janela = 'enc-guardar'; render(); }")
    pg.wait_for_selector('#window [data-a="enc-guardar-ok"]')
    pg.unroute("**/api/encomendas/comodos")


def arrival(pg):
    """A chegada já criada, com o Apagar e o Salvar."""
    pg.route("**/api/chegadas", lambda r: r.fulfill(json={"on": True, "agenda": True, "pessoas": [{"id": "person.davi", "nome": "Davi", "tem": True}, {"id": "person.ana", "nome": "Ana", "tem": True}],
                                                         "lugares": [{"id": "zone.home", "nome": "Em casa"}, {"id": "zone.escola", "nome": "Escola"}], "lista": []}))
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE, x = { id: 'aaaa0001', pessoa: 'person.davi', lugar: 'zone.home', ate: '12:40', dias: [0, 1], para: ['person.ana'], descansa: true };
        S.cheg = { agenda: true, pessoas: [{ id: 'person.davi', nome: 'Davi', tem: true }, { id: 'person.ana', nome: 'Ana', tem: true }], lugares: [{ id: 'zone.home', nome: 'Em casa' }, { id: 'zone.escola', nome: 'Escola' }], lista: [x] };
        S.chg = x; S.janela = 'chegada'; render(); S.chg.orig = JSON.stringify([x.pessoa, x.lugar, x.ate, x.dias, x.para, x.descansa]); }""")
    pg.wait_for_selector('#window [data-a="chegada-salvar"]')
    pg.unroute("**/api/chegadas")


def mcp_external(pg):
    """Um MCP de fora já guardado, com o Apagar e o Salvar."""
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE; S.mc = { id: 'm1', nome: 'Oficina', url: '', token: '', onde: 'https://mcp.exemplo.com', fim: '', assunto: '', todos: false, fora: [], direto: [],
        ferramentas: [{ nome: 'ver_pecas', titulo: 'Ver peças', grava: false }] }; S.janela = 'mcp-fora'; render(); }""")
    pg.wait_for_selector('#window [data-a="mc-salvar"]')


def alexa_alarm(pg):
    """O alarme novo."""
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE; S.alexa = { aparelhos: [{ id: 'S1', nome: 'Alexa da Sala', tipo: 'caixa', ligada: true }], avisos: [] };
        S.al = { onde: 'S1', hora: '', dias: [] }; S.janela = 'alexa-alarme'; render(); }""")
    pg.wait_for_selector('#window [data-a="alexa-criar"]')


def resume_request(pg):
    """Mais um pedido na mesma conversa do programa."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.pgV = { id: 'p1' }; S.janela = 'prog-mais'; render(); }")
    pg.wait_for_selector('#window [data-a="prog-mais-enviar"]')


def follow(pg):
    """Acompanhar uma encomenda pelo código."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.janela = 'trk-new'; render(); }")
    pg.wait_for_selector('#window [data-a="trk-add"]')


def watch_page(pg):
    """Pôr uma página para vigiar."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.janela = 'pw-new'; render(); }")
    pg.wait_for_selector('#window [data-a="pw-add"]')


def follow_topic(pg):
    """Acompanhar um assunto, com um site de preferência."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.topics = { itens: [], quem: 'o Claude', telegram: ['person.ana'] }; render(); }")
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.a = 'tp-new'; document.body.appendChild(b); b.click(); b.remove(); }")
    pg.wait_for_selector('#window [data-a="tp-save"]')
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.topic.sites = [{ nome: 'moddb', endereco: 'moddb.com' }]; render(); }")


DIALOGS = [("Nova ronda", new_round), ("Editar ronda", edit("GARAGEM")), ("Apagar a ronda", request_end("GARAGEM")), ("Ronda pronta mudada", edit("casa")),
           ("Voltar ao original", request_end("casa")), ("Ronda recusada", refused), ("Novo quadro", new_board), ("Editar quadro", board),
           ("Apagar o quadro", delete_board), ("Ordem dos Gráficos", order("agora")), ("Ordem do Relatório", order("relatorio")),
           ("Backup fora de casa", outside_backup), ("Encomenda que chegou", parcel), ("Chegada", arrival),
           ("MCP de fora", mcp_external), ("Alarme da Alexa", alexa_alarm), ("Continuar o pedido", resume_request), ("Acompanhar encomenda", follow), ("Vigiar página", watch_page), ("Acompanhar assunto", follow_topic)]


class DialogsFoot(Base):
    enable = R.Base.enable
    home = R.Base.home

    def test_o_salvar_a_vista_em_todas_as_janelas(self):
        self.home()
        S.APPS.item_list()
        self.addCleanup(lambda: (S._remove_datum(S.MINE_FILE), S.build_rounds()))
        ed = next(r for r in S.round_editor()["rondas"] if r["id"] == "casa")
        S.edit_rounds({"acao": "salvar", "ronda": {"id": "casa", "nome": "Ronda da minha casa", "onde": True, "etapas": [{"de": e["de"], "id": e["id"]} for e in ed["etapas"]]}})
        S.edit_rounds({"acao": "salvar", "ronda": {"nome": "Garagem", "onde": False, "etapas": [{"de": e["de"]} for e in ed["etapas"] if e["ligada"]][:6]}})
        my_own = next(r["id"] for r in S.round_editor()["rondas"] if r["minha"])
        S.write_config({**S.load_config(), "quadro": {"listas": [{"id": "aabbccdd", "nome": "Cristaleira", "ligada": True, "sensores": [{"id": "sensor.cristaleira_luz", "nome": "Luz"}]}]}})
        dialogs = [(name, edit(my_own) if name == "Editar ronda" else request_end(my_own) if name == "Apagar a ronda" else opens) for name, opens in DIALOGS]
        # a régua abre o navegador dela: noutra linha de execução, porque esta já tem um Playwright aberto
        ruler = Foot(self.url, dialogs, dialog="#window .window", foot=".window-footer", is_ready="#ch-txt", context={"bypass_csp": True},
                   touched=("Apagar a ronda", "Voltar ao original", "Ronda recusada", "Apagar o quadro"), loose=[(r"^(Apagar|Voltar ao original).*vão", "a pergunta fica entre os campos e os botões"), (r"^Ronda recusada.*vão", "o porquê da recusa fica em cima do Salvar")])
        with ThreadPoolExecutor(1) as x:
            errors = x.submit(ruler.measure).result()
        self.assertEqual(errors, [], "\n".join(errors))
        they_scroll = {n for (n, _w), r in ruler.seen_items.items() if r.get("alto", 0) > 60}
        self.assertGreaterEqual(they_scroll, {"Nova ronda", "Ronda pronta mudada", "Novo quadro", "Ordem do Relatório"}, "as compridas rolam, e o botão continua à vista")

    def test_toda_janela_com_botao_embaixo_esta_na_lista(self):
        """Uma janela nova com o pé entra na lista de cima: hoje são os passos do backup, o editor da ronda, o guardar
        da encomenda e o acompanhar uma pelo código, a chegada, o MCP de fora, o alarme da Alexa, o pedido de programação, a página vigiada, o assunto acompanhado, o do quadro e as duas de ordem."""
        self.assertEqual(re.findall(r'class="window-footer"(?: id="([\w-]+)")?', screen_source()), ["", "", "rounds-actions", "", "", "", "", "", "", "", "", "qd-acoes"])


if __name__ == "__main__":
    unittest.main()
