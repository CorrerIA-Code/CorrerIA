"""A nota fiscal lida: guardar, juntar, dispensar e lançar o gasto."""
import contextlib
import json
import os
import re
import secrets
import threading
import time

from services import split_receipt
from data import clean, store
from helpers import text_inventaria as text
from integrations import correria_browser, economia, gerencia
from services import enabled, news
import settings
from integrations import barcodes
from shared import nfce


def _nfce_cache_read(key):
    ch = nfce.access_key(key)
    if not ch:
        return None
    with settings.NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        reg = data.get(ch)
        note = reg.get("nota") if isinstance(reg, dict) else None
        if not isinstance(note, dict) or not isinstance(note.get("itens"), list) or not note["itens"]:
            return None
        out = json.loads(json.dumps(note, ensure_ascii=False))
        for it in out["itens"]:  # Uma nota lida antes desta versão pode ter o IMEI no nome
            if isinstance(it, dict):
                it.update({k: text.without_ids(it[k]) or "Item da nota" for k in ("nome", "nome_original") if it.get(k)})
        barcodes.apply_ean_cache(out.get("itens") or [], settings.EAN_CACHE_FILE)
        return {**out, **_nfce_brands(reg)}


def _nfce_brands(reg) -> dict:
    """O que a tela precisa saber de uma nota guardada: já lançada no GerencIA (quando e quanto); Os itens já entraram aqui, mas o gasto não entrou
    lá (falta_gasto; Gasto_duvida, quando ele pode ter entrado); Quando os itens entraram e quais (lancado_inventario)."""
    return {**({"lancado_gerencia": dict(reg["lancado_gerencia"])} if isinstance(reg.get("lancado_gerencia"), dict) else {}),
            **({"lancado_inventario": dict(reg["lancado_inventario"])} if isinstance(reg.get("lancado_inventario"), dict) else {}),
            **({"compra": reg["compra"]} if reg.get("compra") else {}), **_nfce_missing(reg)}


def _nfce_missing(reg) -> dict:
    """Com o número da compra (compra: foi e ficou sem resposta), lançar de novo não repete: não há o que conferir lá."""
    return {k: True for k in ("falta_gasto", "gasto_duvida") if reg.get(k) and not (k == "gasto_duvida" and reg.get("compra"))}


def _nfce_cache_write(note) -> dict:
    """Guarda a nota lida e devolve as marcas de quando ela já tinha passado por aqui."""
    if not isinstance(note, dict):
        return {}
    ch = nfce.access_key(note.get("chave"))
    if not ch or not note.get("itens"):
        return {}
    backup = json.loads(json.dumps({**note, "ean_achados": 0}, ensure_ascii=False))
    backup.pop("lancado_gerencia", None), backup.pop("lancado_inventario", None)
    new_eans = sum(1 for i in backup.get("itens") or [] if isinstance(i, dict) and i.get("ean"))
    with settings.NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        prev_reg = data.get(ch) if isinstance(data.get(ch), dict) else {}
        ant = prev_reg.get("nota") if isinstance(prev_reg.get("nota"), dict) else None
        prev_entry = prev_reg.get("lancado_gerencia") if isinstance(prev_reg.get("lancado_gerencia"), dict) else None
        prev_inv = prev_reg.get("lancado_inventario") if isinstance(prev_reg.get("lancado_inventario"), dict) else None
        prev_eans = sum(1 for i in (ant.get("itens") or []) if isinstance(i, dict) and i.get("ean")) if isinstance(ant, dict) else -1
        if prev_eans <= new_eans:
            new_record = {"em": int(time.time()), "nota": backup}
            if prev_entry:
                new_record["lancado_gerencia"] = prev_entry
            if prev_inv:
                new_record["lancado_inventario"] = prev_inv
            new_record.update({k: prev_reg[k] for k in ("falta_gasto", "gasto_duvida", "compra") if prev_reg.get(k)})
            data[ch] = new_record
            if len(data) > 100:
                ord_k = sorted(data.items(), key=lambda kv: int((kv[1] or {}).get("em") or 0), reverse=True)
                data = dict(ord_k[:100])
            with contextlib.suppress(OSError):
                os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
                tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False)
                os.replace(tmp, settings.NFCE_CACHE_FILE)
        return _nfce_brands(prev_reg)


def _nfce_cache_refresh(key, fields):
    ch = nfce.access_key(key)
    if not ch:
        return
    with settings.NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except (OSError, ValueError):
            data = {}
        reg = data.get(ch) if isinstance(data.get(ch), dict) else {"em": int(time.time()), "nota": {}}
        reg.update(fields)
        data[ch] = reg
        with contextlib.suppress(OSError):
            os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
            tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, settings.NFCE_CACHE_FILE)


def _nfce_cache_blend_items(key, indices, new_items):
    """Persiste no backup da nota os nomes, destinos, categorias e flags EAN/IA já identificados."""
    ch = nfce.access_key(key)
    if not ch or not isinstance(new_items, list) or not new_items:
        return
    with settings.NFCE_CACHE_LOCK:
        try:
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict) or not isinstance(data.get(ch), dict):
            return
        note = data[ch].get("nota")
        item_list = note.get("itens") if isinstance(note, dict) and isinstance(note.get("itens"), list) else None
        if not item_list:
            return
        changed = False
        for pos, it in enumerate(new_items):
            if not isinstance(it, dict):
                continue
            orig_idx = indices[pos] if isinstance(indices, list) and pos < len(indices) and isinstance(indices[pos], int) else pos
            if not (0 <= orig_idx < len(item_list)) or not isinstance(item_list[orig_idx], dict):
                continue
            target = item_list[orig_idx]
            for k in ("nome", "ean", "ean_achado", "ean_fonte", "ia_achado", "cat", "destino", "marca"):
                if k in it and it[k] not in (None, ""):
                    target[k] = it[k]
                    changed = True
        if not changed:
            return
        with contextlib.suppress(OSError):
            os.makedirs(os.path.dirname(settings.NFCE_CACHE_FILE), exist_ok=True)
            tmp = f"{settings.NFCE_CACHE_FILE}.{os.getpid()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            os.replace(tmp, settings.NFCE_CACHE_FILE)


def _nfce_cache_mark_gerencia(key, summary, purchase=""):
    _nfce_cache_refresh(key, {"lancado_gerencia": {"em": int(time.time()), "resumo": str(summary or "")[:160], **({"compra": purchase} if purchase else {})},
                                  "falta_gasto": False, "gasto_duvida": False, "compra": ""})


def _nfce_cache_marcar_inventaria(key, n_cons, n_items, rows=(), expense=False):
    """Linhas, os nomes que entraram, como estão na nota: lida de novo, ela diz quando entrou e quais. Somam com os
    da vez de antes (a pessoa volta só para o que faltou). Gasto, quando ele vai ao GerencIA em seguida: se o app parar no
    meio, a nota continua nas Pendentes, para conferir lá."""
    before = ((_nfce_cache_read(key) or {}).get("lancado_inventario") or {}).get("linhas") or []
    _nfce_cache_refresh(key, {"lancado_inventario": {
        "em": int(time.time()), "consumiveis": int(n_cons), "itens": int(n_items),
        "linhas": list(dict.fromkeys([*before, *(str(x)[:160] for x in rows if x)]))[:240]}, "dispensada": False,
        **({"falta_gasto": True, "gasto_duvida": True} if expense else {})})


_NFCE_PEND = [None, []]  # o arquivo lido por último e as pendentes dele: o /api/rev pergunta a cada 30 s


def _nfce_pending():
    """As notas guardadas que ainda não foram lançadas no InventarIA nem dispensadas, da lida por último à mais antiga. Também a que já entrou aqui,
    mas cujo gasto não entrou no GerencIA (falta_gasto)."""
    with settings.NFCE_CACHE_LOCK:
        try:
            s = os.stat(settings.NFCE_CACHE_FILE)
            file = (settings.NFCE_CACHE_FILE, s.st_ino, s.st_mtime_ns, s.st_size)
            if _NFCE_PEND[0] == file:
                return [dict(x) for x in _NFCE_PEND[1]]
            with open(settings.NFCE_CACHE_FILE, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return []
        if not isinstance(data, dict):
            return []
        out = []
        for ch, reg in data.items():
            if not isinstance(reg, dict) or reg.get("dispensada") or (reg.get("lancado_inventario") and not reg.get("falta_gasto")):
                continue
            note = reg.get("nota")
            if not isinstance(note, dict) or not isinstance(note.get("itens"), list) or not note["itens"]:
                continue
            out.append({
                "chave": str(ch),
                "emitente": str(note.get("emitente") or "Estabelecimento"),
                "data": str(note.get("data") or ""),
                "total": round(float(note.get("total") or 0), 2),
                "qtd_itens": len(note["itens"]),
                "modelo": str(note.get("modelo") or ""),
                "em": int(reg.get("em") or 0),
                "lancado_gerencia": bool(reg.get("lancado_gerencia")),
                **_nfce_missing(reg),
            })
        out.sort(key=lambda x: x["em"], reverse=True)
        _NFCE_PEND[:] = [file, out[:30]]
        return [dict(x) for x in out[:30]]


def invoices_to_post() -> list:
    """As da
    janela da Nota fiscal, para o cartão e o número do Agora e a ferramenta agora. Com os itens da casa e os consumíveis
    desligados não há Nota fiscal: nenhuma."""
    return _nfce_pending() if enabled.items_enabled() or enabled.consumables_enabled() else []


def _nfce_item_photo(raw) -> dict:
    """A foto do produto que a tela já guardou (api/photos), se ela existe aqui."""
    f = raw.get("foto")
    return {"photos": [f]} if isinstance(f, str) and clean.photo_exists(f) else {}


def invoice_categories() -> dict:
    """A categoria do GerencIA que a pessoa escolheu para cada produto (o separada.chaves)."""
    v = store.STORE.settings.get("nota_categorias")
    return v if isinstance(v, dict) else {}


def _nfce_separate_expense(ger, payload, total, installments, before, key_n) -> dict:
    """o gasto direto no GerencIA, um lançamento para cada categoria, todos da mesma compra. O número da compra fica
     na nota antes de ir: sem a resposta, o de antes sai (se entrou) e vai de novo, sem repetir. Guarda o que a pessoa escolheu."""
    info = gerencia.gerencia_receives()
    if not info:
        raise settings.ApiError(409, settings.GERENCIA_NOT_SHARED)
    rows = [p for p in (ger.get("partes") if isinstance(ger.get("partes"), list) else [])[:500] if isinstance(p, dict)]
    parts = split_receipt.sum_([(str(p.get("categoria") or "")[:80], p.get("valor")) for p in rows], total) or [{"categoria": payload.get("categoria", ""), "valor": total}]
    purchase, did_remove = before or "nf-" + secrets.token_hex(8), not before
    is_muted = correria_browser.EXPENSE_AGAIN if _nfce_cache_read(key_n) else correria_browser.DOUBT_EXPENSE
    _nfce_cache_refresh(key_n, {"compra": purchase})
    try:
        if before:
            gerencia.gerencia_send(info, economia.GERENCIA_UNDO, {"id": "compra:" + purchase}, is_muted)
            did_remove = True
        gerencia.gerencia_send(info, info["recebimentos"], {
            "compra": purchase, "descricao": payload["descricao"], "data": payload.get("data") or news.news_today().isoformat(), "valor": total, "conta": payload.get("conta", ""),
            "cartao": payload["cartao"], "parcelas": installments, "obs": payload["obs"], "partes": parts}, is_muted)
    except settings.ApiError as e:
        if did_remove and not e.took_long:  # ele respondeu que não, ou o pedido nem saiu: não há nada desta compra no GerencIA
            _nfce_cache_refresh(key_n, {"compra": ""})
        raise
    choices = [({"nome_original": text.without_ids(str(p.get("nome_original") or p.get("nome") or "")[:200]), "ean": p.get("ean")}, str(p.get("categoria") or "")[:80])
                for p in rows if p.get("escolha") is True]
    if choices:
        with store.STORE.lock:
            store.STORE.settings["nota_categorias"] = split_receipt.remember(invoice_categories(), choices)
            store.STORE.save_settings()
    return {"gerencia_compra": purchase, "gerencia_partes": parts}


def _nfce_post_expense(ger, emitter, data_n, model, key_n, doubt=False) -> dict:
    """Lança no GerencIA, pelo CorrerIA, o gasto que a pessoa conferiu (ger). Devolve gerencia_ok com o resumo, ou gerencia_erro com o
    motivo. O que não entrou fica marcado na nota (falta_gasto): ela continua nas Pendentes de lançamento até o gasto entrar ou a pessoa
    dispensar. gasto_duvida: ele pode ter entrado (agora ou, com duvida, na tentativa anterior)."""
    try:
        desc_g = " ".join(str(ger.get("descricao") or emitter or "Compra").split())[:120]
        val_tot = round(float(ger.get("valor") or 0), 2)
        if val_tot <= 0:
            raise ValueError("Informe um valor maior que zero para lançar no GerencIA.")
        card_g = bool(ger.get("cartao"))
        parc_g = max(1, min(120, int(ger.get("parcelas") or 1))) if card_g else 1
        val_env = round(val_tot / parc_g, 2) if parc_g >= 2 else val_tot
        iso_date = ""
        m_dt = re.match(r"^(\d{2})/(\d{2})/(\d{4})", data_n)
        if m_dt:
            iso_date = f"{m_dt.group(3)}-{m_dt.group(2)}-{m_dt.group(1)}"
        elif re.match(r"^\d{4}-\d{2}-\d{2}", data_n):
            iso_date = data_n[:10]
        parts_obs = ["NF-e" if model == "55" else "NFC-e"]
        if len(key_n) == 44:
            parts_obs.append(f"Chave {key_n}")
        payload_g = {"descricao": desc_g, "valor": val_env, "cartao": card_g, "obs": " · ".join(parts_obs)}
        if iso_date:
            payload_g["data"] = iso_date
        if str(ger.get("conta") or "").strip():
            payload_g["conta"] = str(ger.get("conta")).strip()[:80]
        if str(ger.get("categoria") or "").strip():
            payload_g["categoria"] = str(ger.get("categoria")).strip()[:80]
        if parc_g >= 2:
            # O total vai junto, para o GerencIA dividir com a sobra na última parcela (R$ 100,00 em 3 vezes), quando o CorrerIA e ele souberem ler;
            # até lá, vale o valor de cada uma
            payload_g["parcelas"], payload_g["valor_total"] = parc_g, val_tot
        purchase = (_nfce_cache_read(key_n) or {}).get("compra") or ""
        if (gerencia.split_on() or purchase) and gerencia.gerencia_splits():
            done = _nfce_separate_expense(ger, payload_g, val_tot, parc_g, purchase, key_n)
        else:
            # o CorrerIA espera o GerencIA por 15 s: um pouco mais aqui, para ouvir dele o que aconteceu
            r_g = correria_browser.correria_chrome_call("POST", "/api/central/gerencia/lancar", payload_g, timeout=20)
            done = {"gerencia_texto": str((r_g or {}).get("texto") or "")}
        val_fmt = "R$ " + f"{val_tot:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        shape_txt = (f"Cartão de crédito ({parc_g}x)" if parc_g >= 2 else "Cartão de crédito") if card_g else "À vista"
        summary_g = f"{val_fmt} · {shape_txt}"
        _nfce_cache_mark_gerencia(key_n, summary_g, done.get("gerencia_compra"))
        return {"gerencia_ok": True, "gerencia_resumo": summary_g, **done}
    except (settings.ApiError, ValueError, TypeError) as e:
        msg = str(getattr(e, "msg", None) or e)
        took_long = getattr(e, "took_long", False) or "não respondeu a tempo" in msg
        _nfce_cache_refresh(key_n, {"falta_gasto": True, "gasto_duvida": took_long or doubt})
        if took_long:  # pode ter entrado lá: a tela não diz que não
            return {"gerencia_ok": False, "gerencia_duvida": True, "gerencia_erro": msg if msg == correria_browser.EXPENSE_AGAIN else correria_browser.DOUBT_EXPENSE}
        if getattr(e, "status", 0) == 503:
            msg = correria_browser.EXPENSE_WITHOUT_CORRERIA
        elif getattr(e, "status", 0) == 409 and not correria_browser.correria_chrome_info():
            msg = "Ligue o CorrerIA em Configurações › Integrações e lance de novo."
        return {"gerencia_ok": False, "gerencia_erro": msg}


EXPENSE_LOCK = threading.Lock()
