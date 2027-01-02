"""Ler uma lista, um cupom ou um encarte pela foto."""
import base64
import re
import threading

from services import at_home_rules
from ai import requests_economia as requests, usage
from assistant import files as assistant_files
from data import config, files as data_files
from flyers import store_site
from helpers import dates, text_economia as text
from search import merge, results
from services import allergy, at_home
import settings
import state
from stores import direct as stores_direct
from shared.text_sizes import NAME

# ---------- ler a lista de fotos ou texto ----------
def reading_instructions(msg_text, n_photos, cfg, origin="mensagem"):
    current = [config.name_of_item(i) for i in (cfg.get("lista") or []) if config.name_of_item(i)]
    parts = []
    if n_photos:
        parts.append(f"{n_photos} imagem(ns) em anexo")
    if msg_text:
        parts.append("o texto abaixo")
    opening = ("A pessoa falou o que precisa comprar, e a fala para texto do Home Assistant transcreveu. Você recebe a transcrição abaixo; "
                "números podem vir por extenso e pode haver erros de transcrição: corrija pelo sentido."
                if origin == "fala" else f"Alguém mandou, provavelmente pelo WhatsApp, coisas para comprar. Você recebe {' e '.join(parts)}.")
    return f"""{opening}
Pode ser print de conversa, lista escrita à mão, foto de produto ou de embalagem vazia, encarte ou receita.

Extraia só os itens a comprar, em português do Brasil, um por item, do jeito que se escreve numa lista de compras: o nome do produto e, se aparecer, a marca, o tamanho ou a dosagem (por exemplo "Detergente neutro", "Leite integral 1 L", "Dipirona 500 mg"). A quantidade (por exemplo "2" ou "3 pacotes") vai em "quantidade", não no nome. Junte itens repetidos. Ignore conversa que não seja item de compra, preços, horários e nomes de pessoas.
Itens que já estão na lista: {'; '.join(current) or 'nenhum'}. Se um item for o mesmo de um desses, use exatamente o nome que já está na lista.
{('Texto:' + chr(10) + chr(34) * 3 + msg_text + chr(34) * 3) if msg_text else ''}

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"itens": [{{"produto": "Leite integral 1 L", "quantidade": "2", "obs": null}}]}}
Se for uma lista de material escolar que a escola mandou, acrescente "escola": true ao objeto.
Se não achar nenhum item, responda {{"itens": []}}."""


def coupon_instructions(n_photos, names):
    return f"""Você recebe {n_photos} print(s) do app ou do site de lojas (farmácias, mercados, pet shops) com cupons ou ofertas da conta do cliente.

Extraia cada cupom ou oferta pessoal: a loja, o código (muitos são ativados com um toque e não têm código: use null), um benefício curto (por exemplo "20% em Colgate" ou "R$ 10 acima de R$ 80"), a condição, a validade e o produto, se for de um produto específico.
Ignore propaganda que não seja cupom ou oferta da conta. Não invente: se a validade não aparecer, use null.
Lojas que o morador acompanha: {'; '.join(names) or 'nenhuma'}. Quando for uma delas, use exatamente esse nome em "loja".

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"cupons": [{{"loja": "Farmácia Azul", "codigo": null, "beneficio": "20% em Colgate", "condicao": "Ativado no app", "valido_ate": "AAAA-MM-DD ou null", "produto": "Colgate"}}]}}
Se não achar nenhum cupom, responda {{"cupons": []}}."""


def read_coupons(answers):
    of = data_files.read_json(settings.OFFERS, {}) or {}
    networks = {text.norm(r.get("nome") or ""): r.get("id") for c in of.get("categorias") or [] if isinstance(c, dict)
             for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id")}
    coupons, seen_items = [], set()
    for c in (x for raw in answers for x in ((raw.get("cupons") if isinstance(raw, dict) else None) or [])):
        if not isinstance(c, dict) or not text.clipped_text(c.get("beneficio"), NAME):
            continue
        coup = {"loja": text.clipped_text(c.get("loja"), NAME) or "", "beneficio": text.clipped_text(c.get("beneficio"), NAME)}
        coup["rede"] = networks.get(text.norm(coup["loja"]))
        for field in ("codigo", "condicao", "produto"):
            if text.clipped_text(c.get(field), NAME):
                coup[field] = text.clipped_text(c.get(field), NAME)
        if dates.data_ok(c.get("valido_ate")):
            coup["valido_ate"] = dates.data_ok(c.get("valido_ate"))
        k = (text.norm(coup["loja"]), text.norm(coup["beneficio"]), coup.get("codigo"))
        if k not in seen_items:
            seen_items.add(k)
            coupons.append(coup)
    return coupons


PHOTOS_A_REQUEST, PART_LINES, PART_CHARS = 6, 80, 4_000  # o que a IA lê por vez: uma mensagem comprida ou muitas fotos vão em pedaços, até o fim


def text_parts(msg_text):
    """O texto em pedaços que cabem num pedido, em linhas inteiras; uma linha enorme, em palavras inteiras."""
    parts, lines, size = [], [], 0
    for line in msg_text.splitlines():
        while len(line) > PART_CHARS:
            at = line.rfind(" ", 1, PART_CHARS)
            at = at if at > 0 else PART_CHARS
            parts, lines, size, line = [*parts, "\n".join([*lines, line[:at]])], [], 0, line[at:].strip()
        if lines and (len(lines) >= PART_LINES or size + len(line) > PART_CHARS):
            parts, lines, size = [*parts, "\n".join(lines)], [], 0
        lines, size = [*lines, line], size + len(line) + 1
    return [p for p in [*parts, "\n".join(lines)] if p.strip()]


def in_parts(job, photos, msg_text, ask, keep):
    """Lê tudo, um pedaço por pedido. ask(fotos, texto) → a resposta da IA; keep(respostas) → o que a tela mostra do que já foi lido. Se um pedaço falha, o que
    veio antes vale, e `resto` diz o que faltou: {fotos (quantas já foram lidas), texto}. O primeiro que falha é um erro de verdade."""
    asks = [(photos[i:i + PHOTOS_A_REQUEST], msg_text) for i in range(0, len(photos), PHOTOS_A_REQUEST)] if photos else [([], t) for t in text_parts(msg_text) or [msg_text]]
    answers = []
    for n, (some, part) in enumerate(asks):
        try:
            answers.append(ask(some, part))
        except settings.SearchError as e:
            if not n:
                raise
            state.READINGS[job].update({"status": "pronto", "falhou": str(e), "resto": {"fotos": n * PHOTOS_A_REQUEST, "texto": msg_text} if photos else {"fotos": 0, "texto": "\n".join(p for _, p in asks[n:])}})
            return
        state.READINGS[job].update({**keep(answers), "partes": [n + 1, len(asks)]})
    state.READINGS[job]["status"] = "pronto"


def _items(answers, current, cfg, msg_text):
    """Os itens lidos em todas as respostas, sem repetir, com o que a casa já tem, as alergias e, na lista da escola, o que ela não pode pedir."""
    items, seen_items = [], set()
    for it in (x for raw in answers for x in ((raw.get("itens") if isinstance(raw, dict) else None) or [])):
        if not isinstance(it, dict):
            continue
        prod = text.clipped_text(it.get("produto"), NAME)
        if not prod or len(prod) < 2 or text.norm(prod) in seen_items:
            continue
        seen_items.add(text.norm(prod))
        item = {"produto": current.get(text.norm(prod), prod), "ja_na_lista": text.norm(prod) in current}
        for field in ("quantidade", "obs"):
            if text.clipped_text(it.get(field), NAME):
                item[field] = text.clipped_text(it.get(field), NAME)
        items.append(item)
    from_school = any(isinstance(raw, dict) and raw.get("escola") is True for raw in answers) or at_home_rules.school_list(msg_text)
    already = at_home.at_home([i["produto"] for i in items], cfg)["itens"]
    bad = allergy.allergies([(i["produto"], "", "") for i in items], cfg)["itens"]
    for item in items:
        if already.get(item["produto"]) and not item["ja_na_lista"]:
            item["em_casa"] = already[item["produto"]]
        if bad.get(item["produto"]):
            item["alergia"] = bad[item["produto"]]
        if from_school and at_home_rules.school(item["produto"]):
            item["escola"] = True
    return items


def read_list(job, photos, msg_text, kind="lista", origin="mensagem"):
    try:
        cfg = config.load_config()
        if kind == "cupons":
            of = data_files.read_json(settings.OFFERS, {}) or {}
            names = [r.get("nome") for c in of.get("categorias") or [] if isinstance(c, dict)
                     for r in c.get("redes") or [] if isinstance(r, dict) and r.get("nome")]
            in_parts(job, photos, "", lambda some, _: requests.call_ai_task(usage.task_ai("cupons"), coupon_instructions(len(some), names), usage_info="fotos", files=some, prefix=f"lista-{job}"),
                     lambda answers: {"cupons": read_coupons(answers)})
            settings.log(f"leitura {job}: {len(state.READINGS[job].get('cupons') or [])} cupom(ns)")
            return
        current = {text.norm(config.name_of_item(i)): config.name_of_item(i) for i in (cfg.get("lista") or []) if config.name_of_item(i)}
        in_parts(job, photos, msg_text, lambda some, part: requests.call_ai_task(usage.task_ai("fala" if origin == "fala" else "fotos"), reading_instructions(part, len(some), cfg, origin),
                                                                                usage_info="fotos", files=some, prefix=f"lista-{job}"),
                 lambda answers: {"itens": _items(answers, current, cfg, msg_text)})
        settings.log(f"leitura {job}: {len(state.READINGS[job].get('itens') or [])} item(ns)")
    except settings.SearchError as e:
        state.READINGS[job].update({"status": "erro", "erro": str(e)})
    except Exception as e:  # noqa: BLE001
        state.READINGS[job].update({"status": "erro", "erro": settings.with_reason("A leitura falhou. Tente de novo.", e)})


def reading_starts(datum):
    photos = []
    for img in datum.get("imagens") or []:
        m = re.match(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", str(img), re.S)
        if not m:
            continue
        try:
            raw = base64.b64decode(m.group(2), validate=False)
        except ValueError:
            continue
        if 0 < len(raw) <= 6 * 1024 * 1024:
            photos.append((raw, m.group(1)))
    kind = "cupons" if datum.get("tipo") == "cupons" else "lista"
    msg_text = "" if kind == "cupons" else str(datum.get("texto") or "").strip()
    if not photos and not msg_text:
        return None
    job = assistant_files._new_reading()
    origin = "fala" if datum.get("origem") == "fala" and not photos else "mensagem"
    threading.Thread(target=read_list, args=(job, photos, msg_text, kind, origin), daemon=True).start()
    return job


# ---------- encarte ou print de preços mandado pelo morador ----------
def kind_of_store(name, asked):
    """O tipo da loja que a casa já conhece, e não o da aba aberta: a farmácia virava também um mercado, com os preços no setor errado. O da aba só ganha
    quando a loja dele tem lugar, ou quando nenhuma tem."""
    wanted, found = text.norm(stores_direct.direct_name(name)), []
    for c in (data_files.read_json(settings.OFFERS, {}) or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in settings.CATEGORIES or c["id"] == "online":
            continue
        ids = {r.get("id") for r in c.get("redes") or [] if isinstance(r, dict) and text.norm(r.get("nome") or "") == wanted}
        found += [(bool(l.get("endereco") or l.get("distancia_km") is not None), c["id"] == asked, c["id"]) for l in c.get("lojas") or [] if isinstance(l, dict) and l.get("rede") in ids]
    found += [(False, a["categoria"] == asked, a["categoria"]) for a in (config.raw_config().get("lojas") or {}).get("adicionar") or []
              if isinstance(a, dict) and a.get("categoria") in settings.CATEGORIES and a["categoria"] != "online" and text.norm(str(a.get("nome") or "").split(",")[0]) == text.norm(name)]
    return max(found)[2] if found else asked


def read_flyer_photos(job, photos, store):
    try:
        cfg = config.load_config()
        answers, missing = [], {}
        for i in range(0, len(photos), PHOTOS_A_REQUEST):
            some = photos[i:i + PHOTOS_A_REQUEST]
            try:
                answers.append(requests.call_ai_task(usage.task_ai("encarte"), store_site.flyer_instructions(store, "", len(some), cfg), usage_info="fotos", files=some, prefix=f"encarte-{job}"))
            except settings.SearchError as e:
                if not i:
                    raise
                missing = {"falhou": str(e), "lidas": [i, len(photos)]}
                break
            state.READINGS[job]["partes"] = [min(i + PHOTOS_A_REQUEST, len(photos)), len(photos)]
        answers = [r for r in answers if isinstance(r, dict)]
        r = {"validade": next((r["validade"] for r in answers if r.get("validade")), None), **{k: [x for r in answers for x in r.get(k) or []] for k in ("ofertas", "lista")}}
        until = dates.data_ok(r.get("validade"))
        if until and until < dates.today_br():
            raise settings.SearchError(f"Esse encarte venceu em {dates.br_date(until)}: nenhum preço dele entrou.")
        cat, partial = results.normalize(store["categoria"], store_site.flyer_raw(store, r), cfg)
        for l in cat["lojas"]:
            l["fontes"] = sorted(set(l.get("fontes") or []) | {"Encarte"})
        merge.blend_result([(cat, partial)], cfg, out_of_search=True)
        state.READINGS[job].update({**missing, "status": "pronto", "ofertas": len(cat["ofertas"]), "precos": sorted(partial),
                              "loja": store["nome"], "itens": [{"produto": o["produto"], "preco": o["preco_oferta"]} for o in cat["ofertas"]]})
        settings.log(f"encarte por foto {store['nome']}: {len(cat['ofertas'])} oferta(s), {len(partial)} item(ns) da lista")
    except settings.SearchError as e:
        state.READINGS[job].update({"status": "erro", "erro": str(e)})
    except Exception as e:  # noqa: BLE001
        state.READINGS[job].update({"status": "erro", "erro": settings.with_reason("A leitura falhou. Tente de novo.", e)})


def flyer_starts(datum):
    photos = []
    for img in datum.get("imagens") or []:
        m = re.match(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", str(img), re.S)
        if m:
            try:
                raw = base64.b64decode(m.group(2), validate=False)
            except ValueError:
                continue
            if 0 < len(raw) <= 6 * 1024 * 1024:
                photos.append((raw, m.group(1)))
    name = text.clipped_text(datum.get("loja"), NAME)
    cat = datum.get("categoria") if datum.get("categoria") in settings.CATEGORIES and datum.get("categoria") != "online" else "mercados"
    if not photos or not name:
        return None
    job = assistant_files._new_reading()
    threading.Thread(target=read_flyer_photos, args=(job, photos, {"nome": name, "site": None, "categoria": kind_of_store(name, cat)}), daemon=True).start()
    return job


# A foto de uma nota ou cupom de compra, lida pela IA daqui: a loja, o dia, o total e o preço de cada item. A foto não fica guardada; o
# total, a loja e o dia entram no registro de gastos; o CorrerIA lança o gasto no GerencIA e anota os itens da lista com o comprei. Sem CPF,
# nome ou endereço: o pedido manda deixar de fora, e a saída não tem campo.
def invoice_instructions(hint="", n=1):
    return (("A imagem em anexo é uma nota ou cupom de compra (NFC-e, cupom fiscal ou recibo de loja). Leia só o que está escrito nela, "
             if n == 1 else
             f"As {n} imagens em anexo são partes de uma nota ou cupom de compra (NFC-e, cupom fiscal ou recibo de loja), ou de mais de uma: "
             "leia todas e junte os itens, sem repetir o que aparece em duas; o total é a soma das notas, e a loja fica vazia se forem "
             "lojas diferentes. Leia só o que está escrito nelas, ")
            + "sem inventar. Devolva JSON: {\"loja\": o nome da loja, \"data\": \"AAAA-MM-DD\" ou \"\", \"total\": o total pago (número), "
            "\"itens\": [{\"produto\": o nome do produto por extenso quando der para entender a abreviação, \"quantidade\": número, "
            "\"preco\": o total daquele item (número)}]}. Não devolva CPF, nome de pessoa, endereço nem número de cartão. "
            "Se a imagem não é uma nota de compra, devolva {\"itens\": []}."
            + (f" A pessoa disse: {hint}" if hint else ""))
