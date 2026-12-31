# CronologIA: o pé de cada janela da prévia (tests/window_footer.py), em 390, 320 e 1280 px.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from window_footer import Foot, long_notice
REPO = os.environ["E2E_CRONOLOGIA"].replace("\\", "/")
opens = lambda js: f"async () => {{ const el = document.querySelector('cronologia-app'); if (el._sheet) await el._closeSheet(); {js}; await el.updateComplete; }}"
new_item = lambda kind: opens(f"el._openKindForm({{ kind: '{kind}' }})")
# a ficha de uma coisa do índice (a primeira daquele tipo)
info_card = lambda where: opens(f"el._openIndexItem(el._ix().{where}.find((x) => x.uid))")
DIALOGS = [("Novo compromisso", opens("el._openForm({})")), ("Nova rotina", new_item("rotina")), ("Novo remédio", new_item("remedio")), ("Nova conta", new_item("conta")),
           ("Nova manutenção", new_item("manutencao")), ("Nova tarefa", opens("el._openTodoForm()")), ("Ficha da rotina", info_card("routines")), ("Ficha do remédio", info_card("meds")),
           ("Ficha da manutenção", info_card("maint")), ("Dias fora", opens("el._openOutside()")), ("Exportar", opens("el._openExport()")), ("Calendário", opens("el._openCalSheet(el._cals()[0])")),
           ("Nova pessoa", opens("el._openPerson()")), ("Novo voo", opens("el._openFlightForm()")), ("Prêmio", opens("el._openPrize('week')")), ("Demérito", opens("el._openDemeritForm()")),
           ("Manutenção da casa", opens("el._openSheet('maint')")), ("Falar", opens("el._openImport('voice')")), ("Adicionar com IA", opens("el._openImport('text')")),
           # O Voltar à ordem de sempre, no pé da Ordem dos cartões
           ("Ordem do Agora", opens("el._openSheet('nowcards')")), ("Ordem dos Gráficos", opens("el._openSheet('graficos')")), ("Ordem do Relatório", opens("el._openSheet('relatorio')")),
           # O apagado de um calendário que não existe mais, e o Tirar do Google
           ("Trazer de volta", opens("el._openSheet('apagados', { list: [], escolhe: { id: 'x', tipo: 'manutencao', summary: 'Podar a cerca viva', calendario: 'Clube' }, cal: el._defaultCal() })")),
           ("Tirar do Google", opens("el._confirmCopies()"))]
URL = f"file:///{REPO.lstrip('/')}/preview/cronologia-preview.html"
ruler = Foot(URL, DIALOGS, foot=":scope > .sheet-actions", is_ready="cronologia-app .page-title")
errors = ruler.measure() + long_notice(URL, "cronologia-app", dict(DIALOGS)["Novo compromisso"])
they_scroll = sorted({n for (n, w), r in ruler.seen_items.items() if r.get("alto", 0) > 60})
for e in errors: print("FAIL " + e)
if len(they_scroll) < 5: errors.append("poucas"); print(f"FAIL poucas janelas compridas para medir ({they_scroll})")
print(f"{len(errors)} FAILED" if errors else f"{len(DIALOGS) * 3 + 2} checks passed ({len(they_scroll)} janelas rolam)")
sys.exit(1 if errors else 0)
