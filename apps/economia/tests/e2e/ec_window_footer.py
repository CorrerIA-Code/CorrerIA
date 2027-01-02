# EconomIA: os botões de baixo de toda janela que tem Salvar, Adicionar, Pronto ou outro, em 390, 320 e 1280 px (o tests/window_footer.py, igual nos 8 apps),
# cada uma aberta pelo botão dela. E o aviso (o toast) de um botão da janela, que nunca cobre os botões de baixo; e o celular deitado, onde eles
# voltam para o fim do texto. Tudo inventado (Mercado Solaris, Farmácia Lar); as janelas da marca, da avaliação e do Reclame Aqui respondem com um
# servidor de mentira.
import json
import sys

from playwright.sync_api import sync_playwright

from base_e2e import CEP, SHOTS, App, FakeHA, category, check, ean13, state, code_png, summary
from window_footer import Foot  # tests/, que o base_e2e põe no caminho

CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "ia": {"fotos": "ai_task.casa"}, "opcoes": {"listas": True, "repor_dias": True},
       "listas": [{"id": "semana", "nome": "Semanal", "padrao": True}, {"id": "mes", "nome": "Mensal"}, {"id": "festa", "nome": "Festa do Davi"}],
       "lista": [{"produto": n, "listas": ["semana"]} for n in ("Arroz 5 kg", "Café 500 g", "Leite integral", "Detergente", "Pão de forma", "Sabão em pó", "Azeite", "Vinho tinto")],
       "reposicao": [{"id": "aaaa1", "nome": "Filtro de água", "cada": 6, "unidade": "mes", "desde": "2099-01-01"}]}
OFFERS = {"versao": 2, "gerado_em": "2026-12-20T10:00:00-03:00", "categorias": [category("mercados", [("merc-solaris", "Mercado Solaris", 0.5), ("merc-lume", "Mercado Lume", 1.2)],
                                                                                            offers=[{"id": "o-cafe", "rede": "merc-solaris", "produto": "Café Solar 500 g", "preco_oferta": 21.9, "preco_normal": 26.9, "tipo": "promo", "tags": []}]),
                                                                                  category("farmacias", [("farm-lar", "Farmácia Lar", 0.8)])],
           "lista": [{"produto": "Arroz 5 kg", "precos": {"merc-solaris": 24.9, "merc-lume": 26.5}}]}
LINK = "https://exemplo.test/"
# A loja da internet do Comparar preço, com a nota do Reclame Aqui
COMPARED = {"o-cafe": {"em": "2026-12-20T13:00:00+00:00", "produto": "Café Solar 500 g", "preco": 21.9,
                        "precos": [{"loja": "Loja Lume", "preco": 17.9, "equivale": 17.9, "online": True, "fonte": "https://www.lojalume.com.br/cafe/p"}]}}
RECLAME = {"ok": True, "em": "2026-12-20T13:00:00+00:00", "empresa": {"nome": "Loja Lume", "link": "https://www.reclameaqui.com.br/empresa/loja-lume/", "site": "lojalume.com.br",
                                                                      "reputacao": "Ótima", "nota": 8.4, "resolve": 90.2, "reclamacoes": 1234}}
PHOTO = code_png(ean13("789100010001"))
RATING = {"produto": "Arroz 5 kg", "estado": "pronto", "em": "2026-12-20T10:00:00", "media": 4.6, "total": 1560,
             "fontes": [{"site": f"Loja {n}", "nota": 4.5, "avaliacoes": 300, "link": LINK} for n in ("Um", "Dois", "Três")],
             "veredito": {"comparado": "", "texto": "Vale a pena: cozinha solto e rende bem.", "link": LINK},
             "pros": [{"texto": t, "link": LINK} for t in ("Rende bem", "Fica solto", "Não empapa")], "contras": [{"texto": "O pacote rasga", "link": LINK}],
             "alertas": [{"texto": "Pacote aberto na entrega", "link": LINK}]}
BRANDS = {"produto": "Arroz 5 kg", "estado": "pronto", "em": "2026-12-20T10:00:00", "gostos": {"amados": [], "odiados": [], "ligados": True},
          "linhas": [{"chave": f"c{i}", "nome": f"Arroz {m} 5 kg", "marca": m, "preco": 20 + i, "loja": "Mercado Solaris", "lojas": 1, "quantidade": 5, "unidade": "kg", "por_unidade": 4 + i / 5, "contra": i}
                     for i, m in enumerate(("Serra Azul", "Doce Lar", "Vale Verde", "Sol Nascente", "Campo Belo", "Boa Mesa", "Lume"))]}


def closes(pg):
    """A janela aberta sai pelo X; o «Salvar as mudanças?», se vier, descarta."""
    if pg.locator("#window").is_visible():
        pg.click("#window-x")
        if pg.locator("#leave-window").is_visible():
            pg.click("#leave-discard-button")
        pg.wait_for_function("() => document.getElementById('window').hidden && !(history.state && history.state.janela)")


def plays(pg, sel):
    """O toque no botão, esteja a barra dele à vista (o celular e o computador têm barras diferentes) ou não."""
    pg.wait_for_selector(sel, state="attached")
    pg.evaluate("(s) => document.querySelector(s).click()", sel)


def screen(pg, name):
    """O Agora, o Roteiro, as Ofertas ou uma tela de Mais, sem nada aberto por cima nem a seleção ligada."""
    closes(pg)
    if pg.locator("#sel-top").is_visible():
        plays(pg, "#sel-end")
    if name in ("lista", "ofertas", "roteiro"):
        plays(pg, f'.tabbar [data-view="{name}"]')
        pg.wait_for_function("(v) => !document.getElementById('v-' + v).hidden", arg=name)
    else:
        plays(pg, '.tabbar [data-view="mais"]')
        pg.wait_for_function("() => !(history.state && history.state.tela) && !document.getElementById('more-menu').hidden")
        plays(pg, f'#more-menu [data-mais="{name}"]')
    pg.wait_for_timeout(120)


def opens(where, *buttons):
    def goes(pg):
        screen(pg, where)
        for b in buttons:
            plays(pg, b)
            pg.wait_for_timeout(80)
        pg.wait_for_selector("#window-body .window-actions", state="attached")
    return goes


def new_pasted_item(pg):
    opens("lista", "#tabAdd", "#text-btn")(pg)
    pg.fill("#fotoTxt", "Amor, traz arroz, café, leite, pão e sabão em pó. Beijo")


def circular(pg):
    """O pé do encarte aparece com a foto escolhida (antes, só o Escolher fotos)."""
    screen(pg, "ofertas")
    plays(pg, "#tabAdd")
    pg.set_input_files("#flyer-file", [{"name": "encarte.png", "mimeType": "image/png", "buffer": PHOTO}])
    pg.wait_for_selector("#flyer-read", state="visible")


def how_much_paid(pg):
    """Do aviso do Comprei hoje; o Desfazer devolve o item às outras janelas."""
    screen(pg, "lista")
    plays(pg, "#wish [data-comprei]")
    plays(pg, "#toast-more")
    pg.wait_for_selector("#window-body #paid-form", state="attached")


def purchase(pg):
    """O Comprar agora do Roteiro; antes, o Comprei hoje da janela de cima volta."""
    closes(pg)
    if pg.locator("#sel-undo").is_visible():
        plays(pg, "#sel-undo")
    opens("roteiro", "[data-comprar]")(pg)


def reclame(pg):
    screen(pg, "ofertas")
    plays(pg, '#deals [data-act="reclame"]')
    pg.wait_for_selector("#window-body .notice-average")


def before(S):
    S.write_json(S.OFFERS, OFFERS)
    S.write_json(S.COMPARISONS, COMPARED)
    S.write_secrets({"serpapi": {"key": "chave-serpapi"}})


def after(pg):
    """O que as janelas da marca, da avaliação e do Falar pedem lá fora, com resposta de mentira."""
    pg.route("**/api/marcas**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(BRANDS)))
    pg.route("**/api/avaliar**", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(RATING)))
    pg.route("**/api/reclame-aqui", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(RECLAME)))
    pg.evaluate("() => { navigator.mediaDevices.getUserMedia = () => new Promise(() => {}); }")
    pg.wait_for_function("() => document.querySelectorAll('#wish [data-buscaitem]').length && !document.getElementById('speak-btn').hidden")


DIALOGS = [
    ("Novo item", opens("lista", "#tabAdd")),
    ("Novo item com a mensagem", new_pasted_item),
    ("Falar", opens("lista", "#speak-btn")),
    ("Nova lista", opens("lista", "#lists-bar [data-lnova]")),
    ("Editar lista", opens("lista", '#lists-bar [data-la="semana"]', "#lists-extra [data-lren]")),
    ("Mover itens", opens("lista", '#lists-bar [data-la="semana"]', "#lists-extra [data-lmover]")),
    ("Apagar lista", opens("lista", '#lists-bar [data-la="mes"]', "#lists-extra [data-ldel]")),
    ("Alterar itens", opens("lista", '#lists-bar [data-la="semana"]', "#selBtn", "#sel-all", "#sel-edit")),
    ("Escolher a marca", opens("lista", "#wish [data-buscaitem]")),
    ("Avaliação", opens("lista", "#wish [data-avaliar]")),
    ("Encarte", circular),
    ("Nova reposição", opens("reposicao", "#tabAdd")),
    ("Um item da Reposição", opens("reposicao", '#restock-items [data-rep="aaaa1"]')),
    ("Nova loja", opens("lojas", "#tabAdd")),
    ("Desconto fixo", opens("lojas", "#stores-cats .opener-actions", "#stores-cats [data-have]", '[data-have-part="discount"]')),
    ("Aceita o meu vale", opens("lojas", "#stores-cats .opener-actions", "#stores-cats [data-have]", '[data-have-part="voucher"]')),
    ("Carteirinha do clube", opens("lojas", "#stores-cats .opener-actions", "#stores-cats [data-have]", '[data-have-part="card"]')),
    ("Telefone e horário", opens("lojas", "#stores-cats .opener-actions", "#stores-cats [data-contact]")),
    ("Ordem dos Gráficos", opens("graficos", "#grOrdem")),
    ("Ordem do Relatório", opens("relatorio", "#relOrdem")),
    ("Quanto pagou", how_much_paid),
    ("Comprar agora", purchase),
    ("Loja no Reclame Aqui", reclame),
]

# o aviso de um botão da janela não cobre os botões de baixo nem o título dela
NOTICE = """() => { const t = document.getElementById('toast').getBoundingClientRect(), p = document.querySelector('#window-body .window-actions').getBoundingClientRect(), x = document.getElementById('window-x').getBoundingClientRect();
  const cruza = (r) => t.left < r.right && t.right > r.left && t.top < r.bottom && t.bottom > r.top;
  return {alto: Math.round(t.top), pe: Math.round(p.top), cobre: cruza(p), fora: t.top < 0 || t.bottom > innerHeight || t.left < 0 || t.right > innerWidth, x: cruza(x)}; }"""


def notices(url):
    with sync_playwright() as p:
        b = p.chromium.launch()
        for width, height in ((390, 844), (320, 568), (844, 390), (1280, 720)):
            tag = f"[{width}×{height}]"
            ctx = b.new_context(viewport={"width": width, "height": height}, has_touch=width < 1000, is_mobile=width < 1000, locale="pt-BR", timezone_id="America/Sao_Paulo")
            ctx.set_default_timeout(9000)
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(url)
            after(pg)
            opens("lista", "#tabAdd")(pg)
            pg.wait_for_timeout(300)
            if height < 420:
                m = pg.evaluate("() => [getComputedStyle(document.querySelector('#window-body .window-actions')).position, getComputedStyle(document.querySelector('#window-body .window-actions')).boxShadow]")
                check(m[0] == "static", f"{tag} com a tela baixa, os botões ficam no fim do texto, não por cima dos campos ({m})")
                ctx.close()
                continue
            pg.dispatch_event("#new-item", "pointerdown", {"pointerType": "touch"})
            pg.fill("#new-item", f"Lume{width} biscoito")
            pg.click("#add-other")
            pg.wait_for_function("() => !document.getElementById('toast').hidden")
            pg.wait_for_timeout(450)
            m = pg.evaluate(NOTICE)
            check(not m["cobre"] and not m["fora"], f"{tag} o aviso aparece inteiro e não cobre os botões de baixo ({m})")
            check(pg.locator("#addOk").is_visible(), f"{tag} o Adicionar e abrir outro deixa a janela aberta, com o Adicionar à vista")
            pg.screenshot(path=SHOTS + f"/ecpe-aviso-{width}.png")
            check(not errors, f"{tag} sem erro na página ({errors[:2]})")
            ctx.close()
        b.close()


def main():
    ha = FakeHA()
    ha.task_ai("ai_task.casa", "Casa")
    ha.states["stt.casa"] = state("stt.casa", "unknown", friendly_name="Casa")
    ha.pipelines = {"pipelines": [{"id": "p1", "name": "Casa", "stt_engine": "stt.casa", "stt_language": "pt-BR"}], "preferred_pipeline": "p1"}
    with App(CFG, fetch=False, before=before, ha=ha) as app:
        ruler = Foot(app.url, DIALOGS, dialog=".window-body", foot=".window-actions", is_ready=".tabbar:visible, #sidebar:visible", before=after, waits=350, touched=("Encarte",))
        errors = ruler.measure()
        for (name, width), r in ruler.seen_items.items():
            mine_list = [e for e in errors if e.startswith(f"{name} ({width} px)")]
            check(not mine_list, f"[{width}] {name}: os botões de baixo à vista, no fim da janela ({'; '.join(mine_list) or 'vão de ' + str(r.get('vao')) + ' px, ' + str(round(r.get('alto', 0))) + ' px para rolar'})")
        they_scroll = sorted({n for (n, _), r in ruler.seen_items.items() if r.get("alto", 0) > 60})
        check(len(they_scroll) >= 5, f"janelas compridas para medir com os botões presos ({they_scroll})")
        notices(app.url)
    summary()


main()
sys.exit(0)
