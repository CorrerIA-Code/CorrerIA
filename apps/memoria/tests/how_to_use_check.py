# MemorIA 1.142.0 (FA-V01, «Como faço para…?»): a Conversa mostra a tela que a resposta diz, com o Abrir, que leva ao cartão certo, no celular
# (390 e 320 px) e no computador; todo caminho escrito no manual existe na tela, com tudo ligado.
#
# Uses the preview (no server): cd frontend && npm run build, then
#   python3 tests/how_to_use_check.py [folder for the screenshots]
import json, os, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
SHOTS = Path(sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MEMORIA_SHOTS", Path(tempfile.gettempdir()) / "memoria-shots"))
SHOTS.mkdir(parents=True, exist_ok=True)
HA_TELAS = {"Pessoas", "Aplicativo complementar", "Dispositivos e serviços", "Sistema", "Assistentes de voz", "Áreas, etiquetas e zonas", "Aplicativos", "Tags"}
RESPOSTA = "Ligue em Mais › Configurações › Opções › Nova folha."
DO_MANUAL = json.loads(subprocess.run(["node", "--input-type=module", "-e", "const { Manual } = await import(process.argv[1]); const m = new Manual('MemorIA'); console.log(JSON.stringify([m.conhecidos(), m.caminhos(process.argv[2])]))", (REPO / "rootfs/app/shared/manual.js").as_uri(), RESPOSTA], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
TUDO = {"rooms_on": True, "equips_on": True, "bens_on": True, "receita_on": True, "cats_off": False, "ai_off": False}
ABRE = """async (e, n) => { const s = window.abreCaminho.sabe(n, e._mapaTelas()); if (!s) return "sem tela"; const el = await window.abreCaminho.ir(n, { ...e._mapaTelas(), espera: 500 });
  const d = (t) => t.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase(); return !s.resto.length || (el && d(el.textContent).includes(d(n[n.length - 1]))) ? "" : "não achei " + n[n.length - 1]; }"""
n_ok, failed = 0, []


def check(c, label):
    global n_ok
    print(("PASS " if c else "FAIL ") + label, flush=True)
    if c:
        n_ok += 1
    else:
        failed.append(label)


with sync_playwright() as p:
    b = p.chromium.launch()
    for nome, w, h, tema in (("cel", 390, 844, "dark"), ("estreito", 320, 700, "light"), ("pc", 1280, 860, "light")):
        ctx = b.new_context(viewport={"width": w, "height": h}, color_scheme=tema, has_touch=w < 1000, is_mobile=w < 1000)
        ctx.set_default_timeout(8000)
        pg = ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(PREVIEW)
        pg.wait_for_timeout(1500)
        a = pg.locator("memoria-app")
        a.evaluate("async (e, app) => { await e._saveSettings({ app }); }", TUDO)
        # a prévia não tem servidor: a resposta (com o caminho que o manual conhece) entra aqui
        a.evaluate("(e, r) => { e.api.chat = async (ms) => (/como faço/i.test(ms[ms.length - 1].text) ? { reply: r[0], actions: [], caminhos: r[1] } : { reply: 'Nada hoje.', actions: [] }); e._openChat(); }", [RESPOSTA, DO_MANUAL[1]])
        chat = a.locator(".sheet .chat")
        chat.locator("textarea").click()
        chat.locator("textarea").fill("Como faço para guardar uma receita da internet?")
        chat.locator(".chat-send").click()
        linha = chat.locator(".chat-act")
        linha.wait_for()
        check(linha.inner_text().split("\n") == ["Nova folha", "Mais › Configurações › Opções", "Abrir"], f"{nome}: a tela da resposta, com o Abrir ({linha.all_inner_texts()})")
        check(linha.evaluate("(x) => { const s = x.closest('.chat').getBoundingClientRect(), r = x.getBoundingClientRect(), b = x.querySelector('button').getBoundingClientRect(); return r.left >= s.left - 1 && r.right <= s.right + 1 && b.right <= r.right; }"), f"{nome}: nada passa da largura")
        check(chat.locator(".chat-all").count() == 0, f"{nome}: o Abrir não entra no Fazer todas")
        pg.wait_for_timeout(300)
        pg.screenshot(path=str(SHOTS / f"como-usar-resposta-{nome}.png"))
        linha.locator("button").click()
        pg.wait_for_timeout(1000)
        alvo = a.evaluate("(e) => { const c = [...e.renderRoot.querySelectorAll('.panel h2')].find((x) => x.textContent.trim() === 'Nova folha'); const r = c && c.getBoundingClientRect(); const d = c && c.closest('[aria-expanded]'); return { path: e._path, chat: !!e.renderRoot.querySelector('.sheet .chat'), aberto: d ? d.getAttribute('aria-expanded') : '', vista: !!r && r.top >= 0 && r.top < innerHeight }; }")
        check(alvo["path"] == "/config/opcoes" and not alvo["chat"] and alvo["aberto"] != "false" and alvo["vista"], f"{nome}: o Abrir leva ao cartão, aberto e à vista ({alvo})")
        pg.screenshot(path=str(SHOTS / f"como-usar-abriu-{nome}.png"))
        if nome == "cel":
            # todo caminho que o manual escreve existe na tela (o Atalho no celular só aparece dentro do Home Assistant)
            ruins = []
            for nomes in DO_MANUAL[0]:
                r = a.evaluate(ABRE, nomes)
                if r and nomes[-1] != "Atalho no celular" and not (r == "sem tela" and nomes[2:3] and nomes[2] in HA_TELAS):
                    ruins.append(f"{' › '.join(nomes[1:])}: {r}")
            check(not ruins, f"os caminhos do manual existem na tela ({ruins})")
        check(not errs, f"{nome}: sem erro na página {errs[:2]}")
        ctx.close()
    b.close()
print(f"{n_ok} checks passed" + (f", FAILED: {failed}" if failed else ""))
sys.exit(1 if failed else 0)
