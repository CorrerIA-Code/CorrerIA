"""O robô das tabelas: põe em dia os preços das IAs, todo dia, e a lista da Farmácia Popular, e vigia as páginas das outras. Só lê a internet e escreve na pasta das tabelas; quem publica e abre
as issues é o tables.yml, com o que fica na pasta do --out.

python3 robot/update.py --tables tables --out saida     # como a ação roda
python3 robot/update.py --tables tables                 # só lê e diz o que faria
python3 robot/update.py --tables tables --only ai-prices    # só os preços das IAs"""
import argparse
import datetime
import json
import os
import re

import ai_prices
import airports
import fetch
import holidays
import popular_pharmacy
import watch

BRASILIA = datetime.timezone(datetime.timedelta(hours=-3))
ALIVE_DAYS = 28  # o GitHub desliga a ação agendada de um repositório parado há 60 dias: o dia da conferência é gravado antes disso
WHAT_TO_DO = ("**O que fazer:** abra a página, veja se {tables} muda e, se mudar, corrija a tabela e ponha o dia de hoje em `updated`. "
              "As casas recebem em até uma semana. Se não mudar nada, feche esta issue.")


def say(text):
    """Uma linha no registro. O GitHub lê como ordem a linha que começa com «::» ou «##[»; o texto daqui pode ter vindo de uma página."""
    print("- " + re.sub(r"[\x00-\x1f\x7f]+", " ", text))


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
        return [], [f"Farmácia Popular: {e}"], ""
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


def run_holidays(folder, today, download=fetch.download):
    """(as issues, o que não deu para ler)."""
    try:
        lines = holidays.compare(load(folder, "holidays"), today, download)
    except (holidays.WrongList, fetch.FetchError) as e:
        say(f"Feriados: não conferi. {e}")
        return [], [f"Feriados: {e}"]
    say(f"Feriados: {'; '.join(lines) if lines else 'iguais aos da BrasilAPI'}")
    if not lines:
        return [], []
    difference = "\n".join(lines)
    return [{"mark": f"holidays {watch.fingerprint(difference)[:16]}", "title": "Feriados: a BrasilAPI tem uma data diferente",
             "body": f"**Onde:** {holidays.API.format(today[:4])}\n\n{quote(difference)}\n\n**O que fazer:** se é uma lei nova, ponha a data em `tables/holidays.json`, com o ano em `desde`, e o "
                     "dia de hoje em `updated`. Se o erro é da BrasilAPI, feche esta issue."}], []


def run_watch(folder, today, save, read_all=watch.read_all):
    """(as issues, o que não deu para ler)."""
    path, texts_folder = os.path.join(folder, "watch.json"), os.path.join(folder, "watch")
    state = load(folder, "watch") if os.path.exists(path) else {"checked": "", "pages": {}}
    before = {}
    for name in state["pages"]:
        if os.path.exists(os.path.join(texts_folder, f"{name}.txt")):
            with open(os.path.join(texts_folder, f"{name}.txt"), encoding="utf-8") as f:
                before[name] = f.read()
    sources = {table: load(folder, table)["source"] for p in watch.PAGES for table in p[1]}
    texts, failed = read_all(sources)
    pages, changes = watch.compare(state["pages"], before, texts, sources, today)
    changed = {c["name"] for c in changes}
    for name in texts:
        say(f"{name}: {'MUDOU' if name in changed else 'igual' if name in state['pages'] else 'primeira leitura'}, {len(texts[name])} letras")
    for name, reason in failed.items():
        say(f"{name}: não li. {reason}")
    old = datetime.date.fromisoformat(state["checked"]) if state["checked"] else datetime.date.min
    if save and (pages != state["pages"] or (datetime.date.fromisoformat(today) - old).days >= ALIVE_DAYS):
        for name in texts:
            if pages[name] != state["pages"].get(name):
                write(os.path.join(texts_folder, f"{name}.txt"), texts[name])
        write(path, json.dumps({"checked": today, "pages": pages}, ensure_ascii=False, indent=1) + "\n")
    issues = [{"mark": f"{c['name']} {c['fingerprint'][:16]}", "title": f"Conferir {' e '.join(c['tables'])}: a página oficial mudou",
               "body": f"**Mudou:** {c['title']}\n\n**Onde:** {c['url']}\n\n{quote(c['difference'])}\n\n{WHAT_TO_DO.format(tables=' ou '.join(f"a tabela `tables/{t}.json`" for t in c['tables']))}"} for c in changes]
    return issues, [f"{name}: {reason}" for name, reason in failed.items()]


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tables", required=True, help="a pasta das tabelas")
    parser.add_argument("--out", help="a pasta do que a ação publica: issues.json, message.txt, failed.txt e summary.md; sem ela, nada é gravado")
    parser.add_argument("--only", choices=["ai-prices"], help="só esta tabela: a que se lê todo dia")
    options = parser.parse_args(args)
    today = datetime.datetime.now(BRASILIA).date().isoformat()
    save = bool(options.out)
    issues, failed, message, summary = run_ai_prices(options.tables, today, save)
    messages = [message]
    if not options.only:
        found, unread, message = run_popular_pharmacy(options.tables, today, save)
        flown, unflown, flights = run_airports(options.tables, today, save)
        days_off, unchecked = run_holidays(options.tables, today)
        more, unseen = run_watch(options.tables, today, save)
        issues, failed, messages = issues + found + flown + days_off + more, failed + unread + unflown + unchecked + unseen, [message, flights, *messages]
    if save:
        write(os.path.join(options.out, "issues.json"), json.dumps(issues, ensure_ascii=False))
        write(os.path.join(options.out, "failed.txt"), "".join(f"- {x}\n" for x in failed))
        write(os.path.join(options.out, "message.txt"), ("\n\n".join(m for m in messages if m) or "Tabelas: o que a vigia leu hoje") + "\n")
        write(os.path.join(options.out, "summary.md"), summary)
    else:
        print(summary)


if __name__ == "__main__":
    main()
