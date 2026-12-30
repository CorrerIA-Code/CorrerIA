# ResolvIA: o pé de cada janela da prévia (tests/window_footer.py), em 390, 320 e 1280 px. Depois, o aviso de baixo com uma janela aberta (o curto, o de duas
# linhas e o com botão), que nunca cobre os botões do pé, também no tablet, numa tela baixa do computador e no modo janela do CorrerIA; e a folga da
# borda de baixo do aparelho, dentro do pé.
import os, sys
from playwright.sync_api import sync_playwright
REPO = os.environ["E2E_RESOLVIA"].replace("\\", "/")
sys.path.insert(0, f"{REPO}/tests")
from window_footer import Foot
opens = lambda js: f"""async () => {{ const el = document.querySelector('resolvia-panel'); if (el._sheet) await el._closeSheet(true); if (el._sel) {{ el._endSelect(); await new Promise((r) => setTimeout(r, 300)); }} delete el._aiInfo;
  const l = el._list('todo.casa'), its = l.items.filter((i) => i.status !== 'completed'); {js}; await el.updateComplete; }}"""
ITEMS = "Array.from({ length: 8 }, (_, i) => ({ text: 'Item ' + (i + 1), on: true, target: null }))"
HAS_SAVED = "el._setForm({ aviso: 'O item foi salvo, mas faltou salvar os pontos. Salve de novo.' })"
NO_AI = "el._aiInfo = () => ({ ready: false })"
revision = lambda more="{}": f"el._openImport(l.id, 'text'); el._setForm({{ step: 'review', items: {ITEMS}, ...{more} }})"
DIALOGS = [("Nova tarefa", opens("el._openAdd(l.id)")), ("Nova tarefa, Mais detalhes", opens("el._openAdd(l.id); await el.updateComplete; el.renderRoot.querySelector('.detail-line').click()")),
           ("Nova tarefa, Mais detalhes fechado de novo", opens("el._openAdd(l.id); await el.updateComplete; el.renderRoot.querySelector('.detail-line').click()")), ("Nova tarefa, com o aviso", opens(f"el._openAdd(l.id); {HAS_SAVED}")),
           ("Editar tarefa", opens("el._openEdit(l, its[0])")), ("Item do CronologIA", opens("el._openEdit(l, its[0]); el._setForm({ mirrored: { tipo: 'rotina' } })")),
           ("Nova lista", opens("el._openNewList()")), ("Personalizar lista", opens("el._openCustomize(l)")), ("Personalizar lista, com o aviso", opens(f"el._openCustomize(l); {HAS_SAVED}")),
           ("Alterar itens", opens("el._go('/lista/' + l.id); await el.updateComplete; el._startSelect(l); its.slice(0, 3).forEach((i) => el._toggleSel(i)); el._openBulk()")),
           ("Colar mensagem", opens("el._openImport(l.id, 'text')")), ("Colar mensagem, sem a IA", opens(f"{NO_AI}; el._openImport(l.id, 'text')")),
           ("Lendo", opens("el._openImport(l.id, 'text'); el._setForm({ step: 'loading', loadingText: 'Separando os itens…' })")), ("Revisar a lista", opens(revision())),
           ("Revisar a lista, sem a IA", opens(f"{NO_AI}; {revision()}")), ("Falar", opens("el._openImport(l.id, 'voice')")), ("Limpar concluídos", opens("el._confirmClearDone(l)")),
           ("Ordem dos cartões do Agora", opens("el._openSheet('cards')")), ("Ordem dos cartões dos Gráficos", opens("el._openSheet('graficos')")),
           ("Ordem dos cartões do Relatório, com as listas", opens("el._setRepItems(true); el._openSheet('relatorio')"))]
URL = f"file:///{REPO.lstrip('/')}/preview/resolvia-preview.html"
LONG = "O arquivo passa de 500 MB, o máximo para importar. Copie o .zip para a pasta share/resolvia do Home Assistant e use Ver backups."
NOTICE = "async ([texto, acao]) => { const el = document.querySelector('resolvia-panel'); el._showToast(texto, acao ? { label: 'Desfazer', run() {} } : null); await el.updateComplete; }"
MEASURE_JS = """() => { const raiz = document.querySelector('resolvia-panel').renderRoot, q = (e) => e.getBoundingClientRect(), s = raiz.querySelector('.sheet'), p = s.querySelector(':scope > .sheet-actions'), a = q(raiz.querySelector('.toast'));
  const botoes = [...p.querySelectorAll('button')].map(q);
  return { cobre: botoes.some((b) => a.top < b.bottom && a.bottom > b.top && a.left < b.right && a.right > b.left), fora: a.top < 0 || a.bottom > innerHeight || a.left < 0 || a.right > innerWidth,
    folga: parseFloat(getComputedStyle(p).paddingBottom), solto: Math.round(Math.abs(q(s).bottom - q(p).bottom)), baixo: innerHeight - Math.max(...botoes.map((b) => b.bottom)) }; }"""


def notices():
    errors, times = [], 0
    with sync_playwright() as p:
        b = p.chromium.launch()
        # w, h, o endereço, a folga que o pé tem de ter com a borda do aparelho de 34 px
        for w, h, where, leeway in ((390, 844, "", 56), (320, 568, "", 56), (820, 1180, "", 56), (1000, 600, "", 22), (1280, 720, "", 22), (390, 844, "?novo=item&janela=1", 56), (1280, 720, "?novo=item&janela=1", 56)):
            ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=w < 1000, locale="pt-BR", timezone_id="America/Sao_Paulo")
            pg = ctx.new_page(); pg.goto(URL + where); pg.wait_for_selector("resolvia-panel .page-title, resolvia-panel .sheet"); pg.wait_for_timeout(700)
            if not where: pg.evaluate(DIALOGS[1][1]); pg.wait_for_timeout(450)
            name = f"{w}x{h}{' janela' if where else ''}"
            for text, action in (("Item salvo", False), (LONG, False), (LONG, True)):
                pg.evaluate(NOTICE, [text, action]); pg.wait_for_timeout(400); m = pg.evaluate(MEASURE_JS); times += 1
                if m["cobre"] or m["fora"]: errors.append(f"{name}: o aviso {'cobre os botões' if m['cobre'] else 'sai da tela'} ({text[:12]}…{', com botão' if action else ''})")
            ctx.new_cdp_session(pg).send("Emulation.setSafeAreaInsetsOverride", {"insets": {"bottom": 34}}); pg.wait_for_timeout(150); m = pg.evaluate(MEASURE_JS); times += 1
            if m["folga"] != leeway or (not where and (m["solto"] > 1 or m["baixo"] < leeway - 1)): errors.append(f"{name}: a folga de baixo do pé, {leeway} px ({m})")
            ctx.close()
        b.close()
    return errors, times


if __name__ == "__main__":
    ruler = Foot(URL, DIALOGS, foot=":scope > .sheet-actions", is_ready="resolvia-panel .page-title")
    errors = ruler.measure()
    they_scroll = sorted({n for (n, w), r in ruler.seen_items.items() if r.get("alto", 0) > 60})
    for e in errors: print("FAIL " + e)
    if len(they_scroll) < 5: errors.append("poucas"); print(f"FAIL poucas janelas compridas para medir ({they_scroll})")
    more, times = notices() if os.environ.get("SCREEN_READER") != "only" else ([], 0)
    for e in more: print("FAIL " + e)
    errors += more
    print(f"{len(errors)} FAILED" if errors else f"{len(DIALOGS) * 3 + times} checks passed ({len(they_scroll)} janelas rolam)")
    sys.exit(1 if errors else 0)
