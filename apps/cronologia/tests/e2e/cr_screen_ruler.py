# A régua da família (tests/screen_ruler.py) no CronologIA: cada tela da prévia com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from screen_ruler import Ruler
REPO = os.environ["E2E_CRONOLOGIA"].replace("\\", "/")
goes = lambda p: f"() => {{ const el = document.querySelector('cronologia-app'); if (el._sheet) el._closeSheet(true); el._go('{p}'); }}"
opens = lambda js: f"() => {{ const el = document.querySelector('cronologia-app'); if (el._sheet) el._closeSheet(true); {js} }}"
mode = lambda m: lambda pg: (pg.evaluate(goes("/calendario")), pg.wait_for_timeout(200), pg.evaluate(f"() => document.querySelector('cronologia-app')._setMode('{m}')"))
SCREEN_LIST = [("Agora", goes("")), ("Calendário, mês", mode("mes")), ("Calendário, semana", mode("semana")), ("Calendário, dia", mode("dia")), ("Calendário, lista", mode("lista")), ("Rotinas", goes("/rotinas")), ("Recompensas", goes("/recompensas")),
         ("Mais", goes("/mais")), ("Calendários", goes("/mais/calendarios")), ("Avisos", goes("/mais/avisos")), ("Gráficos", goes("/graficos")), ("Relatório", goes("/relatorio")),
         ("Integrações", goes("/config")), ("Opções", goes("/config/opcoes")), ("Aparência", goes("/config/aparencia")), ("Dados", goes("/config/dados")), ("Sobre", goes("/mais/sobre")),
         ("Adicionar", opens("el._openForm({});")), ("Conversa", opens("el._openChat();"))]
errors = Ruler(f"file:///{REPO.lstrip('/')}/preview/cronologia-preview.html", SCREEN_LIST, is_ready="cronologia-app .page-title", outside=["Ana", "Beto", "Casa", "Aurora", "Davi"], accepted=[
    (r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px"),
    (r"^toque: .*(\.cell|ws-day)", "os 7 dias da semana dividem a largura do celular"),
    (r"^toque: .*(tg-ev|tg-ad|tg-any)", "na grade da semana, a caixa tem o tamanho da hora; o mesmo compromisso está na Lista"),
    (r"^(cortado|encostado): .*(tg-ev|tg-ad)", "na grade da semana, o toque na caixa abre o compromisso com o nome inteiro"),
], error=False).measure()
for e in errors: print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "1 checks passed")
sys.exit(1 if errors else 0)
