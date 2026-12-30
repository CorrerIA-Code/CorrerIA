"""Verificações dos testes visuais. Cada uma imprime "ok <o quê>" ou "FALHOU <o quê>: <detalhe>";
o run.sh dá o teste como falho se aparecer qualquer linha FALHOU (o script segue até o fim, para as capturas)."""
import json
import os
import re
import sys
from datetime import date

if os.environ.get("COBERTURA_TELA"):  # a medida da tela (tools/screen_coverage.py --juntar): as páginas deste script contam
    sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

failures = []


def spaces(x):
    """Na tela, o «R$ 5», o « ·» e o «50 mil» não quebram a linha (o espaço deles é o \\xa0); aqui, como o espaço comum."""
    if isinstance(x, (list, tuple)):
        return type(x)(spaces(i) for i in x)
    return x.replace("\xa0", " ") if isinstance(x, str) else x


def _exit_path(ok, the_what, detail=""):
    if ok:
        print("ok", the_what)
    else:
        failures.append(the_what)
        print("FALHOU", the_what + (": " + detail if detail else ""))
    return ok


def is_equal(obtained, awaited, the_what):
    return _exit_path(spaces(obtained) == spaces(awaited), the_what, f"veio {obtained!r}, esperado {awaited!r}")


def has(text, excerpt, the_what):
    return _exit_path(spaces(excerpt) in spaces(text or ""), the_what, f"{excerpt!r} não está em {str(text)[:160]!r}")


def without(text, excerpt, the_what):
    return _exit_path(spaces(excerpt) not in spaces(text or ""), the_what, f"{excerpt!r} está em {str(text)[:160]!r}")


def yes(cond, the_what, detail=""):
    return _exit_path(bool(cond), the_what, str(detail))


def state(pg):
    """Os dados que o servidor tem agora."""
    return json.loads(pg.evaluate("fetch('api/state').then(r=>r.text())"))


def month(delta=0, today=None):
    """AAAA-MM de daqui a delta meses."""
    h = today or date.today()
    m = h.year * 12 + h.month - 1 + delta
    return f"{m // 12:04d}-{m % 12 + 1:02d}"


def values(text):
    """Os valores em reais de um texto, na ordem ("R$ 1.234,56 → R$ 2.000" -> [1234.56, 2000.0])."""
    return [float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"R\$\s*(\d[\d.]*(?:,\d{1,2})?)", text or "")]


def values_s(text):
    """Como valores, mas com o sinal: "−R$ 1.234", "-R$ 5" e "R$ -367" saem negativos."""
    return [(-1 if (s1 or s2) else 1) * float(n.replace(".", "").replace(",", "."))
            for s1, s2, n in re.findall(r"([−-])?\s*R\$\s*([−-])?\s*(\d[\d.]*(?:,\d{1,2})?)", text or "")]


def near(a, b, the_what, tol=0.011):
    return _exit_path(a is not None and b is not None and abs(a - b) <= tol, the_what, f"veio {a!r}, esperado {b!r}")


def photo(pg, target, full_path):
    """A captura de um pedaço da tela (o seletor ou o locator). Redesenhado na hora (o render depois de salvar), tenta de
    novo: é só a imagem, não confere nada."""
    for _ in range(3):
        try:
            (pg.locator(target) if isinstance(target, str) else target).screenshot(path=full_path)
            return
        except Exception:
            pg.wait_for_timeout(400)


def go_to_more(pg, screen, tab=None, waits=400):
    """Abre uma tela de Mais pelo menu, como a pessoa faz: Mais (embaixo, ou na barra lateral no computador), a linha
    (bancos, caixa, invest ou config) e, em Configurações, a aba (integracoes, dados, aparencia ou opcoes)."""
    pg.click('#sidebar [data-v="mais"]' if pg.locator('#sidebar [data-v="mais"]').is_visible() else '#nav [data-v="mais"]')
    pg.wait_for_timeout(200)
    pg.click(f'#app .menu-row[data-v="{screen}"]')
    pg.wait_for_timeout(waits)
    if tab:
        pg.click(f'#app .more-tab-row [data-a="mais-aba"][data-v="{tab}"]')
        pg.wait_for_timeout(waits)


def data(pg, id_, iso):
    """Escolhe uma data no campo de data (os atalhos ou o Outra data, o mês e o dia), como a pessoa faz."""
    box = f'[data-dc="{id_}"]'
    shortcut = pg.locator(f'{box} .date-choice-ch .chip[data-v="{iso}"]')
    if shortcut.count():
        shortcut.first.click()
        pg.wait_for_timeout(200)
        return
    if not pg.locator(f'{box} .cal').count():
        pg.click(f'{box} [data-a="dc-cal"]')
    for _ in range(120):
        day = pg.locator(f'{box} .cal-d[data-v="{iso}"]')
        if day.count():
            day.click()
            pg.wait_for_timeout(200)
            return
        current = pg.locator(f'{box} .cal-d').first.get_attribute("data-v")
        pg.click(f'{box} [data-a="dc-mes"][data-v="{1 if iso > current else -1}"]')
    raise AssertionError(f"não achei o dia {iso} no campo {id_}")
