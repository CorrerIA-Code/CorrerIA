"""As ferramentas que vão para a IA em cada pergunta: o catálogo de todos os apps passa de 100 KB, demais para ir em cada rodada.

Vão as dos apps prováveis, escolhidos pela pergunta (apps.Apps.pontos), pela conversa (as ferramentas da resposta anterior e o app dela)
e pelo app que está na tela (foco), mais um núcleo pequeno: as de ler do próprio CorrerIA, a de lembrar, a pesquisa na internet e a
leitura da agenda e das tarefas. As de mudar o CorrerIA vêm quando a pergunta fala delas, como um app.

Na dúvida o conjunto alarga (o resumo de cada app), mas nunca vai tudo; a IA traz um app que faltou com correria_mais_ferramentas ou
chamando uma ferramenta dele pelo nome (ia.py), e ele vem na rodada seguinte. Um catálogo pequeno (até ALL_FITS letras) vai inteiro: não
há o que escolher."""
import json
import re

from integrations import apps as A
from ai import tools_correria as F
from shared import manual
from shared.text import fold_keep_spaces

CORE = ("correria_indicadores_da_casa", "correria_lembrar", "cronologia_agenda", "resolvia_tarefas")
HOW_TO_USE = "como_usar"  # A ferramenta de cada app que responde pelo manual dele
CORE_APPS = ("internet", "arquivo")  # a pesquisa e a leitura do arquivo; do CorrerIA («correria»), as de ler (DAQUI_LE) e as do NUCLEO
FROM_HERE = "correria"
INDEX = ("resumo", "lista", "agora")   # a leitura curta de cada app (a primeira que ele tiver), para a pergunta larga
ALL_FITS = 16000  # letras do catálogo inteiro (uns 4 mil tokens): até isso, vai tudo
MAX_APPS = 4       # os apps da pergunta, os de mais pontos (fora o núcleo, o foco e os da resposta anterior)
SHORT_WORDS = 6          # palavras: «e no mês passado?», «e a Carla?», «sim», «não, é 50» continuam o assunto de antes

# sem acento e em minúsculas (apps._sem_acento)
DECISION_RE = re.compile(r"\b(?:posso|podemos|devo|devemos|consigo|conseguimos|da para|da pra) (?:comprar|gastar|pagar|trocar|viajar|"
                        r"parcelar|fazer)\b|\bvale a pena\b|\bcabe no\b|\b(?:tenho|temos) dinheiro\b|\bcompensa\b|\bsai mais barato\b")
GENERAL_RE = re.compile(r"\b(?:resumo|resuma|resumir|analise|analisa|analisar|como (?:estamos|esta a casa|anda a casa|vai a casa|estao as coisas)|"
                      r"piorou|melhorou|visao geral|panorama|balanco)\b")
CONTINUES_RE = re.compile(r"^(?:e|e no|e na|e o|e a|e os|e as|e se|e quanto|e para|e pra|tambem|mesma coisa|de novo|outra vez|agora)\b")
ID_RE = re.compile(r"\b([a-z0-9]{2,20})_[a-z0-9_]{2,40}\b")


def dimension(f):
    """Quanto uma ferramenta ocupa no catálogo (o ia.catalogo), em letras, mais ou menos."""
    props = (f.get("entrada") or {}).get("properties") or {}
    return len(f.get("descricao") or "") + len(json.dumps(props, ensure_ascii=False, separators=(",", ":"))) + 80


def _ids_in_text(t, by_app):
    """Os apps de uma ferramenta citada pelo nome (a etapa da ronda: «Use resolvia_tarefas»; o Desfazer: «gerencia_lancar(…)»)."""
    return {m.group(1) for m in ID_RE.finditer(str(t or "").lower()) if m.group(1) in by_app}


def _from_answer(m, by_app, names):
    """Os apps da resposta anterior: os das ferramentas que ela usou e os nomes que a tela mostra embaixo dela."""
    out = {str(u.get("ferramenta") or "").split("_", 1)[0] for u in m.get("usou") or [] if isinstance(u, dict)}
    out |= {names[n.strip()] for n in str(m.get("app") or "").split(",") if n.strip() in names}
    return {a for a in out if a in by_app}


def choose(every_one, history_log, attachment=None, focus=(), point_list=A.Apps.point_list):
    """{ids: as ferramentas que vão, apps: os apps que vão inteiros, filtrou: se ficou alguma de fora, motivo: para o registro}."""
    by_app, info = {}, {}
    for f in every_one:
        a = f["app"]["app"]
        by_app.setdefault(a, []).append(f)
        info.setdefault(a, f["app"])
    if sum(dimension(f) for f in every_one) <= ALL_FITS:
        return {"ids": {f["id"] for f in every_one}, "apps": set(by_app), "filtrou": False, "motivo": "tudo (cabe)"}
    names = {str(x.get("nome") or ""): a for a, x in info.items()}
    hist = [m for m in history_log or [] if isinstance(m, dict)]
    last_ai = max((i for i, m in enumerate(hist) if m.get("papel") == "ia"), default=-1)
    of_this_one = [str(m.get("texto") or "") for m in hist[last_ai + 1:]]  # o pedido e as notas desta vez (a ronda, o desfazer)
    cited_items = set().union(*[_ids_in_text(x, by_app) for x in of_this_one]) if of_this_one else set()
    # a nota que cita uma ferramenta pelo nome (a etapa da ronda, o desfazer) diz os apps por ela; as palavras dela não contam
    now = " \n".join(x for x in of_this_one if not _ids_in_text(x, by_app))
    request = str(hist[-1].get("texto") or "") if hist else ""
    t = fold_keep_spaces(now)
    choices = [a for a in by_app if a not in CORE_APPS]
    notes_list = sorted(((point_list(info[a], now), -i, a) for i, a in enumerate(choices)), reverse=True)
    of_question = [a for p, _, a in notes_list if p > 0][:MAX_APPS]
    apps, reason = set(of_question), [f"pergunta: {', '.join(of_question)}"] if of_question else []
    cited_items = {a for a in cited_items if a != FROM_HERE} | {a for a in focus or () if a in by_app}  # o CorrerIA citado: só as citadas (abaixo)
    if cited_items:
        apps |= cited_items
        reason.append(f"citados: {', '.join(sorted(cited_items))}")
    is_short = len(re.findall(r"\w+", request)) <= SHORT_WORDS or bool(CONTINUES_RE.match(fold_keep_spaces(request).strip()))
    if last_ai >= 0 and (is_short or not apps):
        before = _from_answer(hist[last_ai], by_app, names)
        apps |= before
        if before:
            reason.append(f"resposta anterior: {', '.join(sorted(before))}")
    if not apps:  # nada nesta mensagem: as duas mensagens de antes da pessoa
        from_before = " ".join(str(m.get("texto") or "") for m in hist[:last_ai + 1] if m.get("papel") != "ia")[-600:]
        before = [a for p, _, a in sorted(((point_list(info[a], from_before), -i, a) for i, a in enumerate(choices)), reverse=True) if p > 0][:2]
        apps |= set(before)
        if before:
            reason.append(f"conversa: {', '.join(before)}")
    apps -= set(CORE_APPS)
    ids = {f["id"] for a in list(apps) + list(CORE_APPS) for f in by_app.get(a, [])} | set(CORE)
    ids |= {f["id"] for f in by_app.get(FROM_HERE, []) if not f.get("grava")}  # as de ler do CorrerIA
    ids |= {m.group(0) for x in of_this_one for m in ID_RE.finditer(str(x).lower()) if m.group(1) == FROM_HERE}
    if GENERAL_RE.search(t) or not apps:  # larga ou sem pista: a leitura curta de cada app, nunca tudo
        for a in choices:
            names_f = {f["nome"]: f["id"] for f in by_app[a]}
            ids |= {next((names_f[n] for n in INDEX if n in names_f), "")} - {""}
        reason.append("o resumo de cada módulo")
    if manual.how(request):  # O manual de cada app
        ids |= {f["id"] for f in every_one if f["nome"] == HOW_TO_USE}
        reason.append("como usar")
    if DECISION_RE.search(t):
        ids |= {i for i, _ in F.Tools.CROSS_MATCH}
        reason.append("decisão")
    kinds = {str(x.get("tipo") or "").lower() for x in (attachment if isinstance(attachment, list) else [attachment] if attachment else []) if isinstance(x, dict)}
    if kinds:  # um arquivo: as ferramentas que o recebem, de todos os apps; o app de quem leu vem inteiro depois (ia.py)
        ids |= {f["id"] for f in every_one if set(f.get("anexo") or []) & kinds}
        reason.append("arquivo")
    ids &= {f["id"] for f in every_one}
    return {"ids": ids, "apps": apps, "filtrou": len(ids) < len(every_one), "motivo": "; ".join(reason) or "sem pista"}


FROM_MCP = "pedida_por"  # o nome da conexão, posto pelo mcp.py na mudança que abre um link; a IA não consegue escrever
NOT_SAID = ("ERRO: não abri. Só abro um link que a pessoa mandou ou que apareceu inteiro num resultado desta conversa. Nunca monte um endereço: peça o link à "
            "pessoa.")


def is_built_link(tool, call, history, results):
    """A mudança que abre um link só vale com um que está escrito na conversa. A que só pesquisa (internet «pesquisa») não tem link."""
    args = call.get("argumentos")
    return bool(tool.get("internet") is True and tool.get("grava")) and not said_link(args.get("link") if isinstance(args, dict) else "", history, results)


def said_link(link, history, results):
    """O link está escrito, inteiro, na conversa ou no que uma ferramenta devolveu? O endereço que a IA monta poderia levar um dado da casa para fora."""
    link = str(link or "").strip()
    texts = [str(m.get("texto") or "") for m in history if isinstance(m, dict)] + [r.split(" → ", 1)[-1] for r in results]
    end = r"(?![^\s<>\"')\],]*[\w/=&%#?])"  # o endereço acaba ali: um pedaço de outro maior não conta
    return bool(link) and any(re.search(re.escape(link) + end, text) for text in texts)
