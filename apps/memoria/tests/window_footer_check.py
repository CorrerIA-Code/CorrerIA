# MemorIA 1.129.0: o pé de cada janela da prévia (tests/window_footer.py), em 390, 320 e 1280 px.
#   python3 tests/window_footer_check.py [pasta das capturas]
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from window_footer import Foot, long_notice

REPO = Path(__file__).resolve().parent.parent
PREVIEW = os.environ.get("MEMORIA_PREVIEW_URL") or (REPO / "preview" / "memoria-preview.html").as_uri()
if len(sys.argv) > 1:
    os.environ["PE_FOTOS"] = sys.argv[1]
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
opens = lambda js: f"async () => {{ const el = document.querySelector('memoria-app'), d = el._data; if (el._sheet) await el._closeSheet(); {js}; await el.updateComplete; }}"
DIALOGS = [("Novo bloco", opens("el._openBlockSheet(null)")), ("Ajustes do bloco", opens("el._openBlockSheet(d.blocks.find((b) => b.times && b.times.length) || d.blocks[0])")),
           ("Nova categoria", opens("el._openCategorySheet(null)")), ("Editar categoria", opens("el._openCategorySheet(d.categories[0])")),
           ("Adicionar link", opens("el._openLinkSheet(d.pages[0].id)")), ("Ajustes da folha", opens("const p = d.pages[0]; el._openSheet('pagemenu', { page: p.id, times: ['09:00'], dur: 0, block: p.block })")),
           ("Wi-Fi da visita", opens("el._openWifi(d.pages[0].id)")),
           ("Alterar blocos", opens("el._sel = new Set(d.blocks.slice(0, 3).map((b) => b.id)); el._openBulk(d.blocks)")),
           ("Importar textos", opens("await el._checksTexts([1, 2, 3].map((n) => new File([`Folha ${n}\\n\\nTexto da folha ${n}`], `Bloco ${n}.md`)))")),
           ("Escrever", opens("el._openNew('pick'); el._setForm({ step: 'escrever', result: 'Lista de compras' })")),
           ("Colar mensagem", opens("el._openNew('text')")),
           ("Revisar", opens("el._openNew('pick'); el._setForm({ step: 'review', result: 'Lista de compras' })")),
           ("Ordem dos cartões dos Gráficos", opens("el._openSheet('graficos')")), ("Ordem dos cartões do Relatório", opens("el._openSheet('relatorio')"))]
ruler = Foot(PREVIEW, DIALOGS, foot=":scope > .sheet-actions", is_ready="memoria-app .page-title")
errors = ruler.measure() + long_notice(PREVIEW, "memoria-app", dict(DIALOGS)["Ajustes do bloco"])
they_scroll = sorted({n for (n, w), r in ruler.seen_items.items() if r.get("alto", 0) > 60})
for e in errors:
    print("FAIL " + e)
if len(they_scroll) < 3:
    errors.append("poucas")
    print(f"FAIL poucas janelas compridas para medir ({they_scroll})")
print(f"{len(errors)} FAILED" if errors else f"{len(DIALOGS) * 3 + 2} checks passed ({len(they_scroll)} janelas rolam: {', '.join(they_scroll)})")
sys.exit(1 if errors else 0)
