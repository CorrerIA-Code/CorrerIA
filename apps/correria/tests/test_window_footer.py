"""Em todas as janelas com botão embaixo, ele fica preso no fim da janela, à vista em qualquer ponto da rolagem (a régua é o tests/window_footer.py, igual nos 8
apps). O servidor é o de verdade, com os apps de mentira das rondas; Garagem, Cristaleira e os quadros são inventados. PE_FOTOS=<pasta> guarda a
foto de cada janela."""
import re
import unittest
from concurrent.futures import ThreadPoolExecutor

from tests import test_rounds as R
from tests.base import screen_source
from tests.window_footer import Pe
from tests.test_screen_states import Base, S

ANA = {"X-Remote-User-Id": "u-ana", "X-Remote-User-Display-Name": "Ana Exemplo"}


def ir(pg, tela):
    """Da Conversa a uma tela, pelo Mais (no computador, pelo lado, quando ela está lá)."""
    pg.goto(pg.url.split("?")[0].split("#")[0])
    pg.wait_for_selector("#ch-txt")
    no_lado = pg.locator(f'#lado [data-a="lado-ir"][data-v="{tela}"]')
    if no_lado.count() and no_lado.is_visible():
        return no_lado.click()
    pg.locator('#lado [data-a="lado-ir"][data-v="mais"], .cab-bts [data-a="mais"]').locator("visible=true").first.click()
    pg.click(f'.mais-menu [data-a="tela-{tela}"]')
    return None


def nova_ronda(pg):
    ir(pg, "rondas")
    pg.click('#app [data-aqui="rd-editar"]')
    pg.wait_for_selector("#rd-acoes .btn")


def editar(ronda):
    def abre(pg):
        ir(pg, "rondas")
        pg.click(f'#ronda-{ronda} [data-a="rd-editar"]')
        pg.wait_for_selector("#rd-acoes .btn")
    return abre


def pedir_fim(ronda):
    """O Apagar da ronda da pessoa ou o Voltar ao original da pronta, com a pergunta no lugar dos botões."""
    def abre(pg):
        editar(ronda)(pg)
        pg.click('[data-a="dados-pedir"][data-v="rd-fim"]')
        pg.wait_for_selector("#rd-acoes .dados-conf")
    return abre


def recusada(pg):
    """O Salvar que o servidor recusa: o porquê fica em cima dele, dentro do pé."""
    pg.route("**/api/rondas/editor", lambda r: r.fulfill(status=400, json={"erro": "Escreva a pergunta da etapa Contas."}) if r.request.method == "POST" else r.continue_())
    editar("casa")(pg)
    pg.click('[data-a="rd-salvar"]')
    pg.wait_for_selector("#rd-acoes .rd-erro")
    pg.unroute("**/api/rondas/editor")


def novo_quadro(pg):
    ir(pg, "quadros")
    pg.click('#app [data-aqui="qd-nova"]')
    pg.wait_for_selector("#qd-acoes .btn")


def quadro(pg):
    ir(pg, "quadros")
    pg.click('.qd-lista:has-text("Cristaleira") .qd-abre')
    pg.wait_for_selector("#qd-acoes .btn")


def apagar_quadro(pg):
    quadro(pg)
    pg.click('#qd-acoes [data-a="dados-pedir"]')
    pg.wait_for_selector("#qd-acoes .dados-conf")


def ordem(tela):
    def abre(pg):
        ir(pg, tela)
        pg.wait_for_selector(".ordem-fim")
        pg.click(".ordem-fim")
        pg.wait_for_selector("#janela .gr-voltar")
    return abre


def backup_fora(pg):
    """Os passos do backup que está só em casa, com o quadro Casa em dia dizendo isso."""
    linha = {"nome": "Último backup", "valor": "hoje · Só em casa", "tom": "atrasado", "backup": {"tipo": "casa", "lugar": "", "motivo": ""}}
    pg.route("**/api/agora*", lambda r: r.fulfill(json={"apps": [], "em_dia": [], "paginas": [{"id": "c1", "titulo": "Casa em dia", "estilo": "proprio", "vis": "estado", "linhas": [linha]}]}))
    ir(pg, "agora")
    pg.click('[data-a="backup-fora"]')
    pg.wait_for_selector("#janela .passos")
    pg.unroute("**/api/agora*")


def encomenda(pg):
    """A encomenda que chegou, com o Guardar no InventarIA."""
    pg.route("**/api/encomendas/comodos", lambda r: r.fulfill(json={"comodos": [{"id": "Sala", "nome": "Sala"}, {"id": "Cozinha", "nome": "Cozinha"}]}))
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.enc = { itens: [{ id: 'e1', nome: 'Fone de ouvido', loja: 'Loja Sol' }] }; S.encG = { id: 'e1', comodo: '', comodos: [{ id: 'Sala', nome: 'Sala' }, { id: 'Cozinha', nome: 'Cozinha' }] }; S.form['enc-nome'] = 'Fone de ouvido'; S.janela = 'enc-guardar'; render(); }")
    pg.wait_for_selector('#janela [data-a="enc-guardar-ok"]')
    pg.unroute("**/api/encomendas/comodos")


def chegada(pg):
    """A chegada já criada, com o Apagar e o Salvar."""
    pg.route("**/api/chegadas", lambda r: r.fulfill(json={"on": True, "agenda": True, "pessoas": [{"id": "person.davi", "nome": "Davi", "tem": True}, {"id": "person.ana", "nome": "Ana", "tem": True}],
                                                         "lugares": [{"id": "zone.home", "nome": "Em casa"}, {"id": "zone.escola", "nome": "Escola"}], "lista": []}))
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE, x = { id: 'aaaa0001', pessoa: 'person.davi', lugar: 'zone.home', ate: '12:40', dias: [0, 1], para: ['person.ana'], descansa: true };
        S.cheg = { agenda: true, pessoas: [{ id: 'person.davi', nome: 'Davi', tem: true }, { id: 'person.ana', nome: 'Ana', tem: true }], lugares: [{ id: 'zone.home', nome: 'Em casa' }, { id: 'zone.escola', nome: 'Escola' }], lista: [x] };
        S.chg = x; S.janela = 'chegada'; render(); S.chg.orig = JSON.stringify([x.pessoa, x.lugar, x.ate, x.dias, x.para, x.descansa]); }""")
    pg.wait_for_selector('#janela [data-a="chegada-salvar"]')
    pg.unroute("**/api/chegadas")


def mcp_fora(pg):
    """Um MCP de fora já guardado, com o Apagar e o Salvar."""
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE; S.mc = { id: 'm1', nome: 'Oficina', url: '', token: '', onde: 'https://mcp.exemplo.com', fim: '', assunto: '', todos: false, fora: [], direto: [],
        ferramentas: [{ nome: 'ver_pecas', titulo: 'Ver peças', grava: false }] }; S.janela = 'mcp-fora'; render(); }""")
    pg.wait_for_selector('#janela [data-a="mc-salvar"]')


def alarme_da_alexa(pg):
    """O alarme novo."""
    pg.evaluate("""() => { const { S, render } = window.CORRERIA_TESTE; S.alexa = { aparelhos: [{ id: 'S1', nome: 'Alexa da Sala', tipo: 'caixa', ligada: true }], avisos: [] };
        S.al = { onde: 'S1', hora: '', dias: [] }; S.janela = 'alexa-alarme'; render(); }""")
    pg.wait_for_selector('#janela [data-a="alexa-criar"]')


def continuar_pedido(pg):
    """Mais um pedido na mesma conversa do programa."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.pgV = { id: 'p1' }; S.janela = 'prog-mais'; render(); }")
    pg.wait_for_selector('#janela [data-a="prog-mais-enviar"]')


def acompanhar(pg):
    """Acompanhar uma encomenda pelo código."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.janela = 'trk-new'; render(); }")
    pg.wait_for_selector('#janela [data-a="trk-add"]')


def watch_page(pg):
    """Pôr uma página para vigiar."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.janela = 'pw-new'; render(); }")
    pg.wait_for_selector('#janela [data-a="pw-add"]')


def follow_topic(pg):
    """Acompanhar um assunto, com um site de preferência."""
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.topics = { itens: [], quem: 'o Claude', telegram: ['person.ana'] }; render(); }")
    pg.evaluate("() => { const b = document.createElement('button'); b.dataset.a = 'tp-new'; document.body.appendChild(b); b.click(); b.remove(); }")
    pg.wait_for_selector('#janela [data-a="tp-save"]')
    pg.evaluate("() => { const { S, render } = window.CORRERIA_TESTE; S.topic.sites = [{ nome: 'moddb', endereco: 'moddb.com' }]; render(); }")


JANELAS = [("Nova ronda", nova_ronda), ("Editar ronda", editar("GARAGEM")), ("Apagar a ronda", pedir_fim("GARAGEM")), ("Ronda pronta mudada", editar("casa")),
           ("Voltar ao original", pedir_fim("casa")), ("Ronda recusada", recusada), ("Novo quadro", novo_quadro), ("Editar quadro", quadro),
           ("Apagar o quadro", apagar_quadro), ("Ordem dos Gráficos", ordem("agora")), ("Ordem do Relatório", ordem("relatorio")),
           ("Backup fora de casa", backup_fora), ("Encomenda que chegou", encomenda), ("Chegada", chegada),
           ("MCP de fora", mcp_fora), ("Alarme da Alexa", alarme_da_alexa), ("Continuar o pedido", continuar_pedido), ("Acompanhar encomenda", acompanhar), ("Vigiar página", watch_page), ("Acompanhar assunto", follow_topic)]


class PeDasJanelas(Base):
    ligar = R.Base.ligar
    casa = R.Base.casa

    def test_o_salvar_a_vista_em_todas_as_janelas(self):
        self.casa()
        S.APPS.lista()
        self.addCleanup(lambda: (S._tirar_dado(S.MINHAS_ARQ), S.montar_rondas()))
        ed = next(r for r in S.editor_rondas()["rondas"] if r["id"] == "casa")
        S.editar_rondas({"acao": "salvar", "ronda": {"id": "casa", "nome": "Ronda da minha casa", "onde": True, "etapas": [{"de": e["de"], "id": e["id"]} for e in ed["etapas"]]}})
        S.editar_rondas({"acao": "salvar", "ronda": {"nome": "Garagem", "onde": False, "etapas": [{"de": e["de"]} for e in ed["etapas"] if e["ligada"]][:6]}})
        minha = next(r["id"] for r in S.editor_rondas()["rondas"] if r["minha"])
        S.gravar_config({**S.ler_config(), "quadro": {"listas": [{"id": "aabbccdd", "nome": "Cristaleira", "ligada": True, "sensores": [{"id": "sensor.cristaleira_luz", "nome": "Luz"}]}]}})
        janelas = [(nome, editar(minha) if nome == "Editar ronda" else pedir_fim(minha) if nome == "Apagar a ronda" else abre) for nome, abre in JANELAS]
        # a régua abre o navegador dela: noutra linha de execução, porque esta já tem um Playwright aberto
        regua = Pe(self.url, janelas, janela="#janela .janela", pe=".jn-pe", pronto="#ch-txt", contexto={"bypass_csp": True},
                   touched=("Apagar a ronda", "Voltar ao original", "Ronda recusada", "Apagar o quadro"), soltos=[(r"^(Apagar|Voltar ao original).*vão", "a pergunta fica entre os campos e os botões"), (r"^Ronda recusada.*vão", "o porquê da recusa fica em cima do Salvar")])
        with ThreadPoolExecutor(1) as x:
            erros = x.submit(regua.medir).result()
        self.assertEqual(erros, [], "\n".join(erros))
        rolam = {n for (n, _w), r in regua.vistos.items() if r.get("alto", 0) > 60}
        self.assertGreaterEqual(rolam, {"Nova ronda", "Ronda pronta mudada", "Novo quadro", "Ordem do Relatório"}, "as compridas rolam, e o botão continua à vista")

    def test_toda_janela_com_botao_embaixo_esta_na_lista(self):
        """Uma janela nova com o pé entra na lista de cima: hoje são os passos do backup, o editor da ronda, o guardar
        da encomenda e o acompanhar uma pelo código, a chegada, o MCP de fora, o alarme da Alexa, o pedido de programação, a página vigiada, o do quadro e as duas de ordem."""
        self.assertEqual(re.findall(r'class="jn-pe"(?: id="([\w-]+)")?', screen_source()), ["", "", "rd-acoes", "", "", "", "", "", "", "", "qd-acoes"])


if __name__ == "__main__":
    unittest.main()
