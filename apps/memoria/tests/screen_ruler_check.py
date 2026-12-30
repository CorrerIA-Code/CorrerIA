# A régua da família (tests/screen_ruler.py) no MemorIA: cada tela da prévia com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas.
import os, sys
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from screen_ruler import Ruler
REPO = Path(Path(__file__).resolve().parent.parent)
URL = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
goes = lambda p: f"() => {{ const el = document.querySelector('memoria-app'); if (el._sheet) el._closeSheet(true); el._go('{p}'); }}"
opens = lambda js: f"() => {{ const el = document.querySelector('memoria-app'); if (el._sheet) el._closeSheet(true); {js} }}"
# Com o Seu dia todo passado (de manhã, o teste não via a letra apagada)
AFTERNOON = "() => { const el = document.querySelector('memoria-app'); el._now = new Date().setHours(23, 30, 0, 0); }"
SCREEN_LIST = [("Agora", goes("")), ("Blocos", goes("/blocos")), ("Blocos às 23:30", lambda pg: (pg.evaluate(goes("/blocos")), pg.evaluate(AFTERNOON))), ("Folhas", goes("/buscar")), ("um bloco", lambda pg: (pg.evaluate(goes("/blocos")), pg.wait_for_timeout(300), pg.evaluate("() => { const el = document.querySelector('memoria-app'); el._openPage(el._data.blocks[0].id); }"))),
         ("Categorias", goes("/categorias")), ("Mais", goes("/mais")), ("Gráficos", goes("/graficos")), ("Relatório", goes("/relatorio")), ("Integrações", goes("/config")), ("Opções", goes("/config/opcoes")),
         ("Aparência", goes("/config/aparencia")), ("Dados", goes("/config/dados")), ("Sobre", goes("/sobre")), ("Adicionar", opens("el._addHere(el._view());")), ("Conversa", opens("el._openChat();"))]
errors = Ruler(URL, SCREEN_LIST, is_ready="memoria-app .page-title", outside=["Ana", "Beto", "Ana Souza", "Casa"], accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")], error=False).measure()
for e in errors: print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "1 checks passed")
sys.exit(1 if errors else 0)
