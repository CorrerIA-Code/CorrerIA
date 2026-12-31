"""As opções do app e o backup."""

import json
import re
from ai import requests_inventaria as requests
from data import backup
from data import store
from helpers import text_inventaria as text
from integrations import notify
from routes import options
from services import enabled
from services import news_settings
from services.number_options import NUMBERS, all_numbers
from shared import house_numbers
from services import repair_or_replace
from services import warranty
from assistant import values_inventaria as values


OPTIONS = (("itens_da_casa", "itens"), ("bens", "bens"), ("consumiveis", "consumiveis"), ("zonas", "zones"),
          ("consumiveis_por_comodo", "cons_comodo"), ("novidades", "news"), ("apps_do_celular", "news_apps"), ("apps_do_computador", "news_pc"),
          ("valor_de_hoje", "deprec"), ("sensores", "ha_sensors"), ("avisar_no_celular", "news_aviso"), ("garantia", "garantia"),
          ("avisar_garantia", "garantia_aviso"), ("avisar_devolucao", "devolver_aviso"), ("garantia_do_cartao", "garantia_cartao"), ("vendeu_o_resto_vai_junto", "venda_apps"), ("a_nota_no_email", "nota_email"), ("a_nota_separada_por_categoria", "nota_separada"), ("anexos", "anexos"), ("o_que_ele_usa", "pecas"), ("aparelhos_do_home_assistant", "aparelhos"), ("gasto_de_luz", "luz"),
          ("backup_sozinho", "backup_auto"))


def _options(a) -> str:
    st = store.STORE.settings
    try:
        people_list = notify.news_people()
    except Exception:  # noqa: BLE001  o Home Assistant fora do ar: sem os nomes
        people_list = []
    name = lambda pid: next((p["name"] for p in people_list if p["id"] == pid), pid)  # noqa: E731
    out = {k: st.get(s) is True for k, s in OPTIONS}
    out.update(all_numbers())
    out.update({"itens_da_casa": enabled.items_enabled(), "bens": enabled.assets_enabled(), "consumiveis": enabled.consumables_enabled(), "zonas": enabled.zones_enabled(),
                "garantia": warranty.warranty_enabled(), "novidades": news_settings.news_enabled(), "avisar_no_celular": news_settings.news_notice_text(), "backup_sozinho": backup.backup_auto(),
                "conferir_a_cada": news_settings.news_every(), "horario": news_settings.news_hour(),
                "aviso_para": [name(p) for p in st.get("news_para") or []] or "todas as pessoas",
                "garantia_horario": warranty.warranty_time(), "garantia_para": [name(p) for p in warranty.warranty_for()], "usar_ia": requests.ai_enabled(),
                "quanto_dura_em_anos": {c["name"]: n for c in store.STORE.cats() if (n := repair_or_replace.lasts(c["id"], store.STORE.cats()))}})
    return json.dumps(out, ensure_ascii=False)


def _change_options(a) -> str:
    body, mud = {}, []
    for k, s in OPTIONS:
        if k in a:
            if not isinstance(a[k], bool):
                raise values.ToolError(f"{k}: true ou false.")
            body[s] = a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    if "conferir_a_cada" in a:
        each = text.integer_of(a["conferir_a_cada"], 0, news_settings.EVERY_LIMIT)
        if each is None:
            raise values.ToolError(f"conferir_a_cada: de 1 a {news_settings.EVERY_LIMIT} dias (0: só quando pedir).")
        body["news_every"] = each
        mud.append("conferir as novidades " + ("só quando pedir" if not each else "todo dia" if each == 1 else f"a cada {each} dias"))
    for k, spec in NUMBERS.items():
        if k in a:
            body[k] = house_numbers.valid(spec, a[k])
            if body[k] is None:
                raise values.ToolError(f"{k}: {house_numbers.range_text(spec)}")
            mud.append(f"{spec.label[0].lower()}{spec.label[1:]}: {house_numbers.text(spec, body[k])}")
    for k, s, sentence in (("horario", "news_hora", "às {}"), ("garantia_horario", "garantia_hora", "o aviso da garantia às {}")):
        if k in a:
            h = str(a[k] or "").strip()
            if not re.fullmatch(r"([01]\d|2[0-3]):(00|30)", h):
                raise values.ToolError(f"{k}: HH:MM, de meia em meia hora (como 09:30).")
            body[s] = h
            mud.append(sentence.format(h))
    for k, s, sentence in (("aviso_para", "news_para", "o aviso vai para "), ("garantia_para", "garantia_para", "o aviso da garantia vai para ")):
        if k in a:
            if not isinstance(a[k], list):
                raise values.ToolError(f"{k}: a lista das pessoas.")
            people_list = notify.news_people()
            ids = []
            for v in a[k]:
                n = text.fold(str(v or ""))
                p = next((p for p in people_list if text.fold(p["name"]) == n), None)
                first = [p for p in people_list if n and text.fold(p["name"]).split(" ")[0] == n]
                p = p or (first[0] if len(first) == 1 else None)  # com duas Marias, «Maria» não diz qual
                if not p:
                    raise values.ToolError(f"{k}: {v} não é uma pessoa da casa. As pessoas: {', '.join(p['name'] for p in people_list) or 'nenhuma'}.")
                if p["id"] not in ids:
                    ids.append(p["id"])
            body[s] = ids
            mud.append(sentence + (", ".join(next(p["name"] for p in people_list if p["id"] == i) for i in ids) or "ninguém"))
    if (body.get("garantia_aviso") or body.get("devolver_aviso")) and not body.get("garantia_para", warranty.warranty_for()):
        mud.append("falta dizer quem recebe o aviso da garantia (garantia_para)")
    if not mud:
        raise values.ToolError("Nada a mudar: mande ao menos uma opção. As de agora estão em inventario_opcoes.")
    options.apply_settings(body)
    return "Opções mudadas: " + "; ".join(mud) + "."


def _make_backup(a) -> str:
    b = backup.create_backup()
    return f"Backup salvo em share/inventario/{b.get('name') if isinstance(b, dict) else b}."
