"""Os benefícios: ler com IA, procurar de todos e procurar sozinho."""
import json
import os
import re
import threading
import time
from datetime import date, datetime

from integrations import notify_gerencia as notices
from services import benefit_reading
from services import calc
from services import miles
from ai import prompts, reading, requests_gerencia as requests, usage
from data import store
from integrations import home_assistant
from services import investment_offers, savings_tips
import settings
from shared import safe_files


def benefits_read(body):
    """Um print, uma foto, um PDF, um texto ou o endereço da página oficial: a IA lista os benefícios para a tela conferir.
    Da página e do texto, só fica o que está escrito lá (beneficios.limpar)."""
    origin = str(body.get("origem") or "")[:60]
    d, text, files, url = reading._ai_source(body, "Benefícios", empty=bool(origin))
    src = benefit_reading.source_name(d, origin)
    # Sem print, texto nem página, só a conta (o banco e o nível) ou o fixo: o que a IA sabe dele, para conferir
    memoria = not text and not files
    if memoria and not src:
        raise ValueError("Envie um print, uma foto ou um PDF, ou cole o texto ou o endereço da página.")
    recurring = next((r for r in d.get("recorrencias") or [] if origin.startswith("fixo:") and r.get("id") == origin[5:]), None)
    price = calc.recurrence_monthly(recurring) if recurring else 0  # o plano de agora: a IA só traz os mais caros
    check = text if not files else ""  # do print e da foto não há texto para conferir
    options = [] if origin else benefit_reading.origins(d)  # Sem De onde vêm, a IA diz de qual conta ou fixo vem cada um
    valid = {c for c, _ in options}
    if settings.IA_MOCK:
        time.sleep(0.3)
        usage.record_usage("beneficios", "ai_task.simulada", 1500, 400, len(files), 0.3, "ok")
        data = benefit_reading.mocked(benefit_reading.SAMPLE_MEMORY if memoria else text if not files else benefit_reading.SAMPLE_ATTACHMENT)
    else:
        do_send = benefit_reading.excerpts(text) if url else text[:14000]
        instr = benefit_reading.prompt(src, url, do_send, bool(files), price, memoria=memoria, account=origin.startswith("conta:"), options=options)
        try:
            # Sem print, texto nem página, pesquisa no site oficial de hoje, pela IA Para pesquisar na internet
            data = reading.ai_task(d, "beneficios", "GerencIA: ler benefícios", instr, files, usage_info="pesquisa" if memoria else None)
        except home_assistant.HaError as e:
            # IA que não aceita PDF: tenta de novo só com o texto tirado do arquivo
            extra = prompts.pdf_text(files[0][0]) if files and files[0][1] == "application/pdf" else ""
            if not extra:
                raise ValueError(str(e)) from None
            check = (text + "\n" + extra).strip()
            try:
                data = reading.ai_task(d, "beneficios", "GerencIA: ler benefícios", benefit_reading.prompt(src, "", check[:14000], price=price, account=origin.startswith("conta:"), options=options))
            except home_assistant.HaError as e2:
                raise ValueError(str(e2)) from None
    parsed = prompts.extract_json(data)
    items, refused_items = benefit_reading.clear(parsed, check or None, valid)
    goals, refused = benefit_reading.clear_goals(parsed, check or None, valid)
    # Numa conta, o próximo nível e quanto pede (a mesma condição não vem de novo como oportunidade)
    nxt = benefit_reading.clear_next(parsed, check or None) if origin.startswith("conta:") else None
    if nxt:
        goals = [m for m in goals if not (m["tipo"] == "investido" and abs(m["valor"] - nxt["valor"]) < 0.01)]
    # O nível que a pessoa já tem (e o que ele pede para continuar nele) não é oportunidade, nem próximo nível
    already = benefit_reading.account_levels(d, origin)
    goals = [m for m in goals if not benefit_reading.of_current_level(m["ganha"], already)]
    if nxt and benefit_reading.of_current_level(nxt["nivel"], benefit_reading.account_levels(d, origin, only_counts=True)):
        nxt = None
    if not items and not goals and not nxt:
        if memoria:
            raise ValueError(f"A IA não sabe os benefícios de {src}. Mande um print ou a página deles.")
        raise ValueError("A IA citou benefícios que não estão escritos " + ("na página" if url else "no texto") + ", então o GerencIA ignorou."
                         if refused_items or refused else "A IA não achou benefícios nem oportunidades aqui.")
    if not settings.IA_MOCK:
        _check_sites(items)
    if not origin:
        benefit_reading.give_origins(d, items, goals)
    r = {"beneficios": items, "oportunidades": goals, "recusados": refused_items + refused, "origem": origin}
    if nxt:
        r["proximo"] = nxt
    if memoria:
        r["memoria"] = True  # do que a IA sabe, sem fonte: a tela pede para conferir
    return r


def _site_opens(url):
    try:
        with investment_offers._open_url(url, timeout=6) as r:
            return r.status < 400
    except Exception:  # noqa: BLE001
        return False


def _check_sites(items):
    """O site que a IA disse para cada benefício só fica se abrir (a IA pode inventar um endereço); em paralelo."""
    with_ = [x for x in items if x.get("url")]
    if not with_:
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as ex:
        for x, ok in zip(with_, ex.map(lambda y: _site_opens(y["url"]), with_)):
            if not ok:
                del x["url"]


def benefits_explain(body):
    """O que é um benefício já cadastrado e o site oficial dele (Explicar com IA, no formulário)."""
    d = store.load()
    if not usage.is_ai_enabled(d):
        raise ValueError("A IA está desligada. Para usar, ligue em Mais › Configurações › Integrações.")
    name = str(body.get("nome") or "").strip()[:60]
    if not name:
        raise ValueError("Dê um nome ao benefício.")
    src = benefit_reading.source_name(d, str(body.get("origem") or "")[:60])
    if not settings.IA_MOCK and not savings_tips.is_ai_available(d):
        raise ValueError(settings.NO_AI + " Veja como configurar em Mais › Configurações › Integrações › IA.")

    def ask_for(do_research):
        if settings.IA_MOCK:
            usage.record_usage("beneficios", "ai_task.simulada", 300, 80, 0, 0.1, "ok")
            return benefit_reading.about(benefit_reading.simulated_explanation(name))
        data = reading.ai_task(d, "beneficios", "GerencIA: explicar benefício", benefit_reading.explain_prompt(name, src, do_research=do_research),
                          usage_info="pesquisa" if do_research else "conversa")
        return benefit_reading.about(prompts.extract_json(data))
    # Primeiro pesquisando na internet; sem achar, ou com a IA de pesquisar fora do ar (outra que a de conversar), pelo que a IA de conversar sabe
    try:
        r = ask_for(True)
    except home_assistant.HaError as e:
        if settings.IA_MOCK or requests.ai_entity(d, "pesquisa") == requests.ai_entity(d, "conversa"):
            raise ValueError(str(e)) from None
        r = {}
    if not r.get("descricao"):
        try:
            r = ask_for(False)
        except home_assistant.HaError as e:
            raise ValueError(str(e)) from None
    if not r.get("descricao"):
        raise ValueError(f"A IA não sabe o que é {name}.")
    if r.get("url") and not settings.IA_MOCK and not _site_opens(r["url"]):
        del r["url"]
    return r


# Procurar de todos (Benefícios de Cartões e Benefícios Gerais): um lote por vez, em segundo plano, o mesmo benefits_read do Identificar em
# cada conta ou fixo. O que a IA acha fica para conferir no banco (o `achados`, fora do Exportar e dos backups da pasta share) até a pessoa
# cadastrar ou descartar.
BENEFIT_BATCH_GROUPS = ("cartoes", "gerais", "metas")  # metas: o Para ganhar mais (todas as contas e os fixos)
BENEFIT_BATCH_IN_A_ROW = 3  # três falhas da IA seguidas param o lote (a IA fora do ar)
RE_BENEFIT_SOURCE = re.compile(r"^(conta|fixo):\S{1,60}$")
_benefit_batch_lock = threading.Lock()
_found_lock = threading.Lock()
BENEFIT_BATCH = {}  # o lote de agora, ou o último: grupo, total, feitos, achou, sem, falhou, atual, andando, erro, fim


def accounts_with_card(d):
    """As origens (conta:<id>) das contas com cartão de crédito."""
    return {"conta:" + str(c["id"]) for bc in d.get("bancos") or [] if isinstance(bc, dict)
            for c in bc.get("contas") or [] if isinstance(c, dict) and c.get("id") and c.get("cartao")}


def batch_sources(d, group):
    """As origens de um grupo, [(código, nome)]: cartoes, as contas com cartão; gerais, as contas sem cartão e os fixos; metas, todas."""
    if group == "metas":
        return benefit_reading.origins(d)
    with_ = accounts_with_card(d)
    return [(c, n) for c, n in benefit_reading.origins(d) if (c in with_) == (group == "cartoes")]


def read_finds():
    try:
        a = store.DATABASE.read("achados")
    except (OSError, ValueError):
        a = {}
    return {k: v for k, v in a.items() if RE_BENEFIT_SOURCE.match(str(k)) and isinstance(v, dict)} if isinstance(a, dict) else {}


def _change_finds(f):
    with _found_lock:
        a = read_finds()
        f(a)
        store.DATABASE.write("achados", a)


def benefit_batch_state():
    with _benefit_batch_lock:
        batch = {k: v for k, v in BENEFIT_BATCH.items() if k != "parar"} or None
    return {"lote": batch, "achados": read_finds()}


def start_benefit_batch(body):
    """{grupo: cartoes|gerais|metas, origens?: [conta:… | fixo:…]}: sem origens, os que ainda não têm benefício (nas metas,
    oportunidade) nem achado."""
    d = store.load()
    if not usage.is_ai_enabled(d):
        raise ValueError("Ligue o Usar IA em Mais › Configurações › Integrações.")
    group = body.get("grupo")
    if group not in BENEFIT_BATCH_GROUPS:
        raise ValueError("O grupo é cartoes, gerais ou metas.")
    every_one = batch_sources(d, group)
    if not every_one:
        raise ValueError({"cartoes": "Nenhuma conta com cartão.", "metas": "Nenhuma conta nem fixo."}.get(group, "Nenhum fixo nem conta sem cartão."))
    requested = body.get("origens")
    if requested is None:
        has = {str(b.get("origem")) for b in d.get("metas" if group == "metas" else "beneficios") or [] if isinstance(b, dict) and b.get("origem")}
        findings = read_finds()
        item_list = [(c, n) for c, n in every_one if c not in has and c not in findings]
        if not item_list:
            raise ValueError({"cartoes": "Todos os cartões já têm benefícios.", "metas": "Todos já têm oportunidades."}.get(group, "Todos já têm benefícios."))
    else:
        if not isinstance(requested, list) or not all(isinstance(x, str) for x in requested):
            raise ValueError("Mande as contas e os fixos numa lista.")
        wants = set(requested)
        item_list = [(c, n) for c, n in every_one if c in wants]
        if not item_list:
            raise ValueError("Escolha pelo menos um.")
    with _benefit_batch_lock:  # um lote por vez: um segundo toque acompanha o que já anda
        if not BENEFIT_BATCH.get("andando"):
            BENEFIT_BATCH.clear()
            BENEFIT_BATCH.update(grupo=group, total=len(item_list), feitos=0, achou=0, sem=0, falhou=0, atual="", andando=True,
                            erro="", parar=False)
            threading.Thread(target=_run_benefit_batch, args=(item_list,), daemon=True).start()
    return benefit_batch_state()


def stop_benefit_batch():
    with _benefit_batch_lock:
        if BENEFIT_BATCH.get("andando"):
            BENEFIT_BATCH["parar"] = True
    return benefit_batch_state()


def _run_benefit_batch(item_list, auto=False):
    in_arow, error, last, new_ones = 0, "", "", []
    for code_id, name in item_list:
        with _benefit_batch_lock:
            if BENEFIT_BATCH.get("parar"):
                break
            BENEFIT_BATCH["atual"] = name
        if not usage.is_ai_enabled():
            error = "A IA foi desligada."
            break
        try:
            r = benefits_read({"origem": code_id})
            r.update(nome=name, em=settings.now_iso())
            if auto and not ben_new(store.load(), code_id, r):
                account = "iguais"  # A busca sozinha achou só o que já está cadastrado: nada para conferir
            else:
                if auto:
                    ns = ben_new(store.load(), code_id, r, read_finds().get(code_id))
                    if ns:
                        new_ones.append((name, ns))
                _change_finds(lambda a, code_id=code_id, r=r: a.__setitem__(code_id, r))
                account = "achou"
        except ValueError as e:  # a IA não sabe os benefícios dele: segue para o próximo
            account, last = ("sem" if str(e).startswith("A IA não sabe") else "falhou"), str(e)
        except Exception as e:  # noqa: BLE001
            settings.log("Erro no lote de benefícios", code_id, e)
            account, last = "falhou", "A IA não respondeu."
        in_arow = in_arow + 1 if account == "falhou" else 0
        with _benefit_batch_lock:
            BENEFIT_BATCH[account] = BENEFIT_BATCH.get(account, 0) + 1
            BENEFIT_BATCH["feitos"] += 1
        if in_arow >= BENEFIT_BATCH_IN_A_ROW:
            error = last
            break
    try:
        if auto:
            ben_auto_end(new_ones)  # O aviso sai antes do fim; quem espera o lote acabar já encontra o aviso enviado
    finally:
        with _benefit_batch_lock:
            BENEFIT_BATCH.update(andando=False, atual="", fim=settings.now_iso(), erro=error)


# O Procurar sozinho dos benefícios. Com a chave dele e a IA ligadas, no Horário (ben_hora), a cada tantos dias (ben_dias), o Procurar de
# todos roda sozinho. Só fica para conferir a conta ou o fixo com algo ainda não cadastrado; o que é novo de verdade (nem cadastrado, nem no
# achado anterior) vai para os celulares de Quem recebe (ben_para). O dia da última vez fica em BEN_AUTO_FILE, marcado antes de começar.
BEN_AUTO_FILE = os.path.join(settings.DATA_DIR, "beneficios_auto.json")


def ben_auto_read():
    try:
        c = safe_files.read_json(BEN_AUTO_FILE)
    except (OSError, ValueError):
        return {}
    return c if isinstance(c, dict) else {}


def _ben_auto_write(c):
    os.makedirs(settings.DATA_DIR, exist_ok=True)
    safe_files.write(BEN_AUTO_FILE, json.dumps(c, ensure_ascii=False, indent=1))


def _benefit_name(t):
    return calc._strip_accent(str(t or "")).lower().strip()


def ben_new(d, code_id, r, before=None):
    """Os nomes do que a IA achou numa conta ou num fixo e ainda não está cadastrado nele: os benefícios (o mesmo nome, sem acento nem
    maiúsculas) e as oportunidades (o mesmo tipo e o mesmo valor). antes: o achado ainda por conferir, que também não conta como novo."""
    has = {_benefit_name(b.get("nome")) for b in d.get("beneficios") or [] if isinstance(b, dict) and str(b.get("origem") or "") == code_id}
    goals = {(m.get("tipo"), round(calc.num(m.get("valor")), 2)) for m in d.get("metas") or []
             if isinstance(m, dict) and str(m.get("origem") or "") == code_id}
    if isinstance(before, dict):
        has |= {_benefit_name(x.get("nome")) for x in before.get("beneficios") or [] if isinstance(x, dict)}
        goals |= {(x.get("tipo"), round(calc.num(x.get("valor")), 2)) for x in before.get("oportunidades") or [] if isinstance(x, dict)}
    exit_ = [str(x.get("nome")) for x in r.get("beneficios") or [] if isinstance(x, dict) and x.get("nome") and _benefit_name(x.get("nome")) not in has]
    exit_ += [str(x.get("ganha") or x.get("tipo")) for x in r.get("oportunidades") or []
              if isinstance(x, dict) and (x.get("tipo"), round(calc.num(x.get("valor")), 2)) not in goals]
    return list(dict.fromkeys(exit_))


def benefit_line(name, new_ones):
    """«Cartão Rex · Ana: Sala VIP, Frete grátis e mais 2»."""
    more = f" e mais {len(new_ones) - 3}" if len(new_ones) > 3 else ""
    return f"{name}: {', '.join(new_ones[:3])}{more}"


def ben_auto_turn(d, now=None):
    """Na rotina de minuto em minuto: está na hora do Procurar sozinho? Começa o lote (em segundo plano) e devolve True."""
    aj = d["ajustes"]
    now = now or datetime.now()
    if aj.get("ben_auto") is not True or not usage.is_ai_enabled(d):
        return False
    h, m = (int(x) for x in aj["ben_hora"].split(":"))
    if (now.hour, now.minute) < (h, m):
        return False
    try:
        if (now.date() - date.fromisoformat(str(ben_auto_read().get("dia")))).days < aj["ben_dias"]:
            return False
    except ValueError:
        pass  # nunca procurou: hoje
    item_list = batch_sources(d, "cartoes") + batch_sources(d, "gerais")
    if not item_list:
        return False
    with _benefit_batch_lock:
        if BENEFIT_BATCH.get("andando"):
            return False  # um lote da tela andando: tenta de novo no minuto seguinte
        _ben_auto_write({"dia": now.date().isoformat(), "em": settings.now_iso()})
        BENEFIT_BATCH.clear()
        BENEFIT_BATCH.update(grupo="todos", total=len(item_list), feitos=0, achou=0, sem=0, falhou=0, iguais=0, atual="", andando=True,
                        erro="", parar=False, auto=True)
        threading.Thread(target=_run_benefit_batch, args=(item_list, True), daemon=True).start()
    return True


def ben_auto_end(new_ones):
    """O fim do Procurar sozinho: anota quantos novos e avisa Quem recebe. Devolve quantos celulares receberam."""
    c = ben_auto_read()
    c.update(fim=settings.now_iso(), novos=sum(len(n) for _, n in new_ones))
    _ben_auto_write(c)
    if not new_ones:
        return 0
    try:
        targets = investment_offers._phones_of(store.load()["ajustes"].get("ben_para"))
    except Exception as e:  # noqa: BLE001
        settings.log("Benefícios, o aviso:", e)
        return 0
    text = notices.benefits_text([benefit_line(n, ns) for n, ns in new_ones], c["novos"])
    return savings_tips.TIP_NOTICES.submit(targets, text, "gerencia-beneficios", group="gerencia-beneficios", channel="Benefícios",
                         full_path="/beneficios") if targets else 0


def remove_find(body):
    """Cadastrou ou descartou o que o lote achou de uma conta ou fixo: sai da lista para conferir."""
    o = str(body.get("origem") or "")
    if not RE_BENEFIT_SOURCE.match(o):
        raise ValueError("Diga a conta ou o fixo (origem).")
    _change_finds(lambda a: a.pop(o, None))
    return benefit_batch_state()


def read_miles(body):
    """Milhas: um print ou uma foto da conta do programa (saldo, nível, qualificáveis, o que vence), um texto ou a página oficial
    (benefícios do nível, como trocar, a tabela de resgate). Da página e do texto, só fica o que está escrito lá (milhas.limpar); a
    pessoa confere e salva na tela."""
    d, text, files, url = reading._ai_source(body, "Milhas")
    program, level = str(body.get("programa") or "")[:40], str(body.get("nivel") or "")[:30]
    check = text if not files else ""
    if settings.IA_MOCK:
        time.sleep(0.3)
        usage.record_usage("milhas", "ai_task.simulada", 1500, 400, len(files), 0.3, "ok")
        data = miles.mocked(text if not files else miles.SAMPLE_ATTACHMENT)
    else:
        do_send = miles.excerpts(text) if url else text[:14000]
        try:
            data = reading.ai_task(d, "milhas", "GerencIA: ler milhas", miles.prompt(program, level, url, do_send, bool(files)), files)
        except home_assistant.HaError as e:
            extra = prompts.pdf_text(files[0][0]) if files and files[0][1] == "application/pdf" else ""
            if not extra:
                raise ValueError(str(e)) from None
            check = (text + "\n" + extra).strip()
            try:
                data = reading.ai_task(d, "milhas", "GerencIA: ler milhas", miles.prompt(program, level, "", check[:14000]))
            except home_assistant.HaError as e2:
                raise ValueError(str(e2)) from None
    read_data, refused_items = miles.clear(prompts.extract_json(data), check or None)
    if not read_data:
        raise ValueError(("A IA citou coisas que não estão escritas " + ("na página" if url else "no texto") + ", então o GerencIA ignorou.")
                         if refused_items else "A IA não achou milhas aqui.")
    if url:
        read_data["url"] = url
    return dict(read_data, recusados=refused_items)
