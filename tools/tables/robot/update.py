"""O robô das tabelas: põe em dia os preços e o fim dos modelos das IAs, todo dia, e os limites do Google, a lista da Farmácia Popular, os aeroportos, os sites oficiais e os
códigos dos aplicativos, toda semana, vigia as páginas das outras e lembra de um Android novo. A página
que não respondeu fica no pending.json e é tentada de novo todo dia. Só lê a internet e escreve na pasta das tabelas; quem publica e abre as issues é o tables.yml, com o
que fica na pasta do --out.

python3 robot/update.py --tables tables --out saida     # como a ação roda
python3 robot/update.py --tables tables                 # só lê e diz o que faria
python3 robot/update.py --tables tables --daily         # só as páginas das IAs e o que ficou para trás"""
import argparse
import datetime
import json
import os
import re
import urllib.parse

import ai_models
import ai_prices
import airports
import android_levels
import api_versions
import app_codes
import appliance_states
import central_bank
import civil_defense
import weather_regions
import coding_programs
import cvm_funds
import energy_rates
import fetch
import flyer_sites
import google_album
import google_limits
import holidays
import home_assistant_alerts
import links
import mail_servers
import mcp_versions
import ncm_codes
import newcomers
import official_sites
import outside_lists
import open_sources
import openrouter_limits
import page_links
import payment_codes
import popular_pharmacy
import receipt_portals
import treasury
import watch
import weekly_numbers

BRASILIA = datetime.timezone(datetime.timedelta(hours=-3))
PHARMACY, AIRPORTS, HOLIDAYS, ANDROID, TREASURY, BANKS, LINKS, FUNDS = "Farmácia Popular", "Aeroportos", "Feriados", "Android", "Tesouro Direto", "Bancos em funcionamento", "Endereços dos módulos", "Fundos da CVM"
HOME_ASSISTANT, MCP, FLYERS = "Falhas do Home Assistant", "Versões do MCP", "Sites de folhetos"
CODING = "Programas do Programar"
OLD_DAYS = 365


def is_year_old(updated, today):
    return (datetime.date.fromisoformat(today) - datetime.date.fromisoformat(updated)).days > OLD_DAYS


def is_last_quarter(updated, today):
    year, month, _ = today.split("-")
    return updated < f"{year}-{(int(month) - 1) // 3 * 3 + 1:02d}-01"


# As tabelas sem página que um robô leia: {tabela: (quando uma pessoa confere de novo, como o título diz, por quê)}
YEARLY = (is_year_old, "mais de um ano sem conferência", "Nenhum robô lê a fonte dela.")
BY_HAND = {**dict.fromkeys(("home-limits", "bank-notices", "peak-hours", "service-addresses", "robot-walls", "ai-errors", "parcel-phrases", "suggested-names", "streamings", "video-sites", "calendar-services", "stores", "subscriptions"), YEARLY),
           "starting-models": (is_last_quarter, "começou um trimestre", "Os modelos mudam a cada poucos meses, e a nota e o preço de cada um dizem qual indicar."),
           "service-limits": (is_last_quarter, "começou um trimestre", "O robô vigia as páginas do Google e do Telegram, mas a Meta não deixa um robô ler a do WhatsApp, e a Amazon não publica o da Alexa, nem a Microsoft o do Xbox. O Mercado Livre também não deixa: veja se ele passou a dizer o limite em https://developers.mercadolivre.com.br/pt-br/rate-limit-erro-429, para o EconomIA usar."),
           "service-errors": (is_last_quarter, "começou um trimestre", "O robô vigia as páginas da Microsoft e do Google, mas a Meta não deixa um robô ler a do WhatsApp, e a da Shopee e a do AliExpress só abrem com a conta de afiliado."),
           "api-versions": (is_last_quarter, "começou um trimestre", "O robô confere as outras, mas duas só uma pessoa vê. A Meta não deixa um robô ler a página dela, "
                            "https://developers.facebook.com/docs/graph-api/changelog/versions: veja se saiu uma versão nova e até quando vale a nossa (`meta_graph`), porque cada uma vale uns 2 anos. A Amazon não documenta o "
                            "caminho dos alarmes da Alexa (`alexa_alarms`), e o projeto que o usa está no GitLab, que também não deixa: em https://gitlab.com/keatontaylor/alexapy/-/blob/dev/alexapy/alexaapi.py, procure "
                            "`alerts/alarms`."),
           "whatsapp-price": (is_last_quarter, "começou um trimestre", "A Meta só muda o preço no primeiro dia de um trimestre, e não deixa um robô ler a página dela.")}
# O que não cabe numa tabela e uma pessoa revê uma vez por ano: (o título, o dia (MM-DD), o que fazer)
REVIEWS = (
    ("O que ficou fixo no código", "11-15", "Peça à IA a skill `fixed-values`, no repositório CorrerIA: ela lê o código atrás do que o mundo muda (lei, preço, prazo, nome, endereço) e de limite que a casa devia escolher. "
     "É antes da virada do ano, quando mais coisa muda."),
    ("Quem vigia o que vem de fora", "05-15", "Rode `python3 tools/watched.py --list`, no repositório CorrerIA, ou peça à IA a skill `watched`: a lista diz quem confere cada pacote, cada cópia e cada tabela. "
     "Veja se algo novo entrou sem passar por ela, como um serviço que só um módulo usa."))
LATE_DAYS = 7  # há quantos dias uma página não responde para a rodada ficar vermelha e abrir uma issue
ALIVE_DAYS = 28  # o GitHub desliga a ação agendada de um repositório parado há 60 dias: o dia da conferência é gravado antes disso
NO_TABLE = ("**O que fazer:** abra a página e veja se o módulo dito em cima continua certo. Se ele precisar mudar, corrija no repositório CorrerIA. Se não, feche esta issue.")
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
    table, wrong, failed = ai_prices.update(before, today, get, uses=ai_models.in_use(load(folder, "ai-models")["data"], today))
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


USE_NAMES = {"fala": "passar a fala para texto", "sentido": "comparar palavras pelo sentido"}


def run_ai_models(folder, today, save, get=fetch.page):
    """(as issues, o que não deu para ler, a frase do commit)."""
    before = load(folder, "ai-models")
    table, wrong, failed, conflicts = ai_models.update(before, today, get)
    changed, names = ai_models.changes(before["data"], table["data"]), ai_prices.NAMES
    for company, name in names.items():
        reason = wrong.get(company) or failed.get(company)
        say(f"Fim dos modelos do {name}: " + (f"ficam os de antes. {reason}" if reason else "lidos"))
    for line in changed:
        say(f"mudou: {line}")
    if save and table != before:
        write(os.path.join(folder, "ai-models.json"), ai_models.dump(table))
    issues = [{"mark": f"ai-models {company} {today[:7]} {watch.fingerprint(reason)[:16]}", "title": f"Fim dos modelos de IA: não entendi a página do {names[company]}",
               "body": f"**Onde:** {ai_models.READABLE[company]}\n\nContinuam valendo os dias de antes.\n\n{quote(reason)}\n\n"
                       "**O que fazer:** abra a página. Se ela mudou de forma, o `robot/ai_models.py` precisa aprender a nova."} for company, reason in wrong.items()]
    issues += [{"mark": f"ai-models days {model} {' '.join(days)}", "title": f"{model}: as páginas oficiais dizem dias diferentes",
                "body": f"**Os dias:** {', '.join(show_day(day) for day in days)}. A tabela ficou com o mais cedo.\n\n**Onde:** {ai_models.READABLE[table['data']['saem'][model]['empresa']]}\n\n"
                        "**O que fazer:** nada, se o mais cedo serve. Quando as páginas concordarem, o robô acerta sozinho."} for model, days in conflicts.items()]
    for company, use, model, day, following in ai_models.ending(table["data"], today):
        issues.append({"mark": f"ai-models use {model} {day}", "title": f"{model} sai do ar em {show_day(day)}",
                       "body": f"Os módulos usam esse modelo do {names[company]} para {USE_NAMES[use]}.\n\n" + (
                           f"**O que vai acontecer:** no dia, entra o `{following}`, que é o que a empresa manda usar.\n\n**O que fazer:** antes disso, teste se ele responde ao mesmo pedido (`apps/correria/app/ai/provider_apis.py`)."
                           if following else "**O que vai acontecer:** a empresa não disse um substituto que sirva, e o uso vai parar.\n\n**O que fazer:** escolha outro em `usos`, no `tables/ai-models.json`.") + (
                           " O EconomIA também precisa das medidas do modelo novo em `medidas`: rode o `apps/economia/tests/llm/embeddings.py` com uma chave do Gemini. Sem elas, ele compara pelas letras." if use == "sentido" else "")})
    message = f"Fim dos modelos de IA: {'; '.join(changed)}"[:300] if changed else "Fim dos modelos de IA: lido, sem mudança"
    return issues, [f"Fim dos modelos do {names[c]}: {reason}" for c, reason in failed.items()], message if table != before else ""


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
    message = f"Limites grátis: {'; '.join(changed)}" if changed else "Limites grátis: lidos, sem mudança"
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
                 "body": f"**Onde:** {holidays.LIST}\n\nContinuam valendo as datas de antes.\n\n{quote(str(e))}\n\n**O que fazer:** abra o endereço. Se a lista mudou de forma, o "
                         "`robot/holidays.py` precisa aprender a nova."}], [], ""
    except fetch.FetchError as e:
        say(f"Feriados: não conferi. {e}")
        return [], [f"{HOLIDAYS}: {e}"], ""
    say(f"Feriados: {'; '.join(lines) if lines else 'iguais aos da BrasilAPI'}")
    if not lines:
        return [], [], ""
    difference = "\n".join(lines)
    return [{"mark": f"holidays {watch.fingerprint(difference)[:16]}", "title": "Feriados: a BrasilAPI tem uma data diferente",
             "body": f"**Onde:** {holidays.LIST}\n\n{quote(difference)}\n\n**O que fazer:** se é uma lei nova, ponha a data em `tables/holidays.json`, com o ano em `desde`, e o "
                     "dia de hoje em `updated`. Se o erro é da BrasilAPI, feche esta issue."}], [], ""


def run_number(table, name, read, tell=lambda data: ", ".join(f"{k} {v}" for k, v in data.items()), reader="weekly_numbers"):
    """O leitor de uma tabela que vem inteira de um endereço só (weekly_numbers.py e outside_lists.py): (as issues, o que não deu para ler, a frase do commit)."""
    def run(folder, today, save):
        try:
            now = weekly_numbers.newer(load(folder, table), read(today), today)
        except fetch.WrongPage as e:
            say(f"{name}: não entrou. {e}")
            return [{"mark": f"{table} {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": f"{name}: não entendi a resposta",
                     "body": f"Continua valendo o de antes.\n\n{quote(str(e))}\n\n**O que fazer:** abra o endereço do `robot/{reader}.py`. Se ela mudou de forma, ele precisa aprender a nova."}], [], ""
        except fetch.FetchError as e:
            say(f"{name}: não li. {e}")
            return [], [f"{name}: {e}"], ""
        said = f"{name}: " + tell((now or load(folder, table))["data"])
        say(said + ("" if now else ", sem mudança"))
        if now and save:
            write(os.path.join(folder, f"{table}.json"), json.dumps(now, ensure_ascii=False, indent=1) + "\n")
        return [], [], said if now else ""
    return run


def run_open_sources(folder, today, _save, due, review=open_sources.review, home=open_sources.review_home_assistant):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque quem lê essas fontes é o módulo)."""
    asked = [source for source in open_sources.OPEN if due(source[0])]
    changed, unread, right = review(load(folder, "service-addresses")["data"], load(folder, api_versions.TABLE)["data"], sources=asked) if asked else ({}, {}, 0)
    issues = [{"mark": f"source {watch.fingerprint(name + why)[:16]}", "title": f"{name}: a resposta mudou",
               "body": f"**Quem lê:** {reader}\n\n**Onde:** {address}\n\n{quote(why)}\n\n**O que fazer:** abra o endereço. Se ele mudou, corrija onde ele mora (`tables/service-addresses.json` ou o módulo). Se a "
                       "resposta mudou de forma, o módulo e o `robot/open_sources.py` precisam aprender a nova."} for name, (reader, address, why) in changed.items()]
    say(f"Fontes abertas: {right} certas" + "".join(f"; {name} mudou" for name in changed) + "".join(f"; {name}: {why}" for name, why in unread.items()))
    failed = [f"{name}: {why}" for name, why in unread.items()]
    if due(HOME_NAMES):
        gone, unseen, there = home()
        say(f"{HOME_NAMES}: {there} nomes no lugar" + "".join(f"; sumiu {x}" for x in gone))
        if gone:
            issues.append({"mark": f"home-assistant {watch.fingerprint(' '.join(gone))[:16]}", "title": "Home Assistant: um nome que os módulos usam some na próxima versão",
                           "body": "Na versão que ainda vai sair (o ramo `dev`):\n\n" + "\n".join(f"- {x}" for x in gone) + "\n\n**Onde:** https://github.com/home-assistant/core/tree/dev/homeassistant/components\n\n"
                                   "**O que fazer:** veja no repositório do Home Assistant o que entrou no lugar e ensine os módulos antes de a versão sair, sem perder a de hoje."})
        failed += [f"{HOME_NAMES}: {file}, {why}" for file, why in unseen.items()][:1]
    return issues, failed, ""


def run_android(_folder, today, _save, review=android_levels.review):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque não é tabela)."""
    try:
        issues, said = review()
    except fetch.WrongPage as e:
        say(f"{ANDROID}: não conferi. {e}")
        return [{"mark": f"android {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": "Aplicativos: não entendi a página do Android",
                 "body": f"**Onde:** {android_levels.VERSIONS} e {android_levels.REQUIRED}\n\n{quote(str(e))}\n\n**O que fazer:** abra as páginas. Se uma mudou de forma, o `robot/android_levels.py` precisa "
                         "aprender a nova."}], [], ""
    except fetch.FetchError as e:
        say(f"{ANDROID}: não conferi. {e}")
        return [], [f"{ANDROID}: {e}"], ""
    say(f"{ANDROID}: {said}")
    return issues, [], ""


def run_review(name, where, review, program):
    """Quem só confere, sem mudar tabela: review(folder, today) devolve (as issues, o resumo). where: a página, para a issue de quando ela muda de forma."""
    def run(folder, today, _save, review=review):
        try:
            issues, said = review(folder, today)
        except fetch.WrongPage as e:
            say(f"{name}: não conferi. {e}")
            return [{"mark": f"{program} {watch.fingerprint(str(e))[:16]}", "title": f"{name}: não entendi a página",
                     "body": f"**Onde:** {where}\n\n{quote(str(e))}\n\n**O que fazer:** abra a página. Se ela mudou de forma, o módulo que a lê e o `robot/{program}.py` precisam aprender a nova."}], [], ""
        except fetch.FetchError as e:
            say(f"{name}: não conferi. {e}")
            return [], [f"{name}: {e}"], ""
        say(f"{name}: {said}")
        return issues, [], ""
    return run


def run_api_versions(folder, _today, _save, due, review=api_versions.review):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque uma pessoa testa antes de trocar)."""
    asked = [service for service in api_versions.READ if due(api_versions.reading(service))]
    if not asked:
        return [], [], ""
    issues, read, silent = review(load(folder, api_versions.TABLE)["data"], load(folder, api_versions.ADDRESSES)["data"], asked)
    for line in read:
        say(f"{api_versions.NAME}: {line}")
    if silent:
        say(f"{api_versions.NAME}: não conferi {', '.join(f'{api_versions.NAMES[service]} ({why})' for service, why in silent.items())}")
    return issues, [f"{api_versions.reading(service)}: {why}" for service, why in silent.items()], ""


def run_treasury(folder, today, _save, review=treasury.review):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque quem baixa as taxas é o módulo)."""
    address = load(folder, "service-addresses")["data"][treasury.ADDRESS]
    try:
        said = review(address, today)
    except fetch.WrongPage as e:
        say(f"{TREASURY}: mudou. {e}")
        return [{"mark": f"treasury {watch.fingerprint(str(e))[:16]}", "title": "Tesouro Direto: o arquivo das taxas mudou",
                 "body": f"**Onde:** {address}\n\n{quote(str(e))}\n\n**O que fazer:** abra o endereço. Se o conjunto mudou de lugar, corrija `{treasury.ADDRESS}` em `tables/service-addresses.json` e ponha o dia de "
                         "hoje em `updated`. Se as colunas mudaram, o GerencIA (`rate_opportunities.py`) precisa aprender as novas."}], [], ""
    except fetch.FetchError as e:
        say(f"{TREASURY}: não conferi. {e}")
        return [], [f"{TREASURY}: {e}"], ""
    say(f"{TREASURY}: {said}")
    return [], [], ""


def run_funds(folder, today, _save, review=cvm_funds.review):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque quem baixa as cotas é o módulo)."""
    addresses = {name: load(folder, "service-addresses")["data"][name] for name in (cvm_funds.DAILY, cvm_funds.REGISTRY)}
    try:
        said = review(addresses, today)
    except fetch.WrongPage as e:
        say(f"{FUNDS}: mudou. {e}")
        return [{"mark": f"cvm-funds {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": "Cota dos fundos: os arquivos da CVM mudaram",
                 "body": f"**Onde:** {addresses[cvm_funds.DAILY]}\n\n{quote(str(e))}\n\n**O que fazer:** abra o endereço. Se a pasta mudou de lugar, corrija `{cvm_funds.DAILY}` ou `{cvm_funds.REGISTRY}` em "
                         "`tables/service-addresses.json` e ponha o dia de hoje em `updated`. Se as colunas mudaram, confira se o GerencIA (`cvm.py`) ainda acha a cota certa e ponha os nomes novos nele e no `robot/cvm_funds.py`."}], [], ""
    except fetch.FetchError as e:
        say(f"{FUNDS}: não conferi. {e}")
        return [], [f"{FUNDS}: {e}"], ""
    say(f"{FUNDS}: {said}")
    return [], [], ""


def run_google_album(folder, today, _save, review=google_album.review):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque uma pessoa testa antes de trocar)."""
    try:
        said = review(load(folder, google_album.TABLE)["data"])
    except fetch.WrongPage as e:
        say(f"{google_album.NAME}: mudou. {e}")
        return [{"mark": f"google-album {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": f"{google_album.NAME}: o jeito de ler mudou",
                 "body": f"**Onde:** {google_album.FILE}\n\n{quote(str(e))}\n\n**O que fazer:** veja no projeto o que mudou e por quê. Se foi só um código, e ele lê um álbum de verdade, troque em `tables/google-photos.json` e ponha o dia de hoje em `updated`. "
                         "Se mudou o jeito, o `photo_album.py` do CorrerIA precisa aprender o novo, e as casas ficam com as fotos já copiadas até lá. Se foi só o código do projeto, ensine o `robot/google_album.py`."}], [], ""
    except fetch.FetchError as e:
        say(f"{google_album.NAME}: não conferi. {e}")
        return [], [f"{google_album.NAME}: {e}"], ""
    say(f"{google_album.NAME}: {said}")
    return [], [], ""


def run_payment_codes(folder, today, _save, compare=payment_codes.compare):
    """(as issues, o que não deu para ler, a frase do commit: nenhuma, porque quem corrige é uma pessoa)."""
    try:
        news = compare(load(folder, payment_codes.TABLE)["data"])
    except fetch.WrongPage as e:
        news = [str(e)]
    except fetch.FetchError as e:
        say(f"{payment_codes.NAME}: não li. {e}")
        return [], [f"{payment_codes.NAME}: {e}"], ""
    say(f"{payment_codes.NAME}: {'; '.join(news) or 'igual ao Portal'}")
    return [{"mark": f"payment-codes {watch.fingerprint(' '.join(news))[:16]}", "title": f"{payment_codes.NAME}: o Portal da NF-e mudou",
             "body": f"**Onde:** {payment_codes.SOURCE}\n\n{quote(chr(10).join(news))}\n\n**O que fazer:** ponha em `tables/payment-codes.json` o código novo, com um nome curto, o `oficial` do Portal e o `meio`, e o dia de hoje em `updated`. "
                     "Até lá, as casas mostram «Outra forma»."}] if news else [], [], ""


def mail_providers(folder):
    return load(folder, mail_servers.TABLE)["data"]["provedores"] if os.path.exists(os.path.join(folder, f"{mail_servers.TABLE}.json")) else []


def run_mail_servers(folder, today, _save, due=lambda name: True, compare=mail_servers.compare):
    """Uma leitura por provedor: (as issues, o que não deu para ler, a frase do commit: nenhuma, porque quem corrige é uma pessoa)."""
    issues, failed = [], []
    for row in mail_providers(folder):
        name = mail_servers.reading(row)
        if not due(name):
            continue
        try:
            news = compare(row)
        except fetch.WrongPage as e:
            news = [str(e)]
        except fetch.FetchError as e:
            failed.append(f"{name}: {e}")
            continue
        say(f"{name}: {'; '.join(news) or 'igual à tabela'}")
        if news:
            issues.append({"mark": f"mail {row['servidor']} {watch.fingerprint(' '.join(news))[:16]}", "title": f"{name}: mudou",
                           "body": f"**Onde:** {mail_servers.SOURCE}\n\n{quote(chr(10).join(news))}\n\n**O que fazer:** confira na ajuda do {row['nome']}. Se mudou, corrija o provedor em `tables/mail-servers.json` "
                                   "(`senha`: `nao` quando ele não aceita mais nenhuma) e ponha o dia de hoje em `updated`. As casas avisam a pessoa antes de ela tentar. Um servidor de outro domínio também pede o "
                                   "`mail_servers.py` do GerencIA: a senha só vai para um domínio que está nele."})
    return issues, failed, ""


def run_official_sites(folder, today, save, due=lambda name: True, update=official_sites.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    names = official_sites.NAMES
    if not any(due(name) for name in names.values()):
        return [], [], ""
    table, added, doubts, failed, wrong = update(load(folder, "scam-signs"), today)
    say(f"Sites oficiais: entraram {', '.join(added) or 'nenhum'}; para conferir, {len(doubts)}")
    for source, reason in (failed | wrong).items():
        say(f"{names[source]}: não li. {reason}")
    if table and save:
        write(os.path.join(folder, "scam-signs.json"), official_sites.dump(table))
    what_to_do = "**O que fazer:** se o site é mesmo da marca, ponha em `outros` na `tables/scam-signs.json`; se deixou de ser, tire. Nos dois casos, ponha o dia de hoje em `updated`. Se nada muda, feche esta issue."
    issues = [{**doubt, "body": f"{doubt['body']}\n\n{what_to_do}"} for doubt in doubts]
    issues += [{"mark": f"scam-signs {source} {today[:7]} {watch.fingerprint(reason)[:16]}", "title": f"{names[source]}: não entendi a resposta",
                "body": f"**Onde:** {official_sites.PAGES[source]}\n\nContinua valendo a tabela de antes.\n\n{quote(reason)}\n\n**O que fazer:** se a fonte mudou de forma, o `robot/official_sites.py` precisa aprender a nova."}
               for source, reason in wrong.items()]
    return issues, [f"{names[source]}: {reason}" for source, reason in failed.items()], f"Sites oficiais: {', '.join(added)}"[:300] if table else ""


def run_app_codes(folder, today, save, due=lambda name: True, update=app_codes.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    issues, failed, messages = [], {}, []
    for name, title in app_codes.NAMES.items():
        if not any(due(project) for project in app_codes.projects(name)):
            continue
        table, changed, doubts, unread = update(name, load(folder, name), today)
        say(f"{title}: {', '.join(changed) or 'sem mudança'}; para conferir, {len(doubts)}")
        if table and save:
            write(os.path.join(folder, f"{name}.json"), app_codes.dump(table))
        what_to_do = f"**O que fazer:** veja no projeto por que mudou. Se o novo é o certo, corrija a `tables/{name}.json` e ponha o dia de hoje em `updated`. Se o arquivo mudou de lugar, o `robot/app_codes.py` precisa do caminho novo."
        issues += [{**doubt, "body": f"{doubt['body']}\n\n{what_to_do}"} for doubt in doubts]
        failed |= unread
        messages += [f"{title}: {', '.join(changed)}"] if table else []
    for where, reason in failed.items():
        say(f"Projeto {where}: não li. {reason}")
    return issues, [f"Projeto {where}: {reason}" for where, reason in failed.items()], "; ".join(messages)[:300]


def run_receipt_portals(folder, today, save, update=receipt_portals.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    name = receipt_portals.NAME
    try:
        table, changed, refused = update(load(folder, "receipt-portals"), today)
    except fetch.WrongPage as e:
        say(f"{name}: ficam os de antes. {e}")
        return [{"mark": f"receipt-portals {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": f"{name}: não entendi a lista do ENCAT",
                 "body": f"**Onde:** {receipt_portals.SOURCE}\n\nContinuam valendo os endereços de antes.\n\n{quote(str(e))}\n\n**O que fazer:** abra a página. Se ela mudou de forma, o `robot/receipt_portals.py` precisa aprender a nova."}], [], ""
    except fetch.FetchError as e:
        say(f"{name}: não li. {e}")
        return [], [f"{name}: {e}"], ""
    say(f"{name}: {', '.join(changed) or 'sem mudança'}")
    if table and save:
        write(os.path.join(folder, "receipt-portals.json"), receipt_portals.dump(table))
    issues = [{"mark": f"receipt-portals {state} {watch.fingerprint(written)[:16]}", "title": f"{name}: o endereço novo de {state} não é do governo do estado",
               "body": f"**Onde:** {receipt_portals.SOURCE}\n\nO ENCAT diz:\n\n{quote(written)}\n\nContinua valendo o de antes.\n\n**O que fazer:** confira no site da Fazenda do estado e corrija a `tables/receipt-portals.json`, com o texto do ENCAT em `encat`."}
              for state, written in refused.items()]
    return issues, [], f"{name}: {', '.join(changed)}"[:300] if table else ""


def run_openrouter(folder, today, save, update=openrouter_limits.update):
    """(as issues, o que não deu para ler, a frase do commit)."""
    name, before = openrouter_limits.NAME, load(folder, "openrouter-limits")
    try:
        table, changed, has_automatic = update(before, today)
    except fetch.WrongPage as e:
        say(f"{name}: ficam os de antes. {e}")
        return [{"mark": f"openrouter-limits {today[:7]} {watch.fingerprint(str(e))[:16]}", "title": f"{name}: não entendi a página",
                 "body": f"**Onde:** {openrouter_limits.SOURCE}\n\nContinuam valendo os limites de antes.\n\n{quote(str(e))}\n\n**O que fazer:** abra a página. Se ela mudou de forma, o `robot/openrouter_limits.py` precisa aprender a nova."}], [], ""
    except fetch.FetchError as e:
        say(f"{name}: não li. {e}")
        return [], [f"{name}: {e}"], ""
    say(f"{name}: {', '.join(changed) or 'sem mudança'}")
    if table and save:
        write(os.path.join(folder, "openrouter-limits.json"), json.dumps(table, ensure_ascii=False, indent=1) + "\n")
    model = before["data"]["automatico"]
    issues = [] if has_automatic else [{"mark": f"openrouter-limits {model}", "title": f"O OpenRouter não tem mais o {model}",
                                       "body": f"É o modelo do **Grátis automático**, e ele saiu da lista em {openrouter_limits.MODELS}.\n\n**O que fazer:** veja no site do OpenRouter qual entrou no lugar e ponha em `automatico`, na `tables/openrouter-limits.json`, com o dia de hoje em `updated`."}]
    return issues, [], f"{name}: {', '.join(changed)}"[:300] if table else ""


def run_banks(folder, today, save, banks=central_bank.banks, domains=central_bank.verified_domains):
    """Os bancos da banks.json continuam em funcionamento? (as issues, o que não deu para ler, a frase do commit)."""
    before = load(folder, "banks")
    try:
        seen = {bank["cnpj"] for bank in banks()} | set(domains())
    except fetch.FetchError as e:
        say(f"{BANKS}: não li. {e}")
        return [], [f"{BANKS}: {e}"], ""
    gone = [bank for bank in before["data"]["bancos"] if bank.get("no_bc") and bank["ispb"] not in seen]
    rows = [{**bank, "no_bc": True} if bank["ispb"] in seen else bank for bank in before["data"]["bancos"]]
    new = [now["nome"] for now, old in zip(rows, before["data"]["bancos"], strict=True) if now != old]
    say(f"{BANKS}: {sum(bank['ispb'] in seen for bank in rows)} de {len(rows)} nos dados de hoje; sumiram {', '.join(bank['nome'] for bank in gone) or 'nenhum'}")
    if new and save:
        write(os.path.join(folder, "banks.json"), links.dump({**before, "data": {**before["data"], "bancos": rows}}))
    issues = [{"mark": f"banks {bank['ispb']}", "title": f"{bank['nome']} saiu da lista do Banco Central",
               "body": f"O {bank['nome']} (código {bank['codigo']}, ISPB {bank['ispb']}) não está mais nos dados abertos das instituições em funcionamento.\n\n**Onde:** {central_bank.SOURCE}\n\n"
                       "**O que fazer:** veja se ele fechou ou se juntou a outro. Se sim, tire da `tables/banks.json` ou troque pelo que ficou no lugar. Se não, tire o `no_bc` dele. Nos dois casos, ponha o dia de hoje em `updated`."} for bank in gone]
    return issues, [], f"{BANKS}: visto {', '.join(new)}"[:300] if new else ""


def run_links(folder, today, save, visit=links.visit):
    """Abre cada endereço que não tem lista oficial: (as issues, o que não deu para ler, a frase do commit). Uma issue só, com todos os mortos: quando a lista muda, abre a
    nova e fecha a de antes."""
    path = os.path.join(folder, "links.json")
    state = load(folder, "links") if os.path.exists(path) else {"mark": "", "dead": {}}
    known = links.addresses({name: load(folder, name)["data"] for name in links.TABLES})
    try:
        found = visit(list(known))
    except fetch.FetchError as e:
        say(f"{LINKS}: {e}")
        return [], [f"{LINKS}: {e}"], ""
    dead = links.remember(state["dead"], found, today)
    for result in (links.DEAD, links.UNKNOWN):
        for url, (_, why) in ((u, r) for u, r in found.items() if r[0] == result):
            say(f"{known[url][1]}: {result}, {why}. {url}")
    say(f"{LINKS}: {sum(r[0] == links.OPENED for r in found.values())} de {len(found)} abriram")
    lines = "\n".join(f"- {known[url][1]}: {url}\n  {row['porque']}, desde {show_day(row['desde'])}. `tables/{known[url][0]}.json`" for url, row in sorted(dead.items(), key=lambda x: known[x[0]]))
    mark, issues = one_dead_list("links", state["mark"], dead, today, "dos módulos", f"{lines}\n\n**O que fazer:** abra cada um no navegador. Se mudou mesmo, ponha o endereço novo na tabela, com o "
                                 "dia de hoje em `updated`. ")
    if save and dead != state["dead"]:
        write(path, json.dumps({"mark": mark, "dead": dead}, ensure_ascii=False, indent=1) + "\n")
    return issues, [], ""


def one_dead_list(kind, before, dead, today, of, body):
    """(a marca de agora, as issues): uma issue só, com todos os que não existem mais. Quando a lista muda, abre a nova e fecha a de antes. body: a lista e o que fazer."""
    mark = f"{kind} {watch.fingerprint(' '.join(sorted(dead)))[:16]}" if dead else ""
    issues = []
    if dead:
        issues.append({"mark": mark, "title": f"{len(dead)} {'endereço' if len(dead) == 1 else 'endereços'} {of} {'não existe' if len(dead) == 1 else 'não existem'} mais",
                       "body": f"{body}O robô não troca nenhum sozinho. Esta issue se fecha quando todos abrirem."})
    if before and before != mark:
        issues.append({"mark": before, "close": f"A lista mudou em {show_day(today)}: a de hoje está em outra issue." if dead else f"Todos os endereços voltaram a abrir em {show_day(today)}."})
    return mark, issues


def run_newcomers(folder, today, save, review=newcomers.review):
    """O que apareceu no mundo e não está nas tabelas: só abre issue. O que já foi contado fica em seen.json."""
    path = os.path.join(folder, f"{newcomers.STATE}.json")
    before = load(folder, newcomers.STATE) if os.path.exists(path) else {}
    state, issues, failed = review({name: load(folder, name)["data"] for name in newcomers.TABLES}, before, today)
    for line in failed:
        say(line)
    say(f"{newcomers.NAME}: {len(issues)} novidades" if issues else f"{newcomers.NAME}: nada")
    if save and state != before:
        write(path, json.dumps(state, ensure_ascii=False, indent=1) + "\n")
    return issues, failed, ""


def run_page_links(folder, today, save, visit=page_links.visit, path=page_links.LIST):
    """Uma vez por mês, os links que uma pessoa abre nas telas e no manual: (as issues, o que não deu para ler, a frase do commit)."""
    place, name = os.path.join(folder, f"{page_links.STATE}.json"), page_links.NAME
    state = load(folder, page_links.STATE) if os.path.exists(place) else {"mark": "", "dead": {}, "checked": ""}
    if not page_links.is_due(state, today):
        say(f"{name}: já conferidos este mês")
        return [], [], ""
    try:
        known = page_links.known(load(folder, page_links.TABLE)["data"], path)
        found = visit(list(known))
    except (fetch.FetchError, fetch.WrongPage) as e:
        say(f"{name}: {e}")
        return [], [f"{name}: {e}"], ""
    dead = links.remember(state["dead"], found, today)
    for url, (result, why) in found.items():
        if result != links.OPENED:
            say(f"{result}, {why}. {url}")
    say(f"{name}: {sum(r[0] == links.OPENED for r in found.values())} de {len(found)} abriram")
    lines = "\n".join(page_links.line(url, known[url], row, show_day(row["desde"])) for url, row in sorted(dead.items()))
    mark, issues = one_dead_list("page-links", state["mark"], dead, today, "das telas e do manual", f"{lines}\n\n**O que fazer:** abra cada um no navegador. O que está num arquivo muda no repositório "
                                 f"CorrerIA. O que está na `tables/{page_links.TABLE}.json` muda na tabela; sem página nova, deixe vazio (`\"\"`), e a tela tira o botão ou diz onde procurar. ")
    asked = state.get("by_hand", "") if not page_links.is_time_for_a_person(state, today) else today
    if closed := sorted(url for url, (_, why) in found.items() if why == links.NO_ROBOTS):  # a mesma marca não abre outra issue: vale até a próxima volta
        issues.append({"mark": f"page-links by-hand {asked}", "title": "Abrir à mão os links que não deixam um robô entrar",
                       "body": "\n".join(f"- {url}\n  Em {', '.join(known[url][:page_links.MAX_PLACES])}" for url in closed)
                               + "\n\n**O que fazer:** abra cada um no navegador, com a sua conta, e veja se os botões ainda têm o nome que o passo diz. Volta em 6 meses."})
    if save:
        write(place, json.dumps({"mark": mark, "dead": dead, "checked": today, "by_hand": asked}, ensure_ascii=False, indent=1) + "\n")
    return issues, [], ""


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
    subject = lambda tables, title: " e ".join(tables) or title.partition(":")[0]  # noqa: E731
    issues = [{"mark": f"{c['name']} {c['fingerprint'][:16]}", "title": f"Conferir {subject(c['tables'], c['title'])}: a página oficial mudou",
               "body": f"**Mudou:** {c['title']}\n\n**Onde:** {c['url']}\n\n{quote(c['difference'])}\n\n{WHAT_TO_DO.format(tables=' ou '.join(f"a tabela `tables/{t}.json`" for t in c['tables'])) if c['tables'] else NO_TABLE}"} for c in changes]
    issues += [{"mark": f"watch {name} {today[:7]} {watch.fingerprint(wrong[name])[:16]}", "title": f"Conferir {subject(tables, title)}: não entendi a página oficial",
                "body": f"**Página:** {title}\n\n**Onde:** {url or sources[tables[0]]}\n\nEla mudou de forma, e o robô não sabe dizer o que muda para os módulos. Continua valendo o de antes.\n\n{quote(wrong[name])}\n\n"
                        f"**O que fazer:** abra a página e confira {'a tabela' if tables else 'o módulo dito em cima'}. Depois, o `robot/watch.py` precisa aprender a forma nova."} for name, tables, title, url, _ in watch.PAGES if name in wrong]
    return issues, [f"{name}: {reason}" for name, reason in failed.items()]


def sources(folder):
    """{o nome de cada leitura no registro: (a página, as tabelas que dependem dela)}."""
    pages = {f"Preços do {name}": (ai_prices.PAGES[company], ("ai-prices",)) for company, name in ai_prices.NAMES.items()}
    pages |= {f"Fim dos modelos do {name}": (ai_models.READABLE[company], ("ai-models",)) for company, name in ai_prices.NAMES.items()}
    pages |= {f"Limites do {name}": (google_limits.READABLE[page], ("google-limits",)) for page, name in google_limits.NAMES.items()}
    pages |= {mail_servers.reading(row): (f"https://{row['servidor']}", (mail_servers.TABLE,)) for row in mail_providers(folder)}
    pages |= {name: (official_sites.PAGES[source], ("scam-signs",)) for source, name in official_sites.NAMES.items()}
    for table in app_codes.NAMES:
        pages |= {name: (url, (*pages.get(name, ("", ()))[1], table)) for name, url in app_codes.projects(table).items()}
    pages |= {name: (url or load(folder, tables[0])["source"], tables) for name, tables, _, url, _ in watch.PAGES}
    addresses, versions = load(folder, "service-addresses")["data"], load(folder, api_versions.TABLE)["data"]
    pages |= {name: (open_sources.full_address(place, rest, addresses, versions), ()) for name, _, place, rest, _ in open_sources.OPEN}
    pages |= {HOME_NAMES: (open_sources.CORE, ())}
    pages |= {CHROME: (weekly_numbers.CHROME, ("browser",)), RATES: (weekly_numbers.BANK.format(weekly_numbers.SERIES["cdi"]), ("starting-rates",)),
              ZONES: (outside_lists.ZONES, ("windows-zones",)), WEATHER: (outside_lists.WEATHER, ("weather-codes",)), PHONES: (outside_lists.PHONES, ("phone-codes",))}
    return {
        **pages,
        PHARMACY: (popular_pharmacy.START, ("popular-pharmacy",)),
        AIRPORTS: (airports.SOURCE, ("airports",)),
        HOLIDAYS: (holidays.LIST, ("holidays",)),
        ANDROID: (android_levels.VERSIONS, ()),
        TREASURY: (treasury.SITE, ("service-addresses",)),
        receipt_portals.NAME: (receipt_portals.SOURCE, ("receipt-portals",)),
        openrouter_limits.NAME: (openrouter_limits.SOURCE, ("openrouter-limits",)),
        BANKS: (central_bank.SOURCE, ("banks",)),
        LINKS: (links.HOME, links.TABLES),
        FUNDS: (cvm_funds.SITE, ("service-addresses",)),
        HOME_ASSISTANT: ("https://alerts.home-assistant.io", ("service-addresses",)),
        MCP: (mcp_versions.SPEC, ()),
        CODING: (coding_programs.TOOLS, ()),
        google_album.NAME: (google_album.SOURCE, (google_album.TABLE,)),
        energy_rates.NAME: (energy_rates.SITE, ("service-addresses", energy_rates.HOURS)),
        appliance_states.NAME: (open_sources.CORE, (appliance_states.TABLE,)),
        civil_defense.NAME: (civil_defense.SITE, (civil_defense.TABLE,)),
        weather_regions.NAME: (weather_regions.SITE, (weather_regions.TABLE,)),
        payment_codes.NAME: (payment_codes.SOURCE, (payment_codes.TABLE,)),
        ncm_codes.NAME: (ncm_codes.SOURCE, (ncm_codes.TABLE,)),
        FLYERS: (links.HOME, (flyer_sites.TABLE,)),
        **{api_versions.reading(service): (api_versions.page_of(service), (api_versions.ADDRESSES if service in api_versions.IN_ADDRESSES else api_versions.TABLE,)) for service in api_versions.READ},
        newcomers.NAME: (newcomers.JUSTWATCH, newcomers.TABLES),
        page_links.NAME: (page_links.HOME, (page_links.TABLE,)),
    }


def neglected(folder, pages):
    """As tabelas que ninguém confere: nem uma página que o robô lê ou vigia, nem a lista das conferidas à mão."""
    tables = {file.removesuffix(".json") for file in os.listdir(folder) if file.endswith(".json")}
    return sorted(tables - {table for _, of_page in pages.values() for table in of_page} - set(BY_HAND) - {"watch", "pending", "links", page_links.STATE, newcomers.STATE})


def check_by_hand(folder, pages, today):
    """As issues das tabelas sem página que o robô leia: a que está na hora de uma pessoa conferir e a que não tem caminho nenhum."""
    issues = []
    for table in (name for name in BY_HAND if os.path.exists(os.path.join(folder, f"{name}.json"))):
        updated, (is_time, when, why) = load(folder, table)["updated"], BY_HAND[table]
        if is_time(updated, today):
            issues.append({"mark": f"by-hand {table} {updated}", "title": f"Conferir {table}: {when}",
                           "body": f"A `tables/{table}.json` foi conferida em {show_day(updated)}. {why}\n\n**O que fazer:** confira na fonte que está em `source` e ponha o dia de hoje em `updated`, mude "
                                   "ou não mude algum número."})
    issues += [{"mark": f"review {day} {today[:4]}", "follows": f"review {day} ", "title": f"Revisão do ano: {title[0].lower()}{title[1:]}", "body": f"**O que fazer:** {what}\n\nQuando terminar, feche esta issue. Volta no ano que vem."}
               for title, day, what in REVIEWS if day <= today[5:] <= f"{day[:2]}-31"]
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
        kept = f"o que já está em {tables}" if tables else "tudo: nenhuma tabela depende desta página"
        issues.append({"mark": f"unread {place} {mark}", "title": f"O robô não consegue ler {place} há {LATE_DAYS} dias",
                       "body": f"{quote(chr(10).join(show(name) for name in names))}\n\n**Onde:**\n{links}\n\n**O que continua valendo:** {kept}. O robô tenta de novo todo dia e fecha "
                               "esta issue quando conseguir.\n\n**O que fazer:** abra a página no navegador. Se ela mudou de endereço, corrija no `robot/`."})
    issues += [{"mark": f"unread {place} {mark}", "close": f"O robô voltou a ler {place} em {show_day(today)}."} for place, mark in told.items()]
    lines = "\n".join(show(name) for name in unread)
    return now, [show(name) for names in late.values() for name in names], issues, f"\n## Sem resposta\n\n{lines}\n\nO robô tenta de novo amanhã.\n" if unread else ""


# {o que diz quando não consegue ler: como lê}, uma vez por semana. Os limites do Google, os sites oficiais, os códigos e a vigia têm várias páginas, e cada uma é tentada à parte
CHROME, RATES = "Versão do Chrome", "Índices de partida"
ZONES, WEATHER, PHONES = "Fusos do Windows", "Códigos do WeatherAPI", "Códigos de telefone"
HOME_NAMES = "Nomes do Home Assistant"
WEEKLY = {
    CHROME: run_number("browser", CHROME, lambda today: {"chrome": weekly_numbers.chrome()}),
    RATES: run_number("starting-rates", RATES, weekly_numbers.rates),
    ZONES: run_number("windows-zones", ZONES, outside_lists.zones, outside_lists.count, "outside_lists"),
    WEATHER: run_number("weather-codes", WEATHER, outside_lists.weather, outside_lists.count, "outside_lists"),
    PHONES: run_number("phone-codes", PHONES, outside_lists.phones, outside_lists.count, "outside_lists"),
    PHARMACY: run_popular_pharmacy,
    AIRPORTS: run_airports,
    HOLIDAYS: run_holidays,
    ANDROID: run_android,
    TREASURY: run_treasury,
    receipt_portals.NAME: run_receipt_portals,
    openrouter_limits.NAME: run_openrouter,
    BANKS: run_banks,
    LINKS: run_links,
    FUNDS: run_funds,
    HOME_ASSISTANT: run_review(HOME_ASSISTANT, "https://alerts.home-assistant.io e https://github.com/home-assistant/core/security/advisories", lambda folder, _today: home_assistant_alerts.review(load(folder, "service-addresses")["data"]), "home_assistant_alerts"),
    MCP: run_review(MCP, mcp_versions.SPEC, lambda _folder, _today: mcp_versions.review(), "mcp_versions"),
    appliance_states.NAME: run_review(appliance_states.NAME, open_sources.CORE, lambda folder, _today: appliance_states.review(load(folder, appliance_states.TABLE)), "appliance_states"),
    CODING: run_review(CODING, coding_programs.TOOLS, lambda _folder, _today: coding_programs.review(), "coding_programs"),
    energy_rates.NAME: run_review(energy_rates.NAME, energy_rates.SITE, lambda folder, today: energy_rates.review(load(folder, "service-addresses")["data"], load(folder, energy_rates.HOURS)["data"], today), "energy_rates"),
    google_album.NAME: run_google_album,
    civil_defense.NAME: run_review(civil_defense.NAME, civil_defense.SITE, lambda folder, _today: civil_defense.review(load(folder, "service-addresses")["data"][civil_defense.ADDRESS], load(folder, civil_defense.TABLE)["data"]), "civil_defense"),
    weather_regions.NAME: run_review(weather_regions.NAME, weather_regions.SITE, lambda folder, _today: weather_regions.review(load(folder, "service-addresses")["data"][weather_regions.ADDRESS], load(folder, weather_regions.TABLE)["data"]), "weather_regions"),
    payment_codes.NAME: run_payment_codes,
    ncm_codes.NAME: run_review(ncm_codes.NAME, ncm_codes.SOURCE, ncm_codes.review, "ncm_codes"),
    FLYERS: run_review(FLYERS, links.HOME, lambda folder, today: flyer_sites.review(load(folder, flyer_sites.TABLE), today), "flyer_sites"),
    page_links.NAME: run_page_links,
    newcomers.NAME: run_newcomers,
}


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tables", required=True, help="a pasta das tabelas")
    parser.add_argument("--out", help="a pasta do que a ação publica: issues.json, message.txt, failed.txt e summary.md; sem ela, nada é gravado")
    parser.add_argument("--daily", action="store_true", help="só as páginas das IAs, que se leem todo dia, e as páginas que não responderam nos dias de antes")
    options = parser.parse_args(args)
    today = datetime.datetime.now(BRASILIA).date().isoformat()
    save, waiting = bool(options.out), os.path.join(options.tables, "pending.json")
    pending = load(options.tables, "pending") if os.path.exists(waiting) else {}

    def due(name):
        return not options.daily or name in pending
    models = run_ai_models(options.tables, today, save)
    *done, summary = run_ai_prices(options.tables, today, save)
    rounds = [done, models, *(run(options.tables, today, save) for name, run in WEEKLY.items() if due(name)), run_google_limits(options.tables, today, save, due),
              run_open_sources(options.tables, today, save, due), run_api_versions(options.tables, today, save, due), run_official_sites(options.tables, today, save, due), run_app_codes(options.tables, today, save, due), run_mail_servers(options.tables, today, save, due),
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
