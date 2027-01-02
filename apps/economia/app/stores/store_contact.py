"""O telefone e o horário de cada loja: o que o mapa traz e o que a casa escreve, que vale mais.

Na configuração, lojas.contato = {id da loja: {fone?, zap?, horas?: {dia: "08:00-20:00"}}}; na loja das ofertas, fone, zap e horas, como o mapa os deu."""
import re
from datetime import timedelta

from helpers import dates, money
from shared import holidays, home_country, phone_codes
from stores import opening_hours

MAX_PHONE = 40


def phone_txt(said):
    """O telefone como se lê, do primeiro que o mapa traz: «(48) 3333-0000»; None no que não é um. O de outro país fica com o + dele."""
    first = re.split(r"[;,/]| ou ", str(said or "").strip())[0].strip()
    digits = re.sub(r"\D", "", first)
    if not 8 <= len(digits) <= 15 or re.search(r"[A-Za-z]{3}", first):
        return None
    if digits.startswith("55") and len(digits) in (12, 13):
        digits = digits[2:]
    elif first.startswith("+"):
        return "+" + digits
    if len(digits) in (10, 11) and not digits.startswith("0"):
        return f"({digits[:2]}) {digits[2:-4]}-{digits[-4:]}"
    return f"{digits[:4]}-{digits[4:]}" if len(digits) == 8 else f"{digits[:5]}-{digits[5:]}" if len(digits) == 9 else digits


def is_holiday(day):
    """O nome do feriado nacional deste dia AAAA-MM-DD; "" nos outros."""
    return holidays.calculated(int(day[:4])).get(day, "")


def holidays_ahead():
    """{dia: nome} dos feriados nacionais de ontem até daqui a um ano, para a tela."""
    today = dates.house_now().date()
    first, last = (today - timedelta(days=1)).isoformat(), (today + timedelta(days=370)).isoformat()
    return {day: name for year in range(today.year - 1, today.year + 3) for day, name in holidays.calculated(year).items() if first <= day <= last}


def dial():
    """O código de telefone do país da casa («55»), para a tela montar o link do WhatsApp."""
    phone_codes.set_country(home_country.code())
    return phone_codes.house_dial()


def from_map(tags):
    """{fone?, zap?, horas?} das etiquetas de uma loja do mapa aberto."""
    phone = next((p for p in (phone_txt(tags.get(k)) for k in ("phone", "contact:phone", "contact:mobile")) if p), None)
    zap = phone_txt(tags.get("contact:whatsapp"))
    return _kept(phone, zap, opening_hours.from_map(tags.get("opening_hours")))


def from_google(place):
    """{fone?, horas?} de um lugar do Google."""
    return _kept(phone_txt(place.get("internationalPhoneNumber") or place.get("nationalPhoneNumber")), None, opening_hours.from_google((place.get("regularOpeningHours") or {}).get("periods")))


def _kept(phone, zap, hours):
    return {k: v for k, v in (("fone", phone), ("zap", zap if zap != phone else None), ("horas", hours)) if v}


FIELDS = ("fone", "zap", "horas")


def house_row(cfg, store, name=""):
    """O que a casa escreveu desta loja; o da loja posta à mão fica pelo nome, até a busca lhe dar um id."""
    kept = (cfg.get("lojas") or {}).get("contato") if isinstance(cfg.get("lojas"), dict) else None
    row = (kept.get(store) or name and kept.get(money.desc_key(name))) if isinstance(kept, dict) else None
    return row if isinstance(row, dict) else {}


def of_store(cfg, store, row=None, name=""):
    """O contato que vale: {"fone", "zap", "horas", "conferir": o horário veio do mapa, e a casa não o escreveu}."""
    mine, theirs = house_row(cfg, store, name), row or {}
    hours, written = opening_hours.checked(theirs.get("horas")), opening_hours.checked(mine.get("horas"))
    return {"fone": mine.get("fone") or theirs.get("fone") or "", "zap": mine.get("zap") or ("" if mine.get("fone") else theirs.get("zap") or ""), "horas": {**hours, **written}, "conferir": bool(hours) and not written}


def open_txt(contact, moment=None):
    """«Aberta, fecha às 20h (confira)»; "" quando ninguém sabe o horário."""
    moment = moment or dates.house_now()
    said = opening_hours.state_txt(opening_hours.state_at(contact["horas"], moment, is_holiday), moment)
    return said + (" (confira)" if said and contact["conferir"] and "confira" not in said else "")
