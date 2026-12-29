"""As ferramentas que a Conversa e o CorrerIA usam."""
import json
import time
from datetime import date

from ai import ferramentas_odisseia as ferramentas
from ai import ia_odisseia as IA
from services import novidades_jogos as NV
from services import regras as R
from reports import relatorio_odisseia as relatorio
from services import ritmo as RT
from services import sagas as SG
from integrations import streamings as ST
from data import backup
from data import progress
from data import store
from integrations import catalogs
from integrations import gamerpower
from integrations import correria_odisseia as correria
from integrations import home_assistant
from services import covers
from services import news
from services import options
from services import ratings
from services import search
from services import stats
from services import stores
from services import streaming
from services import titles
import settings

# O que o + daqui cria, para o Adicionar do CorrerIA (os nomes do R.TIPOS e os ícones da tela, os da família)
NOVOS_IC = {"filme": "film", "serie": "tv", "jogo": "gamepad", "livro": "book-open"}


def novos(d):
    """Os tipos ligados (Opções › O que controlar), na ordem do +, que dá para criar agora: os filmes e as séries com a
    chave do TMDB, os jogos com a conta do IGDB; os livros não pedem conta."""
    tem = {"filme": bool(catalogs.chave_tmdb()), "serie": bool(catalogs.chave_tmdb()), "jogo": bool(catalogs.conta_igdb()[0]), "livro": True}
    return [{"tipo": k, "nome": R.TIPOS[k], "ic": NOVOS_IC[k]} for k in R.tipos_ligados(d) if tem[k]]


APAGADOS = {"em": 0.0, "titulos": []}  # Os títulos apagados pela conversa, para o desfazer_apagar
SEM_HISTORICO_SAIU = ("Como o Guardar o que foi concluído está desligado, o que foi concluído saiu da lista "
                      "(o desfazer_apagar o traz de volta como estava).")
APAGADOS_SEG = 30 * 60


def ferramenta_do_servidor(nome, args):
    """As ferramentas que rodam aqui (as opções, o Atualizar, o desfazer o apagar e o backup)."""
    a = ferramentas.conferir(nome, args)
    if nome == "buscar_livro":  # Procurar um livro sem pôr na lista
        try:
            R.conferir_tipo(store.ler(), "livro")
            return ferramentas.texto_livros(search.marcar_ja(catalogs.buscar_livros(a["nome"])))
        except (*covers.ERROS, ValueError) as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
    if nome == "novidades":  # O que a IA achou dos jogos (só lê; com buscar, um jogo agora)
        try:
            return news.nov_texto(a)
        except (ValueError, R.ErroRegra, IA.ErroIA) as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
    if nome == "biblioteca":  # Os jogos das lojas (só lê o que já foi lido)
        return stores.biblioteca_texto(a)
    if nome == "continuacoes":  # A parte nova das sagas que a casa já viu (só lê o que já foi conferido)
        xs, hoje = streaming.sagas_novas(store.ler()), settings.agora_iso()[:10]
        return "\n".join(f"{x['nome']}: {SG.linha(x, hoje)} ({x['tipo']}, {x['saga']})." for x in xs) or "Nenhuma continuação do que a casa já viu."
    if nome == "precos":  # O menor preço e o Grátis na Epic (só lê o que já foi conferido)
        return stores.precos_texto(a)
    if nome == "graficos":  # A tela Gráficos (e o Relatório) para o CorrerIA
        # Só com as datas, sem o período, é o Outro
        per = a.get("periodo") or ("outro" if a.get("de") or a.get("ate") else "")
        try:
            return relatorio.texto(stats.graficos({"periodo": [per], "tipo": [a.get("tipo") or ""], "de": [a.get("de") or ""], "ate": [a.get("ate") or ""]}))
        except ValueError as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
    if nome == "indicadores":
        return stats.indicadores(a)
    if nome == "cotas":
        apis = []
        gb = catalogs.estado_gb()
        if gb.get("tem"):
            c = gb.get("cota") or catalogs.gb_cota()
            apis.append({"nome": "Google Books", "periodo": "dia", "usadas": c["usadas"], "limite": c["limite"], "restam": c["restam"], "real": False})
        omdb_card = ratings.card()
        if omdb_card["chave"]:
            apis.append(dict(omdb_card["cota"], nome="OMDb", periodo="dia", real=False))
        return json.dumps({"app": "OdisseIA", "apis": apis}, ensure_ascii=False, separators=(",", ":"))
    if nome == "como_usar":  # O que o manual diz, com o que está ligado
        pergunta = str(a.get("pergunta") or "").strip()[:500]
        if not pergunta:
            raise ferramentas.ErroFerramenta("pergunta: o que a pessoa quer saber fazer no OdisseIA.")
        return ferramentas.MANUAL.resposta(pergunta, usar_ferramenta({"nome": "opcoes"})["texto"])
    if nome == "opcoes":
        d = store.ler()
        aj = d["ajustes"]
        tl = R.tipos_ligados(d)
        return json.dumps({"filmes": "filme" in tl, "series": "serie" in tl, "jogos": "jogo" in tl, "livros": "livro" in tl,
                           "categorias_unicas": aj.get("cat_unicas") is True, "marcar_quem_ve": aj.get("quem") is not False,
                           "sensores": aj.get("sensores") is True, "usar_ia": aj.get("ia") is not False,
                           "guardar_concluidos": R.guarda_concluidos(d), "novidades_dos_jogos": aj.get("novidades") is True,
                           "novidades_a_cada": aj["nov_cada"], "menor_preco_a_cada": aj["pre_cada"],  # Em dias (0: só quando pedir)
                           "lojas": {x["id"]: {"ligada": x["ligada"], "conectada": x["conectada"]} for x in stores.estado_lojas(d)["lojas"]},
                           "menor_preco": aj.get("precos") is True, "gratis_na_epic": aj.get("gratis") is True, "jogos_gratis": aj["free_games"], "lojas_dos_gratis": aj["free_stores"], "avisar_o_que_sai": aj["sai_aviso"],
                           "streamings_da_casa": ST.da_casa(aj), "streamings_do_gerencia": aj["servicos_gerencia"], "avisar_quando_entra": aj["ser_aviso"], "avisar_antes_de_sair": aj["ser_saida"], "continuacao_das_sagas": aj["sagas"], "sagas_sem_acompanhar": [x["nome"] for x in aj["sagas_fora"]],
                           "backup_sozinho": aj["backup_auto"], "cor": aj["cor"], "cor_do_dia": aj.get("cor_dia") is not False,
                           "tmdb": catalogs.estado_tmdb()["chave"], "igdb": catalogs.estado_igdb()["chave"]}, ensure_ascii=False)
    if nome == "mudar_opcoes":
        corpo, mud, sg = {}, [], []
        tipos = {t: a[k] for k, t in (("filmes", "filme"), ("series", "serie"), ("jogos", "jogo"), ("livros", "livro")) if k in a}
        if tipos:
            corpo["tipos"] = tipos
            mud += [f"{R.PLURAIS[t].lower()} {'ligados' if v else 'desligados'}" for t, v in tipos.items()]
        for k, c, rot in (("categorias_unicas", "cat_unicas", "categorias únicas"), ("marcar_quem_ve", "quem", "marcar quem vê"), ("sensores", "sensores", "sensores"),
                          ("guardar_concluidos", "historico", "guardar o que foi concluído"), ("novidades_dos_jogos", "novidades", "novidades dos jogos"),
                          ("menor_preco", "precos", "menor preço"), ("gratis_na_epic", "gratis", "grátis na Epic"), ("jogos_gratis", "free_games", "jogos grátis"),
                          ("avisar_o_que_sai", "sai_aviso", "aviso do que sai"), ("avisar_quando_entra", "ser_aviso", "aviso de quando entra num streaming da casa"), ("avisar_antes_de_sair", "ser_saida", "aviso do que vai sair dos streamings da casa"), ("continuacao_das_sagas", "sagas", "continuação de uma saga"), ("backup_sozinho", "backup_auto", "backup sozinho")):
            if k in a:
                corpo[c] = a[k]
                mud.append(f"{rot} {'ligado' if a[k] else 'desligado'}")
        if "lojas_dos_gratis" in a:
            corpo["free_stores"] = gamerpower.chosen_stores(a["lojas_dos_gratis"])
            mud.append("lojas dos jogos grátis: " + (", ".join(gamerpower.STORES[k][0] for k in corpo["free_stores"]) or "nenhuma"))
        for k, c, rot in (("novidades_a_cada", "nov_cada", "as novidades dos jogos"), ("menor_preco_a_cada", "pre_cada", "os preços")):
            if k in a:
                corpo[c] = a[k]
                mud.append(f"conferir {rot} {NV.cada_nome(a[k]).lower() if a[k] else 'só quando pedir'}")
        for k, acao in (("parar_saga", "parar"), ("voltar_saga", "voltar")):
            if a.get(k):
                d = store.ler()
                tem = {(t["tipo"], t["colecao"]["id"]): t["colecao"]["nome"] for t in R.visiveis(d) if t.get("colecao")} if acao == "parar" else {(x["tipo"], x["id"]): x["nome"] for x in d["ajustes"]["sagas_fora"]}
                alvo = R.sem_acento(a[k])
                r = next((q for igual in (True, False) for q, v in tem.items() if (R.sem_acento(v) == alvo if igual else alvo and alvo in R.sem_acento(v))), None)
                if not r:
                    raise ferramentas.ErroFerramenta(f"Não achei a saga «{a[k]}» {'nos títulos da lista' if acao == 'parar' else 'entre as que a casa parou de acompanhar'}.")
                streaming.sagas_mudar({"acao": acao, "tipo": r[0], "id": r[1]})
                sg.append(f"{tem[r]} {'sem acompanhar' if acao == 'parar' else 'de volta às continuações'}")
        for k, on in (("marcar_streamings", True), ("desmarcar_streamings", False)):
            for x in a.get(k) or []:
                n = ferramentas.streaming_de(store.ler(), x)
                corpo.setdefault("servicos", {})[n] = on
                mud.append(f"{n} {'marcado' if on else 'desmarcado'} nos streamings da casa")
        if "cor" in a:  # A cor do app (Aparência), da paleta da família; escolher uma desliga a Cor do dia
            corpo["cor"] = a["cor"]
            mud.append(f"cor do módulo {a['cor']}")
        if "cor_do_dia" in a:
            corpo["cor_dia"] = a["cor_do_dia"]
            mud.append(f"cor do dia {'ligada' if a['cor_do_dia'] else 'desligada'}")
        if not corpo and not sg:
            raise ferramentas.ErroFerramenta("Nada a mudar: mande ao menos uma opção. As de agora estão em odisseia_opcoes.")
        try:
            options.mudar_ajustes(corpo)
        except ValueError as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
        return "Opções mudadas: " + "; ".join(mud + sg) + "."
    if nome == "atualizar_titulo":
        try:
            t = R.achar(store.ler(), a["titulo"])
            t = titles.atualizar(t["id"])
        except (*covers.ERROS, ValueError) as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
        prox = t.get("proximo") or {}
        return f"Atualizado: {t['nome']}." + (f" Próximo episódio: T{prox.get('temp')}E{prox.get('ep')} em {R.data_br(prox['data'])}." if prox.get("data") else "")
    if nome == "desfazer_apagar":
        if not APAGADOS["titulos"] or time.time() - APAGADOS["em"] > APAGADOS_SEG:
            raise ferramentas.ErroFerramenta("Não há títulos apagados pela conversa nos últimos 30 minutos para trazer de volta.")
        try:
            r = titles.restaurar_titulos({"titulos": APAGADOS["titulos"]})
        except ValueError as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
        APAGADOS.update(em=0.0, titulos=[])
        if not r["titulos"]:
            return "Esses títulos já estavam de volta na lista."
        return "\n".join([f"{'Voltou' if len(r['titulos']) == 1 else 'Voltaram'} {len(r['titulos'])}:"] + ["- " + t["nome"] for t in r["titulos"]])
    try:
        nome_zip_ = backup.fazer_backup()
    except ValueError as e:  # O SEM_SHARE, o mesmo da tela
        raise ferramentas.ErroFerramenta(str(e)) from e
    return f"Backup salvo em share/odisseia/backups/{nome_zip_}."


def usar_ferramenta(corpo):
    nome = str(corpo.get("nome") or "")
    if nome not in ferramentas.POR_NOME:
        raise KeyError(nome)
    if store.nao_abriram():  # O CorrerIA e a Conversa recebem o porquê, e não «nenhum título na lista»
        raise ferramentas.ErroFerramenta(store.NAO_ABRIU)
    if not ferramentas.ligada(nome, store.ler()):  # A ferramenta de um tipo desligado (fora da lista) não pede nada lá fora
        raise ferramentas.ErroFerramenta(ferramentas.desligada(nome))
    if nome in ferramentas.SO_DO_SERVIDOR:
        texto = ferramenta_do_servidor(nome, corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {})
        if corpo.get("cliente") != "OdisseIA":
            correria.CORRERIA.ultimo = {"app": str(corpo.get("cliente") or "CorrerIA")[:40], "em": settings.agora_iso(), "nome": nome}
        if ferramentas.POR_NOME[nome]["grava"]:
            settings.log(f"{corpo.get('cliente') or 'CorrerIA'}:", nome, "→", texto.split("\n")[0][:160])
        return {"texto": texto}
    args = corpo.get("argumentos") if isinstance(corpo.get("argumentos"), dict) else {}
    # A Conversa daqui não conta como uso do CorrerIA; Nem o agora (o Agora do CorrerIA pede a cada minuto)
    de_fora = corpo.get("cliente") != "OdisseIA" and nome != "agora"
    p = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), dict) else {}
    ps = [{"id": x["id"], "nome": x["nome"]} for x in home_assistant.pessoas()]
    pid = str(p.get("id") or "") if str(p.get("id") or "").startswith("person.") else next(
        (x["id"] for x in ps if R.sem_acento(x["nome"]) == R.sem_acento(p.get("nome"))), "")
    det, capa = None, None
    if nome == "lista_pronta":
        a = ferramentas.conferir(nome, args)
        try:
            r = search.lista_pronta(a["lista"], a.get("tipo") or "")
        except (*covers.ERROS, R.ErroRegra) as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
        if de_fora:
            correria.CORRERIA.ultimo = {"app": str(corpo.get("cliente") or "CorrerIA")[:40], "em": settings.agora_iso(), "nome": nome}
        return {"texto": ferramentas.texto_lista(a["lista"], r["resultados"], search.tipo_de_busca(a.get("tipo") or ""))}
    if nome == "adicionar_colecao":
        a = ferramentas.conferir(nome, args)
        tipo = a.get("tipo") or "filme"
        try:
            R.conferir_tipo(store.ler(), tipo)
            if tipo == "jogo":
                col = ferramentas.melhor([r for r in catalogs.igdb_fez(catalogs.cliente_igdb().buscar, a["nome"]) if r["tipo"] == "colecao_jogos"], a["nome"])
            else:
                col = ferramentas.melhor(catalogs.tmdb_fez(catalogs.cliente().colecoes, a["nome"]), a["nome"])
            if not col:
                raise ferramentas.ErroFerramenta(f"Não achei a coleção «{a['nome']}» no {'IGDB' if tipo == 'jogo' else 'TMDB'}.")
            extra = {"categoria": R.achar_categoria(store.ler(), tipo, a["categoria"])} if "categoria" in a else {}
            res = search.adicionar_colecao(dict({"colecao": col[R.fonte(tipo)], "tipo": tipo, "situacao": a.get("situacao") or "quero"}, **extra), pid)
        except (*covers.ERROS, ValueError) as e:  # R.ErroRegra também é um ValueError
            raise ferramentas.ErroFerramenta(str(e)) from e
        texto = ferramentas.texto_colecao(res, a.get("situacao") or "quero")
        if res.get("concluidos") is not None and a.get("situacao") == "visto" and not R.guarda_concluidos(store.ler()):
            APAGADOS.update(em=time.time(), titulos=res["concluidos"])  # O desfazer_apagar os traz de volta
            texto += "\n" + SEM_HISTORICO_SAIU
        if de_fora:
            correria.CORRERIA.ultimo = {"app": str(corpo.get("cliente") or "CorrerIA")[:40], "em": settings.agora_iso(), "nome": nome}
        settings.log(f"{corpo.get('cliente') or 'CorrerIA'}:", nome, "→", texto)
        return {"texto": texto}
    ligados = R.tipos_ligados(store.ler())
    if nome == "adicionar":
        ferramentas.conferir(nome, args)
        tipo = args.get("tipo") or (ligados[0] if len(ligados) == 1 else None)
        try:
            R.conferir_tipo(store.ler(), tipo)
        except R.ErroRegra as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
        try:
            # sem tipo, procura nos dois (os filmes e as séries no TMDB, os jogos no IGDB): o nome igual decide
            achou = ferramentas.melhor([r for r in search.buscar(args["nome"], tipo or "") if r["tipo"] in R.TIPOS], args["nome"], tipo, args.get("ano"))
            if achou:
                with settings.TRAVA:
                    ja = R.ja_na_lista(store.ler(), achou)
                if not ja:
                    det = search.detalhes(achou["tipo"], R.ref(achou))
                    capa = covers.baixar_capa(achou["tipo"], det.get("capa"))
                else:
                    det = dict({k: ja.get(k) for k in ("ol", "gb", "isbn") if ja.get(k)} if ja["tipo"] == "livro" else {R.fonte(ja["tipo"]): R.ref(ja)}, tipo=ja["tipo"])
        except covers.ERROS as e:
            raise ferramentas.ErroFerramenta(str(e)) from e
    with settings.TRAVA:
        d = store.ler()
        voltou = False
        if nome == "adicionar" and det and not R.guarda_concluidos(d):
            ja = R.ja_na_lista(d, det)
            if ja and ja["situacao"] == "visto" and args.get("situacao") != "visto":
                R.mudar(ja, {"situacao": "quero"}, None, settings.agora_iso())  # O concluído escondido volta para o Quero ver (como na tela)
                voltou = True
        # o que está desligado em Opções › O que controlar (e, sem guardar o que foi concluído, o concluído) fica fora do
        # que o CorrerIA vê, e volta inteiro ao gravar
        vis = {t["id"] for t in R.visiveis(d)}
        fora = [t for t in d["titulos"] if t["id"] not in vis]
        d["titulos"] = [t for t in d["titulos"] if t["id"] in vis]
        antes = titles.copias(d)
        texto, mudou = ferramentas.chamar(nome, args, d, ps, pid, det, settings.agora_iso(), news.nov_novas(d) if nome == "agora" else None,
                                         RT.medir(progress.prog_ler(), date.fromisoformat(settings.agora_iso()[:10])) if nome in ("ver", "lendo") else None, streaming.saidas_da_lista(d) if nome in ("ver", "sugerir", "agora") else None,
                                         streaming.sagas_novas(d) if nome == "agora" else None)
        mudou = mudou or voltou
        concluidos = titles.tirar_concluidos(d, antes) if mudou else []
        if concluidos:  # Concluído sem guardar o que foi concluído: sai da lista; o desfazer_apagar o traz de volta
            APAGADOS.update(em=time.time(), titulos=concluidos)
            texto += "\n" + SEM_HISTORICO_SAIU
        d["titulos"] += fora
        if mudou:
            if nome == "adicionar" and capa:
                covers.gravar_capa(d["titulos"][0], capa)
            if nome in ("apagar", "apagar_varios"):
                ficam = {t["id"] for t in d["titulos"]}
                saem = [t for t in store.ler()["titulos"] if t["id"] not in ficam]
                APAGADOS.update(em=time.time(), titulos=[dict(t) for t in saem])  # Para o desfazer_apagar
                titles.capas_para_o_lixo(saem, d)  # como no Apagar do Selecionar: o desfazer traz a capa de volta
            store.salvar_titulos(d)
    if nome == "ver":  # fora da trava: pode esperar a internet
        texto = "\n".join(filter(None, (texto, ratings.for_ai(R.achar(d, args.get("titulo"))))))
    if de_fora:
        correria.CORRERIA.ultimo = {"app": str(corpo.get("cliente") or "CorrerIA")[:40], "em": settings.agora_iso(), "nome": nome}
    if mudou:
        settings.log(f"{corpo.get('cliente') or 'CorrerIA'}:", nome, "→", texto.split("\n")[0][:160])
    return {"texto": texto}
