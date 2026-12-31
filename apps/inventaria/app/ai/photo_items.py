"""Os itens que a IA vê numa foto, num texto ou numa etiqueta."""
from shared import central_ai
import os
import re
import time

from ai import conversation, requests_inventaria as requests, usage
from data import clean, restore, store
from helpers import text_inventaria as text
from integrations import image_search
from services import enabled, news, warranty
from shared.text_sizes import NAME, TEXT
import settings

AI_RULES = """Para cada item, devolva:
- "name": nome curto em português, com marca e modelo quando estiverem legíveis ou forem claramente reconhecíveis (ex.: "Liquidificador Marca Exemplo 1000 W").
- "details": 1 ou 2 frases objetivas sobre o que é, cor, material, tamanho e estado. Sem preço. Nunca inclua número de série, IMEI, telefone, nome de pessoa ou endereço.
- "cat": uma destas chaves: {cats}.
- "qty": quantidade como texto ("1", "2", "1 par", "1 conj.").
- "value": valor TOTAL estimado em reais (número, sem símbolo), pensando no mercado de usados no Brasil (anúncios da OLX), um pouco abaixo da mediana dos anúncios de usados. Se a quantidade for maior que 1, some todas as unidades.
- "zone": onde o item fica dentro do cômodo, curto (ex.: "Estante", "Bancada", "Rack da TV"). Eletrônicos e aparelhos de saúde usam "Eletrônicos". Use "" se não der para saber.
- "existing": se o item já estiver na lista de itens cadastrados abaixo, o nome exato dele; senão "".
- "confidence": "alta", "media" ou "baixa".
Responda somente com JSON válido, sem markdown e sem texto antes ou depois, neste formato:
{{"items":[{{"name":"","details":"","cat":"","qty":"1","value":0,"zone":"","existing":"","confidence":"media"}}]}}"""


# O que a mensagem colada diz a mais do que uma foto: quanto foi pago, quando chegou e até quando vale a garantia
MESSAGE_VALUE = ("Valor: se a mensagem diz quanto o item custou ou quanto vale, use exatamente esse valor (somando as unidades). Só estime, como "
                 "explicado abaixo, quando ela não diz. Se a mensagem não fala de nenhum item para cadastrar, devolva \"items\" vazio.")
MESSAGE_DATES = """- "arrived": o dia em que o item chegou ou foi entregue, AAAA-MM-DD, só se a mensagem diz ("chegou ontem"; "chegou", sem o dia, é hoje); senão "".
- "warranty": o dia em que a garantia acaba, AAAA-MM-DD, só se a mensagem fala dela ("1 ano de garantia" conta do dia da compra ou, sem ele, de quando chegou); senão ""."""


def ai_house() -> list[tuple[dict, list[dict]]]:
    """Os cômodos da casa (sem a área Bens, que não é cômodo) e os itens de cada um, do mais caro para o mais barato."""
    with store.STORE.lock:
        rooms = [r for r in store.STORE.data["rooms"] if not r.get("kind")] if enabled.items_enabled() else []
        its = list(store.STORE.data["items"])
    return [(r, sorted((i for i in its if i["room"] == r["id"]), key=lambda i: -(i.get("value") or 0))) for r in rooms]


def ai_room_id(v) -> str:
    """O cômodo que a IA respondeu (o id ou o nome) se for um cômodo da casa, ou ""."""
    v = v.strip() if isinstance(v, str) else ""
    if not v:
        return ""
    with store.STORE.lock:
        rooms = [r for r in store.STORE.data["rooms"] if not r.get("kind")] if enabled.items_enabled() else []
    r = next((r for r in rooms if r["id"] == v), None) or next((r for r in rooms if r["name"].casefold() == v.casefold()), None)
    return r["id"] if r else ""


def ai_prompt(mode: str, room: dict | None, hint: str, spoken: str = "", consumable: bool = False) -> str:
    cats = ", ".join(f"{k} ({v})" for k, v in store.STORE.cat_map().items())
    parts = ["Você ajuda a catalogar o inventário de uma casa no Brasil, para controle de patrimônio e seguro."]
    if mode == "single":
        parts.append("A foto mostra um item para cadastrar. Identifique só o objeto principal (o mais em destaque) e devolva exatamente 1 item.")
    elif mode == "lido":  # O Substituir pela foto, pelo PDF ou pela mensagem colada (do WhatsApp, por exemplo)
        parts.append("O material da pessoa (as fotos e os PDFs em anexo e a mensagem colada no fim, que pode vir de uma conversa do "
                     "WhatsApp, de um print da compra ou de uma nota fiscal) mostra o produto que ela comprou. Identifique esse "
                     "produto e devolva exatamente 1 item, com a marca, o nome e o tamanho que estiverem escritos. Se houver vários "
                     "produtos, o que mais aparece ou o primeiro da lista.")
        if not consumable:
            parts.append(MESSAGE_VALUE)
    elif mode == "voice":
        parts.append("O texto no fim é o que a pessoa falou, transcrito automaticamente (pode ter palavras trocadas pelo reconhecimento de voz). "
                     "Liste cada objeto que ela citou para cadastrar, na ordem em que falou. Junte objetos iguais num item só, com a quantidade. "
                     "Corrija nomes, marcas e modelos que a transcrição claramente trocou.")
        parts.append("Valor: se a pessoa disse quanto o item vale ou quanto pagou, use exatamente esse valor (somando as unidades). "
                     "Só estime, como explicado abaixo, quando ela não disse.")
    elif consumable:
        parts.append("Liste todos os consumíveis da foto, e só eles: o que se gasta e se compra de novo (cremes, loções, sabonetes, xampus, "
                     "produtos de limpeza, remédios, pilhas, comida). Ignore os móveis, a louça, as toalhas, os aparelhos, a decoração e "
                     "tudo o que não se gasta. Junte embalagens iguais num item só. Use a marca e o nome que estiverem legíveis no rótulo; "
                     "sem rótulo legível, o tipo do produto.")
    else:
        parts.append("Liste cada objeto da foto que valha a pena catalogar. Ignore paredes, piso, tomadas, interruptores, "
                     "embalagens vazias, objetos cortados na borda que não dê para identificar e coisas sem valor de revenda. "
                     "Junte objetos iguais num item só, com a quantidade.")
    rules = AI_RULES.format(cats=cats)
    use_zones = enabled.zones_enabled() and not consumable
    if consumable:  # Um consumível: o que é e para que serve (é por aí que se acha depois)
        # As categorias dos consumíveis e quanto dura (estimado), no lugar da quantidade e do valor
        if mode in ("single", "lido"):
            parts.append("Este item é um consumível: algo que se gasta e se compra de novo (ex.: sabão em pó, filtro de café, pilhas).")
        ccats = ", ".join(f"{k} ({v})" for k, v in store.STORE.cons_cat_map().items())
        rules = "\n".join(
            '- "details": 1 ou 2 frases objetivas dizendo o que é e para que serve (o uso), com o tamanho ou o volume da embalagem '
            'quando estiver legível. Sem preço. Nunca inclua número de série, telefone, nome de pessoa ou endereço.' if ln.startswith('- "details"')
            else f'- "cat": uma destas chaves: {ccats}.' if ln.startswith('- "cat"')
            else '- "dur": quantos dias uma embalagem costuma durar numa casa, um destes números: 7, 15, 30, 90, 180 ou 365; 0 se não der para estimar.'
            if ln.startswith('- "value"') else '- "existing": "".' if ln.startswith('- "existing"') else ln
            for ln in rules.splitlines() if not ln.startswith('- "qty"')).replace('"qty":"1","value":0,', '"dur":0,')
    if not use_zones:  # zonas desligadas: a IA nem pergunta onde fica o item
        rules = "\n".join(ln for ln in rules.splitlines() if not ln.startswith('- "zone"')).replace('"zone":"",', "")
    # o cômodo: quem fala pode citar um cômodo para cada item; sem cômodo escolhido, a IA escolhe (a da foto, pelo que ela mostra);
    # se não der para saber, "" e a pessoa escolhe na revisão
    house = ai_house() if mode != "single" and not consumable and (room or mode != "lido") else []  # um consumível e um bem não têm cômodo
    if mode in ("voice", "lido") and house:
        guess = ('o cômodo onde esse objeto claramente fica (ex.: geladeira na cozinha); "" se não der para saber com segurança' if not room
                 else '""')
        rules = rules.replace('- "existing"', '- "room": o id do cômodo onde o item fica, da lista de cômodos abaixo: o que a pessoa disse '
                              f'para ele (ou para todos); se ela não disse, {guess}.\n- "existing"', 1).replace('"existing":""', '"room":"","existing":""')
    elif mode != "single" and house and not room:
        rules += ('\nResponda também "room", ao lado de "items": o id do cômodo que a foto mostra, da lista de cômodos abaixo, '
                  'se der para reconhecer com segurança pelos móveis e objetos; senão "".')
        rules = rules.replace('{"items":[', '{"room":"","items":[')
    if mode == "lido" and not consumable and warranty.warranty_enabled():
        rules = rules.replace('- "existing"', MESSAGE_DATES + '\n- "existing"', 1).replace('"existing":""', '"arrived":"","warranty":"","existing":""')
        parts.append(f"Hoje é {news.news_today().isoformat()}.")
    if mode not in ("single", "lido"):
        rules += '\nSe algum objeto ficar de fora da resposta, responda também "more": true, ao lado de "items".'
    parts.append(rules)
    if room:
        if mode in ("voice", "lido") and house:
            parts.append("Cômodos da casa (id = nome): " + "; ".join(f"{r['id']} = {r['name']}" for r, _ in house) + ".")
        with store.STORE.lock:
            its = [i for i in store.STORE.data["items"] if i["room"] == room["id"]]
            zones = sorted({i.get("zone") for i in its if i.get("zone")})
            names = [i["name"] for i in sorted(its, key=lambda i: -(i.get("value") or 0))][:150]
        parts.append(f"Cômodo: {room['name']}.")
        if zones and use_zones:
            parts.append("Zonas já usadas neste cômodo (prefira uma delas): " + "; ".join(zones) + ".")
        if names and mode not in ("single", "lido"):
            parts.append("Itens já cadastrados neste cômodo: " + "; ".join(names) + ".")
    elif house:
        lines = []
        for r, its in house:
            ln = f"- {r['id']} = {r['name']}."
            zones = sorted({i.get("zone") for i in its if i.get("zone")})
            if zones and use_zones:
                ln += " Zonas: " + "; ".join(zones) + "."
            if its:
                ln += " Itens já cadastrados: " + "; ".join(i["name"] for i in its[:60]) + "."
            lines.append(ln)
        parts.append("Cômodos da casa (id = nome):\n" + "\n".join(lines))
    if hint:
        parts.append(f"Dica de quem está cadastrando: {hint}")
    if spoken:
        parts.append(f"{'A mensagem que a pessoa colou' if mode == 'lido' else 'O que a pessoa falou'}:\n{spoken}")
    return "\n\n".join(parts)


def _ai_date(value, clean_date) -> str:
    """A data que a IA leu, AAAA-MM-DD; a que não vale fica vazia, e a pessoa escolhe."""
    try:
        return clean_date(value)
    except settings.ApiError:
        return ""


def clean_ai_items(parsed, room: dict | None, per_item: bool = False, consumable: bool = False, dates: bool = False) -> list[dict]:
    """Os itens que a IA devolveu, limpos. "room": o cômodo escolhido; sem ele, o que a IA disse (na fala, um para cada item; na foto, o da foto); ""
    se ninguém soube. dates: também o dia em que chegou e a garantia (a mensagem colada)."""
    items = parsed.get("items") if isinstance(parsed, dict) else parsed
    if isinstance(parsed, dict) and items is None and parsed.get("name"):
        items = [parsed]
    if not isinstance(items, list):
        raise settings.ApiError(502, "A IA não devolveu itens. Tente de novo.")
    fixed = room["id"] if room else ""
    top = ai_room_id(parsed.get("room")) if isinstance(parsed, dict) else ""
    names: dict[str, set] = {}
    with store.STORE.lock:
        assets = {r["id"] for r in store.STORE.data["rooms"] if r.get("kind")}  # as áreas (Bens, Consumíveis) não são cômodos
        for i in store.STORE.data["items"]:
            if i["room"] not in assets:
                names.setdefault(i["room"], set()).add(i["name"])
    house = set().union(*names.values()) if names else set()
    out = []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        name = text.without_ids(raw.get("name") or "").strip()[:NAME]  # O pedido já diz para não trazer; o que vier não passa
        if not name:
            continue
        try:
            value = text.parse_value(raw.get("value"))
        except settings.ApiError:
            value = 0
        conf = str(raw.get("confidence") or "").lower().replace("é", "e")
        existing = str(raw.get("existing") or "").strip()
        rid = (ai_room_id(raw.get("room")) or top or fixed) if per_item else (fixed or top)
        out.append({
            "name": name, "details": text.without_ids(raw.get("details") or "").strip()[:TEXT],
            "cat": raw.get("cat") if isinstance(raw.get("cat"), str) and raw.get("cat") in store.STORE.cat_map() else "outros",
            "qty": str(raw.get("qty") or "1").strip()[:NAME] or "1", "value": value,
            "zone": text.without_ids(raw.get("zone") or "").strip()[:NAME], "room": rid,
            "existing": existing if existing in (names.get(rid, set()) if rid else house) else "",
            "confidence": conf if conf in ("alta", "media", "baixa") else "media",
        })
        if consumable:  # A categoria dos consumíveis e a duração; sem quantidade e sem valor
            out[-1].update(cat=raw.get("cat") if isinstance(raw.get("cat"), str) and raw.get("cat") in store.STORE.cons_cat_map() else settings.CONS_OTHERS,
                           qty="1", value=0, dur=clean.clean_dur(raw.get("dur")))
        elif dates:
            out[-1].update(arrived=_ai_date(raw.get("arrived"), clean.clean_arrived), warranty=_ai_date(raw.get("warranty"), clean.clean_warranty))
    return out


def left_out(parsed) -> dict:
    """{more: True} quando a IA disse que ficou coisa de fora, para a tela pedir outra foto."""
    return {"more": True} if isinstance(parsed, dict) and parsed.get("more") is True else {}


def common_room(items: list[dict]) -> str:
    """O cômodo de todos os itens, se for um só; senão ""."""
    rooms = {i.get("room") or "" for i in items}
    return rooms.pop() if len(rooms) == 1 else ""


MOCK_RESULT = {"room": "escritorio", "items": [
    {"name": "Luminária de mesa articulada preta", "details": "Luminária de braço articulado em metal preto com cúpula cônica.",
     "cat": "decoracao", "qty": "1", "value": 90, "zone": "Mesa", "existing": "", "confidence": "alta"},
    {"name": "Caneca de cerâmica branca", "details": "Caneca lisa de cerâmica branca, cerca de 300 ml.",
     "cat": "cozinha", "qty": "2", "value": 30, "zone": "", "existing": "", "confidence": "media"},
    {"name": "Fone de ouvido Bluetooth", "details": "Fone over-ear preto dobrável.",
     "cat": "eletronicos", "qty": "1", "value": 180, "zone": "Eletrônicos", "existing": "", "confidence": "baixa"},
]}


MOCK_CONSUMABLE = {"name": "Pasta de polir", "details": "Pasta para polir metais e panelas, com um pano. Pote de 100 g.",
                   "cat": "c-manutencao", "dur": 365, "zone": "", "existing": "", "confidence": "alta"}


def ai_fixed_room(body: dict) -> dict | None:
    """O cômodo que a pessoa escolheu (ou de onde abriu), se for um cômodo da casa; sem ele, a IA escolhe."""
    r = store.STORE.room(body.get("room")) if isinstance(body.get("room"), str) and body.get("room") else None
    return r if r and not r.get("kind") and enabled.items_enabled() else None


def ai_identify(body: dict) -> dict:
    requests.need_ai_on()
    file = body.get("file") or ""
    document = body.get("_arquivo") if isinstance(body.get("_arquivo"), tuple) else None  # (bytes, tipo), o PNG ou o PDF do CorrerIA
    if not document and not clean.photo_exists(file):
        raise settings.ApiError(400, "Envie uma foto antes de pedir a leitura por IA.")
    mode = "single" if body.get("mode") == "single" else "multi"
    room = ai_fixed_room(body)
    hint = clean.text(body.get("hint"), 300, "dica")
    # Várias coisas numa foto também podem ser consumíveis (a etapa dos consumíveis de uma ronda do CorrerIA)
    consumable = body.get("consumivel") is True and enabled.consumables_enabled()
    room = None if consumable and mode == "multi" else room
    prompt = ai_prompt(mode, room, hint, consumable=consumable)
    entity = requests.photo_entity()
    kind = "foto" if mode == "single" else "catalogo"
    if requests.mocked(entity):
        with usage.AiCall(kind, "ai_task.simulado", prompt, images=1) as call:
            time.sleep(1.2)
            res = dict(MOCK_RESULT)
            if mode == "single":
                res = {"items": [MOCK_CONSUMABLE] if consumable else MOCK_RESULT["items"][:1]}
            elif consumable:
                res = {"items": [MOCK_CONSUMABLE, dict(MOCK_CONSUMABLE, name="Creme para as mãos", details="Creme hidratante para as mãos. Bisnaga de 60 g.", cat="c-outros", dur=90)]}
            call.answer(res)
        items = clean_ai_items(res, room, consumable=consumable)
        return {"items": items, "room": common_room(items), "entity": "ai_task.simulado"}
    if not os.path.isdir(settings.MEDIA_ROOT) and not central_ai.is_central(entity):
        raise settings.ApiError(500, restore.NO_MEDIA)
    if not document:
        with open(os.path.join(settings.PHOTOS_DIR, file), "rb") as fh:
            document = (fh.read(), "image/jpeg")
    with usage.AiCall(kind, entity, prompt, images=1) as call:
        data = requests.ai_generate("InventarIA: ler foto", prompt, entity, [document])
        if data is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(data)
        try:
            parsed = requests.extract_json(data)
        except settings.ApiError:
            call.result = "formato"
            raise
    items = clean_ai_items(parsed, room, consumable=consumable)
    return {"items": items, "room": common_room(items), "entity": entity or "padrão do Home Assistant", **left_out(parsed)}


def _ask_about_material(kind: str, task: str, prompt: str, files, mock: dict):
    """A resposta da IA sobre a mensagem colada, as fotos e os PDFs; sem o Home Assistant, a de exemplo."""
    entity = requests.photo_entity() if files else requests.chat_entity()
    simulated = requests.mocked(entity)
    with usage.AiCall(kind, "ai_task.simulado" if simulated else entity, prompt, images=len(files)) as call:
        if simulated:
            time.sleep(0.6)
            data = mock
        else:
            data = (conversation.chat_with_files(prompt, entity, files, task) if files
                    else requests.ai_call_text(task, prompt, entity, timeout=180))
        if data is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(data)
    return data


MOCK_READ = {"name": "Pasta de polir metais 100 g", "details": "Pasta para polir metais e panelas, com um pano. "
             "Pote de 100 g.", "cat": "c-manutencao", "dur": 365, "zone": "", "existing": "", "confidence": "alta"}


def ai_read_consumable(body: dict) -> dict:
    """O Substituir de um
    consumível lê a mensagem colada e as fotos e os PDFs (até 6, os do chat_attachments) e devolve {item: {name, details, cat,
    dur}}, o produto que entra no lugar. Não grava nada: a pessoa confere e toca em Substituir."""
    requests.need_ai_on()
    if not enabled.consumables_enabled():
        raise settings.ApiError(409, "Os consumíveis estão desligados. Ligue em Mais › Configurações › Opções.")
    message = clean.text(body.get("texto"), 4000, "mensagem")
    attachments = conversation.chat_attachments(body)
    if not message and not attachments:
        raise settings.ApiError(400, "Cole a mensagem ou escolha uma foto ou um PDF.")
    old = store.STORE.item(body.get("antigo")) if isinstance(body.get("antigo"), str) and body.get("antigo") else None
    hint = (f"Ele entra no lugar de «{old['name']}», que acabou. Use o nome que está no material, não o deste."
            if old and old.get("name") else "")
    prompt = ai_prompt("lido", None, hint, spoken=message, consumable=True)
    data = _ask_about_material("consumivel", "InventarIA: ler o consumível", prompt, attachments, {"items": [MOCK_READ]})
    try:
        parsed = requests.extract_json(data)
        items = clean_ai_items(parsed, None, consumable=True)
    except settings.ApiError:
        items = []
    if not items:
        raise settings.ApiError(422, "Não achei um produto " + ("nessas fotos. Tente mais de perto e com boa luz." if attachments and not message
                                                      else "nessa mensagem." if not attachments else "no que você mandou."))
    it = items[0]
    return {"item": {"name": it["name"], "details": it["details"], "cat": it["cat"], "dur": it.get("dur") or 0}}


MOCK_MESSAGE = {"name": "Cafeteira elétrica", "details": "Cafeteira elétrica nova, para o café de todo dia.", "cat": "cozinha", "qty": "1", "value": 350,
                "zone": "", "room": "cozinha", "existing": "", "confidence": "alta"}


def ai_from_message(body: dict) -> dict:
    """O Colar mensagem do item novo: a mensagem vira um item, com o valor, o cômodo e as datas que ela diz. Não grava nada: a pessoa confere e
    toca em Adicionar."""
    requests.need_ai_on()
    message = clean.text(body.get("text"), 4000, "mensagem", required=True)
    room = ai_fixed_room(body)
    consumable = body.get("consumivel") is True and enabled.consumables_enabled()
    prompt = ai_prompt("lido", room, "", spoken=message, consumable=consumable)
    mock = MOCK_READ if consumable else dict(MOCK_MESSAGE, arrived=news.news_today().isoformat())
    data = _ask_about_material("mensagem", "InventarIA: ler a mensagem", prompt, (), {"items": [mock]})
    try:
        items = clean_ai_items(requests.extract_json(data), room, per_item=bool(room), consumable=consumable, dates=warranty.warranty_enabled())
    except settings.ApiError:
        items = []
    if not items:
        raise settings.ApiError(422, "Não achei um item nessa mensagem. Mude o texto e tente de novo.")
    return {"items": items[:1], "room": items[0]["room"]}


# Analisa as fotos já guardadas do item (até 4) + uma pergunta/dica opcional e devolve a explicação completa (resumo) junto com nome, detalhes,
# categoria e valor/duração sugeridos. Nunca altera o item sozinho: a pessoa confere, edita se quiser e toca em Atualizar item (com Desfazer).
MOCK_IDENTIFIED = {
    "name": "Cafeteira elétrica de vidro 600 ml",
    "brand": "Marca Exemplo",
    "model": "MX-1",
    "details": "Cafeteira elétrica de filtro da Marca Exemplo, jarra de vidro de 600 ml, porta-filtro removível e placa aquecedora.\n\nDica de uso: use filtro de papel nº 102 e passe água limpa antes do primeiro uso.",
    "cat": "cozinha",
    "value": 110,
    "dur": 0,
    "resumo": "Essa é uma cafeteira elétrica de filtro 600 ml com jarra de vidro.\n\nPrincipais partes:\n1. Reservatório traseiro com marcador de xícaras.\n2. Porta-filtro removível com sistema corta-pingos.\n3. Placa aquecedora na base para manter o café quente.\n\nDica de uso: use filtro nº 102 e evite deixar a jarra vazia sobre a placa ligada.",
}


def identify_prompt(it: dict, room: dict | None, hint: str = "", vision_clues: str = "") -> str:
    is_cons = bool(room and room.get("kind") == "consumiveis")
    is_an_asset = bool(room and room.get("kind") == "bens")
    if is_cons:
        cats = ", ".join(f"{k} ({v})" for k, v in store.STORE.cons_cat_map().items())
        kind_txt = "consumível (produto que se gasta e se compra de novo)"
    elif is_an_asset:
        cats = "imoveis (Imóvel), veiculos (Veículo), outros (Outro)"
        kind_txt = "bem de patrimônio"
    else:
        cats = ", ".join(f"{k} ({v})" for k, v in store.STORE.cat_map().items())
        kind_txt = "item da casa"
    parts = [
        f"Você analisa a(s) foto(s) de um {kind_txt} já cadastrado no inventário de uma casa no Brasil.",
        "Identifique com precisão o que aparece na foto: tipo exato de produto, marca e modelo se forem visíveis — ou, se for um modelo padrão (OEM) sem marca aparente vendido no Brasil, diga qual é o tipo exato e cite exemplos comuns de marcas que vendem o mesmo modelo aqui.",
        "Explique de forma útil e prática as características principais (partes, estágios, encaixes, funções ou especificações visíveis) e uma dica breve de uso quando ajudar.",
        f"Cadastro atual: nome «{it.get('name') or ''}»"
        + (f"; marca «{it.get('brand')}»" if it.get("brand") else "")
        + (f"; modelo «{it.get('model')}»" if it.get("model") else "")
        + (f"; detalhes «{(it.get('details') or '')[:300]}»" if it.get("details") else "")
        + (f"; cômodo «{room.get('name')}»" if room and not room.get("kind") else "") + ".",
    ]
    if hint:
        parts.append(f"Pergunta ou dica da pessoa: {hint}")
    if vision_clues:
        parts.append(
            "Pistas automáticas do Google Cloud Vision (podem estar em inglês, genéricas ou erradas — "
            "confira olhando a foto real, responda sempre em português e ignore tudo que não bater com o objeto da imagem): "
            + vision_clues[:350]
        )
    extra_field = ('- "dur": duração estimada em dias (7, 15, 30, 90, 180 ou 365; 0 se não der para estimar).'
                   if is_cons else
                   '- "value": estimativa realista do valor de mercado no Brasil em reais (número inteiro; 0 se não der para estimar).')
    parts.append(
        'Responda SOMENTE com um objeto JSON válido, sem texto fora dele e sem blocos de código markdown:\n'
        '{"name":"","brand":"","model":"","details":"","cat":"","value":0,"dur":0,"resumo":""}\n'
        'Regras:\n'
        '- "name": nome claro, preciso e atualizado do item em português do Brasil (máximo 120 caracteres).\n'
        '- "brand": marca do fabricante visível na foto ou identificada com segurança (máximo 60 caracteres; "" se for genérico/sem marca aparente).\n'
        '- "model": código ou nome do modelo (ex.: "SF100", "L530E"; máximo 60 caracteres; nunca número de série ou IMEI; "" se não der para identificar).\n'
        '- "details": texto pronto para salvar no campo Detalhes do item: o que é, marca/modelo ou padrão OEM, principais características/partes e dica rápida de uso (até 1200 caracteres; pode usar quebras de linha simples \\n; sem **, # ou markdown; sem preço nem dados pessoais).\n'
        f'- "cat": uma destas chaves: {cats}.\n'
        f'{extra_field}\n'
        '- "resumo": explicação clara e completa para mostrar à pessoa (o que é o item da foto, marcas/nomes pelos quais é encontrado no Brasil, como funcionam as partes/estágios visíveis e dica de uso; texto limpo com quebras de linha simples \\n, sem ** nem #).'
    )
    return "\n\n".join(parts)


def identify_clean(parsed, is_cons: bool = False, is_an_asset: bool = False) -> dict:
    obj = parsed
    if isinstance(obj, dict) and isinstance(obj.get("items"), list) and obj["items"] and isinstance(obj["items"][0], dict):
        obj = obj["items"][0]
    if not isinstance(obj, dict):
        raise settings.ApiError(502, "Não deu para ler a resposta da IA. Tente de novo.")
    name = text.without_ids(" ".join(str(obj.get("name") or "").split()))[:NAME]
    brand = "" if is_cons else " ".join(str(obj.get("brand") or "").split())[:NAME]
    model = "" if is_cons else " ".join(str(obj.get("model") or "").split())[:NAME]
    details = re.sub(r"\n{3,}", "\n\n", text.without_ids(str(obj.get("details") or "").replace("\r\n", "\n"))).strip()[:4000]
    summary = re.sub(r"\n{3,}", "\n\n", text.without_ids(str(obj.get("resumo") or "").replace("\r\n", "\n"))).strip()[:4000]
    if not name and not details and not summary:
        raise settings.ApiError(422, "Não consegui identificar este item pela foto. Tente enviar uma foto mais nítida ou escreva uma dica.")
    raw_cat = str(obj.get("cat") or "").strip().lower()
    if is_cons:
        valid = store.STORE.cons_cat_map()
        cat = raw_cat if raw_cat in valid else "c-outros"
    elif is_an_asset:
        cat = raw_cat if raw_cat in ("imoveis", "veiculos", "outros") else "outros"
    else:
        valid = store.STORE.cat_map()
        cat = raw_cat if raw_cat in valid else "outros"
    val = 0.0
    if not is_cons:
        try:
            v = float(obj.get("value") or 0)
            if v > 0 and v <= 1e9:
                val = round(v, 2)
        except (TypeError, ValueError):
            val = 0.0
    dur = clean.clean_dur(obj.get("dur")) if is_cons else 0
    return {
        "name": name,
        "brand": brand,
        "model": model,
        "details": details or summary[:1200],
        "cat": cat,
        "value": val,
        "dur": dur,
        "resumo": summary or details,
    }


def ai_identify_item(body: dict) -> dict:
    iid = str((body or {}).get("item") or "").strip()
    it = store.STORE.item(iid)
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    photos = [f for f in (it.get("photos") or []) if clean.photo_exists(f)][:4]
    if not photos:
        raise settings.ApiError(400, "Adicione uma foto ao item antes de identificar.")
    hint = clean.text((body or {}).get("hint"), 400, "dica")
    room = store.STORE.room(it.get("room"))
    is_cons = bool(room and room.get("kind") == "consumiveis")
    is_an_asset = bool(room and room.get("kind") == "bens")
    vision_clues = ""
    if image_search.vision_key():
        with open(os.path.join(settings.PHOTOS_DIR, photos[0]), "rb") as fh:
            img = fh.read()
        if not requests.ai_enabled():
            found = image_search.vision_identify(img, is_cons, is_an_asset)
            if found:
                return {"item": found, "entity": "Google Cloud Vision", "via": "vision"}
            raise settings.ApiError(422, "O Google Cloud Vision não conseguiu identificar este item pela foto.")
        # Com a IA ligada, o Cloud Vision entra só como pista auxiliar (nunca substitui a IA por etiquetas em inglês)
        try:
            vision_clues = image_search.vision_clues(img)
        except settings.ApiError:
            vision_clues = ""
    requests.need_ai_on()
    prompt = identify_prompt(it, room, hint, vision_clues=vision_clues)
    entity = requests.photo_entity()
    if requests.mocked(entity):
        with usage.AiCall("identificar", "ai_task.simulado", prompt, images=len(photos)) as call:
            time.sleep(0.6)
            res = dict(MOCK_IDENTIFIED)
            if is_cons:
                res.update({"cat": "c-manutencao", "value": 0, "dur": 180})
            call.answer(res)
        return {"item": identify_clean(res, is_cons, is_an_asset), "entity": "ai_task.simulado", "example": True}
    if not os.path.isdir(settings.MEDIA_ROOT) and not central_ai.is_central(entity):
        raise settings.ApiError(500, restore.NO_MEDIA)
    files = []
    for f in photos:
        with open(os.path.join(settings.PHOTOS_DIR, f), "rb") as fh:
            files.append((fh.read(), "image/jpeg"))
    with usage.AiCall("identificar", entity, prompt, images=len(photos)) as call:
        data = requests.ai_generate("InventarIA: identificar item", prompt, entity, files)
        if data is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(data)
        try:
            parsed = requests.extract_json(data)
        except settings.ApiError:
            call.result = "formato"
            raise
    return {"item": identify_clean(parsed, is_cons, is_an_asset), "entity": entity or "padrão do Home Assistant"}
