# As ideias novas de 26/12/2026 no CronologIA, no celular (390 e 320 px) e no computador: a data escrita no nome, no Evento, na Tarefa e na Conta, e
# Lembrar alguém, na ficha de uma rotina.
import json, os, shutil, subprocess, time, urllib.request
from pathlib import Path
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright
REPO = os.environ.get("E2E_CRONOLOGIA", "")
SP = os.environ["E2E_TMP"]
TZ = "America/Sao_Paulo"
n_ok, failed = 0, []
def check(c, label):
    global n_ok
    label = label.replace("\n", " ")
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c: n_ok += 1
    else: failed.append(label)
data = f"{SP}/crid33-data"; shutil.rmtree(data, ignore_errors=True)
os.makedirs(f"{data}/media"); os.makedirs(f"{data}/share/resolvia"); os.makedirs(f"{SP}/shots", exist_ok=True)
Path(f"{data}/share/resolvia/integracao.json").write_text(json.dumps({"app": "ResolvIA", "versao": "2.186.0", "gravado_em": datetime.now(ZoneInfo("UTC")).isoformat(), "prazos": True, "sem_prazo": [], "pontos": {}, "repete": {}}))
with open(f"{data}/fake.log", "w") as exit_:
    procs = [subprocess.Popen(["node", f"{REPO}/dev/fake-ha.mjs"], env=dict(os.environ, TZ=TZ, FAKE_MEDIA_DIR=f"{data}/media"), stdout=exit_, stderr=subprocess.STDOUT)]
time.sleep(0.6)
aenv = dict(os.environ, TZ=TZ, CRONOLOGIA_DEV="1", CRONOLOGIA_DEV_INTEGRATIONS="1", CRONOLOGIA_DEV_USER_ID="u-aurora", CRONOLOGIA_DEV_USER_NAME="Aurora", HA_WS_URL="ws://127.0.0.1:8123/api/websocket", HA_REST_URL="http://127.0.0.1:8123/api", HA_TOKEN="dev", DATA_DIR=data, MEDIA_DIR=f"{data}/media", SHARE_DIR=f"{data}/share")
with open(f"{data}/app.log", "w") as exit_:
    procs.append(subprocess.Popen(["node", f"{REPO}/rootfs/app/server.js"], env=aenv, stdout=exit_, stderr=subprocess.STDOUT))
time.sleep(1.2)
day = lambda n: (datetime.now(ZoneInfo(TZ)) + timedelta(days=n)).strftime("%Y-%m-%d")
all_items = lambda e="todo.casa": json.loads(urllib.request.urlopen(f"http://127.0.0.1:8123/dev/todo?entity_id={e}").read())
notices = lambda: json.loads(urllib.request.urlopen("http://127.0.0.1:8123/dev/notifications").read())
def plays(action):
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8123/dev/fire", data=json.dumps({"event_type": "mobile_app_notification_action", "data": {"action": action}}).encode(), method="POST"))
# o fundo do campo e o campo: a mesma letra, a mesma largura e as mesmas linhas, senão a marca sai do lugar
BRAND = """(el) => { const t = el.shadowRoot.querySelector('.with-brand textarea'), f = el.shadowRoot.querySelector('.brand-backdrop'), a = getComputedStyle(t), b = getComputedStyle(f), r = t.getBoundingClientRect(), q = f.getBoundingClientRect();
  const dif = [...a].filter((k) => /^(font|letter|word|line|text-(rendering|transform|indent|align)|padding|border-.*-width|tab|overflow-wrap|hyphens|white-space)/.test(k) && a.getPropertyValue(k) !== b.getPropertyValue(k)).map((k) => `${k}: ${a.getPropertyValue(k)} | ${b.getPropertyValue(k)}`);
  return {dif, caixa: [r.left - q.left, r.top - q.top, r.width - q.width, r.height - q.height].map(Math.round), dentro: t.clientWidth - f.clientWidth, linhas: t.scrollHeight - f.scrollHeight, rolou: t.scrollTop - f.scrollTop}; }"""
RIGHT_ONE = {"dif": [], "caixa": [0, 0, 0, 0], "dentro": 0, "linhas": 0, "rolou": 0}


def screen(b, w, h, theme_name):
    phone_num = w < 700
    tag = f"{w} px"
    ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=theme_name, has_touch=phone_num, is_mobile=phone_num, device_scale_factor=2 if phone_num else 1, timezone_id=TZ, locale="pt-BR")
    ctx.set_default_timeout(8000)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    a = pg.locator("cronologia-app")
    sheet = a.locator(".sheet")
    photo = lambda name: pg.screenshot(path=f"{SP}/shots/crid33-{name}-{w}.png")
    form = lambda k: a.evaluate("(el, k) => el._form && el._form[k]", k)
    closes = lambda: (a.evaluate("(el) => el._closeSheet()"), pg.wait_for_timeout(400))
    pg.goto("http://127.0.0.1:8099/")
    pg.wait_for_timeout(1500)

    # ---- Evento
    a.evaluate("(el) => el._openForm()"); pg.wait_for_timeout(500)
    field = sheet.locator("textarea.ev-title-input")
    action = sheet.locator(".brand-action")
    field.click()
    pg.keyboard.type(f"Dentista {w}")
    check(action.count() == 0, f"{tag}: sem data no nome, nada muda")
    pg.keyboard.type(" amanhã às 15h"); pg.wait_for_timeout(250)
    says = " ".join(action.inner_text().split())
    check(says == "Começa: amanhã, 15:00", f"{tag}: embaixo do nome, quando começa ({says})")
    check(sheet.locator(".brand-backdrop mark").inner_text() == "amanhã às 15h", f"{tag}: o trecho pintado no próprio campo")
    x = a.evaluate(BRAND)
    check(x == RIGHT_ONE, f"{tag}: a marca no lugar do texto ({x})")
    r = action.evaluate("(b) => { const r = b.getBoundingClientRect(), t = b.previousElementSibling.getBoundingClientRect(); return [Math.round(r.height), Math.round(r.left - t.left), Math.round(r.right - t.right), Math.round(r.top - t.bottom)]; }")
    check(r == [50, 0, 0, 8], f"{tag}: o botão na largura do campo, 8 px abaixo ({r})")
    check([form("date"), form("start"), form("end")] == [day(1), "15:00", "16:00"], f"{tag}: o dia e a hora na janela")
    photo("evento")
    field.fill(f"Dentista {w} da Ana e do Beto para perguntar do aparelho, da limpeza, do raio x e do horário de janeiro " * 5 + "amanhã às 15h"); pg.wait_for_timeout(250)
    field.evaluate("(t) => { t.scrollTop = t.scrollHeight; }"); pg.wait_for_timeout(200)
    x = a.evaluate(BRAND)
    check(x["dif"] == [] and x["caixa"] == [0, 0, 0, 0] and x["dentro"] == 0 and abs(x["linhas"]) <= 1 and abs(x["rolou"]) <= 1, f"{tag}: comprido, a marca acompanha ({x})")
    field.fill(f"Dentista {w} amanhã às 15h"); pg.wait_for_timeout(150)
    sheet.locator(".sheet-actions .btn.outline.other").click(); pg.wait_for_timeout(900)
    check(sheet.count() == 1 and field.input_value() == "" and form("date") == day(0), f"{tag}: Adicionar e abrir outro volta ao dia de antes ({form('date')})")
    closes()
    log = Path(f"{data}/fake.log").read_text()
    check(f"Dentista {w}" in log and f"Dentista {w} amanhã" not in log, f"{tag}: o compromisso salvo sem a data no nome")

    # ---- Tarefa
    a.evaluate("(el) => el._openTodoForm()"); pg.wait_for_timeout(500)
    a.evaluate("(el) => el._setForm({ list: 'todo.casa' })")
    field.fill(f"Levar o carro {w} depois de amanhã às 10h"); pg.wait_for_timeout(200)
    check(action.count() == 1 and " ".join(action.inner_text().split()).endswith(", 10:00"), f"{tag}: na tarefa, o prazo com a hora")
    x = a.evaluate(BRAND)
    check(x == RIGHT_ONE, f"{tag}: na tarefa, a marca no lugar do texto ({x})")
    photo("tarefa")
    sheet.locator(".sheet-actions .btn.primary").click(); pg.wait_for_timeout(900)
    i = next((t for t in all_items() if t["summary"] == f"Levar o carro {w}"), None)
    check(i and str(i.get("due"))[:10] == day(2), f"{tag}: a tarefa salva com o prazo e sem a data no nome ({i})")

    # ---- Conta: desfazer, e a troca do Tipo leva o nome
    a.evaluate("(el) => el._openKindForm({ kind: 'conta' })"); pg.wait_for_timeout(500)
    field.fill(f"Internet {w} amanhã"); pg.wait_for_timeout(200)
    check(" ".join(action.inner_text().split()) == "Vence: amanhã" and form("date") == day(1), f"{tag}: na conta, o vencimento")
    photo("conta")
    sheet.locator(".model", has_text="Compromisso").click(); pg.wait_for_timeout(500)
    check(" ".join(action.inner_text().split()) == "Começa: amanhã" and form("date") == day(1), f"{tag}: trocado o Tipo, a data do nome continua")
    action.click(); pg.wait_for_timeout(200)
    check(action.count() == 0 and form("date") == day(0) and field.input_value().endswith("amanhã"), f"{tag}: um toque desfaz")
    closes()

    # ---- Lembrar alguém: a primeira rotina de hoje que falta
    TODAY = "const d = new Date(); d.setHours(0, 0, 0, 0); const evs = el._events(d, new Date(d.getTime() + 86400000)).filter((e) => e.kind && e.kind.kind === 'rotina' && e.uid && e.start >= d.getTime());"
    r = a.evaluate("(el) => { " + TODAY + " const e = evs.find((e) => !el._checkOf(e)); el._openEvent(e); return {key: e.key, nome: e.summary}; }"); pg.wait_for_timeout(500)
    bt = sheet.locator(".btn.remind")
    bt.scroll_into_view_if_needed()
    m = bt.evaluate("(b) => { const r = b.getBoundingClientRect(), c = b.parentNode.getBoundingClientRect(), p = b.previousElementSibling.getBoundingClientRect(); return [Math.round(r.height), Math.round(r.left - c.left), Math.round(c.right - r.right), Math.round(r.top - p.bottom)]; }")
    check(m == [50, 0, 0, 10] if phone_num else m[0] == 50 and m[2:] == [0, -50], f"{tag}: Lembrar alguém na largura da ficha, a 10 px dos outros; no computador, na linha deles ({m})")
    photo("ficha")
    bt.click(); pg.wait_for_timeout(700)
    check("Lembrar alguém" in sheet.locator("h3").inner_text() and sheet.locator(".confirm-text").inner_text() == r["nome"], f"{tag}: a janela diz qual rotina")
    check([x.strip() for x in sheet.locator(".who-btn b").all_inner_texts()] == ["Aurora", "Davi"], f"{tag}: quem tem celular, à vista")
    photo("lembrar")
    before = len(notices())
    sheet.locator(".who-btn", has_text="Davi").click(); pg.wait_for_timeout(900)
    new_ones = [x for x in notices()[before:] if "lembrou" in str(x.get("title"))]
    check(new_ones and new_ones[0]["title"] == "CronologIA · 🔔 Aurora lembrou" and new_ones[0]["message"].startswith(r["nome"]) and all(x["service"] != "mobile_app_celular_da_aurora" for x in new_ones), f"{tag}: só o celular do Davi recebe ({json.dumps(new_ones, ensure_ascii=False)[:300]})")
    check(sheet.locator(".btn.remind").count() == 1, f"{tag}: depois, volta para a ficha")
    bt.click(); pg.wait_for_timeout(700)
    sheet.locator(".who-btn", has_text="Aurora").click(); pg.wait_for_timeout(700)
    check("Davi recebeu este lembrete às" in sheet.locator("[role=alert]").inner_text(), f"{tag}: outro na mesma hora não vai, e a janela diz quando")
    photo("lembrar-espera")
    pg.go_back(); pg.wait_for_timeout(400)
    check(sheet.locator(".btn.remind").count() == 1, f"{tag}: o Voltar do celular volta para a ficha")
    closes()
    plays(new_ones[0]["data"]["actions"][0]["action"]); pg.wait_for_timeout(1500)
    done = a.evaluate("(el, r) => { " + TODAY + " const e = evs.find((e) => e.key === r.key), c = e && el._checkOf(e); return c && c.by; }", r)
    check(done == "Davi" and notices()[-1].get("message") == "clear_notification", f"{tag}: o Concluir do celular conclui por ele e tira o aviso ({done})")
    check(not errs, f"{tag}: nenhum erro na página ({errs})")
    ctx.close()


try:
    with sync_playwright() as p:
        b = p.chromium.launch()
        for t in ((390, 844, "light"), (320, 640, "dark"), (1280, 860, "light")):
            screen(b, *t)
        b.close()
finally:
    for x in procs:
        x.terminate()
print(f"{n_ok} ok, {len(failed)} com falha")
raise SystemExit(1 if failed else 0)
