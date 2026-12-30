# A régua da família (tests/screen_ruler.py) no InventarIA: cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from screen_ruler import Ruler
from e2e_lib import Run

goes = lambda h: f"() => {{ document.querySelectorAll('dialog[open]').forEach((d) => d.close()); location.hash = '#/{h}'; scrollTo(0, 0); }}"  # noqa: E731
SCREEN_LIST = [("Agora", goes("")), ("Buscar", goes("buscar")), ("Itens", goes("itens")), ("um cômodo", goes("c/sala")), ("Bens", goes("bens")), ("Consumíveis", goes("consumiveis")), ("Vendas", goes("vendas")), ("Amados", goes("amados")), ("Gráficos", goes("graficos")),
         ("Relatório", goes("relatorio")), ("Mais", goes("mais")), ("Cômodos", goes("comodos")), ("Categorias", goes("categorias")), ("Novidades", goes("pesquisas/novidades")), ("Recursos", goes("pesquisas/recursos")), ("Opções", goes("config/opcoes")),
         ("Aparência", goes("config/aparencia")), ("Integrações", goes("config/integracoes")), ("Dados", goes("config/dados")), ("Sobre", goes("sobre")), ("um item", goes("i/sal-001")),
         ("Conversa", lambda pg: (pg.evaluate(goes("")), pg.wait_for_timeout(300), pg.evaluate("() => document.querySelector('.chat-top').click()")))]
r = Run("regua")
try:
    r.start(search=False)
    r.api("PUT", "api/settings", {"consumiveis": True, "zones": True})
    r.api("POST", "api/rooms", {"kind": "consumiveis"})
    for i, v in (("sal-001", 48000), ("sal-003", 11600)):
        r.api("PUT", f"api/items/{i}", {"sale": {"price": v}})
    errors = Ruler(r.base + "/", SCREEN_LIST, is_ready="#view .tag, #view .card, #view .sec", outside=["Ana", "Beto", "Davi"], accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")], context={"extra_http_headers": {"X-Remote-User-Display-Name": "Ana"}}).measure()
finally:
    if r.app:
        r.app.stop()
for e in errors:
    print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "1 checks passed")
sys.exit(1 if errors else 0)
