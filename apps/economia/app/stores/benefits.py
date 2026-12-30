"""Os benefícios do clube de cada loja."""
import os
import threading
from datetime import datetime, timezone

from services import phone_notices
from ai import requests_economia as requests, search_prompts, usage
from data import config, export, files as data_files
from helpers import dates, text_economia as text
from integrations import postal_code
from services import notices, options
import settings
from stores import names, routine, store_list

# ---------- Benefícios do clube: a IA procura na web o que o clube de vantagens da loja dá (desconto, preço de
# clube, cashback, pontos, cupons…), com a fonte; fica guardado em clubes.json (por loja) e aparece em Mais › Lojas.
CLUBS_FILE = os.path.join(settings.DATA, "clubes.json")
MAX_BENEFITS = 8


def club_instructions(name, club, city, uf):
    where = f"{city} ({uf})" if city else "o Brasil"
    return f"""Use a busca na web agora e ache os benefícios do clube de vantagens (programa de fidelidade) da loja {name}{f' ({club})' if club else ''}, que atende {where}.
Diga o que o cliente ganha ao usar o clube: preço de clube nos produtos, descontos, cashback, pontos, cupons, frete grátis, ofertas no aniversário e o que mais tiver. Use a página oficial da loja ou do programa (regulamento, perguntas frequentes) e diga a fonte. Não invente: o que não achar, deixe de fora.
Responda somente com um objeto JSON, sem texto antes ou depois:
{{"clube": "o nome do programa", "custo": "Grátis ou o preço", "como_entrar": "como se cadastra (app, CPF no caixa…)", "beneficios": [{{"titulo": "curto", "detalhe": "uma frase"}}], "fonte": "https://..."}}
Até {MAX_BENEFITS} benefícios, do que mais economiza para o que menos. Se a loja não tiver clube, responda {{"clube": null}}."""


def clean_club(r):
    """O que a IA respondeu, conferido: textos curtos, só os benefícios com título, a fonte só se for um endereço."""
    if not isinstance(r, dict):
        raise settings.SearchError("Não deu para ler a resposta da IA. Tente de novo.")
    club = text.clipped_text(r.get("clube"), 60)
    assets = []
    for b in r.get("beneficios") or []:
        if isinstance(b, dict) and text.clipped_text(b.get("titulo"), 80):
            assets.append({"titulo": text.clipped_text(b.get("titulo"), 80), "detalhe": text.clipped_text(b.get("detalhe"), 220) or ""})
    if not club and not assets:
        return {"clube": None, "beneficios": [], "em": dates.now()}
    return {"clube": club or None, "custo": text.clipped_text(r.get("custo"), 60) or None, "como_entrar": text.clipped_text(r.get("como_entrar"), 160) or None,
            "beneficios": assets[:MAX_BENEFITS], "fonte": r.get("fonte") if text.url_ok(r.get("fonte")) else None, "em": dates.now()}


def club_benefits(datum):
    """POST /api/clube/beneficios {nome, clube}: pergunta à IA e guarda (por loja, pelo nome)."""
    name, club = text.clipped_text(datum.get("nome"), 60), text.clipped_text(datum.get("clube"), 60)
    if not name:
        raise settings.SearchError("Qual loja?")
    cfg = config.load_config()
    try:
        city, uf = postal_code.cep_city(cfg.get("cep"), data_files.read_json(settings.FLYERS, {}) or {})
    except Exception:  # noqa: BLE001
        city, uf = "", ""
    r = clean_club(requests.call_ai_task(usage.task_ai("clube"), club_instructions(name, club, city or "", uf or ""), usage_info="busca"))
    all_items = data_files.read_json(CLUBS_FILE, {}) or {}
    all_items[names.store_key(name)] = dict(r, loja=name)
    data_files.write_json(CLUBS_FILE, all_items)
    return all_items[names.store_key(name)]


# As lojas e os benefícios de tempos em tempos, com o aviso no celular: o lojas_cada e o ben_cada (dias; o segundo, só com a IA), cada um
# com o Avisar no celular (lojas_aviso, ben_aviso) e o Quem recebe (lojas_para, ben_para: os person.* do Home Assistant). O
# sync_loop chama o stores_on_the_spot e o ben_right_away.
BEN_BATCH = 20                  # as lojas de uma vez (a IA é chamada uma vez por loja)
BEN_CATS = ("farmacias", "mercados", "petshops", "online")


def ben_each(cfg):
    """De quantos em quantos dias o app procura de novo os benefícios dos clubes das lojas (0: Nunca, o de início)."""
    return routine._each(cfg, "ben_cada")


def stores_from_benefits(cfg, of, days, now_=None):
    """As lojas acompanhadas (farmácias, mercados, pet shops e online, das mais perto) e os marketplaces de Online cujos
    benefícios não foram procurados nos últimos `dias` dias, até BEN_BATCH: o benefit_stores da página."""
    now_ = now_ or datetime.now(timezone.utc)
    info, is_tracking = export.followed_networks(cfg, of)
    active = set(cfg.get("categorias") or [c.get("id") for c in of.get("categorias") or [] if isinstance(c, dict)])
    clubs = data_files.read_json(CLUBS_FILE, {}) or {}
    sights, name_list = set(), []

    def put(name):
        k = names.store_key(name)
        if k and k not in sights:
            sights.add(k)
            if routine._stale((clubs.get(k) or {}).get("em"), days, now_):
                name_list.append(name)
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in BEN_CATS or c.get("id") not in active:
            continue
        for l in sorted((l for l in c.get("lojas") or [] if isinstance(l, dict)), key=lambda l: 99 if l.get("distancia_km") is None else l["distancia_km"]):
            if l.get("rede") in info and is_tracking(l["rede"]):
                put(info[l["rede"]]["nome"])
    if "online" in active:
        for mk in search_prompts.marked_mkts(cfg):
            if mk in store_list.MARKETPLACES:
                put(store_list.MARKETPLACES[mk])
    return name_list[:BEN_BATCH]


def ben_right_away(now_=None):
    """No laço do servidor, uma vez por dia: com o Procurar os benefícios a cada e a IA ligada, procura os das lojas que
    passaram do prazo (stores_from_benefits), numa thread. Devolve a thread."""
    cfg = config.load_config()
    days = ben_each(cfg)
    if not days or not options.is_ai_enabled(cfg) or routine.ROUTINE["ben_rodando"] or routine.ROUTINE["ben_dia"] == dates.today_br():
        return None
    routine.ROUTINE["ben_dia"] = dates.today_br()
    name_list = stores_from_benefits(cfg, data_files.read_json(settings.OFFERS, {}) or {}, days, now_)
    if not name_list:
        return None
    routine.ROUTINE["ben_rodando"] = True
    t = threading.Thread(target=ben_run, args=(name_list,), daemon=True)
    t.start()
    return t


def ben_new(before, r):
    """O que o aviso diz de uma loja: o clube que apareceu («Clube X») ou o benefício que não havia («Clube X · título»);
    vazio sem clube ou sem nada novo."""
    if not r.get("clube"):
        return ""
    if not (before or {}).get("clube"):
        return r["clube"]
    stale_list = {text.norm(b.get("titulo")) for b in before.get("beneficios") or [] if isinstance(b, dict)}
    new_ones = [b["titulo"] for b in r.get("beneficios") or [] if text.norm(b["titulo"]) not in stale_list]
    return f"{r['clube']} · {new_ones[0]}" + (f" e mais {len(new_ones) - 1}" if len(new_ones) > 1 else "") if new_ones else ""


def ben_run(name_list):
    """Os benefícios de cada loja, uma de cada vez (o club_benefits do Benefícios de todas da tela); três erros seguidos
    param (a IA fora do ar). O que é novo vai para o aviso."""
    rows, errors = [], 0
    try:
        for name in name_list:
            before = (data_files.read_json(CLUBS_FILE, {}) or {}).get(names.store_key(name)) or {}
            try:
                r = club_benefits({"nome": name, "clube": before.get("clube") or ""})
            except settings.QuotaError as e:  # a cota da IA acabou: o resto fica para o próximo dia
                settings.log(f"Benefícios de {name}: {e}")
                break
            except Exception as e:  # noqa: BLE001
                settings.log(f"Benefícios de {name}: {e}")
                errors += 1
                if errors >= 3:
                    break
                continue
            errors = 0
            new_item = ben_new(before, r)
            if new_item:
                rows.append(f"{name}: {new_item}")
        if rows:
            notices.notify(config.load_config(), "ben", phone_notices.benefits_text(rows), "economia-beneficios", "Benefícios dos clubes")
        return rows
    finally:
        routine.ROUTINE["ben_rodando"] = False
