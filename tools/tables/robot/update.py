"""O robô das tabelas: põe em dia a lista da Farmácia Popular e vigia as páginas das outras. Só lê a internet e escreve na pasta das tabelas; quem publica e abre
as issues é o tables.yml, com o que fica na pasta do --out.

python3 robot/update.py --tables tables --out saida     # como a ação roda
python3 robot/update.py --tables tables                 # só lê e diz o que faria"""
import argparse
import datetime
import json
import os
import re

import fetch
import popular_pharmacy
import watch

BRASILIA = datetime.timezone(datetime.timedelta(hours=-3))
ALIVE_DAYS = 28  # o GitHub desliga a ação agendada de um repositório parado há 60 dias: o dia da conferência é gravado antes disso
WHAT_TO_DO = ("**O que fazer:** abra a página, veja se a tabela `tables/{table}.json` muda e, se mudar, corrija a tabela e ponha o dia de hoje em `updated`. "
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


def run_watch(folder, today, save, read_all=watch.read_all):
    """(as issues, o que não deu para ler)."""
    path, texts_folder = os.path.join(folder, "watch.json"), os.path.join(folder, "watch")
    state = load(folder, "watch") if os.path.exists(path) else {"checked": "", "pages": {}}
    before = {}
    for name in state["pages"]:
        if os.path.exists(os.path.join(texts_folder, f"{name}.txt")):
            with open(os.path.join(texts_folder, f"{name}.txt"), encoding="utf-8") as f:
                before[name] = f.read()
    sources = {table: load(folder, table)["source"] for table in {p[1] for p in watch.PAGES}}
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
    issues = [{"mark": f"{c['name']} {c['fingerprint'][:16]}", "title": f"Conferir a tabela {c['table']}: a página oficial mudou",
               "body": f"**Mudou:** {c['title']}\n\n**Onde:** {c['url']}\n\n{quote(c['difference'])}\n\n{WHAT_TO_DO.format(table=c['table'])}"} for c in changes]
    return issues, [f"{name}: {reason}" for name, reason in failed.items()]


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tables", required=True, help="a pasta das tabelas")
    parser.add_argument("--out", help="a pasta do que a ação publica: issues.json, message.txt e failed.txt; sem ela, nada é gravado")
    options = parser.parse_args(args)
    today = datetime.datetime.now(BRASILIA).date().isoformat()
    issues, failed, message = run_popular_pharmacy(options.tables, today, bool(options.out))
    more, unread = run_watch(options.tables, today, bool(options.out))
    if options.out:
        write(os.path.join(options.out, "issues.json"), json.dumps(issues + more, ensure_ascii=False))
        write(os.path.join(options.out, "failed.txt"), "".join(f"- {x}\n" for x in failed + unread))
        write(os.path.join(options.out, "message.txt"), (message or "Tabelas: o que a vigia leu hoje") + "\n")


if __name__ == "__main__":
    main()
