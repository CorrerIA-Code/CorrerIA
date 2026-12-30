# A régua da família (tests/screen_ruler.py) no ResolvIA: cada tela com nomes de 60 letras, em 320, 390 e 1280 px, nos dois temas.
import datetime, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from screen_ruler import Ruler
SP, REPO, TZ = os.environ["E2E_TMP"], os.environ["E2E_RESOLVIA"], "America/Sao_Paulo"
HA_PORT, APP_PORT = os.environ.get("E2E_HA_PORT", "8123"), os.environ.get("E2E_APP_PORT", "8099")
DATA, SHARE = f"{SP}/rvg-data", f"{SP}/rvg-share"
for d in (DATA, SHARE): shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
with open(f"{SP}/rvg_fake.log", "w") as exit_:
    fake = subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, FAKE_HA_TOKEN="test", FAKE_HA_PORT=HA_PORT, FAKE_HA_EXTRA="1", TZ=TZ), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(0.6)
with open(f"{SP}/rvg_app.log", "w") as exit_:
    app = subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=dict(os.environ, TZ=TZ, RESOLVIA_DEV="1", RESOLVIA_DEV_USER_ID="u-ana", HA_WS_URL=f"ws://127.0.0.1:{HA_PORT}/api/websocket", HA_REST_URL=f"http://127.0.0.1:{HA_PORT}/api", HA_TOKEN="test", DATA_DIR=DATA, SHARE_DIR=SHARE, MEDIA_DIR=f"{SP}/rvg-media", PORT=APP_PORT), stdout=exit_, stderr=subprocess.STDOUT)
time.sleep(1.0)
day = lambda n: (datetime.date.today() + datetime.timedelta(days=n)).isoformat()
by = lambda item, **k: {"type": "call_service", "domain": "todo", "service": "add_item", "service_data": {"item": item, **k}, "target": {"entity_id": "todo.casa"}}
HOME = [{"type": "resolvia/prefs/set_app", "prefs": {"points_on": True, "show_priority": True}}, {"type": "resolvia/prefs/set_list", "entity_id": "todo.casa", "prefs": {"color": "vermelho"}},
        by("Podar a jabuticabeira", due_date=day(-3), description="A tesoura está no depósito"), by("Lavar as janelas", due_date=day(0)), by("Revisar o carro", due_date=day(9))]


def before(pg):
    pg.evaluate("""(msgs) => new Promise((res) => { const ws = new WebSocket(location.origin.replace('http', 'ws') + '/ws'); let n = 0; ws.onopen = () => msgs.forEach((m, k) => ws.send(JSON.stringify({ id: k + 1, ...m })));
      ws.onmessage = (e) => { if (/"type":"result"/.test(e.data) && ++n >= msgs.length) { ws.close(); res(); } }; setTimeout(res, 3000); })""", HOME if not done else [])
    done.append(1)


done = []
goes = lambda p: f"() => document.querySelector('resolvia-panel')._go('{p}')"
opens = lambda js: f"() => {{ const el = document.querySelector('resolvia-panel'); if (el._sheet) el._closeSheet(true); {js} }}"
SCREEN_LIST = [("Agora", goes("/agora")), ("Catálogo", goes("/minhas-listas")), ("uma lista", goes("/lista/todo.casa")), ("Tarefas", goes("/buscar")), ("Mais", goes("/mais")), ("Gráficos", goes("/graficos")), ("Relatório", goes("/relatorio")),
         ("Listas", goes("/listas")), ("Repetições", goes("/repeticoes")), ("Integrações", goes("/config")), ("Opções", goes("/config/opcoes")), ("Aparência", goes("/config/aparencia")), ("Dados", goes("/config/dados")), ("Sobre", goes("/sobre")),
         ("Adicionar", opens("el._openAdd('todo.casa');")), ("Nova lista", opens("el._newList();")), ("a tarefa", lambda pg: (pg.evaluate(goes("/lista/todo.casa")), pg.locator("resolvia-panel .item .it-text").first.click())), ("Conversa", opens("el._openChat();"))]
try:
    errors = Ruler(f"http://127.0.0.1:{APP_PORT}/", SCREEN_LIST, is_ready="resolvia-panel .page-title", outside=["Ana", "Beto", "Casa"], before=before, accepted=[(r"^toque: .*usage-bar", "as 7 barras do Uso da IA dividem a largura do celular de 320 px")]).measure()
finally:
    for x in (app, fake): x.terminate()
for e in errors: print("FAIL " + e)
print(f"{len(errors)} FAILED" if errors else "1 checks passed")
sys.exit(1 if errors else 0)
