"""A Conversa: as mensagens, as confirmações e o ler um texto colado."""
import base64
import json
import re
from datetime import datetime

from ai import ferramentas_odisseia as ferramentas
from ai import ia_odisseia as IA
from shared import memoria_ia
from services import regras as R
from shared import uma_vez
from ai import requests_odisseia as requests
from data import store
from integrations import home_assistant
from services import covers
from services import search
import settings


def ler_conversa():
    try:
        c = store.BANCO.ler("conversa")
    except (OSError, ValueError):
        c = {}
    msgs = [m for m in c.get("mensagens") or [] if isinstance(m, dict) and m.get("papel") in ("eu", "ia")][-requests.MAX_MENSAGENS:]
    pend = c.get("pendente") if isinstance(c.get("pendente"), list) and c.get("pendente") else None
    return {"mensagens": msgs, "pendente": pend}


def gravar_conversa(c):
    c["mensagens"] = c["mensagens"][-requests.MAX_MENSAGENS:]
    store.BANCO.gravar("conversa", c)
    return c


def quem_conversa(usuario):
    pid = home_assistant.eu(usuario)
    return pid, next((p["nome"] for p in home_assistant.pessoas() if p["id"] == pid), "")


def _foto_da_conversa(an):
    """Uma foto mandada na Conversa: ((bytes, tipo), a miniatura ou None)."""
    if not isinstance(an, dict) or an.get("tipo") not in requests.FOTO_TIPOS:
        raise ValueError("Mande uma foto (JPG, PNG ou WebP).")
    try:
        b = base64.b64decode(str(an.get("b64") or ""), validate=True)
    except ValueError as e:
        raise ValueError("Não consegui ler a foto.") from e
    if not b or len(b) > requests.MAX_FOTO:
        raise ValueError("A foto não veio ou é grande demais.")
    m = an.get("mini")
    return (b, an["tipo"]), (m if isinstance(m, str) and m.startswith("data:image/") and len(m) <= 16000 else None)


# Com a resposta perdida no caminho (o celular bloqueou com a IA pensando, a rede trocou), a tela manda de novo com o mesmo número: a mensagem não
# entra em dobro na conversa nem vai duas vezes à IA, e o Sim não diz que não há o que fazer
CONVERSA_UMA_VEZ = uma_vez.UmaVez()


def conversar_uma_vez(corpo, usuario):
    return CONVERSA_UMA_VEZ.fazer("conversa", corpo.get("pedido"), lambda: conversar(corpo, usuario), ler_conversa)


def confirmar_uma_vez(corpo, usuario):
    return CONVERSA_UMA_VEZ.fazer("sim", corpo.get("pedido"), lambda: confirmar(corpo.get("sim") is True, usuario), ler_conversa)


def conversar(corpo, usuario):
    """Uma mensagem da Conversa (o texto e, se houver, as fotos) e a resposta da IA; uma mudança espera o Sim.
    As fotos em anexos (até 6); o anexo de uma foto só continua valendo."""
    requests.precisa_ia()
    texto = str(corpo.get("texto") or "").strip()[:2000]
    lista = corpo.get("anexos")
    if lista is None:
        lista = [corpo["anexo"]] if isinstance(corpo.get("anexo"), dict) else []
    if not isinstance(lista, list):
        raise ValueError("Mande as fotos numa lista.")
    if len(lista) > requests.MAX_FOTOS_CONVERSA:
        raise ValueError(f"No máximo {requests.MAX_FOTOS_CONVERSA} fotos por mensagem.")
    lidas = [_foto_da_conversa(an) for an in lista]
    fotos, minis = [f for f, _ in lidas], [m for _, m in lidas if m]
    if not texto and not fotos:
        raise ValueError("Escreva o que quer perguntar.")
    pid, nome = quem_conversa(usuario)
    eu_msg = {"papel": "eu", "texto": texto, "em": settings.agora_iso(), **({"foto": True} if fotos else {}),
              **({"fotos": len(fotos)} if len(fotos) > 1 else {}), **({"mini": minis[0]} if minis else {}),
              **({"minis": minis} if len(minis) > 1 else {})}
    with requests.CONVERSA_TRAVA:
        historico = ler_conversa()["mensagens"] + [eu_msg]
        vez = requests.CONVERSA_VEZ["n"]
    # a IA responde fora da trava, porque leva minutos: a Nova conversa, o Sim e o Não e o Apagar tudo não esperam por ela
    try:
        r = requests.agente(pid).responder(historico[-20:], {"id": pid, "nome": nome}, datetime.now(), fotos or None)
        ia_msg, pend = {"papel": "ia", "texto": r["resposta"], "em": settings.agora_iso(), **({"sim": True} if r["pendente"] else {}),
                        **({"caminhos": r["caminhos"]} if r.get("caminhos") else {})}, r["pendente"] or None
    except IA.ErroIA as e:
        ia_msg, pend = {"papel": "ia", "texto": str(e), "em": settings.agora_iso(), "erro": True}, None
    with requests.CONVERSA_TRAVA:
        c = ler_conversa()
        if requests.CONVERSA_VEZ["n"] != vez:  # a Nova conversa (ou o Apagar tudo) no meio: a resposta não volta para a conversa nova
            return c
        for m in c["mensagens"]:
            m.pop("sim", None)  # outra mensagem descarta a mudança que esperava o Sim
        c["mensagens"] += [eu_msg, ia_msg]
        c["pendente"] = pend
        return gravar_conversa(c)


MAX_LIDOS = 12


def ler_titulos(corpo):
    """O Colar mensagem e o
    Ler com IA do Adicionar, como nos outros apps. A IA só diz os nomes (e o tipo e o ano, se der); cada um vai à busca de
    sempre (TMDB, IGDB, livros) e volta como um resultado dela, para a pessoa pôr na lista pelas capas. Nada grava aqui.
    -> {resultados, nao_achei}"""
    requests.precisa_ia()
    texto = str(corpo.get("texto") or "").strip()[:6000]
    lista = corpo.get("anexos") or []
    if not isinstance(lista, list):
        raise ValueError("Mande as fotos numa lista.")
    if len(lista) > requests.MAX_FOTOS_CONVERSA:
        raise ValueError(f"No máximo {requests.MAX_FOTOS_CONVERSA} fotos de uma vez.")
    fotos = [_foto_da_conversa(an)[0] for an in lista]
    if not texto and not fotos:
        raise ValueError("Cole a mensagem ou escolha uma foto.")
    tipos = R.tipos_ligados(store.ler())
    nomes = {"filme": "filmes", "serie": "séries", "jogo": "jogos", "livro": "livros"}
    instr = (f"Ache os títulos de {', '.join(nomes[t] for t in tipos if t in nomes)} "
             + ("citados na mensagem abaixo" if texto else "que aparecem na foto (capas, pôsteres, caixas, lombadas, telas)")
             + ". Responda só com JSON: {\"titulos\": [{\"tipo\": \"" + "|".join(tipos) + "\", \"nome\": \"o nome do título\", "
             f"\"ano\": o ano ou null}}]}}, no máximo {MAX_LIDOS}, sem repetir. Nada inventado: sem título, a lista vazia."
             + (f"\n\nMensagem:\n{texto}" if texto else ""))
    tarefa = "foto_titulos" if fotos else "mensagem"
    if requests.simulada(bool(fotos)):  # a IA simulada: cada linha da mensagem é um nome; a foto, um jogo de exemplo
        dados = {"titulos": [{"nome": x.strip(" -•*")} for x in texto.splitlines() if x.strip(" -•*")] if texto else [{"tipo": "jogo", "nome": "Ilha dos Ventos"}]}
        requests.USO.registrar(tarefa, len(instr), len(json.dumps(dados)), 0.0, None, ia="ai_task.simulada")
    else:
        dados = IA.extrair_json(requests.ia_chamar(tarefa, instr, "fotos" if fotos else "conversa", fotos or None))
    pedidos, vistos = [], set()
    for x in (dados.get("titulos") if isinstance(dados.get("titulos"), list) else [])[:MAX_LIDOS]:
        nome = " ".join(str((x or {}).get("nome") or "").split())[:120] if isinstance(x, dict) else ""
        if len(nome) < 2 or R.sem_acento(nome) in vistos:
            continue
        vistos.add(R.sem_acento(nome))
        tipo = x.get("tipo") if x.get("tipo") in tipos else ""
        ano = x.get("ano") if isinstance(x.get("ano"), int) and not isinstance(x.get("ano"), bool) else None
        pedidos.append((nome, tipo, ano))
    resultados, nao, refs = [], [], set()
    for nome, tipo, ano in pedidos:
        try:
            achou = ferramentas.melhor([r for r in search.buscar(nome, tipo) if r["tipo"] in R.TIPOS], nome, tipo or None, ano)
        except covers.ERROS:
            achou = None
        chave = achou and (achou["tipo"], json.dumps(R.ref(achou), sort_keys=True))
        if not achou:
            nao.append(nome)
        elif chave not in refs:
            refs.add(chave)
            resultados.append(achou)
    return {"resultados": resultados, "nao_achei": nao}


def confirmar(sim, usuario):
    """O Sim (faz as mudanças, pelas mesmas ferramentas) ou o Não da mudança que a IA propôs."""
    pid, nome = quem_conversa(usuario)
    with requests.CONVERSA_TRAVA:
        c = ler_conversa()
        pend = c["pendente"]
        if not pend:
            raise ValueError("Nada esperando o Sim.")
        c["pendente"] = None
        for m in reversed(c["mensagens"]):
            if m.pop("sim", None):
                m["decidido"] = "sim" if sim else "nao"
                break
        if not sim:
            c["mensagens"].append({"papel": "ia", "texto": "Tudo bem, não mudei nada.", "em": settings.agora_iso()})
            return gravar_conversa(c)
        feitos, falhas = [], []
        for p in pend:
            args = p.get("argumentos") if isinstance(p.get("argumentos"), dict) else {}
            if p.get("ferramenta") == "lembrar":
                try:
                    memoria_ia.lembrar(args.get("fato"), "OdisseIA", nome, requests.MEMORIA_ARQ)
                    feitos.append(f"Guardei na Memória da IA: {str(args.get('fato') or '').strip()}")
                except ValueError as e:
                    falhas.append(f"{p.get('resumo') or 'Lembrar'}: {e}")
                continue
            t, erro = requests.usar_na_conversa(str(p.get("ferramenta") or ""), args, pid)
            t = re.sub(r"\bt[0-9a-f]{8}\s*\|\s*", "", t)  # os ids são para a IA, não para a pessoa
            (falhas if erro else feitos).append(f"{p.get('resumo')}: {t}" if erro else t.split("\n")[0][:300])
        texto = ("Feito:\n" + "\n".join(f"- {x}" for x in feitos) if feitos else "") + \
            (("\n\n" if feitos else "") + "Não deu:\n" + "\n".join(f"- {x}" for x in falhas) if falhas else "")
        c["mensagens"].append({"papel": "ia", "texto": texto, "em": settings.agora_iso(), **({"erro": True} if falhas and not feitos else {})})
        return gravar_conversa(c)


def nova_conversa():
    with requests.CONVERSA_TRAVA:
        requests.CONVERSA_VEZ["n"] += 1
        return gravar_conversa({"mensagens": [], "pendente": None})


def memoria_mudar(corpo, usuario):
    if corpo.get("acao") == "apagar":
        memoria_ia.esquecer(corpo.get("id"), requests.MEMORIA_ARQ)
    else:
        memoria_ia.lembrar(corpo.get("texto"), "OdisseIA", quem_conversa(usuario)[1], requests.MEMORIA_ARQ)
    return {"lista": memoria_ia.ler(requests.MEMORIA_ARQ), "max": memoria_ia.MAX_FRASES}
