"""Ferramentas: a nota e os arquivos que o CorrerIA manda."""
import base64
import os
from datetime import datetime

from ai import reading, requests_economia as requests, usage
from data import config
from helpers import dates, money, text_economia as text
from integrations import purchases
from services import at_home, spending
import settings
import state
from assistant import schema
from shared.text_sizes import NAME


def read_correria_invoice(photos, hint=""):
    """A nota de compra pelas fotos [(bruto, mime)] (todas as da mensagem, que podem ser partes da mesma nota)."""
    try:
        r = requests.call_ai_task(usage.task_ai("nota"), reading.invoice_instructions(hint, len(photos)), usage_info="fotos", files=photos, prefix="nota")
    except settings.MediaError as e:
        raise schema.ToolError(settings.MEDIA_EXCLUDED + " Diga isso à pessoa.") from e
    except settings.SearchError as e:
        raise schema.ToolError(f"O EconomIA não conseguiu ler a foto: {e} Diga isso à pessoa, sem inventar o que há nela.") from None
    r = r if isinstance(r, dict) else {}
    items = []
    for it in r.get("itens") if isinstance(r.get("itens"), list) else []:
        prod = text.clipped_text(it.get("produto"), NAME) if isinstance(it, dict) else ""
        if prod and spending._paid_amount(it.get("preco")):  # o número pode vir como texto («43,00»)
            items.append((prod, spending._paid_amount(it["preco"]), spending._paid_quantity(it.get("quantidade"))))
    if not items:
        return "A IA do EconomIA leu a foto e não achou uma nota de compra com itens e preços. Diga isso à pessoa e pergunte o que ela quer fazer."
    store, data = text.clipped_text(r.get("loja"), NAME), str(r.get("data") or "")
    data = data if dates.data_ok(data) and data <= dates.today_br() else ""
    total = money.number(r.get("total"))
    total = total if total and total < 10000000 else round(sum(p for _, p, _ in items), 2)
    spending.expense_record(data or dates.today_br(), store, total, "nota")  # O Gasto por mês e por loja dos Gráficos
    names = [config.name_of_item(i) for i in (config.load_config().get("lista") or []) if config.name_of_item(i)]
    rows = []
    for prod, price, qty_count in items:
        na = purchases.similar_name(prod, names)
        rows.append(f"- {prod}" + (f" ({spending._qty_txt(qty_count)})" if qty_count and qty_count != 1 else "") + f": {money.br_price(price)}" + (f" [na lista: «{na}»]" if na else ""))
    hdr = "; ".join(x for x in (f"loja: {store}" if store else "", f"data: {data}" if data else "", f"total: {money.br_price(total)}") if x)
    return (f"Nota de compra (lida pela IA do EconomIA; {hdr}), {'1 item' if len(items) == 1 else f'{len(items)} itens'}:\n" + "\n".join(rows)
            + "\nO total entrou no gasto do EconomIA (Mais › Gráficos); os itens, não. Mostre o total à pessoa. Para anotar a compra dos itens "
              "marcados «na lista», use economia_comprei de cada um, "
              "com o nome da lista, preco_pago (o valor da linha), quantidade (o número entre parênteses; sem ele, 1), loja e a data da "
              "nota; os outros não entram. O gasto (o total) vai para o GerencIA, se houver.")


def correria_photos(attachment, attachments=None):
    """As fotos que o CorrerIA mandou (anexos, todas da mensagem; ou só o anexo), [(bruto, mime)]; o PDF fica de fora."""
    item_list = [x for x in (attachments if isinstance(attachments, list) and attachments else [attachment]) if isinstance(x, dict)]
    photos, other_items = [], 0
    for x in item_list:
        b64 = x.get("b64") if isinstance(x.get("b64"), str) else ""
        b64 = b64.split(",", 1)[1] if b64.startswith("data:") and "," in b64 else b64
        if not b64:
            continue
        mime = str(x.get("tipo") or "").lower()
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            other_items += 1
            continue
        try:
            raw = base64.b64decode(b64, validate=False)
        except ValueError:
            raw = b""
        if not 0 < len(raw) <= 6 * 1024 * 1024:
            raise schema.ToolError(("A foto" if len(item_list) == 1 else "Uma das fotos") + " não abriu ou é grande demais (até 6 MB). Peça uma foto menor.")
        photos.append((raw, mime))
    if not photos:
        raise schema.ToolError("O EconomIA lê foto ou imagem (JPG, PNG ou WebP); PDF, não. Diga isso à pessoa." if other_items else
                             "Falta a foto: peça para a pessoa mandar a foto na conversa e tente de novo.")
    return photos


def _new_reading():
    """Uma leitura nova em LEITURAS; ficam as 20 anteriores. Saem as que chegaram primeiro (o dicionário guarda a ordem), não as de id
    menor: o id começa pela hora, e depois da meia-noite sairia a que acabou de começar."""
    job = datetime.now().strftime("%H%M%S") + "-" + os.urandom(3).hex()
    for old in list(state.READINGS)[:-20]:
        state.READINGS.pop(old, None)
    state.READINGS[job] = {"status": "lendo", "itens": [], "erro": None}
    return job


def read_correria_file(a, attachment, attachments=None):
    """Economia_ler_arquivo: a foto da conversa do CorrerIA lida como uma lista de compras, pelo mesmo read_list do
    Ler com IA da página (os mesmos limites: JPG, PNG ou WebP, até 6 MB). Devolve o texto; nada entra na lista. Todas
    as fotos da mensagem, lidas juntas."""
    photos = correria_photos(attachment, attachments)
    if a.get("nota") is True:
        return read_correria_invoice(photos, str(a.get("dica") or "").strip()[:500])
    job = "correria-" + os.urandom(4).hex()
    state.READINGS[job] = {"status": "lendo", "itens": [], "erro": None}
    try:
        reading.read_list(job, photos, str(a.get("dica") or "").strip()[:500])
        r = state.READINGS[job]
    finally:
        state.READINGS.pop(job, None)
    if r.get("status") == "erro":
        raise schema.ToolError(f"O EconomIA não conseguiu ler a foto: {r.get('erro')} Diga isso à pessoa, sem inventar o que há nela.")
    items = r.get("itens") or []
    if not items:
        return "A IA do EconomIA leu a foto e não achou nenhum item de compra nela. Diga isso à pessoa e pergunte o que ela quer fazer."
    rows = []
    for it in items:
        extra = "; ".join(x for x in (it.get("quantidade"), it.get("obs")) if x)
        rows.append(f"- {it['produto']}" + (f" ({extra})" if extra else "") + (" [já está na lista]" if it.get("ja_na_lista") else "")
                      + (f" [{at_home.at_home_txt(it['em_casa'])}]" if it.get("em_casa") else "") + (" [a escola não pode pedir]" if it.get("escola") else "")
                      + (f" [{it['alergia']['txt'].rstrip('.')}]" if it.get("alergia") else ""))
    where = "Na foto (lida" if len(photos) == 1 else f"Nas {len(photos)} fotos (lidas"
    return (f"{where} pela IA do EconomIA) {'há 1 item' if len(items) == 1 else f'há {len(items)} itens'}:\n" + "\n".join(rows)
            + (f"\nA IA parou no meio, e o resto não foi lido: {r['falhou']} Diga isso à pessoa." if r.get("resto") else "")
            + ("\nA escola não pode pedir material de uso coletivo (Lei 12.886/2013)." if any(it.get("escola") for it in items) else "")
            + "\nNada foi posto na lista. Mostre à pessoa e use economia_por_na_lista com os que ela quiser.")
