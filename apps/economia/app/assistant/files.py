"""Ferramentas: a nota e os arquivos que o CorrerIA manda."""
import base64
import os
from datetime import datetime

from ai import reading, requests, usage
from data import config
from helpers import dates, money, text
from integrations import purchases
from services import at_home, spending
import settings
import state
from assistant import schema


def ler_nota_correria(fotos, dica=""):
    """A nota de compra pelas fotos [(bruto, mime)] (todas as da mensagem, que podem ser partes da mesma nota)."""
    try:
        r = requests.chamar_ai_task(usage.tarefa_ia("nota"), reading.instrucoes_nota(dica, len(fotos)), uso="fotos", arquivos=fotos, prefixo="nota")
    except settings.ErroMidia as e:
        raise schema.ErroFerramenta(settings.MIDIA_FORA + " Diga isso à pessoa.") from e
    except settings.ErroBusca as e:
        raise schema.ErroFerramenta(f"O EconomIA não conseguiu ler a foto: {e} Diga isso à pessoa, sem inventar o que há nela.") from None
    r = r if isinstance(r, dict) else {}
    itens = []
    for it in r.get("itens") if isinstance(r.get("itens"), list) else []:
        prod = text.texto(it.get("produto"), 80) if isinstance(it, dict) else ""
        if prod and spending._valor_pago(it.get("preco")):  # O número que veio como texto («43,00») parava a leitura inteira
            itens.append((prod, spending._valor_pago(it["preco"]), spending._quantidade_paga(it.get("quantidade"))))
    if not itens:
        return "A IA do EconomIA leu a foto e não achou uma nota de compra com itens e preços. Diga isso à pessoa e pergunte o que ela quer fazer."
    itens = itens[:60]
    loja, data = text.texto(r.get("loja"), 60), str(r.get("data") or "")
    data = data if dates.data_ok(data) and data <= dates.hoje_br() else ""
    total = money.numero(r.get("total"))
    total = total if total and total < 10000000 else round(sum(p for _, p, _ in itens), 2)
    spending.gasto_registrar(data or dates.hoje_br(), loja, total, "nota")  # O Gasto por mês e por loja dos Gráficos
    nomes = [config.nome_item(i) for i in (config.ler_config().get("lista") or []) if config.nome_item(i)]
    linhas = []
    for prod, preco, qtd in itens:
        na = purchases.nome_parecido(prod, nomes)
        linhas.append(f"- {prod}" + (f" ({spending._qtd_txt(qtd)})" if qtd and qtd != 1 else "") + f": {money.br_preco(preco)}" + (f" [na lista: «{na}»]" if na else ""))
    cab = "; ".join(x for x in (f"loja: {loja}" if loja else "", f"data: {data}" if data else "", f"total: {money.br_preco(total)}") if x)
    return (f"Nota de compra (lida pela IA do EconomIA; {cab}), {'1 item' if len(itens) == 1 else f'{len(itens)} itens'}:\n" + "\n".join(linhas)
            + "\nO total entrou no gasto do EconomIA (Mais › Gráficos); os itens, não. Mostre o total à pessoa. Para anotar a compra dos itens "
              "marcados «na lista», use economia_comprei de cada um, "
              "com o nome da lista, preco_pago (o valor da linha), quantidade (o número entre parênteses; sem ele, 1), loja e a data da "
              "nota; os outros não entram. O gasto (o total) vai para o app de finanças, se houver.")


MAX_FOTOS_CORRERIA = 6


def fotos_correria(anexo, anexos=None):
    """As fotos que o CorrerIA mandou (anexos, todas da mensagem; ou só o anexo), [(bruto, mime)], até 6; o PDF fica de fora."""
    lista = [x for x in (anexos if isinstance(anexos, list) and anexos else [anexo]) if isinstance(x, dict)][:MAX_FOTOS_CORRERIA]
    fotos, outros = [], 0
    for x in lista:
        b64 = x.get("b64") if isinstance(x.get("b64"), str) else ""
        b64 = b64.split(",", 1)[1] if b64.startswith("data:") and "," in b64 else b64
        if not b64:
            continue
        mime = str(x.get("tipo") or "").lower()
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            outros += 1
            continue
        try:
            bruto = base64.b64decode(b64, validate=False)
        except ValueError:
            bruto = b""
        if not 0 < len(bruto) <= 6 * 1024 * 1024:
            raise schema.ErroFerramenta(("A foto" if len(lista) == 1 else "Uma das fotos") + " não abriu ou é grande demais (até 6 MB). Peça uma foto menor.")
        fotos.append((bruto, mime))
    if not fotos:
        raise schema.ErroFerramenta("O EconomIA lê foto ou imagem (JPG, PNG ou WebP); PDF, não. Diga isso à pessoa." if outros else
                             "Falta a foto: peça para a pessoa mandar a foto na conversa e tente de novo.")
    return fotos


def _nova_leitura():
    """Uma leitura nova em LEITURAS; ficam as 20 de antes. A revisão completa: saem as que chegaram primeiro (o dicionário
    guarda a ordem); antes, pelo id em ordem, e o id começa pela hora: depois da meia-noite, saía a que acabou de começar."""
    job = datetime.now().strftime("%H%M%S") + "-" + os.urandom(3).hex()
    for antigo in list(state.LEITURAS)[:-20]:
        state.LEITURAS.pop(antigo, None)
    state.LEITURAS[job] = {"status": "lendo", "itens": [], "erro": None}
    return job


def ler_arquivo_correria(a, anexo, anexos=None):
    """Economia_ler_arquivo: a foto da conversa do CorrerIA lida como uma lista de compras, pelo mesmo ler_lista do
    Ler com IA da página (os mesmos limites: JPG, PNG ou WebP, até 6 MB). Devolve o texto; nada entra na lista. Todas
    as fotos da mensagem, lidas juntas."""
    fotos = fotos_correria(anexo, anexos)
    if a.get("nota") is True:
        return ler_nota_correria(fotos, str(a.get("dica") or "").strip()[:500])
    job = "correria-" + os.urandom(4).hex()
    state.LEITURAS[job] = {"status": "lendo", "itens": [], "erro": None}
    try:
        reading.ler_lista(job, fotos, str(a.get("dica") or "").strip()[:500])
        r = state.LEITURAS[job]
    finally:
        state.LEITURAS.pop(job, None)
    if r.get("status") == "erro":
        raise schema.ErroFerramenta(f"O EconomIA não conseguiu ler a foto: {r.get('erro')} Diga isso à pessoa, sem inventar o que há nela.")
    itens = r.get("itens") or []
    if not itens:
        return "A IA do EconomIA leu a foto e não achou nenhum item de compra nela. Diga isso à pessoa e pergunte o que ela quer fazer."
    linhas = []
    for it in itens:
        extra = "; ".join(x for x in (it.get("quantidade"), it.get("obs")) if x)
        linhas.append(f"- {it['produto']}" + (f" ({extra})" if extra else "") + (" [já está na lista]" if it.get("ja_na_lista") else "")
                      + (f" [{at_home.em_casa_txt(it['em_casa'])}]" if it.get("em_casa") else "") + (" [a escola não pode pedir]" if it.get("escola") else "")
                      + (f" [{it['alergia']['txt'].rstrip('.')}]" if it.get("alergia") else ""))
    onde = "Na foto (lida" if len(fotos) == 1 else f"Nas {len(fotos)} fotos (lidas"
    return (f"{onde} pela IA do EconomIA) {'há 1 item' if len(itens) == 1 else f'há {len(itens)} itens'}:\n" + "\n".join(linhas)
            + ("\nA escola não pode pedir material de uso coletivo (Lei 12.886/2013)." if any(it.get("escola") for it in itens) else "")
            + "\nNada foi posto na lista. Mostre à pessoa e use economia_por_na_lista com os que ela quiser.")
