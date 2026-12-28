"""O cupom fiscal pelo Chrome virtual."""

from integrations import chrome
from ai import ia
from shared import nfce
from services import rondas
from ai import answer
import context

# ---------- Cupom fiscal (NFC-e / NF-e) pelo Chrome virtual ou XML/HTML ----------
def nfce_destinos(pessoa=None):
    """Estado do Chrome virtual e destinos disponíveis no InventarIA (Consumíveis e cômodos)."""
    inv_f = context.FERR.achar("inventario_cadastrar_itens")
    comodos, cons_on = [], False
    if inv_f:
        try:
            inv = rondas._resumo_inventario(context.FERR, context.FERR.todas(), pessoa) or {}
            comodos = [str(c.get("nome")) for c in inv.get("comodos") or [] if isinstance(c, dict) and c.get("nome")][:60]
            cons_on = bool((inv.get("opcoes") or {}).get("consumiveis", True))
        except Exception:  # noqa: BLE001
            cons_on = True
    return {
        "chrome": context.CHROME.estado(),
        "inventario": {"ligado": bool(inv_f), "comodos": comodos, "consumiveis": cons_on},
    }


def nfce_abrir(corpo, tela_cheia=False):
    """Normaliza o link do QR Code (ou chave de 44 dígitos), liga o Chrome virtual e abre a página na aba."""
    alvo = nfce.normalizar_destino((corpo or {}).get("url") or (corpo or {}).get("chave"))
    st = context.CHROME.estado()
    if not st["disponivel"]:
        raise ValueError(chrome.SO_AMD64 + " Você ainda pode importar o XML ou HTML da nota aqui.")
    if not st["ligado"]:
        raise ValueError("Ligue o Chrome virtual em Configurações › Opções › Tela cheia, ou importe o XML/HTML da nota.")
    if not st["pronto"]:
        st = context.CHROME.ligar()
        return {"aguardando": True, "url": alvo["url"], "chave": alvo["chave"], "chrome": st}
    ab = context.CHROME.abrir_url(alvo["url"], tela_cheia=tela_cheia)
    return {"aguardando": False, "url": alvo["url"], "chave": alvo["chave"], "aba": ab.get("aba") or "", "chrome": context.CHROME.estado()}


def nfce_ler(corpo):
    """Lê a nota do conteúdo enviado (XML/HTML) ou da aba aberta no Chrome virtual (depois que o usuário resolveu o CAPTCHA)."""
    c = corpo or {}
    conteudo = c.get("conteudo")
    url_pref = str(c.get("url") or "").strip()
    if isinstance(conteudo, str) and conteudo.strip():
        nota = nfce.parse_conteudo(conteudo, url=url_pref)
        return {"nota": nota, "url": url_pref, "titulo": nota.get("emitente") or ""}
    lido = context.CHROME.ler_html(url_preferida=url_pref, escolher=nfce.eh_url_nota)
    nota = nfce.parse_conteudo(lido.get("html") or "", url=lido.get("url") or url_pref)
    return {"nota": nota, "url": lido.get("url") or url_pref, "titulo": lido.get("titulo") or ""}


def nfce_enviar(corpo, pessoa=None):
    """Envia os itens conferidos do cupom fiscal para o InventarIA (Consumíveis e/ou Itens da casa)."""
    c = corpo or {}
    f = context.FERR.achar("inventario_cadastrar_itens")
    if not f:
        raise ValueError(ia.o_que_fazer(context.FERR.mudo("inventario_cadastrar_itens") or "") or "Ligue o InventarIA nas integrações para enviar os itens do cupom.")
    itens_in = c.get("itens")
    if not isinstance(itens_in, list) or not itens_in:
        raise ValueError("Escolha pelo menos um item para adicionar.")
    comodo = " ".join(str(c.get("comodo") or "").split())[:80]
    emitente = " ".join(str(c.get("emitente") or "").split())[:80]
    data_n = " ".join(str(c.get("data") or "").split())[:20]
    origem = " · ".join(x for x in (emitente, data_n) if x)

    cons_lote, itens_lote = [], []
    for raw in itens_in[:120]:
        if not isinstance(raw, dict):
            continue
        nome = " ".join(str(raw.get("nome") or "").split())[:140]
        if not nome:
            continue
        dest = "item" if raw.get("destino") == "item" else "consumivel"
        un = " ".join(str(raw.get("un") or "UN").split()).upper()[:10] or "UN"
        try:
            qtd = float(raw.get("qtd") or 1)
        except (TypeError, ValueError):
            qtd = 1.0
        if qtd <= 0:
            qtd = 1.0
        try:
            val = round(float(raw.get("valor") or 0), 2)
        except (TypeError, ValueError):
            val = 0.0
        q_txt = str(int(qtd)) if qtd == int(qtd) else f"{qtd:.3f}".rstrip("0").rstrip(".").replace(".", ",")
        if dest == "consumivel":
            det_parts = [f"{q_txt} {un}" if (q_txt != "1" or un != "UN") else ""]
            if val > 0:
                det_parts.append("R$ " + f"{val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
            if origem:
                det_parts.append(origem)
            entry = {"nome": nome}
            det = " · ".join(x for x in det_parts if x)
            if det:
                entry["detalhes"] = det[:300]
            cons_lote.append(entry)
        else:
            entry = {"nome": nome, "quantidade": f"{q_txt} {un}" if un != "UN" else q_txt}
            if val > 0:
                entry["valor"] = val
            if origem:
                entry["detalhes"] = f"Cupom fiscal · {origem}"[:300]
            itens_lote.append(entry)

    if not cons_lote and not itens_lote:
        raise ValueError("Nenhum item válido para adicionar.")
    if itens_lote and not comodo:
        raise ValueError("Escolha o cômodo para adicionar os itens da casa.")

    mensagens = []
    # envia em lotes de 25 (dentro do MAX_LOTE do InventarIA)
    for destino_comodo, lote in (("Consumíveis", cons_lote), (comodo, itens_lote)):
        for i in range(0, len(lote), 25):
            pedaco = lote[i:i + 25]
            txt, erro = context.FERR.usar(f, {"comodo": destino_comodo, "itens": pedaco}, pessoa or {}, "tela")
            if erro:
                raise ValueError(answer.erro_para_gente(txt) or "O InventarIA não aceitou os itens.")
            if txt:
                mensagens.append(txt)
    return {"ok": True, "consumiveis": len(cons_lote), "itens": len(itens_lote), "mensagens": mensagens}
