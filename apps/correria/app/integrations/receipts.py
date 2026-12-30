"""O cupom fiscal pelo Chrome virtual."""

from integrations import chrome
from ai import ai_correria as ia
from shared import nfce
from services import rounds
from ai import answer
import context

# O cupom fiscal (NFC-e / NF-e) pelo Chrome virtual ou por XML/HTML
def nfce_destinations(person=None):
    """Estado do Chrome virtual e destinos disponíveis no InventarIA (Consumíveis e cômodos)."""
    inv_f = context.TOOL_DEF.find("inventario_cadastrar_itens")
    rooms, cons_on = [], False
    if inv_f:
        try:
            inv = rounds._resumo_inventaria(context.TOOL_DEF, context.TOOL_DEF.every_one(), person) or {}
            rooms = [str(c.get("nome")) for c in inv.get("comodos") or [] if isinstance(c, dict) and c.get("nome")][:60]
            cons_on = bool((inv.get("opcoes") or {}).get("consumiveis", True))
        except Exception:  # noqa: BLE001
            cons_on = True
    return {
        "chrome": context.CHROME.state(),
        "inventario": {"ligado": bool(inv_f), "comodos": rooms, "consumiveis": cons_on},
    }


def nfce_open(body, full_screen=False):
    """Normaliza o link do QR Code (ou chave de 44 dígitos), liga o Chrome virtual e abre a página na aba."""
    target = nfce.normalize_destination((body or {}).get("url") or (body or {}).get("chave"))
    st = context.CHROME.state()
    if not st["disponivel"]:
        raise ValueError(chrome.AMD64_ONLY + " Você ainda pode importar o XML ou HTML da nota aqui.")
    if not st["ligado"]:
        raise ValueError("Ligue o Chrome virtual em Configurações › Opções › Tela cheia, ou importe o XML/HTML da nota.")
    if not st["pronto"]:
        st = context.CHROME.enable()
        return {"aguardando": True, "url": target["url"], "chave": target["chave"], "chrome": st}
    ab = context.CHROME.open_url(target["url"], full_screen=full_screen)
    return {"aguardando": False, "url": target["url"], "chave": target["chave"], "aba": ab.get("aba") or "", "chrome": context.CHROME.state()}


def nfce_read(body):
    """Lê a nota do conteúdo enviado (XML/HTML) ou da aba aberta no Chrome virtual (depois que o usuário resolveu o CAPTCHA)."""
    c = body or {}
    content = c.get("conteudo")
    url_pref = str(c.get("url") or "").strip()
    if isinstance(content, str) and content.strip():
        note = nfce.parse_content(content, url=url_pref)
        return {"nota": note, "url": url_pref, "titulo": note.get("emitente") or ""}
    read_data = context.CHROME.read_html(preferred_url=url_pref, choose=nfce.is_invoice_url)
    note = nfce.parse_content(read_data.get("html") or "", url=read_data.get("url") or url_pref)
    return {"nota": note, "url": read_data.get("url") or url_pref, "titulo": read_data.get("titulo") or ""}


def nfce_send(body, person=None):
    """Envia os itens conferidos do cupom fiscal para o InventarIA (Consumíveis e/ou Itens da casa)."""
    c = body or {}
    f = context.TOOL_DEF.find("inventario_cadastrar_itens")
    if not f:
        raise ValueError(ia.what_to_do(context.TOOL_DEF.is_muted("inventario_cadastrar_itens") or "") or "Ligue o InventarIA nas integrações para enviar os itens do cupom.")
    items_in = c.get("itens")
    if not isinstance(items_in, list) or not items_in:
        raise ValueError("Escolha pelo menos um item para adicionar.")
    room = " ".join(str(c.get("comodo") or "").split())[:80]
    emitter = " ".join(str(c.get("emitente") or "").split())[:80]
    data_n = " ".join(str(c.get("data") or "").split())[:20]
    origin = " · ".join(x for x in (emitter, data_n) if x)

    cons_batch, batch_items = [], []
    for raw in items_in:
        if not isinstance(raw, dict):
            continue
        name = " ".join(str(raw.get("nome") or "").split())[:140]
        if not name:
            continue
        dest = "item" if raw.get("destino") == "item" else "consumivel"
        unit = " ".join(str(raw.get("un") or "UN").split()).upper()[:10] or "UN"
        try:
            qty_count = float(raw.get("qtd") or 1)
        except (TypeError, ValueError):
            qty_count = 1.0
        if qty_count <= 0:
            qty_count = 1.0
        try:
            val = round(float(raw.get("valor") or 0), 2)
        except (TypeError, ValueError):
            val = 0.0
        q_txt = str(int(qty_count)) if qty_count == int(qty_count) else f"{qty_count:.3f}".rstrip("0").rstrip(".").replace(".", ",")
        if dest == "consumivel":
            det_parts = [f"{q_txt} {unit}" if (q_txt != "1" or unit != "UN") else ""]
            if val > 0:
                det_parts.append("R$ " + f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            if origin:
                det_parts.append(origin)
            entry = {"nome": name}
            det = " · ".join(x for x in det_parts if x)
            if det:
                entry["detalhes"] = det[:300]
            cons_batch.append(entry)
        else:
            entry = {"nome": name, "quantidade": f"{q_txt} {unit}" if unit != "UN" else q_txt}
            if val > 0:
                entry["valor"] = val
            if origin:
                entry["detalhes"] = f"Cupom fiscal · {origin}"[:300]
            batch_items.append(entry)

    if not cons_batch and not batch_items:
        raise ValueError("Nenhum item válido para adicionar.")
    if batch_items and not room:
        raise ValueError("Escolha o cômodo para adicionar os itens da casa.")

    messages, sent, total = [], 0, len(cons_batch) + len(batch_items)
    # em partes de 25: o InventarIA recebe até 30 de cada vez (o MAX_BATCH dele)
    for destination_room, batch in (("Consumíveis", cons_batch), (room, batch_items)):
        for i in range(0, len(batch), 25):
            chunk = batch[i:i + 25]
            txt, error = context.TOOL_DEF.use(f, {"comodo": destination_room, "itens": chunk}, person or {}, "tela")
            if error:
                why = answer.error_for_humans(txt) or "O InventarIA não aceitou os itens."
                raise ValueError(f"Entraram {sent} de {total}; os outros, não. {why}" if sent else why)
            sent += len(chunk)
            if txt:
                messages.append(txt)
    return {"ok": True, "consumiveis": len(cons_batch), "itens": len(batch_items), "mensagens": messages}
