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
from services import repair_or_replace
from services import warranty
from assistant import values_inventaria as values


OPCOES = (("itens_da_casa", "itens"), ("bens", "bens"), ("consumiveis", "consumiveis"), ("zonas", "zones"),
          ("consumiveis_por_comodo", "cons_comodo"), ("novidades", "news"), ("apps_do_celular", "news_apps"), ("apps_do_computador", "news_pc"),
          ("valor_de_hoje", "deprec"), ("sensores", "ha_sensors"), ("avisar_no_celular", "news_aviso"), ("garantia", "garantia"),
          ("avisar_garantia", "garantia_aviso"), ("avisar_devolucao", "devolver_aviso"), ("garantia_do_cartao", "garantia_cartao"), ("vendeu_o_resto_vai_junto", "venda_apps"), ("a_nota_no_email", "nota_email"), ("a_nota_separada_por_categoria", "nota_separada"), ("anexos", "anexos"), ("o_que_ele_usa", "pecas"), ("aparelhos_do_home_assistant", "aparelhos"), ("gasto_de_luz", "luz"),
          ("backup_sozinho", "backup_auto"))


def _opcoes(a) -> str:
    st = store.STORE.settings
    try:
        pessoas = notify.news_people()
    except Exception:  # noqa: BLE001  o Home Assistant fora do ar: sem os nomes
        pessoas = []
    nome = lambda pid: next((p["name"] for p in pessoas if p["id"] == pid), pid)  # noqa: E731
    out = {k: st.get(s) is True for k, s in OPCOES}
    out.update({"itens_da_casa": enabled.itens_enabled(), "bens": enabled.bens_enabled(), "consumiveis": enabled.consumiveis_enabled(), "zonas": enabled.zones_enabled(),
                "garantia": warranty.garantia_enabled(), "novidades": news_settings.news_enabled(), "avisar_no_celular": news_settings.news_aviso(), "backup_sozinho": backup.backup_auto(),
                "conferir_a_cada": news_settings.news_every(), "horario": news_settings.news_hora(),
                "aviso_para": [nome(p) for p in st.get("news_para") or []] or "todas as pessoas",
                "garantia_horario": warranty.garantia_hora(), "garantia_para": [nome(p) for p in warranty.garantia_para()], "usar_ia": requests.ai_enabled(),
                "quanto_dura_em_anos": {c["name"]: n for c in store.STORE.cats() if (n := repair_or_replace.dura(c["id"], store.STORE.cats()))}})
    return json.dumps(out, ensure_ascii=False)


def _mudar_opcoes(a) -> str:
    corpo, mud = {}, []
    for k, s in OPCOES:
        if k in a:
            if not isinstance(a[k], bool):
                raise values.ErroFerramenta(f"{k}: true ou false.")
            corpo[s] = a[k]
            mud.append(f"{k.replace('_', ' ')} {'ligado' if a[k] else 'desligado'}")
    if "conferir_a_cada" in a:
        cada = text.inteiro_de(a["conferir_a_cada"], 0, news_settings.CADA_MAX)
        if cada is None:
            raise values.ErroFerramenta(f"conferir_a_cada: de 1 a {news_settings.CADA_MAX} dias (0: só quando pedir).")
        corpo["news_every"] = cada
        mud.append("conferir as novidades " + ("só quando pedir" if not cada else "todo dia" if cada == 1 else f"a cada {cada} dias"))
    for k, s, frase in (("horario", "news_hora", "às {}"), ("garantia_horario", "garantia_hora", "o aviso da garantia às {}")):
        if k in a:
            h = str(a[k] or "").strip()
            if not re.fullmatch(r"([01]\d|2[0-3]):(00|30)", h):
                raise values.ErroFerramenta(f"{k}: HH:MM, de meia em meia hora (como 09:30).")
            corpo[s] = h
            mud.append(frase.format(h))
    for k, s, frase in (("aviso_para", "news_para", "o aviso vai para "), ("garantia_para", "garantia_para", "o aviso da garantia vai para ")):
        if k in a:
            if not isinstance(a[k], list):
                raise values.ErroFerramenta(f"{k}: a lista das pessoas.")
            pessoas = notify.news_people()
            ids = []
            for v in a[k]:
                n = text.fold(str(v or ""))
                p = next((p for p in pessoas if text.fold(p["name"]) == n), None) or next((p for p in pessoas if n and text.fold(p["name"]).split(" ")[0] == n), None)
                if not p:
                    raise values.ErroFerramenta(f"{k}: {v} não é uma pessoa da casa. As pessoas: {', '.join(p['name'] for p in pessoas) or 'nenhuma'}.")
                if p["id"] not in ids:
                    ids.append(p["id"])
            corpo[s] = ids
            mud.append(frase + (", ".join(next(p["name"] for p in pessoas if p["id"] == i) for i in ids) or "ninguém"))
    if (corpo.get("garantia_aviso") or corpo.get("devolver_aviso")) and not corpo.get("garantia_para", warranty.garantia_para()):
        mud.append("falta dizer quem recebe o aviso da garantia (garantia_para)")
    if not mud:
        raise values.ErroFerramenta("Nada a mudar: mande ao menos uma opção. As de agora estão em inventario_opcoes.")
    options.aplicar_ajustes(corpo)
    return "Opções mudadas: " + "; ".join(mud) + "."


def _fazer_backup(a) -> str:
    b = backup.create_backup()
    return f"Backup salvo em share/inventario/{b.get('name') if isinstance(b, dict) else b}."
