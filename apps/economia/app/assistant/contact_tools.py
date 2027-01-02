"""As ferramentas do telefone e do horário de uma loja."""
from datetime import timedelta

from assistant import common, schema
from helpers import dates, money
from stores import opening_hours, store_contact

HOUR_FIELDS = {"horario_semana": opening_hours.WEEK, "horario_sabado": ("sab",), "horario_domingo": ("dom",), "horario_feriado": (opening_hours.HOLIDAY,)}
FIELDS = ("telefone", "whatsapp", *HOUR_FIELDS)


def asked(a):
    return any(a.get(k) is not None for k in FIELDS)


def rows_by_store(of):
    """{id: a linha da loja na última busca}."""
    return {l["rede"]: l for c in (of or {}).get("categorias") or [] if isinstance(c, dict) for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede")}


def contact_txt(cfg, store, row, name):
    """«aberta, fecha às 20h, (48) 3333-0000»; "" sem nada para dizer."""
    contact = store_contact.of_store(cfg, store, row, name)
    return ", ".join(x for x in (store_contact.open_txt(contact), f"telefone {contact['fone']}" if contact["fone"] else "", f"WhatsApp {contact['zap']}" if contact["zap"] else "") if x)


def hours_rows(cfg, of, info, stores):
    """[a linha do Roteiro com as lojas abertas e fechadas agora, e a do feriado]."""
    rows, said = rows_by_store(of), []
    for r in stores:
        now = store_contact.open_txt(store_contact.of_store(cfg, r, rows.get(r), info[r]["nome"]))
        if now:
            said.append(f'{info[r]["nome"]}, {now[0].lower()}{now[1:]}')
    today = dates.house_now().date()
    holiday = "Hoje é feriado: ligue antes de sair." if store_contact.is_holiday(today.isoformat()) else "Amanhã é feriado: ligue antes, se for deixar para amanhã." if store_contact.is_holiday((today + timedelta(days=1)).isoformat()) else ""
    return ([f"Agora: {'; '.join(said)}."] if said else []) + ([holiday] if holiday else [])


def change_contact(a, cfg, of, network, label):
    """O Telefone e horário de uma loja: muda só o que veio; vazio, volta a valer o do mapa."""
    stores = cfg.setdefault("lojas", {})
    kept = stores["contato"] = dict(stores.get("contato") or {})
    row = dict(store_contact.house_row(cfg, network, label))
    kept.pop(money.desc_key(label), None)
    for field, key in (("telefone", "fone"), ("whatsapp", "zap")):
        if a.get(field) is not None:
            said = str(a[field]).strip()
            if said and not store_contact.phone_txt(said):
                raise schema.ToolError(f"{field}: o número com o DDD, como (48) 3333-0000.")
            row[key] = store_contact.phone_txt(said) or ""
    hours = opening_hours.checked(row.get("horas"))
    for field, days in HOUR_FIELDS.items():
        if a.get(field) is None:
            continue
        said = str(a[field]).strip()
        read = opening_hours.read_said(said) if said else None
        if said and read is None:
            raise schema.ToolError(f"{field}: como «8h às 20h», «8h às 12h e 13h30 às 18h», «fechada» ou «24 horas».")
        for d in days:
            hours.pop(d, None)
            if said:
                hours[d] = read
    row["horas"] = hours
    row = {k: v for k, v in row.items() if v}
    kept.pop(network, None)
    if row:
        kept[network] = row
    now = contact_txt(cfg, network, rows_by_store(of).get(network), label)
    return f"{label}: {now or 'sem telefone nem horário'}.", common._redoes("mudar_loja", {k: a[k] for k in ("loja", "categoria", *FIELDS) if a.get(k) is not None}, label)
