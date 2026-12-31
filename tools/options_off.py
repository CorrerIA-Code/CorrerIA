#!/usr/bin/env python3
"""Desliga cada opção dos módulos e diz o que é dela e continua na tela (a regra «Opção desligada some de tudo», da skill ui-standards).

    python tools/build.py && python site/demo/build.py <pasta>      a demonstração
    python tools/options_off.py <pasta> <módulo> --list              as opções que o módulo tem
    python tools/options_off.py <pasta> <módulo> --option <nome>     uma opção: menos de 1 minuto; a primeira de um módulo, até 2, porque anda também com tudo ligado e guarda
    python tools/options_off.py <pasta> [módulo …] [--save <arquivo.json>]   todas: de 5 a 30 minutos por módulo, em segundo plano
    python tools/options_off.py <pasta> [módulo …] --again           compara de novo as voltas já guardadas, sem abrir o navegador
    --deep   toca em tudo com a opção desligada, também quando o código nunca responde que ela está desligada

Liga tudo, anda por todas as telas e janelas, desliga uma opção, anda de novo e compara. O CorrerIA e o OdisseIA abrem com o servidor de verdade e a casa inventada; os outros, na prévia.
Um achado vem com os sinais que o acusaram:
  nome     diz a palavra da opção; «nome?» quando ela é comum demais no módulo (pouco do que tem a palavra some ao desligar): só a conta e uns exemplos
  tela     fala de uma tela que saiu do menu junto com a opção, ou da opção com outro nome (o ALSO)
  aviso    fora das Configurações, algo só para dizer que ela está desligada: devia ter sumido, ou é de propósito o texto que diz como ligar
  some     o mesmo texto ou ícone sumiu da maioria das telas e ficou nesta
  toque    tocou, e a resposta foi que está desligada (só no CorrerIA e no OdisseIA: a prévia não recusa nada)
Nada disto prova sozinho: olhe a tela antes de consertar. O que fica de propósito entra no EXCEPTIONS, com o motivo. Pede o playwright."""
import collections
import functools
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import options_off_walk as walks  # noqa: E402
from options_off_code import APPS, OFF_REPLY, Source, key_of, plain, readers, says, title, token, vocabulary, words_of  # noqa: E402

HOW_TO_TURN_ON = re.compile(r"\bligue\b|\bdesligad[oa]s?\b|precisam? d[aeo]s? .{0,40}\bligad[oa]", re.I)
EXCEPTIONS = (  # (a tela, o texto, por que fica)
    (r"Mais", r"^\w+IA (?:v\d|Prévia)", "a frase do módulo, embaixo do nome e da versão, diz tudo o que ele faz"),
    (r"", r"CorrerIA Code|^CorrerIA$", "o nome de quem faz os módulos e o do módulo não são a opção Usar com o CorrerIA"),
    (r"› Sobre", r"", "o Sobre conta o que cada versão trouxe e o que o módulo faz, com a opção ligada ou não"),
    (r"Dados|procurando", r"^Apaga |^As configurações, |^O ZIP leva |apagad[oa]s ficam aqui", "o Exportar e o Começar do zero levam também o que ficou guardado de uma opção desligada"),
    (r"Integrações", r"por outra IA\b", "a IA de fora lê o módulo pelo CorrerIA, que não depende do Usar IA (a skill ai-standards)"),
)

ALSO = {"Usar recompensas": ("Placar", "Pontos", "Deméritos", "Pontuação")}  # a mesma coisa com outro nome na tela, que o nome da chave não diz


def excused(where, text):
    return next((why for screen, words, why in EXCEPTIONS if re.search(screen, where) and re.search(words, text)), "")


def home(option, where, piece, alone):
    """O que é da própria chave: a linha dela, onde ela estiver, o título e a frase do cartão e, quando ela mora sozinha, o cartão inteiro."""
    return piece["sw"] == option["name"] or ("Configurações" in where or "(procurando)" in where) and (piece["t"] in (option["head"], option["name"]) or (piece["head"] == option["head"] and (alone or not piece["sw"] and not piece["tap"])))


def spread(screens, only):
    """{(texto ou ícone, o que é): as telas onde ele está}, do que se toca e dos títulos."""
    found = collections.defaultdict(set)
    for where in only:
        for p in screens.get(where, []):
            if not p["tap"] and p["t"] != p["head"]:
                continue
            for kind, what in (("texto", token(p["t"])), ("texto", token(p["l"])), ("ícone", p["i"])):
                if what and (kind == "ícone" or 2 < len(what) <= 45):
                    found[kind, what].add(where)
    return found


def lasting(on, off):
    """O que some de verdade ao desligar: {(texto ou ícone): some da maioria das telas do menu e fica em outra}. O que muda sozinho de uma volta para a outra não conta."""
    both = [w for w in off["ways"] if w in on["screens"] and w in off["screens"]]
    before, again, after = (spread(screens, both) for screens in (on["screens"], on["again"], off["screens"]))
    for key, places in before.items():
        steady = places & again.get(key, set())
        left = steady & after.get(key, set())
        few, share = (4, 0.7) if key[0] == "ícone" else (3, 0.6)
        if left and not key[1].startswith("#") and len(steady) >= few and 1 - len(left) / len(steady) >= share:
            yield key


def ready_made(screens):
    """As telas que são o Relatório: na prévia, ele é uma página pronta, que o servidor não monta de novo ao virar uma chave. O dele se confere no código (reports/)."""
    def texts(where):
        return {p["t"] for p in screens.get(where, []) if len(p["t"]) > 3}
    report = texts(next((w for w in screens if w.endswith("Relatório")), "")) - texts("Mais")
    return {w for w in screens if report and len(texts(w) & report) > len(report) * 0.6}


def compare(option, words, on, off, source, alone=False):
    """Os achados de uma opção: {found: [{what, signals, where, code, near}], told: o que diz como ligar}; on e off são as duas voltas."""
    found, told, half_gone = {}, [], set(lasting(on, off))

    def add(what, signal, where, near=""):
        row = found.setdefault(what, {"what": what, "signals": [], "where": [], "near": near})
        for part, new in ((row["signals"], signal), (row["where"], where)):
            if new not in part:
                part.append(new)

    def named_in(screens):
        return {t for pieces in screens.values() for p in pieces for t in (p["t"], p["l"]) if says(t, words) and source.find(t, words)}
    # as telas que saem do menu com a opção («Conversa», com a IA): quem ainda fala delas manda a pessoa a um lugar que não existe
    gone = [w for name in {w.split(" › ")[-1] for w in on["ways"] if not w.endswith(")")} - {w.split(" › ")[-1] for w in off["ways"]} if (w := words_of(name)) and w != words]
    gone += [words_of(name) for name in ALSO.get(option["name"], ())]
    spoke, speaks = named_in(on["screens"]), named_in(off["screens"])
    common = len(speaks) > 5 and len(spoke - speaks) < len(spoke) * 0.4  # pouco do que tem a palavra some: ela diz outra coisa neste módulo
    for where, pieces in off["screens"].items():
        for p in pieces:
            text = p["t"] or p["l"]
            if home(option, where, p, alone) or excused(where, text):
                continue
            named = next((t for t in (p["t"], p["l"]) if says(t, words)), "")
            if named and HOW_TO_TURN_ON.search(named):
                told.append([where, named])
                if "Configurações" not in where and "(procurando)" not in where:
                    add(named, "aviso", where)
            elif named in speaks:
                add(named, "nome?" if common else "nome", where)
            elif text and any(says(text, w) and source.find(text, w) for w in gone):
                add(text, "tela", where)
            for t in (p["t"], p["l"]) if where in off["ways"] else ():
                if ("texto", token(t)) in half_gone and (p["tap"] or t == p["head"]) and source.find(t) and not source.invented(t):
                    add(t, "some", where)
            if ("ícone", p["i"]) in half_gone and p["tap"] and where in off["ways"]:
                add(f"ícone de «{text or p['head']}»", "some", where)
    for where, name, answer in off["replies"]:
        reply = " | ".join(part for part in answer.split(" | ") if OFF_REPLY.search(part) and "prévia" not in part and part not in off.get("flip", ""))
        if reply and [where, name, answer] not in on["replies"]:
            add(name, "toque", where, reply)
    for row in found.values():
        text = re.sub(r"^ícone de «|»$", "", row["what"])
        row["code"] = source.find(text, words if {"nome", "nome?"} & set(row["signals"]) else frozenset())
    return {"found": list(found.values()), "told": told}


def steady(rows):
    """Tira o «some» do que some com três opções ou mais: ele vai e vem com a volta, não com a opção."""
    often = collections.Counter(f["what"] for r in rows for f in r["found"] if "some" in f["signals"])
    for r in rows:
        for f in r["found"]:
            if often[f["what"]] > 2:
                f["signals"] = [s for s in f["signals"] if s != "some"]
        r["found"] = [f for f in r["found"] if f["signals"]]
    return rows


def is_house(option, source):
    """Se a chave leva o nome de um dado da casa (uma lista, um celular): não é uma opção do módulo."""
    return not any(option["name"] in line for f, _, line in source.lines if f in source.screen)


def judge(folder, app, wanted=""):
    """Compara as voltas guardadas de um módulo: {app, screens, options: [{title, key, server, screen, why, found, told, screens, deep}]}: quem lê a chave no servidor e na tela, por que não deu para olhar e o que sobrou."""
    kept, source, rows = walks.places(folder, app), Source(app), []
    on = walks.unpack(kept / "on.gz")
    for k, o in enumerate(on.get("every", [])):
        off = walks.unpack(kept / f"{k}.gz")
        if not off or plain(wanted) not in plain(title(o)) or is_house(o, source):
            continue
        alone = sum((x["tab"], x["head"]) == (o["tab"], o["head"]) for x in on["every"]) == 1
        key = key_of(o, source, off["changed"])
        row = {"title": title(o), "key": key, "server": readers(key, source.server), "screen": readers(key, source.screen), "why": off["why"], "screens": len(off["screens"]), "deep": off["deep"], "found": [], "told": []}
        if app not in walks.LIVE:
            printed = ready_made(off["screens"])
            off["screens"] = {w: pieces for w, pieces in off["screens"].items() if w not in printed}
        rows.append(row if off["why"] else row | compare(o, vocabulary(o, on["every"]), on, off, source, alone))
    return {"app": app, "screens": len(on.get("screens", [])), "options": steady(rows)}


def report(results):
    for r in results:
        for o in r["options"]:
            print(f"\n## {r['app']} · {o['title']}" + (f" [{o['key']}]" if o["key"] else "") + (f": {o['why']}" if o["why"] else ""))
            vague = [f["what"] for f in o["found"] if f["signals"] == ["nome?"]]
            if vague:
                print(f"  nome?: {len(vague)} textos com uma palavra comum demais aqui: " + "; ".join(f"«{t[:60]}»" for t in vague[:4]) + (" e outros (no --save)" if len(vague) > 4 else ""))
            for f in [f for f in o["found"] if f["what"] not in vague]:
                more = f" e mais {len(f['where']) - 4}" if len(f["where"]) > 4 else ""
                print(f"  {'+'.join(f['signals'])}: «{f['what'][:150]}» em {'; '.join(f['where'][:4])}{more} — {f['code']}" + (f" → «{f['near']}»" if f["near"] else ""))
            for text, where in {text: where for where, text in o["told"] if text not in {f["what"] for f in o["found"]}}.items():
                print(f"  diz como ligar: «{text[:200]}» em {where}")
            if not o["why"]:
                for who, files in (("o servidor", o["server"]), ("a tela", o["screen"])):
                    print(f"  {who} lê a chave em " + ", ".join(f"{f}:{at[0]}" for f, at in files.items()) if files else f"  {who} não lê esta chave, ou não achei o nome dela")


def main(args):
    take = lambda flag: args.pop(args.index(flag) + 1) if flag in args else ""  # noqa: E731
    save, wanted = take("--save"), take("--option")
    flags, (folder, *apps) = {a for a in args if a.startswith("--")}, [a for a in args if not a.startswith("--")]
    if "--list" in flags:
        for app in apps or APPS:
            for o in walks.listed(folder, app):
                print(f"{app} {'+' if o['on'] else '-'} {title(o)}")
        return 0
    if "--again" not in flags:
        for app in apps or APPS:
            walks.walk_all(folder, app, wanted, functools.partial(print, file=sys.stderr, flush=True), "--deep" in flags)
    results = [judge(folder, app, wanted) for app in apps or APPS]
    report(results)
    if empty := [r["app"] for r in results if not r["options"]]:
        print(f"nada comparado: {', '.join(empty)}. " + (f"Nenhuma opção tem «{wanted}» no nome (o --list mostra as que há)" if wanted else "Faltam as voltas guardadas: rode sem o --again"))
        return 1
    if save:
        Path(save).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if any(o["found"] for r in results for o in r["options"]) else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
