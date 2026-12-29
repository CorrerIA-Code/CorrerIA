"""O robô das tabelas: põe em dia os preços das IAs, todo dia, e os limites do Google, a lista da Farmácia Popular e os aeroportos, toda semana, e vigia as páginas das outras. A página
que não respondeu fica no pending.json e é tentada de novo todo dia. Só lê a internet e escreve na pasta das tabelas; quem publica e abre as issues é o tables.yml, com o
que fica na pasta do --out.

python3 robot/update.py --tables tables --out saida     # como a ação roda
python3 robot/update.py --tables tables                 # só lê e diz o que faria
python3 robot/update.py --tables tables --daily         # só os preços das IAs e o que ficou para trás"""
import argparse
import datetime
import json
import os
import re
import urllib.parse

import ai_prices
import airports
import fetch
import google_limits
import holidays
import popular_pharmacy
import watch

BRASILIA = datetime.timezone(datetime.timedelta(hours=-3))
PHARMACY, AIRPORTS, HOLIDAYS = "Farmácia Popular", "Aeroportos", "Feriados"
BY_HAND, OLD_DAYS = ("home-limits", "bank-notices", "peak-hours", "service-addresses"), 365  # as tabelas sem página que um robô leia, e de quanto em quanto tempo uma pessoa confere
LATE_DAYS = 7  # há quantos dias uma página não responde para a rodada ficar vermelha e abrir uma issue
ALIVE_DAYS = 28  # o GitHub desliga a ação agendada de um repositório parado há 60 dias: o dia da conferência é gravado antes disso
WHAT_TO_DO = ("**O que fazer:** abra a página, veja se {tables} muda e, se mudar, corrija a tabela e ponha o dia de hoje em `updated`. "
              "As casas recebem em até um dia. Se não mudar nada, feche esta issue.")


def clean(text):
    return re.sub(r"[\x00-\x1f\x7f]+", " ", text)


def say(text):
    """Uma linha no registro. O GitHub lê como ordem a linha que começa com «::» ou «##[»; o texto daqui pode ter vindo de uma página."""
    print("- " + clean(text))


def quote(text):
    """O que veio de fora, num bloco que não vira formatação nem chama ninguém."""
    return "```diff\n" + re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", text).replace("```", "'''") + "\n```"


def load(folder, name):
    with open(os.path.join(folder, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)


def write(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def run_ai_prices(folder, today, save, get=fetch.page, download=fetch.download):
    """(as issues, o que não deu para ler, a frase do commit, o resumo da ação)."""
    before = load(folder, "ai-prices")
    table, wrong, failed = ai_prices.update(before, today, get)
    changed = ai_prices.changes(before["data"], table["data"])
    issues = []
    for company, name in ai_prices.NAMES.items():
        reason = wrong.get(company) or failed.get(company)
        say(f"Preços do {name}: " + (f"ficam os de antes. {reason}" if reason else "lidos"))
        if company in wrong:
            issues.append({"mark": f"ai-prices {company} {today[:7]} {watch.fingerprint(reason)[:16]}", "title": f"Preços das IAs: não entendi a página do {name}",
                           "body": f"**Onde:** {ai_prices.PAGES[company]}\n\nContinuam valendo os preços de antes. Depois de 7 dias, o CorrerIA usa os do models.dev.\n\n{quote(reason)}\n\n"
                                   "**O que fazer:** abra a página. Se ela mudou de forma, o `robot/ai_prices.py` precisa aprender a nova."})
    for line in changed:
        say(f"mudou: {line}")
    try:
        different = ai_prices.compare_models_dev(table["data"], download(ai_prices.MODELS_DEV), today)
        rows = "".join(f"| `{model}` | {field.replace('_', ' ')} | {here:g} | {there:g} |\n" for model, field, here, there in different)
        compared = f"| Modelo | Preço | Página oficial | models.dev |\n|---|---|---|---|\n{rows}" if rows else "Tudo igual ao models.dev.\n"
    except (fetch.FetchError, ValueError, LookupError, TypeError, AttributeError) as e:
        compared = f"O models.dev não respondeu ({type(e).__name__}).\n"
    summary = "## Preços das IAs\n\n" + ("".join(f"- {line}\n" for line in changed) or "Nenhum preço mudou.\n") + f"\n### Diferenças para o models.dev\n\n{compared}"
    if save and table != before:
        write(os.path.join(folder, "ai-prices.json"), ai_prices.dump(table))
    message = f"Preços das IAs: {'; '.join(changed)}"[:300] if changed else "Preços das IAs: lidos, sem mudança"
    return issues, [f"Preços do {ai_prices.NAMES[c]}: {reason}" for c, reason in failed.items()], message if table != before else "", summary


def run_google_limits(folder, today, save, due=lambda name: True, get=fetch.page):
    """(as issues, o que não deu para ler, a frase do commit)."""
    before, names = load(folder, "google-limits"), {page: f"Limites do {name}" for page, name in google_limits.NAMES.items()}
    pages = [page for page, name in names.items() if due(name)]
    table, wrong, failed = google_limits.update(before, today, get, pages)
    changed = google_limits.changes(before["data"], table["data"])
    for page in pages:
        reason = wrong.get(page) or failed.get(page)
        say(f"{names[page]}: " + (f"ficam os de antes. {reason}" if reason else "lidos"))
    for line in changed:
        say(f"mudou: {line}")
    if save and table != before:
        write(os.path.join(folder, "google-limits.json"), google_limits.dump(table))
    issues = [{"mark": f"google-limits {page} {today[:7]} {watch.fingerprint(reason)[:16]}", "title": f"{names[page]}: não entendi a página",
               "body": f"**Onde:** {google_limits.READABLE[page]}\n\nContinuam valendo os limites de antes.\n\n{quote(reason)}\n\n"
                       "**O que fazer:** abra a página. Se ela mudou de forma, o `robot/google_limits.py` precisa aprender a nova."} for page, reason in wrong.items()]
    message = f"Limites do Google: {'; '.join(changed)}" if changed else "Limites do Google: lidos, sem mudança"
    return issues, [f"{names[page]}: {reason}" for page, reason in failed.items()], message if table != before else ""


def run_popular_pharmacy(folder, today, save, update=popular_pharmacy.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    try:
        table, said, _ = update(load(folder, "popular-pharmacy"), today)
    except popular_pharmacy.WrongList as e:
        url, reason = getattr(e, "url", popular_pharmacy.START), str(e)
        say(f"Farmácia Popular: a lista nova não entrou. {reason}")
        return [{"mark": f"popular-pharmacy {watch.fingerprint(url + reason)[:16]}", "title": "Farmácia Popular: a lista nova não passou na conferência",
                 "body": f"A lista mais nova está em {url}, e continua valendo a de antes.\n\n{quote(reason)}\n\n"
                         "**O que fazer:** abra o PDF. Se ele está certo, o `robot/popular_pharmacy.py` precisa aprender a mudança."}], [], ""
    except fetch.FetchError as e:
        say(f"Farmácia Popular: não li. {e}")
        return [], [f"{PHARMACY}: {e}"], ""
    say(f"Farmácia Popular: {'mudou' if table else 'em dia'}, {said}")
    if table and save:
        write(os.path.join(folder, "popular-pharmacy.json"), popular_pharmacy.dump(table))
    return [], [], f"Farmácia Popular: {said}" if table else ""


def run_airports(folder, today, save, update=airports.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    try:
        table, said = update(load(folder, "airports"), today)
    except airports.WrongList as e:
        say(f"Aeroportos: a lista nova não entrou. {e}")
        return [{"mark": f"airports {watch.fingerprint(str(e))[:16]}", "title": "Aeroportos: a lista nova não passou na conferência",
                 "body": f"A lista está em {airports.SOURCE}, e continua valendo a de antes.\n\n{quote(str(e))}"}], [], ""
    except fetch.FetchError as e:
        say(f"Aeroportos: não li. {e}")
        return [], [f"Aeroportos: {e}"], ""
    say(f"Aeroportos: {'mudou' if table else 'em dia'}, {said}")
    if table and save:
        write(os.path.join(folder, "airports.json"), airports.dump(table))
    return [], [], f"Aeroportos: {said}" if table else ""


def run_holidays(folder, today, save, download=fetch.download):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque a tabela não muda sozinha)."""
    try:
        lines = holidays.compare(load(folder, "holidays"), today, download)
    except holidays.WrongList as e:
        say(f"Feriados: não conferi. {e}")
        return [{"mark": f"holidays {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": "Feriados: não entendi a lista da BrasilAPI",
                 "body": f"**Onde:** {holidays.API.format(today[:4])}\n\nContinuam valendo as datas de antes.\n\n{quote(str(e))}\n\n**O que fazer:** abra o endereço. Se a lista mudou de forma, o "
                         "`robot/holidays.py` precisa aprender a nova."}], [], ""
    except fetch.FetchError as e:
        say(f"Feriados: não conferi. {e}")
        return [], [f"{HOLIDAYS}: {e}"], ""
    say(f"Feriados: {'; '.join(lines) if lines else 'iguais aos da BrasilAPI'}")
    if not lines:
        return [], [], ""
    difference = "\n".join(lines)
    return [{"mark": f"holidays {watch.fingerprint(difference)[:16]}", "title": "Feriados: a BrasilAPI tem uma data diferente",
             "body": f"**Onde:** {holidays.API.format(today[:4])}\n\n{quote(difference)}\n\n**O que fazer:** se é uma lei nova, ponha a data em `tables/holidays.json`, com o ano em `desde`, e o "
                     "dia de hoje em `updated`. Se o erro é da BrasilAPI, feche esta issue."}], [], ""


def run_watch(folder, today, save, due=lambda name: True, read_all=watch.read_all):
    """(as issues, o que não deu para ler)."""
    path, texts_folder = os.path.join(folder, "watch.json"), os.path.join(folder, "watch")
    state = load(folder, "watch") if os.path.exists(path) else {"checked": "", "pages": {}}
    before = {}
    for name in state["pages"]:
        if os.path.exists(os.path.join(texts_folder, f"{name}.txt")):
            with open(os.path.join(texts_folder, f"{name}.txt"), encoding="utf-8") as f:
                before[name] = f.read()
    sources = {table: load(folder, table)["source"] for p in watch.PAGES for table in p[1]}
    texts, failed, wrong = read_all(sources, due)
    pages, changes = watch.compare(state["pages"], before, texts, sources, today)
    changed = {c["name"] for c in changes}
    for name in texts:
        say(f"{name}: {'MUDOU' if name in changed else 'igual' if name in state['pages'] else 'primeira leitura'}, {len(texts[name])} letras")
    for name, reason in (failed | wrong).items():
        say(f"{name}: não li. {reason}")
    old = datetime.date.fromisoformat(state["checked"]) if state["checked"] else datetime.date.min
    if save and (pages != state["pages"] or (datetime.date.fromisoformat(today) - old).days >= ALIVE_DAYS):
        for name in texts:
            if pages[name] != state["pages"].get(name):
                write(os.path.join(texts_folder, f"{name}.txt"), texts[name])
        write(path, json.dumps({"checked": today, "pages": pages}, ensure_ascii=False, indent=1) + "\n")
    issues = [{"mark": f"{c['name']} {c['fingerprint'][:16]}", "title": f"Conferir {' e '.join(c['tables'])}: a página oficial mudou",
               "body": f"**Mudou:** {c['title']}\n\n**Onde:** {c['url']}\n\n{quote(c['difference'])}\n\n{WHAT_TO_DO.format(tables=' ou '.join(f"a tabela `tables/{t}.json`" for t in c['tables']))}"} for c in changes]
    issues += [{"mark": f"watch {name} {today[:7]} {watch.fingerprint(wrong[name])[:16]}", "title": f"Conferir {' e '.join(tables)}: não entendi a página oficial",
                "body": f"**Página:** {title}\n\n**Onde:** {url or sources[tables[0]]}\n\nEla mudou de forma, e o robô não sabe dizer se a tabela muda. Continua valendo a de antes.\n\n{quote(wrong[name])}\n\n"
                        "**O que fazer:** abra a página e confira a tabela. Depois, o `robot/watch.py` precisa aprender a forma nova."} for name, tables, title, url, _ in watch.PAGES if name in wrong]
    return issues, [f"{name}: {reason}" for name, reason in failed.items()]


def sources(folder):
    """{o nome de cada leitura no registro: (a página, as tabelas que dependem dela)}."""
    pages = {f"Preços do {name}": (ai_prices.PAGES[company], ("ai-prices",)) for company, name in ai_prices.NAMES.items()}
    pages |= {f"Limites do {name}": (google_limits.READABLE[page], ("google-limits",)) for page, name in google_limits.NAMES.items()}
    pages |= {name: (url or load(folder, tables[0])["source"], tables) for name, tables, _, url, _ in watch.PAGES}
    return {**pages, PHARMACY: (popular_pharmacy.START, ("popular-pharmacy",)), AIRPORTS: (airports.SOURCE, ("airports",)), HOLIDAYS: (holidays.API.format(datetime.date.today().year), ("holidays",))}


def neglected(folder, pages):
    """As tabelas que ninguém confere: nem uma página que o robô lê ou vigia, nem a lista das conferidas à mão."""
    tables = {file.removesuffix(".json") for file in os.listdir(folder) if file.endswith(".json")}
    return sorted(tables - {table for _, of_page in pages.values() for table in of_page} - set(BY_HAND) - {"watch", "pending"})


def check_by_hand(folder, pages, today):
    """As issues das tabelas sem página que o robô leia: a que passou de um ano sem ninguém conferir e a que não tem caminho nenhum."""
    issues = []
    for table in (name for name in BY_HAND if os.path.exists(os.path.join(folder, f"{name}.json"))):
        updated = load(folder, table)["updated"]
        if (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(updated)).days > OLD_DAYS:
            issues.append({"mark": f"by-hand {table} {updated}", "title": f"Conferir {table}: mais de um ano sem conferência",
                           "body": f"A `tables/{table}.json` foi conferida em {show_day(updated)}, e nenhum robô lê a fonte dela.\n\n**O que fazer:** confira na fonte que está em `source` e ponha o dia de "
                                   "hoje em `updated`, mude ou não mude algum número."})
    return issues + [{"mark": f"neglected {table}", "title": f"A tabela {table} não tem quem a confira",
                      "body": f"A `tables/{table}.json` não está em nenhuma leitura do robô.\n\n**O que fazer:** no `robot/`, ponha a página dela na vigia ou o nome em `BY_HAND`."} for table in neglected(folder, pages)]


def show_day(day):
    return "/".join(reversed(day.split("-")))


def settle(pending, failed, today, pages):
    """O que ficou sem ler: (o pending novo, as atrasadas, as issues, o resumo). pending: {nome: {since, issue?}}; failed: ["nome: motivo"]. Amanhã, cada página é
    tentada de novo. Com LATE_DAYS dias, a rodada fica vermelha e abre uma issue, uma só por site, que se fecha quando ele volta."""
    unread = {name: reason for name, _, reason in (clean(line).partition(": ") for line in failed)}
    now = {name: dict(pending.get(name) or {"since": today}) for name in unread}

    def site(name):
        return urllib.parse.urlsplit(pages.get(name, ("",))[0]).hostname or name

    def show(name):
        return f"- {name}: {unread[name]}, desde {show_day(now[name]['since'])}"
    late, told = {}, {}
    for name, state in now.items():
        if (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(state["since"])).days >= LATE_DAYS:
            late.setdefault(site(name), []).append(name)
    for name, state in pending.items():
        if "issue" in state:
            told[site(name)] = min(state["issue"], told.get(site(name), today))
    issues = []
    for place, names in late.items():
        mark = told.pop(place, today)
        for name in names:
            now[name]["issue"] = mark
        links = "\n".join(sorted({f"- {pages[name][0]}" for name in names if name in pages}))
        tables = ", ".join(sorted({f"`tables/{table}.json`" for name in names for table in pages.get(name, ("", ()))[1]}))
        issues.append({"mark": f"unread {place} {mark}", "title": f"O robô não consegue ler {place} há {LATE_DAYS} dias",
                       "body": f"{quote(chr(10).join(show(name) for name in names))}\n\n**Onde:**\n{links}\n\n**O que continua valendo:** o que já está em {tables}. O robô tenta de novo todo dia e fecha "
                               "esta issue quando conseguir.\n\n**O que fazer:** abra a página no navegador. Se ela mudou de endereço, corrija no `robot/`."})
    issues += [{"mark": f"unread {place} {mark}", "close": f"O robô voltou a ler {place} em {show_day(today)}."} for place, mark in told.items()]
    lines = "\n".join(show(name) for name in unread)
    return now, [show(name) for names in late.values() for name in names], issues, f"\n## Sem resposta\n\n{lines}\n\nO robô tenta de novo amanhã.\n" if unread else ""


# {o que diz quando não consegue ler: como lê}, uma vez por semana. Os limites do Google e a vigia têm várias páginas, e cada uma é tentada à parte
WEEKLY = {PHARMACY: run_popular_pharmacy, AIRPORTS: run_airports, HOLIDAYS: run_holidays}


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tables", required=True, help="a pasta das tabelas")
    parser.add_argument("--out", help="a pasta do que a ação publica: issues.json, message.txt, failed.txt e summary.md; sem ela, nada é gravado")
    parser.add_argument("--daily", action="store_true", help="só os preços das IAs, que se leem todo dia, e as páginas que não responderam nos dias de antes")
    options = parser.parse_args(args)
    today = datetime.datetime.now(BRASILIA).date().isoformat()
    save, waiting = bool(options.out), os.path.join(options.tables, "pending.json")
    pending = load(options.tables, "pending") if os.path.exists(waiting) else {}

    def due(name):
        return not options.daily or name in pending
    *done, summary = run_ai_prices(options.tables, today, save)
    rounds = [done, *(run(options.tables, today, save) for name, run in WEEKLY.items() if due(name)), run_google_limits(options.tables, today, save, due),
              (*run_watch(options.tables, today, save, due), "")]
    issues, failed = [x for r in rounds for x in r[0]], [x for r in rounds for x in r[1]]
    messages = sorted((r[2] for r in rounds if r[2]), key=lambda m: m.endswith("sem mudança"))  # a primeira é o título do commit
    pages = sources(options.tables)
    left, late, unread, unanswered = settle(pending, failed, today, pages)
    issues, summary = issues + check_by_hand(options.tables, pages, today) + unread, summary + unanswered
    if save:
        if left:
            write(waiting, json.dumps(left, ensure_ascii=False, indent=1) + "\n")
        elif pending:
            os.remove(waiting)
        write(os.path.join(options.out, "issues.json"), json.dumps(issues, ensure_ascii=False))
        write(os.path.join(options.out, "failed.txt"), "".join(f"{x}\n" for x in late))
        write(os.path.join(options.out, "message.txt"), ("\n\n".join(messages) or "Tabelas: o que a vigia leu hoje") + "\n")
        write(os.path.join(options.out, "summary.md"), summary)
    else:
        print(summary)


if __name__ == "__main__":
    main()
