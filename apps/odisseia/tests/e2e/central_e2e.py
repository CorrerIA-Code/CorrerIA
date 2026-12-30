"""O Claude e o Gemini pelo CorrerIA, de ponta a ponta, na largura de um celular (390 px). Com o central.json do CorrerIA (inventado; as chaves ficam
lá) e «Usar com o CorrerIA» ligado, as caixas Para conversar e Para ler fotos mostram «Claude pelo CorrerIA» e «Gemini pelo CorrerIA» (a de
pesquisar, não); escolhido o Claude, a Conversa vai pelo CorrerIA de mentira (sem rede) e o Uso da IA mostra os tokens de verdade, o custo e onde
ficam o consumo e o limite; o central.json some, «Verificar de novo»: a escolhida fica na caixa só com o nome, que cabe fechada a 390 px, e o
porquê vai no alto do cartão. Pessoas e títulos inventados. Roda pelo tests/e2e/run.sh (as capturas em $E2E_TMP/shots)."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from playwright.sync_api import sync_playwright  # noqa: E402

from tests import support  # noqa: E402  (o TMDB e o IGDB de mentira; os dados numa pasta temporária)
from tests.support import S  # noqa: E402
from tests.test_central_ai import LEFT, FakeCorreria, central  # noqa: E402
from tests.test_screen_central import FITS, OPTIONS  # noqa: E402

SHOTS = os.path.join(os.environ.get("E2E_TMP") or support.FOLDER, "shots")
os.makedirs(SHOTS, exist_ok=True)
USAGE = {"entrada": 1800, "saida": 200, "custo_usd": 0.0042}
failures = []


def checks(cond, msg):
    print(("ok " if cond else "FALHOU ") + msg, flush=True)
    if not cond:
        failures.append(msg)


support.clear()
S.store_key(support.KEY)
S.add({"tipo": "filme", "tmdb": 101, "situacao": "quero"}, "person.ana")
base = support.Server.do_upload()
cr = FakeCorreria(lambda c: (200, {"data": {"resposta": "Vocês querem ver *A Grande Viagem*."}, "ia": c["ia"], "modelo": "modelo-claude", "uso": USAGE}, {}))
central(S.HUB_FILE, cr.url)
errors = []
with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 390, "height": 844}, color_scheme="dark")
    pg.set_default_timeout(8000)
    pg.on("pageerror", lambda e: errors.append(str(e)))

    def integrations():
        pg.click("#nav [data-v=mais]")
        pg.click("[data-a=ir-config]")
        pg.click("[data-a=aba][data-v=integracoes]")
        pg.wait_for_selector("#ia .status:not(.manual)")

    def status():
        return pg.eval_on_selector_all("#ia .status", "ps => ps.map(p => p.textContent)")

    pg.goto(base + "/")
    pg.wait_for_selector("#app .card")
    integrations()
    checks(pg.eval_on_selector_all("#ai-conversation option", OPTIONS) == ["Padrão do Home Assistant", "IA simulada (teste)"], "sem o CorrerIA ligado: só as do Home Assistant")
    pg.click("#correria [data-a=aj][data-k=correria]")
    pg.wait_for_function("() => document.querySelectorAll('#ai-conversation option').length === 4")
    two = ["Claude pelo CorrerIA", "Gemini pelo CorrerIA"]
    checks(pg.eval_on_selector_all("#ai-conversation option", OPTIONS)[2:] == two, "Para conversar: o Claude e o Gemini pelo CorrerIA")
    checks(pg.eval_on_selector_all("#ai-photos option", OPTIONS)[2:] == two, "Para ler fotos: também")
    checks(pg.eval_on_selector_all("#ai-research option", OPTIONS) == ["Igual à de conversar", "IA simulada (teste)"], "Para pesquisar na internet: não")
    pg.select_option("#ai-conversation", "correria.claude")
    pg.wait_for_function("() => document.querySelector('#ia .status').textContent === 'Pronta. Usando Claude pelo CorrerIA.'")
    checks(S.read()["ajustes"]["ia_conversa"] == "correria.claude", "a escolhida fica salva")
    pg.locator("#ia").screenshot(path=os.path.join(SHOTS, "central-escolhido.png"))
    # a Conversa pelo CorrerIA
    pg.click("#nav [data-v=agora]")
    pg.click("#app .chat-top")
    pg.wait_for_selector(".page-sheet.conversation")
    pg.fill("#conv-text", "O que a gente quer ver?")
    pg.click(".page-sheet [data-a=conv-enviar]")
    pg.wait_for_function("() => document.querySelector('.page-sheet .msgs').innerText.includes('Vocês querem ver')")
    checks(len(cr.requests) == 1 and cr.requests[0][1].get("X-App") == "odisseia" and cr.requests[0][2]["ia"] == "correria.claude", "a Conversa foi pelo CorrerIA")
    pg.screenshot(path=os.path.join(SHOTS, "central-conversa.png"))
    pg.go_back()
    pg.wait_for_selector(".page-sheet", state="detached")
    # o Uso da IA: os tokens de verdade, o custo e a nota
    integrations()
    pg.wait_for_selector("#uso-ia .usage-tiles")
    pg.click("#uso-ia summary")
    last = pg.eval_on_selector("#uso-ia details li", "l => l.innerText.replace(/\\s+/g, ' ')")
    checks("Claude pelo CorrerIA" in last and "2,0 mil tokens · US$ 0,0042" in last and "≈" not in last, f"o Uso da IA com os tokens e o custo ({last})")
    checks("o limite de cada módulo, em Chaves para os módulos" in pg.inner_text("#uso-ia"), "a nota de onde ficam o consumo e o limite")
    pg.locator("#uso-ia").screenshot(path=os.path.join(SHOTS, "central-uso.png"))
    # a chave saiu do CorrerIA
    os.remove(S.HUB_FILE)
    pg.click("#ia [data-a=ia-verificar]")
    pg.wait_for_function("t => document.querySelector('#ia .status:not(.manual)') && document.querySelector('#ia .status').textContent === t", arg=LEFT)
    checks(status() == [LEFT], "o porquê no alto do cartão")
    checks(pg.input_value("#ai-conversation") == "correria.claude", "nunca outra no lugar")
    fits = pg.evaluate(FITS, "#ai-conversation")
    checks(fits["texto"] == "Claude pelo CorrerIA" and fits["largura"] <= fits["livre"], f"390 px: só o nome, e ele cabe na caixa fechada ({fits})")
    checks(pg.locator("#app .chat-top").count() == 0, "a Conversa sai do alto até escolher outra")
    checks(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), "nada passa da largura")
    pg.locator("#ia").screenshot(path=os.path.join(SHOTS, "central-saiu.png"))
    nav.close()
cr.close()
checks(errors == [], f"nenhum erro na página {errors}")
sys.exit(1 if failures else 0)
