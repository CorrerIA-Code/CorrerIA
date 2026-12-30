"""As escolhas do quadro: conferir, limpar, aplicar e mudar."""

import re
import secrets
from data import tables
from integrations import photo_album
from board import catalog
from board import house
from board import pages
from shared import house_numbers
from shared.text import fold_keep_spaces


def clear(q):
    """O quadro guardado, sempre inteiro (as prontas existem sempre, uma vez cada; o que não vale sai calado)."""
    q = q if isinstance(q, dict) else {}
    all_lists, seen_items = [], set()
    for l in q.get("listas") if isinstance(q.get("listas"), list) else []:
        if not isinstance(l, dict) or len(all_lists) >= catalog.MAX_LIST_COUNT:
            continue
        ready = l.get("pronta") if l.get("pronta") in dict(catalog.READY_LIST) or l.get("pronta") in catalog.MODEL else ""
        lid = ready or str(l.get("id") or "")
        if not re.match(r"^[a-z0-9_]{1,16}$", lid) or lid in seen_items or (not ready and (lid in dict(catalog.READY_LIST) or lid in catalog.MODEL)):
            continue
        sens, ceiling = [], 0 if catalog.without_sensors(ready) else catalog.MAX_READY if ready else catalog.MAX_SENSORS
        for s in l.get("sensores") if isinstance(l.get("sensores"), list) else []:
            s = {"id": s} if isinstance(s, str) else s
            if isinstance(s, dict) and catalog.ID_RE.match(str(s.get("id") or "")) and (not ready or s["id"].startswith("sensor.")) \
                    and len(sens) < ceiling and all(x["id"] != s["id"] for x in sens):
                name = " ".join(str(s.get("nome") or "").split())[:catalog.MAX_NAME]
                sens.append({"id": s["id"], **({"nome": name} if name else {})})
        folder = ready == "fotos" and l.get("origem") == "pasta"  # As fotos vêm da pasta da casa (photos.py)
        try:  # Do Google Fotos, o quadro é o link do álbum; sem ele, não há quadro
            album = photo_album.clean_link(l.get("album")) if ready == "fotos" else ""
        except ValueError:
            if not folder:
                continue
            album = ""
        name = dict(catalog.READY_LIST)[ready] if ready in dict(catalog.READY_LIST) else catalog.MODEL[ready][1] if ready else " ".join(str(l.get("nome") or "").split())[:catalog.MAX_NAME]
        if not name:
            continue
        seen_items.add(lid)
        block = catalog.block_of(l.get("bloco"), ready)
        # O estilo e as colunas, só quando diferentes dos de início da lista
        est, col = catalog.style_of(l) if ready not in catalog.NO_STYLE else ("linhas", 1)
        default_value = catalog.style_of({"pronta": ready})
        shape = {**({"estilo": est} if est != default_value[0] else {}), **({"colunas": col} if col != catalog.style_of({"pronta": ready, "estilo": est})[1] else {})}
        if ready == "placar" and l.get("tamanho") == "compacto":
            shape["tamanho"] = "compacto"
        if catalog.visit_disappears(l) != (ready in catalog.VISIT_DISAPPEARS):  # Só o que a pessoa mudou
            shape["some_visita"] = catalog.visit_disappears(l)
        limits = catalog.valid_limits(ready, l.get("limites"))
        copies = photo_album.how_many(l.get("quantas")) if ready == "fotos" else photo_album.HOW_MANY.start  # As fotos do álbum; só a escolha diferente da de início
        all_lists.append({"id": lid, "nome": name, **({"pronta": ready} if ready else {}), "bloco": block, "ligada": l.get("ligada") is not False, "sensores": sens, **({"album": album} if album else {}), **({"origem": "pasta"} if folder else {}), **({"quantas": copies} if copies != photo_album.HOW_MANY.start else {}), **({"limites": limits} if limits else {}), **shape})
    new_item = not isinstance(q.get("listas"), list)
    for p, n in catalog.READY_LIST:
        if p not in seen_items:  # A pronta nova chega desligada numa casa que já tinha o quadro
            all_lists.append(catalog._ready(p, n, new_item or p != "tempo"))  # Acontecendo agora, em toda casa (DESLIGADAS, no _ready)
    # O tempo de cada bloco, também pelos nomes antigos: segundos (o de baixo da esquerda) e segundos_meio (o de baixo do meio)
    t = q.get("trocas") if isinstance(q.get("trocas"), dict) else {}
    before = {"esq_baixo": q.get("segundos"), "meio_baixo": q.get("segundos_meio")}
    swaps = {b: t[b] if catalog.is_sec_ok(t.get(b)) else before[b] if catalog.is_sec_ok(before.get(b)) else 60 for b in catalog.BLOCKS}
    return {"ligado": q.get("ligado") is not False, "trocas": swaps, "listas": all_lists}


def check(q):
    """O quadro que a tela manda: ValueError diz o que não vale (o limpar tiraria calado)."""
    if not isinstance(q, dict):
        raise ValueError("O quadro veio num formato que não vale.")
    t = q.get("trocas", {})
    durations = [q[k] for k in ("segundos", "segundos_meio") if k in q] + (list(t.values()) if isinstance(t, dict) else [None])
    if any(not catalog.is_sec_ok(v) for v in durations) or (isinstance(t, dict) and any(b not in catalog.BLOCKS for b in t)):
        raise ValueError(f"O tempo vai de {catalog.MIN_SEC} segundos a {catalog.MAX_SEC // 60} minutos.")
    all_lists = q.get("listas")
    if not isinstance(all_lists, list) or len(all_lists) > catalog.MAX_LIST_COUNT:
        raise ValueError(f"Até {catalog.MAX_LIST_COUNT} listas.")
    names = set()
    for l in all_lists:
        if not isinstance(l, dict):
            raise ValueError("Uma lista veio num formato que não vale.")
        if "bloco" in l and l["bloco"] not in catalog.BLOCKS and l["bloco"] not in catalog.OLD_BLOCK:
            raise ValueError("Cada lista fica num dos nove blocos da Tela cheia.")
        if "estilo" in l and l["estilo"] not in catalog.STYLES:
            raise ValueError("Como mostrar: próprio, linhas ou cartões.")
        if "colunas" in l and (l["colunas"] not in catalog.COLUMNS or isinstance(l["colunas"], bool)):
            raise ValueError("Colunas: 1, 2 ou 3.")
        if "tamanho" in l and l["tamanho"] not in catalog.SIZES:
            raise ValueError("Tamanho: conforto ou compacto.")
        if "some_visita" in l and not isinstance(l["some_visita"], bool):
            raise ValueError("Esconder com visita liga ou desliga.")
        if l.get("pronta") and not isinstance(l["pronta"], str):  # pode vir um número ou uma lista
            raise ValueError("Esse quadro pronto não existe.")
        if l.get("pronta") == "fotos" and l.get("origem") != "pasta":
            photo_album.clean_link(l.get("album"))
        if "quantas" in l and house_numbers.valid(photo_album.HOW_MANY, l["quantas"]) is None:
            raise ValueError("Quantas fotos copiar: " + house_numbers.range_text(photo_album.HOW_MANY))
        if "limites" in l:
            catalog.check_limits(l["limites"], tables.limits())
        if l.get("pronta") in catalog.MODEL:  # Um quadro pronto não tem sensores
            continue
        if l.get("pronta"):
            # A pronta também escolhe os sensores (nenhum: todos os de potência, sozinha)
            sens = l.get("sensores", [])
            if not isinstance(sens, list) or len(sens) > catalog.MAX_READY:
                raise ValueError(f"Até {catalog.MAX_READY} sensores numa lista pronta.")
            for s in sens:
                sid = s if isinstance(s, str) else (s or {}).get("id") if isinstance(s, dict) else None
                if not catalog.ID_RE.match(str(sid or "")) or not str(sid).startswith("sensor."):
                    raise ValueError("Numa lista pronta, só sensores de potência do Home Assistant.")
            continue
        name = catalog._name(l.get("nome"), "Dê um nome ao quadro.")
        if fold_keep_spaces(name) in names:
            raise ValueError(f"Já há uma lista «{name}».")
        names.add(fold_keep_spaces(name))
        sens = l.get("sensores")
        if not isinstance(sens, list) or not sens:
            raise ValueError(f"Escolha pelo menos um sensor para «{name}».")
        if len(sens) > catalog.MAX_SENSORS:
            raise ValueError(f"Até {catalog.MAX_SENSORS} sensores em cada lista.")
        for s in sens:
            sid = s if isinstance(s, str) else (s or {}).get("id") if isinstance(s, dict) else None
            if not catalog.ID_RE.match(str(sid or "")):
                raise ValueError("Um dos sensores não é um sensor do Home Assistant.")
    return clear(q)


def apply(q, m):
    """Só o que mudou na tela, aplicado na lista de agora: a lista inteira que a tela guardou apagaria o quadro que outra acabou de criar.
    m: ligado; trocas {bloco: segundos}; ligada {código: à vista?}; lista (a que se salvou: no lugar da de mesmo código ou no fim);
    apagar (o código); mover (o código) para (o código de quem estava ali), depois dele ou antes. ValueError diz o que não vale."""
    q = clear(q)
    if not isinstance(m, dict) or not isinstance(m.get("lista", {}), dict):
        raise ValueError("O quadro veio num formato que não vale.")
    where = lambda i: next((l for l in q["listas"] if l["id"] == i), None)
    if "ligado" in m:
        q["ligado"] = m["ligado"] is True
    if "trocas" in m:
        q["trocas"] = {**q["trocas"], **m["trocas"]} if isinstance(m["trocas"], dict) else None
    for i, v in m["ligada"].items() if isinstance(m.get("ligada"), dict) else ():
        if where(i):
            where(i)["ligada"] = v is True
    if "lista" in m:
        new_one, current = m["lista"], where(m["lista"].get("id"))
        if current:  # sem a chave na janela, fica a de agora
            q["listas"][q["listas"].index(current)] = {"ligada": current["ligada"], **new_one}
        else:
            q["listas"].append(new_one)
    if "apagar" in m:
        q["listas"] = [l for l in q["listas"] if l["id"] != m["apagar"]]
    a, b = where(m.get("mover")), where(m.get("para"))
    if a and b and a is not b:
        q["listas"].remove(a)
        q["listas"].insert(q["listas"].index(b) + (m.get("depois") is True), a)
    return check(q)


def new_item_id():
    return "q" + secrets.token_hex(3)


def _name_of(s):
    return str((s.get("attributes") or {}).get("friendly_name") or s.get("entity_id") or "")


def do_change(q, args, states):
    """correria_mudar_quadro: cria, muda ou apaga uma lista (ou liga e desliga o quadro, ou muda o tempo). Devolve (quadro, texto)."""
    q = clear(q)
    done = []
    if "ligado" in args:
        q["ligado"] = args["ligado"] is True
        done.append("quadro ligado" if q["ligado"] else "quadro desligado")
    # O tempo de um bloco (segundos com o bloco; sem ele, o de baixo da esquerda; segundos_meio, o de baixo do meio)
    target = catalog.OLD_BLOCK.get(args.get("bloco"), args.get("bloco"))
    for k, b in (("segundos", target if target in catalog.BLOCKS else "esq_baixo"), ("segundos_meio", "meio_baixo")):
        if k in args:
            if not catalog.is_sec_ok(args[k]):
                raise ValueError(f"{k}: de {catalog.MIN_SEC} a {catalog.MAX_SEC} segundos.")
            q["trocas"][b] = args[k]
            done.append(f"o bloco «{catalog.BLOCK_NAME[b]}» troca a cada {catalog.time_txt(args[k])}")
    name = " ".join(str(args.get("lista") or "").split())
    if name:
        current = next((l for l in q["listas"] if fold_keep_spaces(l["nome"]) == fold_keep_spaces(name) or l["id"] == name), None)
        if args.get("apagar") is True:
            if not current:
                raise ValueError(f"Não há a lista «{name}».")
            if current.get("pronta") in dict(catalog.READY_LIST):
                raise ValueError("Uma lista pronta não se apaga: mande ligada false para tirar do quadro.")
            q["listas"].remove(current)
            done.append(f"lista «{current['nome']}» apagada")
        else:
            # Um quadro pronto (MODELOS) se adiciona pelo nome dele, sem sensores
            m = None if current else next((m for m in catalog.BOARD_MODELS if fold_keep_spaces(m[1]) == fold_keep_spaces(name) or m[0] == fold_keep_spaces(name)), None)
            if m:
                if len(q["listas"]) >= catalog.MAX_LIST_COUNT:
                    raise ValueError(f"Já há {catalog.MAX_LIST_COUNT} listas.")
                if m[0] == "fotos" and not args.get("album") and args.get("fotos_de") != "pasta":
                    raise ValueError("Falta dizer de onde vêm as fotos. Pergunte à pessoa: o link compartilhado de um álbum do Google Fotos (album) ou a pasta da casa (fotos_de pasta).")
                current = {"id": m[0], "nome": m[1], "pronta": m[0], "bloco": "esq_baixo", "ligada": True, "sensores": []}
                q["listas"].append(current)
                done.append(f"quadro pronto «{m[1]}» adicionado")
            if not current:
                if not args.get("sensores") or args.get("automatico") is True:
                    raise ValueError(f"Não há a lista «{name}». Para criar, mande os sensores dela.")
                if len(q["listas"]) >= catalog.MAX_LIST_COUNT:
                    raise ValueError(f"Já há {catalog.MAX_LIST_COUNT} listas.")
                current = {"id": new_item_id(), "nome": catalog._name(name, "Falta o nome."), "ligada": True, "sensores": []}
                q["listas"].append(current)
                done.append(f"lista «{current['nome']}» criada")
            if catalog.without_sensors(current.get("pronta")) and ("sensores" in args or args.get("automatico") is True):
                raise ValueError(f"O {current['nome']} não tem sensores: só muda de bloco (bloco), liga e desliga.")
            if args.get("automatico") is True:  # A pronta volta a somar todos os sensores de potência
                if not current.get("pronta"):
                    raise ValueError("automatico vale só nas listas prontas (Energia agora, Energia por cômodo).")
                current["sensores"] = []
                done.append(f"«{current['nome']}» com todos os sensores de potência")
            elif "sensores" in args:
                ready, ceiling = bool(current.get("pronta")), catalog.MAX_READY if current.get("pronta") else catalog.MAX_SENSORS
                ids = []
                for v in args["sensores"] if isinstance(args["sensores"], list) else []:
                    sid = pages.find_sensor(v, [e for e in states if isinstance(e, dict) and house._is_power(e)] if ready else states)
                    if sid not in ids:
                        ids.append(sid)
                if not ids or len(ids) > ceiling:
                    raise ValueError(f"De 1 a {ceiling} sensores.")
                before = {s["id"]: s for s in current["sensores"]}
                current["sensores"] = [before.get(i, {"id": i}) for i in ids]
                done.append(f"«{current['nome']}» com {len(ids)} sensor{'es' if len(ids) != 1 else ''}")
            if "novo_nome" in args:
                if current.get("pronta"):
                    raise ValueError("Uma lista pronta não muda de nome.")
                new_item = catalog._name(args["novo_nome"], "novo_nome vazio.")
                if any(l is not current and fold_keep_spaces(l["nome"]) == fold_keep_spaces(new_item) for l in q["listas"]):
                    raise ValueError(f"Já há uma lista «{new_item}».")
                current["nome"] = new_item
                done.append(f"agora se chama «{new_item}»")
            if "bloco" in args:
                if target not in catalog.BLOCKS:
                    raise ValueError(f"bloco: {', '.join(catalog.BLOCKS)}.")
                current["bloco"] = target
                done.append(f"«{current['nome']}» no bloco «{catalog.BLOCK_NAME[target]}»")
            if "ligada" in args:
                current["ligada"] = args["ligada"] is True
                done.append(f"«{current['nome']}» {'ligada' if current['ligada'] else 'desligada'}")
            if "estilo" in args or "colunas" in args:  # Como mostrar e em quantas colunas
                if current.get("pronta") in catalog.NO_STYLE:
                    raise ValueError(f"O {current['nome']} tem o desenho dele: não muda o jeito de mostrar.")
                if "estilo" in args:
                    if args["estilo"] not in catalog.STYLES:
                        raise ValueError("estilo: proprio, linhas ou cartoes.")
                    if args["estilo"] == "proprio" and current.get("pronta") not in catalog.VIS:
                        raise ValueError(f"O {current['nome']} não tem um desenho próprio: linhas ou cartoes.")
                    current["estilo"] = args["estilo"]
                    current.pop("colunas", None) if "colunas" not in args else None
                if "colunas" in args:
                    if args["colunas"] not in catalog.COLUMNS or isinstance(args["colunas"], bool):
                        raise ValueError("colunas: 1, 2 ou 3.")
                    current["colunas"] = args["colunas"]
                e, c = catalog.style_of(current)
                done.append(f"«{current['nome']}» no desenho próprio" if e == "proprio" else f"«{current['nome']}» em {'cartões' if e == 'cartoes' else 'linhas'}, {c} coluna{'s' if c > 1 else ''}")
            if "tamanho" in args:  # O Placar compacto ou confortável
                if current.get("pronta") != "placar":
                    raise ValueError("tamanho vale só no Placar.")
                if args["tamanho"] not in catalog.SIZES:
                    raise ValueError("tamanho: conforto ou compacto.")
                current["tamanho"] = args["tamanho"]
                done.append(f"«{current['nome']}» {'compacto' if args['tamanho'] == 'compacto' else 'confortável'}")
            if "album" in args:  # O link nunca volta para a IA
                if current.get("pronta") != "fotos":
                    raise ValueError("album vale só no quadro Fotos.")
                current["album"] = photo_album.clean_link(args["album"])
                current.pop("origem", None)
                done.append(f"«{current['nome']}» com o álbum do link")
            if "fotos_de" in args and "album" not in args:
                if current.get("pronta") != "fotos" or args["fotos_de"] not in ("google", "pasta"):
                    raise ValueError("fotos_de vale só no quadro Fotos: google ou pasta.")
                if args["fotos_de"] == "google" and not current.get("album"):
                    raise ValueError("Falta o album: o link compartilhado do álbum do Google Fotos. Peça à pessoa.")
                current.pop("origem", None)
                if args["fotos_de"] == "pasta":
                    current["origem"] = "pasta"
                done.append(f"«{current['nome']}» com {'as fotos da pasta da casa' if args['fotos_de'] == 'pasta' else 'o álbum do Google Fotos'}")
            if "fotos_quantas" in args:  # Do álbum do Google Fotos; 0 são todas
                if current.get("pronta") != "fotos":
                    raise ValueError("fotos_quantas vale só no quadro Fotos.")
                done.append(f"«{current['nome']}»: " + house_numbers.change({"quantas": photo_album.HOW_MANY}, current, "quantas", args["fotos_quantas"]).rstrip("."))
            if "limites" in args:  # null num limite volta ao da tabela
                fields = catalog.LIMITS.get(current.get("pronta"))
                if not fields or not isinstance(args["limites"], dict) or any(k not in fields for k in args["limites"]):
                    raise ValueError("limites vale só no Ar da casa (co2_bom, co2_medio, pm25_bom, pm25_medio) e no Plantas (terra_seca).")
                own = {k: v for k, v in {**current.get("limites", {}), **args["limites"]}.items() if v is not None}
                catalog.check_limits(own, tables.limits())
                current["limites"] = own
                done.append(f"«{current['nome']}»: " + ", ".join(f"{fields[k][0]} {tables.limits(own)[k]}" for k in args["limites"]))
            if "some_com_visita" in args:
                current["some_visita"] = args["some_com_visita"] is True
                done.append(f"«{current['nome']}» {'sai' if current['some_visita'] else 'fica'} com a visita")
    elif any(k in args for k in ("sensores", "novo_nome", "ligada", "apagar", "automatico", "estilo", "colunas", "tamanho", "album", "fotos_de", "fotos_quantas", "limites", "some_com_visita")) or ("bloco" in args and "segundos" not in args):
        raise ValueError("Falta a lista (o nome dela).")
    if not done:
        raise ValueError("Nada a mudar: mande ligado, segundos (com o bloco) ou uma lista (com sensores, automatico, bloco, novo_nome, ligada ou apagar).")
    return clear(q), "Quadro: " + "; ".join(done) + "."
