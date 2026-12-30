# A régua da família (tests/screen_ruler.py) no EconomIA: cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas.
import datetime, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from screen_ruler import Ruler
from base_e2e import CEP, CONFIG_TABS, App

TODAY = datetime.date.today()
DAY = lambda n: (TODAY + datetime.timedelta(days=n)).isoformat()  # noqa: E731
CFG = {"cep": CEP, "raio_km": 5, "categorias": ["mercados", "farmacias"], "lista": [{"produto": "Café Sol 500 g"}, {"produto": "Leite integral 1 L"}],
       "reposicao": [{"id": "aaaa1", "nome": "Ração Rex", "cada": 30, "unidade": "dia", "desde": DAY(-10)}, {"id": "bbbb2", "nome": "Sabão Coral", "cada": 2, "unidade": "semana", "desde": DAY(-20)}]}
TOUCHES = "(a) => { const L = [...document.querySelectorAll(a)], b = L.find((x) => x.getClientRects().length) || L[0]; if (!b) throw new Error('sem ' + a); b.click(); }"


def clicks(*targets):
    def go_to(pg):
        for a in targets:
            pg.evaluate(TOUCHES, a)
            pg.wait_for_timeout(300)
    return go_to


sight = lambda v: clicks(f'.tabbar [data-view="{v}"], #sidebar [data-lado="{v}"]')  # noqa: E731
more = lambda t: clicks('.tabbar [data-view="mais"], #sidebar [data-lado="mais"]', f'#more-menu [data-mais="{t}"]')  # noqa: E731
tab = lambda a: clicks('.tabbar [data-view="mais"], #sidebar [data-lado="mais"]', '#more-menu [data-mais="config"]', f"#tab-{a}")  # noqa: E731
NAMES = {"integracoes": "Integrações", "casa": "Casa", "dados": "Dados", "aparencia": "Aparência", "opcoes": "Opções"}
SCREEN_LIST = [("Agora", sight("lista")), ("Ofertas", sight("ofertas")), ("Roteiro", sight("roteiro")), ("Mais", sight("mais")), ("Lojas", more("lojas")), ("Reposição", more("reposicao")), ("Combustível", more("combustivel")), ("Gráficos", more("graficos")),
         ("Relatório", more("relatorio")), ("Sobre", more("sobre"))] + [(NAMES[a], tab(a)) for a in CONFIG_TABS]

with App(CFG, fetch=True) as app:
    errors = Ruler(app.url, SCREEN_LIST, is_ready=":is(.tabbar, #sidebar):visible", outside=["Ana", "Beto"], accepted=[
        (r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px"),
        (r"^(toque|encostado): .*picks\.days", "os 7 dias da semana dividem a largura do celular"),
    ]).measure()
for e in errors:
    print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "1 checks passed")
sys.exit(1 if errors else 0)
