"""Rotas: o relatório, o do seguro e as etiquetas."""
import json
import os
import re
import tempfile
from datetime import datetime

from reports import room_label
from services import charts_inventaria as charts
from reports import report_inventaria as report
from services import insurance
from data import backup, store
from helpers import dates, text_inventaria as text
from integrations import gerencia, home_assistant, notify, web_pages
from services import attachments as services_attachments, enabled, numbers, photos
import settings
from assistant import definitions_inventaria as definitions
from shared.late_call import after


def r_report_invoices(h, query):
    """As notas anexadas que já têm a cópia menor (o Relatório para o seguro): a tela faz as que faltam."""
    with store.STORE.lock:
        usage = store.STORE.attachments_in_use()
    h.send_json({"prontas": sorted(f for f in usage if os.path.isfile(services_attachments.small_invoice(f)))})


def r_report_insurance(h, query):
    """Mais > Relatório > Filtros > Para o seguro > Baixar PDF (insurance.py): os itens da casa a partir de min reais
     e as notas anexadas (com os Anexos ligados). O arquivo é feito no tmp e mandado aos poucos."""
    backup.require_data()
    one = lambda k: (query.get(k) or [""])[0]  # noqa: E731
    try:
        minimum = int(one("min") or insurance.MINIMUM)
    except ValueError:
        minimum = 0
    if not 1 <= minimum <= insurance.MAXIMUM:
        raise settings.ApiError(400, "A partir de: um valor de R$ 1 a R$ 10.000.000.")
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumables=False)
        living_rooms = {r["id"]: r["name"] for r in rooms if not r.get("kind")}
        items = json.loads(json.dumps([i for i in items if i.get("room") in living_rooms]))
        code_id = {i["id"]: store.STORE.tag(i) for i in items}
    full = None
    if enabled.deprec_enabled():  # o valor de hoje, como na tela
        rates, full = gerencia.gerencia_rates(), {i["id"]: float(i.get("value") or 0) for i in items}
        for i in items:
            i["value"] = round(enabled.item_today(i, rates), 2)
    d = insurance.data(items, lambda i: (code_id[i["id"]], living_rooms[i["room"]]), minimum, now=datetime.now(), full=full, site=web_pages.site_of,
                     notes_list=(after(definitions, "notes_of")) if services_attachments.attachments_enabled() else lambda i: [])
    fd, tmp = tempfile.mkstemp(dir=settings.TMP_DIR, prefix="upload-", suffix=".pdf")  # o que sobrar (o app caiu no meio) sai no cleanup_uploads
    try:
        with os.fdopen(fd, "wb") as f:
            insurance.write(f, d, one("cor"), one("tinta"), photos.photo_path, lambda a: services_attachments.small_invoice(a) if os.path.isfile(services_attachments.small_invoice(a)) else None)
        h.send_disco(tmp, "application/pdf", insurance.file_name(d))
    finally:
        os.unlink(tmp)


def r_report_pdf(h, query):
    """O relatório do inventário como arquivo (o app do Home Assistant no Android não imprime a página). fotos=0: sem as fotos; itens=0: sem
    as tabelas de cada cômodo; consumiveis=1: com os consumíveis; cor e tinta: a cor do app e a do texto em destaque. Os cartões na Ordem
    dos cartões do Relatório, sem os escondidos."""
    backup.require_data()
    one = lambda k, default_value="": (query.get(k) or [default_value])[0]  # noqa: E731
    photo_list, entries = one("fotos", "1") != "0", one("itens", "1") != "0"
    show_cons = one("consumiveis", "0") == "1"
    has_consumable = enabled.consumables_enabled()
    with store.STORE.lock:
        rooms, items = enabled.visible_data(consumables=False)  # o relatório do patrimônio
        cons_room, cons_items, cons_cats = None, [], {}
        if has_consumable:
            t_rooms, t_items = enabled.visible_data(consumables=True)
            cons_room = next((r for r in t_rooms if r.get("kind") == "consumiveis"), None)
            if cons_room:
                cons_items = [i for i in t_items if i.get("room") == cons_room["id"] and not i.get("archived")]
            cons_cats = {c["id"]: c["name"] for c in store.STORE.cons_cats()}
        rooms, items, cats, colors = json.loads(json.dumps(rooms)), json.loads(json.dumps(items)), store.STORE.cat_map(), store.STORE.cat_colors()
        cons_room, cons_items = json.loads(json.dumps(cons_room)), [{**it, "fim": dates.end_txt(it)} for it in json.loads(json.dumps(cons_items))]
    new_ones = charts.to_pdf(numbers.charts_ctx())  # Os gráficos que levam a uma ação, os da tela
    today = enabled.deprec_enabled()
    if today:  # o valor de hoje, só no relatório (a cópia): o gravado não muda
        rates = gerencia.gerencia_rates()
        for it in items:
            it["value"] = round(enabled.item_today(it, rates), 2)
    d = report.data(rooms, items, cats, zone_list=enabled.zones_enabled(), photos=photo_list, today=today, colors=colors, entries=entries,
                        consumables=cons_items if cons_items else None, cons_room=cons_room, cons_cats=cons_cats, show_cons=show_cons,
                        new_ones=new_ones, card_list=charts.charts_to_show(store.STORE.settings, charts.REL_CARDS, "relatorio"), has_items=enabled.items_enabled())

    def read(name):
        p = photos.photo_path(name)
        if p:
            with open(p, "rb") as f:
                return f.read()
        return None
    body = report.generate_pdf(d, color=one("cor"), ink=one("tinta"), read_photo=read)
    return h.send_bytes(200, body, "application/pdf", {"Content-Disposition": f'attachment; filename="{report.file_name(d)}"', "Cache-Control": "no-store"})


def r_tag(h, query):
    """A janela Imprimir etiqueta: os endereços para o QR Code; fora do Home Assistant, nenhum."""
    h.send_json({"enderecos": home_assistant.ha_addresses((query.get("aqui") or [""])[0]) if notify.ingress_path() else []})


def r_tag_pdf(h, query):
    """As etiquetas em PDF. comodo: o id; zona: uma ou mais (sem nenhuma, ou com inteiro=1, a do cômodo todo); tamanho: pequena, media ou
    grande; quantas: de cada uma; endereco: o do Home Assistant (um dos da r_tag)."""
    backup.require_data()
    one = lambda k, default_value="": (query.get(k) or [default_value])[0]  # noqa: E731
    dimension, base = one("tamanho", "media"), room_label.clean_address(one("endereco"))
    if dimension not in room_label.SIZES:
        raise settings.ApiError(400, "Escolha o tamanho da etiqueta.")
    if not base or not notify.ingress_path():
        raise settings.ApiError(400, "Falta o endereço do Home Assistant para o QR Code. Abra a janela da etiqueta de novo.")
    requested = query.get("zona") or []
    with store.STORE.lock:
        room = store.STORE.room(one("comodo"))
        if not room or room.get("kind"):
            raise settings.ApiError(404, "Este cômodo não existe mais.")
        name, code, rid = str(room["name"]), str(room.get("code") or ""), str(room["id"])
        zone_list = {str(i["zone"]) for i in store.STORE.data["items"] if i.get("room") == rid and i.get("zone")}
    found = [z if z in zone_list else next((n for n in sorted(zone_list) if text.fold(n) == text.fold(z)), None) for z in requested]
    if None in found:
        raise settings.ApiError(404, "Esta zona não existe mais neste cômodo.")
    every_one = ([{"nome": name, "codigo": code, "url": room_label.link(base, notify.ingress_path(), rid)}] if not requested or one("inteiro") == "1" else [])
    for z in dict.fromkeys(found):
        every_one.append({"nome": z, "comodo": name, "codigo": code, "url": room_label.link(base, notify.ingress_path(), rid, z)})
    how_many_of = one("quantas", "1")
    if not re.fullmatch(r"[0-9]{1,3}", how_many_of) or not 1 <= int(how_many_of) * len(every_one) <= room_label.MAX:
        raise settings.ApiError(400, f"Escolha de 1 a {room_label.MAX} etiquetas por vez.")
    body = room_label.generate_pdf(every_one, dimension, int(how_many_of))
    file = re.sub(r"[^a-z0-9]+", "-", text.fold(name if len(every_one) > 1 else every_one[0]["nome"])).strip("-") or "comodo"
    return h.send_bytes(200, body, "application/pdf", {"Content-Disposition": f'attachment; filename="etiqueta-{file}.pdf"', "Cache-Control": "no-store"})
