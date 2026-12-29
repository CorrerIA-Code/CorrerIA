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

# ---------- ler a lista de fotos ou texto ----------
def instrucoes_leitura(texto_msg, n_fotos, cfg, origem="mensagem"):
    atuais = [config.nome_item(i) for i in (cfg.get("lista") or []) if config.nome_item(i)]
    partes = []
    if n_fotos:
        partes.append(f"{n_fotos} imagem(ns) em anexo")
    if texto_msg:
        partes.append("o texto abaixo")
    abertura = ("A pessoa falou o que precisa comprar, e a fala para texto do Home Assistant transcreveu. Você recebe a transcrição abaixo; "
                "números podem vir por extenso e pode haver erros de transcrição: corrija pelo sentido."
                if origem == "fala" else f"Alguém mandou, provavelmente pelo WhatsApp, coisas para comprar. Você recebe {' e '.join(partes)}.")
    return f"""{abertura}
Pode ser print de conversa, lista escrita à mão, foto de produto ou de embalagem vazia, encarte ou receita.

Extraia só os itens a comprar, em português do Brasil, um por item, do jeito que se escreve numa lista de compras: o nome do produto e, se aparecer, a marca, o tamanho ou a dosagem (por exemplo "Detergente neutro", "Leite integral 1 L", "Dipirona 500 mg"). A quantidade (por exemplo "2" ou "3 pacotes") vai em "quantidade", não no nome. Junte itens repetidos. Ignore conversa que não seja item de compra, preços, horários e nomes de pessoas.
Itens que já estão na lista: {'; '.join(atuais) or 'nenhum'}. Se um item for o mesmo de um desses, use exatamente o nome que já está na lista.
{('Texto:' + chr(10) + chr(34) * 3 + texto_msg + chr(34) * 3) if texto_msg else ''}

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"itens": [{{"produto": "Leite integral 1 L", "quantidade": "2", "obs": null}}]}}
Se for uma lista de material escolar que a escola mandou, acrescente "escola": true ao objeto.
Se não achar nenhum item, responda {{"itens": []}}."""


def instrucoes_cupons(n_fotos, nomes):
    return f"""Você recebe {n_fotos} print(s) do app ou do site de lojas (farmácias, mercados, pet shops) com cupons ou ofertas da conta do cliente.

Extraia cada cupom ou oferta pessoal: a loja, o código (muitos são ativados com um toque e não têm código: use null), um benefício curto (por exemplo "20% em Colgate" ou "R$ 10 acima de R$ 80"), a condição, a validade e o produto, se for de um produto específico.
Ignore propaganda que não seja cupom ou oferta da conta. Não invente: se a validade não aparecer, use null.
Lojas que o morador acompanha: {'; '.join(nomes) or 'nenhuma'}. Quando for uma delas, use exatamente esse nome em "loja".

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"cupons": [{{"loja": "Farmácia Azul", "codigo": null, "beneficio": "20% em Colgate", "condicao": "Ativado no app", "valido_ate": "AAAA-MM-DD ou null", "produto": "Colgate"}}]}}
Se não achar nenhum cupom, responda {{"cupons": []}}."""


def ler_cupons(bruto):
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    redes = {text.norm(r.get("nome") or ""): r.get("id") for c in of.get("categorias") or [] if isinstance(c, dict)
             for r in c.get("redes") or [] if isinstance(r, dict) and r.get("id")}
    cupons, vistos = [], set()
    for c in (bruto.get("cupons") if isinstance(bruto, dict) else None) or []:
        if not isinstance(c, dict) or not text.texto(c.get("beneficio"), 60):
            continue
        cup = {"loja": text.texto(c.get("loja"), 60) or "", "beneficio": text.texto(c.get("beneficio"), 60)}
        cup["rede"] = redes.get(text.norm(cup["loja"]))
        for campo, lim in (("codigo", 40), ("condicao", 120), ("produto", 60)):
            if text.texto(c.get(campo), lim):
                cup[campo] = text.texto(c.get(campo), lim)
        if dates.data_ok(c.get("valido_ate")):
            cup["valido_ate"] = dates.data_ok(c.get("valido_ate"))
        k = (text.norm(cup["loja"]), text.norm(cup["beneficio"]), cup.get("codigo"))
        if k not in vistos:
            vistos.add(k)
            cupons.append(cup)
    return cupons[:30]


def ler_lista(job, fotos, texto_msg, tipo="lista", origem="mensagem"):
    try:
        cfg = config.ler_config()
        if tipo == "cupons":
            of = data_files.ler_json(settings.OFERTAS, {}) or {}
            nomes = [r.get("nome") for c in of.get("categorias") or [] if isinstance(c, dict)
                     for r in c.get("redes") or [] if isinstance(r, dict) and r.get("nome")]
            cupons = ler_cupons(requests.chamar_ai_task(usage.tarefa_ia("cupons"), instrucoes_cupons(len(fotos), nomes), uso="fotos",
                                               arquivos=fotos, prefixo=f"lista-{job}"))
            state.LEITURAS[job].update({"status": "pronto", "cupons": cupons})
            settings.log(f"leitura {job}: {len(cupons)} cupom(ns)")
            return
        bruto = requests.chamar_ai_task(usage.tarefa_ia("fala" if origem == "fala" else "fotos"),
                               instrucoes_leitura(texto_msg, len(fotos), cfg, origem), uso="fotos", arquivos=fotos, prefixo=f"lista-{job}")
        atuais = {text.norm(config.nome_item(i)): config.nome_item(i) for i in (cfg.get("lista") or []) if config.nome_item(i)}
        itens, vistos = [], set()
        for it in (bruto.get("itens") if isinstance(bruto, dict) else None) or []:
            if not isinstance(it, dict):
                continue
            prod = text.texto(it.get("produto"), 80)
            if not prod or len(prod) < 2 or text.norm(prod) in vistos:
                continue
            vistos.add(text.norm(prod))
            item = {"produto": atuais.get(text.norm(prod), prod), "ja_na_lista": text.norm(prod) in atuais}
            if text.texto(it.get("quantidade"), 20):
                item["quantidade"] = text.texto(it.get("quantidade"), 20)
            if text.texto(it.get("obs"), 60):
                item["obs"] = text.texto(it.get("obs"), 60)
            itens.append(item)
        # O que a casa já tem e, na lista da escola, o que ela não pode pedir
        da_escola = isinstance(bruto, dict) and bruto.get("escola") is True or at_home_rules.lista_escolar(texto_msg)
        ja = at_home.em_casa([i["produto"] for i in itens[:60 if da_escola else 40]], cfg)["itens"]
        ruins = allergy.alergias([(i["produto"], "", "") for i in itens], cfg)["itens"]
        for item in itens:
            if ja.get(item["produto"]) and not item["ja_na_lista"]:
                item["em_casa"] = ja[item["produto"]]
            if ruins.get(item["produto"]):
                item["alergia"] = ruins[item["produto"]]
            if da_escola and at_home_rules.escola(item["produto"]):
                item["escola"] = True
        state.LEITURAS[job].update({"status": "pronto", "itens": itens[:60 if da_escola else 40]})
        settings.log(f"leitura {job}: {len(itens)} item(ns)")
    except settings.ErroBusca as e:
        state.LEITURAS[job].update({"status": "erro", "erro": str(e)})
    except Exception as e:  # noqa: BLE001
        state.LEITURAS[job].update({"status": "erro", "erro": settings.com_motivo("A leitura falhou. Tente de novo.", e)})


def comeca_leitura(dado):
    fotos = []
    for img in (dado.get("imagens") or [])[:8]:
        m = re.match(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", str(img), re.S)
        if not m:
            continue
        try:
            bruto = base64.b64decode(m.group(2), validate=False)
        except ValueError:
            continue
        if 0 < len(bruto) <= 6 * 1024 * 1024:
            fotos.append((bruto, m.group(1)))
    tipo = "cupons" if dado.get("tipo") == "cupons" else "lista"
    texto_msg = "" if tipo == "cupons" else str(dado.get("texto") or "").strip()[:4000]
    if not fotos and not texto_msg:
        return None
    job = assistant_files._nova_leitura()
    origem = "fala" if dado.get("origem") == "fala" and not fotos else "mensagem"
    threading.Thread(target=ler_lista, args=(job, fotos, texto_msg, tipo, origem), daemon=True).start()
    return job


# ---------- encarte ou print de preços mandado pelo morador ----------
def ler_encarte_fotos(job, fotos, loja):
    try:
        cfg = config.ler_config()
        r = requests.chamar_ai_task(usage.tarefa_ia("encarte"), store_site.instrucoes_encarte(loja, "", len(fotos), cfg), uso="fotos",
                           arquivos=fotos, prefixo=f"encarte-{job}")
        cat, parcial = results.normalizar(loja["categoria"], store_site.bruto_encarte(loja, r), cfg)
        for l in cat["lojas"]:
            l["fontes"] = sorted(set(l.get("fontes") or []) | {"Encarte"})
        merge.mesclar_resultado([(cat, parcial)], cfg, fora_da_busca=True)
        state.LEITURAS[job].update({"status": "pronto", "ofertas": len(cat["ofertas"]), "precos": sorted(parcial),
                              "loja": loja["nome"], "itens": [{"produto": o["produto"], "preco": o["preco_oferta"]} for o in cat["ofertas"][:40]]})
        settings.log(f"encarte por foto {loja['nome']}: {len(cat['ofertas'])} oferta(s), {len(parcial)} item(ns) da lista")
    except settings.ErroBusca as e:
        state.LEITURAS[job].update({"status": "erro", "erro": str(e)})
    except Exception as e:  # noqa: BLE001
        state.LEITURAS[job].update({"status": "erro", "erro": settings.com_motivo("A leitura falhou. Tente de novo.", e)})


def comeca_encarte(dado):
    fotos = []
    for img in (dado.get("imagens") or [])[:8]:
        m = re.match(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", str(img), re.S)
        if m:
            try:
                bruto = base64.b64decode(m.group(2), validate=False)
            except ValueError:
                continue
            if 0 < len(bruto) <= 6 * 1024 * 1024:
                fotos.append((bruto, m.group(1)))
    nome = text.texto(dado.get("loja"), 60)
    cat = dado.get("categoria") if dado.get("categoria") in settings.CATEGORIAS and dado.get("categoria") != "online" else "mercados"
    if not fotos or not nome:
        return None
    job = assistant_files._nova_leitura()
    threading.Thread(target=ler_encarte_fotos, args=(job, fotos, {"nome": nome, "site": None, "categoria": cat}), daemon=True).start()
    return job


# A foto de uma nota ou cupom de compra, lida pela IA daqui: a loja, o dia, o total e o preço de cada item. A foto não fica guardada; o
# total, a loja e o dia entram no registro de gastos; o CorrerIA lança o gasto no GerencIA e anota os itens da lista com o comprei. Sem CPF,
# nome ou endereço: o pedido manda deixar de fora, e a saída não tem campo.
def instrucoes_nota(dica="", n=1):
    return (("A imagem em anexo é uma nota ou cupom de compra (NFC-e, cupom fiscal ou recibo de loja). Leia só o que está escrito nela, "
             if n == 1 else
             f"As {n} imagens em anexo são partes de uma nota ou cupom de compra (NFC-e, cupom fiscal ou recibo de loja), ou de mais de uma: "
             "leia todas e junte os itens, sem repetir o que aparece em duas; o total é a soma das notas, e a loja fica vazia se forem "
             "lojas diferentes. Leia só o que está escrito nelas, ")
            + "sem inventar. Devolva JSON: {\"loja\": o nome da loja, \"data\": \"AAAA-MM-DD\" ou \"\", \"total\": o total pago (número), "
            "\"itens\": [{\"produto\": o nome do produto por extenso quando der para entender a abreviação, \"quantidade\": número, "
            "\"preco\": o total daquele item (número)}]}. Não devolva CPF, nome de pessoa, endereço nem número de cartão. "
            "Se a imagem não é uma nota de compra, devolva {\"itens\": []}."
            + (f" A pessoa disse: {dica}" if dica else ""))
