"""A régua da família (tests/screen_ruler.py) no GerencIA: cada tela da prévia com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas."""
import json, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen_ruler import Ruler
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = "window.GERENCIA_TESTE"
ui = lambda **u: f"() => {{ const T = {T}; T.closeSheet(true); Object.assign(T.S.ui, {{ maisTela: '' }}, {json.dumps(u)}); T.render(); scrollTo(0, 0); }}"
opens = lambda js: f"() => {{ const T = {T}; T.closeSheet(true); T.{js}; }}"
more = lambda t, **u: ui(tab="mais", maisTela=t, **u)
SCREEN_LIST = [("Agora", ui(tab="inicio")), ("Caixa", ui(tab="caixa")), ("Caixa, fluxo", ui(tab="caixa", cxModo="fluxo")), ("Caixa, categorias", ui(tab="caixa", cxModo="categorias")), ("Investimentos", ui(tab="investimentos")), ("Mais", ui(tab="mais")),
         ("Bancos", more("bancos")), ("Fixos", more("caixa")), ("Categorias", more("categorias")), ("Índices", more("invest")), ("Benefícios", more("beneficios")), ("Gráficos", more("graficos")), ("Relatório", more("relatorio")),
         ("Integrações", more("config", maisAba="integracoes")), ("Opções", more("config", maisAba="opcoes")), ("Aparência", more("config", maisAba="aparencia")), ("Dados", more("config", maisAba="dados")), ("Sobre", more("sobre")),
         ("Adicionar", opens("openNewChoice()")), ("Despesa", opens("openEntry(null, { tipo: 'despesa' })")), ("Investimento", opens("openInvestment(null)")), ("Benefício", opens("openBenefit(null)")), ("Banco", opens("openBank(null)"))]


class FamilyRuler(unittest.TestCase):
    def test_todas_as_telas(self):
        url = "file:///" + os.path.join(ROOT, "preview", "gerencia-previa.html").replace("\\", "/").lstrip("/")
        errors = Ruler(url, SCREEN_LIST, is_ready="#app .card", script="window.GERENCIA_TESTE = true;", outside=["Ana", "Beto"], before=lambda pg: pg.evaluate(f"() => {{ {T}.S.d = window.__regua.alongar({T}.S.d); {T}.render(); }}"), accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")], error=False).measure()
        self.assertEqual(errors, [], "\n" + "\n".join(errors))


if __name__ == "__main__":
    unittest.main()
