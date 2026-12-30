"""As escolhas do quadro: conferir, limpar, aplicar e mudar."""

import re
import secrets
from data import tables
from integrations import photo_album
from integrations.house_assist import dobrar
from board import catalog
from board import house
from board import pages


def limpar(q):
    """O quadro guardado, sempre inteiro (as prontas existem sempre, uma vez cada; o que não vale sai calado)."""
    q = q if isinstance(q, dict) else {}
    listas, vistos = [], set()
    for l in q.get("listas") if isinstance(q.get("listas"), list) else []:
        if not isinstance(l, dict) or len(listas) >= catalog.MAX_LISTAS:
            continue
        pronta = l.get("pronta") if l.get("pronta") in dict(catalog.PRONTAS) or l.get("pronta") in catalog.MODELO else ""
        lid = pronta or str(l.get("id") or "")
        if not re.match(r"^[a-z0-9_]{1,16}$", lid) or lid in vistos or (not pronta and (lid in dict(catalog.PRONTAS) or lid in catalog.MODELO)):
            continue
        sens, teto = [], 0 if catalog.sem_sensores(pronta) else catalog.MAX_PRONTA if pronta else catalog.MAX_SENSORES
        for s in l.get("sensores") if isinstance(l.get("sensores"), list) else []:
            s = {"id": s} if isinstance(s, str) else s
            if isinstance(s, dict) and catalog.ID_RE.match(str(s.get("id") or "")) and (not pronta or s["id"].startswith("sensor.")) \
                    and len(sens) < teto and all(x["id"] != s["id"] for x in sens):
                nome = " ".join(str(s.get("nome") or "").split())[:catalog.MAX_NOME]
                sens.append({"id": s["id"], **({"nome": nome} if nome else {})})
        folder = pronta == "fotos" and l.get("origem") == "pasta"  # As fotos vêm da pasta da casa (photos.py)
        try:  # Do Google Fotos, o quadro é o link do álbum; sem ele, não há quadro
            album = photo_album.limpar_link(l.get("album")) if pronta == "fotos" else ""
        except ValueError:
            if not folder:
                continue
            album = ""
        nome = dict(catalog.PRONTAS)[pronta] if pronta in dict(catalog.PRONTAS) else catalog.MODELO[pronta][1] if pronta else " ".join(str(l.get("nome") or "").split())[:catalog.MAX_NOME]
        if not nome:
            continue
        vistos.add(lid)
        bloco = catalog.bloco_de(l.get("bloco"), pronta)
        # O estilo e as colunas, só quando diferentes dos de início da lista
        est, col = catalog.estilo_de(l) if pronta not in catalog.SEM_ESTILO else ("linhas", 1)
        padrao = catalog.estilo_de({"pronta": pronta})
        forma = {**({"estilo": est} if est != padrao[0] else {}), **({"colunas": col} if col != catalog.estilo_de({"pronta": pronta, "estilo": est})[1] else {})}
        if pronta == "placar" and l.get("tamanho") == "compacto":
            forma["tamanho"] = "compacto"
        if catalog.some_visita(l) != (pronta in catalog.SOME_VISITA):  # Só o que a pessoa mudou
            forma["some_visita"] = catalog.some_visita(l)
        limites = catalog.valid_limits(pronta, l.get("limites"))
        listas.append({"id": lid, "nome": nome, **({"pronta": pronta} if pronta else {}), "bloco": bloco, "ligada": l.get("ligada") is not False, "sensores": sens, **({"album": album} if album else {}), **({"origem": "pasta"} if folder else {}), **({"limites": limites} if limites else {}), **forma})
    novo = not isinstance(q.get("listas"), list)
    for p, n in catalog.PRONTAS:
        if p not in vistos:  # A pronta nova chega desligada numa casa que já tinha o quadro
            listas.append(catalog._pronta(p, n, novo or p != "tempo"))  # Acontecendo agora, em toda casa (DESLIGADAS, no _pronta)
    # O tempo de cada bloco, também pelos nomes antigos: segundos (o de baixo da esquerda) e segundos_meio (o de baixo do meio)
    t = q.get("trocas") if isinstance(q.get("trocas"), dict) else {}
    antes = {"esq_baixo": q.get("segundos"), "meio_baixo": q.get("segundos_meio")}
    trocas = {b: t[b] if catalog.seg_ok(t.get(b)) else antes[b] if catalog.seg_ok(antes.get(b)) else 60 for b in catalog.BLOCOS}
    return {"ligado": q.get("ligado") is not False, "trocas": trocas, "listas": listas}


def conferir(q):
    """O quadro que a tela manda: ValueError diz o que não vale (o limpar tiraria calado)."""
    if not isinstance(q, dict):
        raise ValueError("O quadro veio num formato que não vale.")
    t = q.get("trocas", {})
    tempos = [q[k] for k in ("segundos", "segundos_meio") if k in q] + (list(t.values()) if isinstance(t, dict) else [None])
    if any(not catalog.seg_ok(v) for v in tempos) or (isinstance(t, dict) and any(b not in catalog.BLOCOS for b in t)):
        raise ValueError(f"O tempo vai de {catalog.MIN_SEG} segundos a {catalog.MAX_SEG // 60} minutos.")
    listas = q.get("listas")
    if not isinstance(listas, list) or len(listas) > catalog.MAX_LISTAS:
        raise ValueError(f"Até {catalog.MAX_LISTAS} listas.")
    nomes = set()
    for l in listas:
        if not isinstance(l, dict):
            raise ValueError("Uma lista veio num formato que não vale.")
        if "bloco" in l and l["bloco"] not in catalog.BLOCOS and l["bloco"] not in catalog.BLOCO_ANTIGO:
            raise ValueError("Cada lista fica num dos nove blocos da Tela cheia.")
        if "estilo" in l and l["estilo"] not in catalog.ESTILOS:
            raise ValueError("Como mostrar: próprio, linhas ou cartões.")
        if "colunas" in l and (l["colunas"] not in catalog.COLUNAS or isinstance(l["colunas"], bool)):
            raise ValueError("Colunas: 1, 2 ou 3.")
        if "tamanho" in l and l["tamanho"] not in catalog.TAMANHOS:
            raise ValueError("Tamanho: conforto ou compacto.")
        if "some_visita" in l and not isinstance(l["some_visita"], bool):
            raise ValueError("Esconder com visita liga ou desliga.")
        if l.get("pronta") and not isinstance(l["pronta"], str):  # pode vir um número ou uma lista
            raise ValueError("Esse quadro pronto não existe.")
        if l.get("pronta") == "fotos" and l.get("origem") != "pasta":
            photo_album.limpar_link(l.get("album"))
        if "limites" in l:
            catalog.check_limits(l["limites"], tables.limits())
        if l.get("pronta") in catalog.MODELO:  # Um quadro pronto não tem sensores
            continue
        if l.get("pronta"):
            # A pronta também escolhe os sensores (nenhum: todos os de potência, sozinha)
            sens = l.get("sensores", [])
            if not isinstance(sens, list) or len(sens) > catalog.MAX_PRONTA:
                raise ValueError(f"Até {catalog.MAX_PRONTA} sensores numa lista pronta.")
            for s in sens:
                sid = s if isinstance(s, str) else (s or {}).get("id") if isinstance(s, dict) else None
                if not catalog.ID_RE.match(str(sid or "")) or not str(sid).startswith("sensor."):
                    raise ValueError("Numa lista pronta, só sensores de potência do Home Assistant.")
            continue
        nome = catalog._nome(l.get("nome"), "Dê um nome ao quadro.")
        if dobrar(nome) in nomes:
            raise ValueError(f"Já há uma lista «{nome}».")
        nomes.add(dobrar(nome))
        sens = l.get("sensores")
        if not isinstance(sens, list) or not sens:
            raise ValueError(f"Escolha pelo menos um sensor para «{nome}».")
        if len(sens) > catalog.MAX_SENSORES:
            raise ValueError(f"Até {catalog.MAX_SENSORES} sensores em cada lista.")
        for s in sens:
            sid = s if isinstance(s, str) else (s or {}).get("id") if isinstance(s, dict) else None
            if not catalog.ID_RE.match(str(sid or "")):
                raise ValueError("Um dos sensores não é um sensor do Home Assistant.")
    return limpar(q)


def aplicar(q, m):
    """Só o que mudou na tela, aplicado na lista de agora: a lista inteira que a tela guardou apagaria o quadro que outra acabou de criar.
    m: ligado; trocas {bloco: segundos}; ligada {código: à vista?}; lista (a que se salvou: no lugar da de mesmo código ou no fim);
    apagar (o código); mover (o código) para (o código de quem estava ali), depois dele ou antes. ValueError diz o que não vale."""
    q = limpar(q)
    if not isinstance(m, dict) or not isinstance(m.get("lista", {}), dict):
        raise ValueError("O quadro veio num formato que não vale.")
    onde = lambda i: next((l for l in q["listas"] if l["id"] == i), None)
    if "ligado" in m:
        q["ligado"] = m["ligado"] is True
    if "trocas" in m:
        q["trocas"] = {**q["trocas"], **m["trocas"]} if isinstance(m["trocas"], dict) else None
    for i, v in m["ligada"].items() if isinstance(m.get("ligada"), dict) else ():
        if onde(i):
            onde(i)["ligada"] = v is True
    if "lista" in m:
        nova, atual = m["lista"], onde(m["lista"].get("id"))
        if atual:  # sem a chave na janela, fica a de agora
            q["listas"][q["listas"].index(atual)] = {"ligada": atual["ligada"], **nova}
        else:
            q["listas"].append(nova)
    if "apagar" in m:
        q["listas"] = [l for l in q["listas"] if l["id"] != m["apagar"]]
    a, b = onde(m.get("mover")), onde(m.get("para"))
    if a and b and a is not b:
        q["listas"].remove(a)
        q["listas"].insert(q["listas"].index(b) + (m.get("depois") is True), a)
    return conferir(q)


def novo_id():
    return "q" + secrets.token_hex(3)


def _nome_de(s):
    return str((s.get("attributes") or {}).get("friendly_name") or s.get("entity_id") or "")


def mudar(q, args, estados):
    """correria_mudar_quadro: cria, muda ou apaga uma lista (ou liga e desliga o quadro, ou muda o tempo). Devolve (quadro, texto)."""
    q = limpar(q)
    feito = []
    if "ligado" in args:
        q["ligado"] = args["ligado"] is True
        feito.append("quadro ligado" if q["ligado"] else "quadro desligado")
    # O tempo de um bloco (segundos com o bloco; sem ele, o de baixo da esquerda; segundos_meio, o de baixo do meio)
    alvo = catalog.BLOCO_ANTIGO.get(args.get("bloco"), args.get("bloco"))
    for k, b in (("segundos", alvo if alvo in catalog.BLOCOS else "esq_baixo"), ("segundos_meio", "meio_baixo")):
        if k in args:
            if not catalog.seg_ok(args[k]):
                raise ValueError(f"{k}: de {catalog.MIN_SEG} a {catalog.MAX_SEG} segundos.")
            q["trocas"][b] = args[k]
            feito.append(f"o bloco «{catalog.NOME_BLOCO[b]}» troca a cada {catalog.tempo_txt(args[k])}")
    nome = " ".join(str(args.get("lista") or "").split())
    if nome:
        atual = next((l for l in q["listas"] if dobrar(l["nome"]) == dobrar(nome) or l["id"] == nome), None)
        if args.get("apagar") is True:
            if not atual:
                raise ValueError(f"Não há a lista «{nome}».")
            if atual.get("pronta") in dict(catalog.PRONTAS):
                raise ValueError("Uma lista pronta não se apaga: mande ligada false para tirar do quadro.")
            q["listas"].remove(atual)
            feito.append(f"lista «{atual['nome']}» apagada")
        else:
            # Um quadro pronto (MODELOS) se adiciona pelo nome dele, sem sensores
            m = None if atual else next((m for m in catalog.MODELOS_DO_QUADRO if dobrar(m[1]) == dobrar(nome) or m[0] == dobrar(nome)), None)
            if m:
                if len(q["listas"]) >= catalog.MAX_LISTAS:
                    raise ValueError(f"Já há {catalog.MAX_LISTAS} listas.")
                if m[0] == "fotos" and not args.get("album") and args.get("fotos_de") != "pasta":
                    raise ValueError("Falta dizer de onde vêm as fotos. Pergunte à pessoa: o link compartilhado de um álbum do Google Fotos (album) ou a pasta da casa (fotos_de pasta).")
                atual = {"id": m[0], "nome": m[1], "pronta": m[0], "bloco": "esq_baixo", "ligada": True, "sensores": []}
                q["listas"].append(atual)
                feito.append(f"quadro pronto «{m[1]}» adicionado")
            if not atual:
                if not args.get("sensores") or args.get("automatico") is True:
                    raise ValueError(f"Não há a lista «{nome}». Para criar, mande os sensores dela.")
                if len(q["listas"]) >= catalog.MAX_LISTAS:
                    raise ValueError(f"Já há {catalog.MAX_LISTAS} listas.")
                atual = {"id": novo_id(), "nome": catalog._nome(nome, "Falta o nome."), "ligada": True, "sensores": []}
                q["listas"].append(atual)
                feito.append(f"lista «{atual['nome']}» criada")
            if catalog.sem_sensores(atual.get("pronta")) and ("sensores" in args or args.get("automatico") is True):
                raise ValueError(f"O {atual['nome']} não tem sensores: só muda de bloco (bloco), liga e desliga.")
            if args.get("automatico") is True:  # A pronta volta a somar todos os sensores de potência
                if not atual.get("pronta"):
                    raise ValueError("automatico vale só nas listas prontas (Energia agora, Energia por cômodo).")
                atual["sensores"] = []
                feito.append(f"«{atual['nome']}» com todos os sensores de potência")
            elif "sensores" in args:
                pronta, teto = bool(atual.get("pronta")), catalog.MAX_PRONTA if atual.get("pronta") else catalog.MAX_SENSORES
                ids = []
                for v in args["sensores"] if isinstance(args["sensores"], list) else []:
                    sid = pages.achar_sensor(v, [e for e in estados if isinstance(e, dict) and house._de_potencia(e)] if pronta else estados)
                    if sid not in ids:
                        ids.append(sid)
                if not ids or len(ids) > teto:
                    raise ValueError(f"De 1 a {teto} sensores.")
                antes = {s["id"]: s for s in atual["sensores"]}
                atual["sensores"] = [antes.get(i, {"id": i}) for i in ids]
                feito.append(f"«{atual['nome']}» com {len(ids)} sensor{'es' if len(ids) != 1 else ''}")
            if "novo_nome" in args:
                if atual.get("pronta"):
                    raise ValueError("Uma lista pronta não muda de nome.")
                novo = catalog._nome(args["novo_nome"], "novo_nome vazio.")
                if any(l is not atual and dobrar(l["nome"]) == dobrar(novo) for l in q["listas"]):
                    raise ValueError(f"Já há uma lista «{novo}».")
                atual["nome"] = novo
                feito.append(f"agora se chama «{novo}»")
            if "bloco" in args:
                if alvo not in catalog.BLOCOS:
                    raise ValueError(f"bloco: {', '.join(catalog.BLOCOS)}.")
                atual["bloco"] = alvo
                feito.append(f"«{atual['nome']}» no bloco «{catalog.NOME_BLOCO[alvo]}»")
            if "ligada" in args:
                atual["ligada"] = args["ligada"] is True
                feito.append(f"«{atual['nome']}» {'ligada' if atual['ligada'] else 'desligada'}")
            if "estilo" in args or "colunas" in args:  # Como mostrar e em quantas colunas
                if atual.get("pronta") in catalog.SEM_ESTILO:
                    raise ValueError(f"O {atual['nome']} tem o desenho dele: não muda o jeito de mostrar.")
                if "estilo" in args:
                    if args["estilo"] not in catalog.ESTILOS:
                        raise ValueError("estilo: proprio, linhas ou cartoes.")
                    if args["estilo"] == "proprio" and atual.get("pronta") not in catalog.VIS:
                        raise ValueError(f"O {atual['nome']} não tem um desenho próprio: linhas ou cartoes.")
                    atual["estilo"] = args["estilo"]
                    atual.pop("colunas", None) if "colunas" not in args else None
                if "colunas" in args:
                    if args["colunas"] not in catalog.COLUNAS or isinstance(args["colunas"], bool):
                        raise ValueError("colunas: 1, 2 ou 3.")
                    atual["colunas"] = args["colunas"]
                e, c = catalog.estilo_de(atual)
                feito.append(f"«{atual['nome']}» no desenho próprio" if e == "proprio" else f"«{atual['nome']}» em {'cartões' if e == 'cartoes' else 'linhas'}, {c} coluna{'s' if c > 1 else ''}")
            if "tamanho" in args:  # O Placar compacto ou confortável
                if atual.get("pronta") != "placar":
                    raise ValueError("tamanho vale só no Placar.")
                if args["tamanho"] not in catalog.TAMANHOS:
                    raise ValueError("tamanho: conforto ou compacto.")
                atual["tamanho"] = args["tamanho"]
                feito.append(f"«{atual['nome']}» {'compacto' if args['tamanho'] == 'compacto' else 'confortável'}")
            if "album" in args:  # O link nunca volta para a IA
                if atual.get("pronta") != "fotos":
                    raise ValueError("album vale só no quadro Fotos.")
                atual["album"] = photo_album.limpar_link(args["album"])
                atual.pop("origem", None)
                feito.append(f"«{atual['nome']}» com o álbum do link")
            if "fotos_de" in args and "album" not in args:
                if atual.get("pronta") != "fotos" or args["fotos_de"] not in ("google", "pasta"):
                    raise ValueError("fotos_de vale só no quadro Fotos: google ou pasta.")
                if args["fotos_de"] == "google" and not atual.get("album"):
                    raise ValueError("Falta o album: o link compartilhado do álbum do Google Fotos. Peça à pessoa.")
                atual.pop("origem", None)
                if args["fotos_de"] == "pasta":
                    atual["origem"] = "pasta"
                feito.append(f"«{atual['nome']}» com {'as fotos da pasta da casa' if args['fotos_de'] == 'pasta' else 'o álbum do Google Fotos'}")
            if "limites" in args:  # null num limite volta ao da tabela
                fields = catalog.LIMITES.get(atual.get("pronta"))
                if not fields or not isinstance(args["limites"], dict) or any(k not in fields for k in args["limites"]):
                    raise ValueError("limites vale só no Ar da casa (co2_bom, co2_medio, pm25_bom, pm25_medio) e no Plantas (terra_seca).")
                own = {k: v for k, v in {**atual.get("limites", {}), **args["limites"]}.items() if v is not None}
                catalog.check_limits(own, tables.limits())
                atual["limites"] = own
                feito.append(f"«{atual['nome']}»: " + ", ".join(f"{fields[k][0]} {tables.limits(own)[k]}" for k in args["limites"]))
            if "some_com_visita" in args:
                atual["some_visita"] = args["some_com_visita"] is True
                feito.append(f"«{atual['nome']}» {'sai' if atual['some_visita'] else 'fica'} com a visita")
    elif any(k in args for k in ("sensores", "novo_nome", "ligada", "apagar", "automatico", "estilo", "colunas", "tamanho", "album", "fotos_de", "limites", "some_com_visita")) or ("bloco" in args and "segundos" not in args):
        raise ValueError("Falta a lista (o nome dela).")
    if not feito:
        raise ValueError("Nada a mudar: mande ligado, segundos (com o bloco) ou uma lista (com sensores, automatico, bloco, novo_nome, ligada ou apagar).")
    return limpar(q), "Quadro: " + "; ".join(feito) + "."
