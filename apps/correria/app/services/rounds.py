"""Rondas: um roteiro fixo que passa pelos apps, uma pergunta de cada vez, dentro da Conversa da tela.

A ordem e as perguntas são do round_catalog.py; a IA só lê o app da etapa, diz o que há e transforma a resposta em mudanças, que esperam o
«sim» como em toda a Conversa. Cada etapa só existe se o app está ligado ao CorrerIA e oferece a ferramenta de que ela precisa. As rondas da
pessoa são criadas em Mais › Rondas e entram pelo build."""
import copy
import json
import re
import secrets
import urllib.parse

from integrations import apps as A
from services.round_catalog import DEFAULT, EMPTY, MORE, stage
from shared.text import fold

END = ("Não mude nada agora: só leia e conte. Responda assim: primeiro uma linha só com «TOTAL: N» (N é o número do que você achou "
       "para esta etapa; 0 se não há nada); depois uma frase curta com o total; depois, se houver itens, um por linha, "
       "cada linha começando com «- » (no máximo 6); nada mais (não diga para seguir nem para tocar em nada, e não repita o nome do cômodo: a tela já mostra). NÃO faça pergunta nenhuma: o módulo escreve a pergunta «{pergunta}» logo abaixo.")
AT_MOST, EVERY_ONE = "(no máximo 6)", "(todos, também quando passam de 6)"  # a etapa com todos: a pergunta só se responde vendo a lista inteira


# DEFAULT são as rondas prontas; ROUNDS, o que vale agora: as prontas com as mudanças e as rondas da pessoa por cima (build).
# O que a pessoa guarda, em /data/rondas_minhas.json:
# {avancado: bool, rondas: {<id>: {nome, onde: bool, etapas: [{id, de: "<ronda>.<etapa>", pergunta, pedido?} ou, no modo avançado, uma etapa
# livre {id, ferramenta, app, nome_app, titulo, pergunta, pedido?}]}}}
# Uma ronda com o id de uma pronta é a pronta mudada (Voltar ao original apaga a mudança); as novas têm o id "m" + 6 letras.
ROUNDS = copy.deepcopy(DEFAULT)
MAX_ROUNDS, MAX_STAGES, MAX_QUESTION, MAX_REQUEST, MAX_NAME, MAX_WHEN = 20, 30, 160, 600, 40, 160
MAX_GOAL = 200  # O objetivo da ronda (o resumo), que a pessoa escreve


def needs_all(e):
    """As ferramentas que a etapa usa e que precisam existir: a dela e as de tambem (a que lê outro app)."""
    return (e["precisa"], *e.get("tambem", ()))


def catalog():
    """As etapas prontas, para escolher numa ronda: [{de, app, nome_app, grupo, titulo, pergunta, le, precisa, tambem, so_com, ronda}]; cada uma uma vez só."""
    return [{"de": f"{rid}.{e['id']}", "app": e["app"], "nome_app": e["nome_app"], "grupo": e["grupo"], "titulo": e["titulo"],
             "pergunta": _display(e["pergunta"]), "le": bool(e.get("pedido")), "precisa": e["precisa"], "tambem": list(e.get("tambem", ())), "so_com": e.get("so_com") or "", "ronda": r["nome"]}
            for rid, r in {**DEFAULT, **MORE}.items() if not r.get("de_mais") for e in r["etapas"] if rid == "mais" or not e.get("de")]


def _ready(src):
    """A etapa pronta «ronda.etapa». A que saiu da ronda pronta continua no MORE: numa ronda mudada pela pessoa, ela fica."""
    rid, _, eid = str(src or "").partition(".")
    places = [DEFAULT[rid], MORE["mais"]] if rid in DEFAULT else [MORE.get(rid) or {}]
    return next((e for r in places for e in r.get("etapas", []) if e["id"] == eid), None)


# O Quando perguntar de cada etapa, numa ronda por cômodo. A frase é da pessoa, mas quem decide não é a IA: o app acha na frase os nomes dos
# cômodos (o mais comprido primeiro, para «Quarto de hóspedes» não virar «Quarto») e vê se ela nega. Negando, a pergunta não sai nesses
# cômodos (fora); senão, só sai neles (so). A tela mostra o que foi entendido.
NEGATE_RE = re.compile(r"(?<![a-z0-9])(nao|nunca|menos|exceto|sem|fora|pular|pule|tirar|tire)(?![a-z0-9])")


def rule_when(text, rooms):
    """{fora: [cômodos]} | {so: [cômodos]} | {} (nenhum cômodo reconhecido na frase)."""
    t, findings = f" {fold(text)} ", []
    for c in sorted({str(c) for c in rooms or [] if fold(c)}, key=lambda c: (-len(fold(c)), c)):
        target = re.compile(rf"(?<![a-z0-9]){re.escape(fold(c))}(?![a-z0-9])")
        if target.search(t):
            findings.append(c)
            t = target.sub(" ", t)
    if not findings:
        return {}
    order = [c for c in rooms if c in findings]
    return {"fora": order} if NEGATE_RE.search(fold(text)) else {"so": order}


def valid_at(e, where):
    """A etapa sai neste cômodo? (sem regra, ou numa ronda sem cômodo, sempre)"""
    n = fold(where)
    if not e or not n:
        return True
    if e.get("fora"):
        return n not in {fold(c) for c in e["fora"]}
    if e.get("so"):
        return n in {fold(c) for c in e["so"]}
    return True


def _store_text(t, maximum):
    """O texto da pessoa vai para um .format: as chaves dela não são campos (só {onde} é)."""
    t = " ".join(str(t or "").split())[:maximum]
    return t.replace("{", "{{").replace("}", "}}").replace("{{onde}}", "{onde}")


def _display(t):
    return str(t or "").replace("{{", "{").replace("}}", "}")


def _question_ok(t):
    """Cada etapa é uma pergunta só: uma frase que termina com um ponto de interrogação."""
    t = " ".join(str(t or "").split())
    if len(t) < 5:
        raise ValueError("Escreva a pergunta de cada etapa.")
    if len(t) > MAX_QUESTION:
        raise ValueError(f"A pergunta fica com até {MAX_QUESTION} letras.")
    if t.count("?") != 1 or not t.endswith("?"):
        raise ValueError("Cada etapa é uma pergunta só, terminando com «?».")
    return t


def check_round(data, before=None, advanced=False, readings=None, rooms=None):
    """Confere o que veio da tela e devolve a ronda como fica guardada; ValueError diz o que não vale. antes: a ronda guardada hoje (com o
    modo avançado desligado, o que é dele continua nela). leituras: {id da ferramenta: {app, nome_app, titulo}}, as ligadas agora."""
    name = " ".join(str(data.get("nome") or "").split())[:MAX_NAME]
    if len(name) < 2:
        raise ValueError("Dê um nome à ronda.")
    item_list = data.get("etapas")
    if not isinstance(item_list, list) or not item_list:
        raise ValueError("A ronda precisa de pelo menos uma etapa.")
    if len(item_list) > MAX_STAGES:
        raise ValueError(f"Uma ronda tem até {MAX_STAGES} etapas.")
    stale_items = {x["id"]: x for x in (before or {}).get("etapas", [])}
    stages, ids = [], set()
    for x in item_list:
        if not isinstance(x, dict):
            raise ValueError("Etapa inválida.")
        stale = stale_items.get(str(x.get("id") or ""))
        ready = _ready(x.get("de"))
        free = not ready and (stale if stale and stale.get("ferramenta") and not advanced else x)
        if ready:
            e = {"de": str(x["de"]), "pergunta": _store_text(_question_ok(x.get("pergunta") or _display(ready["pergunta"])), MAX_QUESTION)}
            base = ready["id"]
        elif free and free.get("ferramenta"):
            if not advanced and not stale:
                raise ValueError("Uma etapa livre só no modo avançado.")
            f = (readings or {}).get(str(free["ferramenta"])) or (stale if stale and stale.get("ferramenta") == free["ferramenta"] else None)
            if not f:
                raise ValueError("Escolha o que a IA lê na etapa livre (o módulo precisa estar ligado).")
            title = (" ".join(str(free.get("titulo") or "").split()) or str(f.get("titulo") or "Etapa livre"))[:MAX_NAME]
            e = {"ferramenta": str(free["ferramenta"]), "app": f["app"], "nome_app": f["nome_app"], "titulo": title,
                 "pergunta": _store_text(_question_ok(x.get("pergunta")), MAX_QUESTION)}
            base = "livre"
        else:
            raise ValueError("Essa etapa não existe mais. Tire-a da ronda.")
        # o que a IA lê: só o modo avançado muda; desligado, fica o que já estava guardado
        request = " ".join(str(x.get("pedido") or "").split()) if advanced else _display((stale or {}).get("pedido"))
        if len(request) > MAX_REQUEST:
            raise ValueError(f"O que a IA lê fica com até {MAX_REQUEST} letras.")
        if request:
            e["pedido"] = _store_text(request, MAX_REQUEST)
        when = " ".join(str(x.get("quando") or "").split()) if data.get("onde") is True else ""
        if len(when) > MAX_WHEN:
            raise ValueError(f"O Quando perguntar fica com até {MAX_WHEN} letras.")
        if when:  # O que a frase quer dizer fica guardado junto (fora ou so), com os cômodos de agora
            rule_def = rule_when(when, rooms)
            if not rule_def:
                raise ValueError(f"Em «Quando perguntar» de {e.get('titulo') or ready['titulo']}, escreva o nome de um cômodo como está no InventarIA."
                                 if rooms else "O Quando perguntar precisa dos cômodos do InventarIA (ligue o CorrerIA nele).")
            e.update(quando=when, **rule_def)
        eid, n = (stale or {}).get("id") or base, 2
        while eid in ids:
            eid, n = f"{base}_{n}", n + 1
        ids.add(eid)
        stages.append(dict(e, id=eid))
    # O objetivo, que a IA também lê
    objective = " ".join(str(data.get("resumo") or "").split())
    if len(objective) > MAX_GOAL:
        raise ValueError(f"O objetivo fica com até {MAX_GOAL} letras.")
    return {"nome": name, "onde": data.get("onde") is True, "etapas": stages, **({"resumo": objective} if objective else {})}


def new_id(existing):
    while True:
        rid = "m" + secrets.token_hex(3)
        if rid not in existing:
            return rid


def build(my_list):
    """Refaz ROUNDS: as prontas (DEFAULT) com as rondas da pessoa por cima. Uma etapa cuja etapa pronta não existe mais sai."""
    new_list = copy.deepcopy(DEFAULT)
    for rid, m in ((my_list or {}).get("rondas") or {}).items():
        if not isinstance(m, dict) or not re.fullmatch(r"[a-z0-9_]{1,20}", str(rid)):
            continue
        stages = []
        for x in m.get("etapas") or []:
            ready = _ready(x.get("de")) if isinstance(x, dict) else None
            if ready:
                e = copy.deepcopy(ready)
                e.update(id=str(x.get("id") or ready["id"]), pergunta=x.get("pergunta") or ready["pergunta"], de=x["de"])
                if x.get("pedido"):  # o modo avançado: a pessoa escreveu o que a IA lê
                    e["pedido"] = f"Use {e['precisa']}{{do_comodo}}. {x['pedido']}"
                    for k in ("pedido_com", "pedido_sem_onde"):
                        e.pop(k, None)
                    e["pedido_meu"] = x["pedido"]
            elif isinstance(x, dict) and x.get("ferramenta"):
                e = stage(str(x.get("id") or "livre"), x.get("nome_app") or "", x.get("titulo") or "", x.get("app") or "", x.get("nome_app") or "",
                       x["ferramenta"], x.get("pergunta") or "", f"Use {x['ferramenta']}{{do_comodo}} e conte o que há. {x.get('pedido') or ''}".strip(),
                       livre=True, pedido_meu=x.get("pedido") or "")
                e["orig"], e["da"] = e["id"], rid
            else:
                continue
            if m.get("onde") and x.get("quando"):  # O Quando perguntar (só numa ronda por cômodo)
                e["quando"] = str(x["quando"])
                for k in ("fora", "so"):
                    if isinstance(x.get(k), list) and x[k]:
                        e[k] = [str(c) for c in x[k]]
            stages.append(e)
        if stages:
            from_here = DEFAULT.get(rid)
            new_list[rid] = {"nome": str(m.get("nome") or (from_here or {}).get("nome") or "Ronda"), "onde": "comodo" if m.get("onde") else "",
                          "resumo": str(m.get("resumo") or (from_here or {}).get("resumo") or ""), "etapas": stages, "minha": not from_here, "mudada": bool(from_here)}
    ROUNDS.clear()
    ROUNDS.update(new_list)


def to_editor(enabled_ids=None, is_on=None):
    """As rondas para a tela de editar: [{id, nome, onde, minha, mudada, etapas: [{id, de?, ferramenta?, app, grupo, titulo,
    pergunta, pedido (o que a pessoa escreveu), le, ligada}]}]. ligada: o app e a opção (is_on) da etapa estão ligados agora."""
    ok = (lambda f: True) if enabled_ids is None else (lambda f: f in enabled_ids)
    return [{"id": rid, "nome": r["nome"], "resumo": r.get("resumo") or "", "onde": bool(r["onde"]), "minha": bool(r.get("minha")), "mudada": bool(r.get("mudada")),
             "etapas": [{"id": e["id"], **({"de": e["de"]} if e.get("de") else {"de": f"{rid}.{e['id']}"} if not e.get("livre") else {"ferramenta": e["precisa"]}),
                         "app": e["nome_app"], "grupo": e["grupo"], "titulo": e["titulo"], "pergunta": _display(e["pergunta"]),
                         "pedido": _display(e.get("pedido_meu") or ""), "quando": e.get("quando") or "", "le": bool(e.get("pedido")),
                         "ligada": all(ok(f) for f in needs_all(e)) and (not is_on or is_on(e.get("so_com")))} for e in r["etapas"]]}
            for rid, r in ROUNDS.items()]


def _resumo_inventaria(tool_def, every_one, person):
    """O resumo do InventarIA (os cômodos e o que está ligado lá), ou {} sem ele."""
    f = next((x for x in every_one if x["id"] == "inventario_resumo"), None)
    if not f:
        return {}
    text, error = tool_def.use(f, {}, person, "CorrerIA")
    if error:
        return {}
    try:
        d = json.loads(text)
    except (TypeError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


ROOMS = []  # Os cômodos da última leitura boa do InventarIA


def available(tool_def, person=None, from_before=()):
    """As rondas que dá para fazer agora: [{id, nome, resumo, etapas: [{id, titulo, app}], onde: [nomes dos cômodos], livre}]; sem nenhuma
    etapa possível, a ronda não aparece. livre: sem o InventarIA, a pessoa escreve o cômodo. Com ele ligado e sem responder, valem os
    cômodos da última leitura boa ou os das rondas anteriores (from_before, os mais recentes primeiro)."""
    global ROOMS
    every_one = tool_def.every_one()
    ids = {f["id"] for f in every_one}
    inv = _resumo_inventaria(tool_def, every_one, person)
    item_list = getattr(getattr(tool_def, "apps", None), "item_list", list)()
    is_enabled = with_resources(options(inv) | app_options(tool_def), item_list)
    rooms = [str(c.get("nome")) for c in inv.get("comodos") or [] if isinstance(c, dict) and c.get("nome")][:60]
    if rooms:
        ROOMS = rooms
    elif any(a.get("app") == "inventario" and a.get("ferramentas") for a in getattr(getattr(tool_def, "apps", None), "item_list", list)()):
        rooms = ROOMS or list(dict.fromkeys(str(n) for n in from_before if n))[:60]
    out = []
    for rid, r in ROUNDS.items():
        stages = [e for e in r["etapas"] if all(f in ids for f in needs_all(e)) and is_valid(e.get("so_com"), is_enabled, item_list)]
        if rid == "aparelhos" and "casa_estado" not in ids:  # Sem os aparelhos da casa, a ronda deles não faz sentido
            continue
        if stages and any(e["app"] != "correria" for e in stages):  # Só com a etapa daqui (a Memória da IA), a ronda não aparece
            where = rooms if r["onde"] else []
            out.append({"id": rid, "nome": r["nome"], "resumo": r["resumo"],
                        "etapas": [{"id": e["id"], "titulo": e["titulo"], "grupo": e["grupo"], "app": e["nome_app"] if e["app"] != "casa" or "casa_estado" in ids else "CorrerIA"} for e in stages],
                        "onde": where, "livre": bool(r["onde"]) and not where, "sem_onde": not r["onde"], "opcoes": sorted(is_enabled)})
    return out


def options(inv):
    """O que está ligado no InventarIA e muda as etapas: bens (Usar bens), consumiveis (Usar consumíveis), consumiveis_por_comodo e novidades."""
    o = inv.get("opcoes") or {}
    is_enabled = {k for k in ("bens", "consumiveis", "consumiveis_por_comodo", "novidades") if o.get(k) is True}
    if o.get("garantia") is not False:  # Controlar garantia; um InventarIA que não manda a chave conta como ligado
        is_enabled.add("garantia")
    return is_enabled


def app_options(tool_def):
    """O que os outros apps dizem que está ligado pelo Adicionar (os novos do correria.json): horas, o Salário por hora
     do GerencIA, que só põe o Horas trabalhadas ligado e pronto."""
    item_list = getattr(getattr(tool_def, "apps", None), "item_list", list)()
    return {"horas"} if any(a.get("app") == "gerencia" and a.get("ferramentas") and any(n.get("tipo") == "horas" for n in a.get("novos") or [])
                            for a in item_list) else set()


# O nome curto de cada opção e o recurso do app que diz a mesma coisa. O recursos do app manda; sem ele, vale o nome curto
FEATURE_OF = {"consumiveis": "inventario.consumiveis", "consumiveis_por_comodo": "inventario.consumiveis", "bens": "inventario.bens",
              "novidades": "inventario.novidades", "horas": "gerencia.horas", "garantia": "inventario.garantia"}


def with_resources(is_enabled, item_list):
    """As opções de antes com o recursos dos apps por cima: true liga, false desliga, sem dizer fica como estava (o
    consumiveis_por_comodo só sai com os consumíveis desligados; quem liga ele é o InventarIA)."""
    out = set(is_enabled)
    for k, key in FEATURE_OF.items():
        v = A.feature(item_list, key)
        if v is False:
            out.discard(k)
        elif v is True and k != "consumiveis_por_comodo":
            out.add(k)
    return out


def is_valid(only_with, is_enabled, item_list):
    """A etapa vale agora? so_com «app.id»: só o false do app desliga, e com mais de um («a.x|a.y») basta um; o nome curto: o que está em ligado."""
    if not only_with:
        return True
    return any(A.feature_enabled(item_list, x) for x in only_with.split("|")) if "." in only_with else only_with in is_enabled


def stage_of(rid, eid):
    return next((e for e in ROUNDS.get(rid, {}).get("etapas", []) if e["id"] == eid), None)


def is_accepted(every_one, fid, field):
    """A ferramenta tem esse campo na entrada? (o ResolvIA só filtra por cômodo com Usar cômodos ligado lá)"""
    f = next((x for x in every_one if x["id"] == fid), None)
    return bool(f and field in ((f.get("entrada") or {}).get("properties") or {}))


def question(rid, eid, where):
    return stage_of(rid, eid)["pergunta"].format(onde=where)


def request(rid, eid, where, every_one, n, total, is_enabled=()):
    """O que vai para a IA numa etapa que lê o app antes de perguntar (None: a etapa só pergunta). A pessoa vê só o rótulo.
    ligado: as opções do InventarIA (opcoes): uma etapa pode ter outro pedido com uma delas (pedido_com)."""
    r, e = ROUNDS[rid], stage_of(rid, eid)
    if not e.get("pedido"):
        return None
    model = next((t for k, t in (e.get("pedido_com") or {}).items() if k in is_enabled), e["pedido"])
    if not where:  # a etapa que é de um cômodo, numa ronda sem cômodo
        model = e.get("pedido_sem_onde") or model
    apply_filter = is_accepted(every_one, e["precisa"], "comodo")
    # Sem cômodo na ronda, o pedido escrito pela pessoa não pode dizer «do cômodo «»»
    text = model.format(onde=where, em=f" em «{where}»" if where else "",
                          do_comodo="" if not where else (f" do cômodo «{where}» (o campo comodo)" if apply_filter else (e.get("pedido_sem_filtro") or "").format(onde=where)))
    return "\n".join([
        f"{r['nome'].upper()}{f', cômodo «{where}»' if where else ''}, etapa {n} de {total}: {e['titulo']} ({e['nome_app']}).",
        text,
        (END.replace(AT_MOST, EVERY_ONE) if e.get("todos") else END).format(pergunta=question(rid, eid, where)),
    ] + ([e["depois"]] if e.get("depois") else []))


def label(rid, eid, where, n, total):
    e = stage_of(rid, eid)
    return f"{where or ROUNDS[rid]['nome']} · {e['grupo']}: {e['titulo']} ({n} de {total})"


# Numa etapa de consumíveis, tudo o que a pessoa manda é consumível
CONSUMABLES = ("Nesta etapa tudo o que eu citar ou mandar em foto é consumível: nunca pergunte se é bem ou consumível e nunca peça valor. "
               "Cadastre com inventario_cadastrar_itens no cômodo «Consumíveis»{usado}, com duracao_dias: a que eu disser; sem ela, a "
               "estimada pela leitura da foto (dizendo que é estimada); sem nenhuma das duas, pergunte só a duração. Antes de cadastrar, "
               "não repita o que já está nos consumíveis.")


# O mesmo para os outros grupos: o que a etapa é, o que mandar e o que nunca perguntar
RULES = {
    "Tarefas": "Nesta etapa tudo é tarefa do ResolvIA{do_onde}: ao criar uma, ligue-a ao cômodo{onde_q} (se a ferramenta tiver esse campo) e não "
               "pergunte prazo, pontos nem repetição que eu não disse; se houver mais de uma lista e eu não disse qual, escolha a que mais "
               "combina e diga qual foi. Para concluir ou mudar uma tarefa, use o id que a leitura das tarefas dá, nunca um id inventado.",
    "Rotinas": "Nesta etapa tudo é rotina da casa ou manutenção do CronologIA{do_onde}: ao criar ou mudar, mande o cômodo{onde_q} (se a "
               "ferramenta tiver esse campo); se eu não disse de quanto em quanto tempo, pergunte só isso. Para mudar ou tirar, use o id que a "
               "leitura dos cadastros dá.",
    "Itens": "Nesta etapa tudo é item da casa{do_onde} (não é consumível nem bem): cadastre no cômodo{onde_q}; sem valor dito, cadastre sem "
             "valor, sem perguntar. Uma foto é lida com o cômodo{onde_q}, sem consumiveis. Para mover ou apagar, use o código ou o id que a busca dá.",
    "Compras": "Nesta etapa tudo vai para a lista de compras do EconomIA: para pôr um produto basta o nome; não pergunte preço, marca nem loja.",
}


def of_consumables(e):
    """Uma etapa em que se cadastram ou conferem consumíveis no InventarIA (a de pôr na lista de compras, não)."""
    return bool(e) and e.get("app") == "inventario" and e.get("orig", e.get("id")) in ("cons_acabando", "cons_novo", "consumivel")


def rule_list(rid, e, where):
    """O contexto fixo da etapa, para a IA não perguntar o que a etapa já responde."""
    if of_consumables(e):
        return " " + CONSUMABLES.format(usado=f", com usado_em «{where}»" if where else "")
    r = RULES.get(e.get("grupo")) if e.get("da", rid) == "casa" and not e.get("livre") else None
    return " " + r.format(do_onde=f" do cômodo «{where}»" if where else "", onde_q=f" «{where}»" if where else "") if r else ""


def context(rid, eid, where):
    """O que a IA precisa saber quando a pessoa responde no meio de uma etapa."""
    e = stage_of(rid, eid)
    obj = ROUNDS[rid].get("resumo") or ""
    return (f"(Estou na {ROUNDS[rid]['nome']}{f', cômodo «{where}»' if where else ''}" + (f" (o objetivo dela: {obj.rstrip('.')})" if obj else "")
            + f", etapa {e['titulo']}: a minha próxima mensagem responde a «{e['pergunta'].format(onde=where)}». "
            f"As mudanças desta etapa são no {e['nome_app']}; responda só a isso, sem fazer outra pergunta; se eu disser que não há nada, diga só para eu tocar em Próxima."
            + rule_list(rid, e, where)
            + (" " + e["depois"] if e.get("depois") else "") + ")")


def attachment_context(e, kind):
    """A pessoa mandou um arquivo no meio da ronda: o que a IA precisa saber para não inventar (ela não vê o arquivo)."""
    que = "um PDF" if kind == "application/pdf" else "uma foto"
    return (f"(A pessoa mandou {que} junto com esta mensagem, no meio da ronda. Você não vê o arquivo. Ele é desta etapa, do "
            f"{e['nome_app']}: use só as ferramentas do {e['nome_app']} que recebem o arquivo. Para saber o que há nele, a de ler o "
            "arquivo; para cadastrar ou guardar, a que cadastra ou guarda, sem pedir o nome do que está nele (o módulo lê). Não use a "
            "ferramenta de outro módulo e não descreva o arquivo sem tê-lo lido."
            + (" A foto é de consumíveis: ao ler, mande consumiveis: true (a leitura traz só os consumíveis e diz os que já estão "
               "cadastrados); fale só do que a leitura trouxe." if of_consumables(e) and que == "uma foto" else "") + ")")


def without_attachment(e, kind):
    """A etapa é de um app que não recebe esse tipo de arquivo: diz isso, sem mandar o arquivo a outro app."""
    que = "um PDF" if kind == "application/pdf" else "uma foto" if str(kind or "").startswith("image/") else "esse arquivo"
    return f"Nesta etapa da ronda ({e['nome_app']}) não dá para usar {que}. Escreva o que você quer fazer aqui."


def open_(rid, eid, where, panels):
    """O link da etapa, {texto, href}, que abre o app dela já no lugar: o InventarIA no cômodo (ou nos consumíveis), o ResolvIA no Buscar
    com as tarefas do cômodo, o CronologIA nas Rotinas ou no Calendário. paineis: {app: /app/<slug>}; sem o endereço do app, None."""
    e = stage_of(rid, eid)
    base = (panels or {}).get(e["app"]) if e else None
    if not base:
        return None
    q, cons = urllib.parse.quote(where or "", safe=""), e["grupo"] == "Consumíveis" or "consum" in e.get("orig", e["id"])
    if e["app"] == "inventario":
        base += "/consumiveis" if cons else f"/comodo/{q}" if where else ""
    elif e["app"] == "resolvia":
        # Os dois jeitos de dizer onde abrir: o resto do endereço (o painel do Home Assistant passa por mensagem, também a uma tela que já estava
        # aberta) e o ?aba= (lido quando a tela carrega)
        base += f"/buscar/comodo/{q}?aba=buscar&comodo={q}" if where else "?aba=prazos"
    elif e.get("abre"):  # A etapa que diz a tela: a leitura não mostra qual é
        base += e["abre"]
    elif e["app"] == "cronologia":
        # Pelo que a etapa lê: a agenda no Calendário, o resumo de hoje no Agora, o placar nas Recompensas
        le = e.get("pedido") or ""
        if e.get("orig", e["id"]) == "agenda" or "cronologia_agenda" in le:
            base += "/calendario?aba=calendario"
        elif "cronologia_placar" in le:
            base += "/mais/recompensas"
        elif "cronologia_resumo" not in le:
            base += f"/mais/rotinas/comodo/{q}?aba=rotinas&comodo={q}" if where else "/mais/rotinas?aba=rotinas"
    return {"texto": f"Abrir no {e['nome_app']}", "href": base}


def and_more(text, did_find):
    """A lista mostra menos do que o TOTAL: uma última linha «- e mais N»."""
    rows = str(text or "").split("\n")
    items = [k for k, l in enumerate(rows) if re.match(r"\s*[-•–]\s+\S", l)]
    if not did_find or not items or did_find <= len(items) or re.search(r"\be mais \d+", rows[items[-1]], re.I):
        return text
    rows.insert(items[-1] + 1, f"- e mais {did_find - len(items)}")
    return "\n".join(rows)


TOTAL_RE = re.compile(r"^[ \t]*[«\"*]*TOTAL[ \t]*:[ \t]*(\d+)[»\"*.]*[ \t]*$\n?", re.M | re.I)


def total(text):
    """(N, o texto sem a linha) da resposta de uma etapa que leu: quantos a IA achou; None se ela não disse."""
    t = str(text or "")
    m = TOTAL_RE.search(t)
    return (int(m.group(1)), TOTAL_RE.sub("", t).strip()) if m else (None, t)


def merge_with(rid, stages, i, n):
    """A etapa i leu, não achou nada e a pergunta dela só vale com alguma coisa: a da etapa seguinte do mesmo grupo (a que vale sempre) vem na
    mesma mensagem. Devolve o índice dessa etapa, ou None. Chame depois do nothing_to_ask."""
    e = stage_of(rid, stages[i])
    if n != 0 or not e.get("se_tem") or i + 1 >= len(stages):
        return None
    p = stage_of(rid, stages[i + 1])
    return i + 1 if p["grupo"] == e["grupo"] and not p.get("pedido") else None


def nothing_to_ask(rid, stages, i, n):
    """Com 0 achados na etapa i (que leu), as etapas que ficam: saem as se_tem que só perguntam, logo depois, no mesmo grupo."""
    if n != 0:
        return stages
    g, stays, k = stage_of(rid, stages[i])["grupo"], list(stages[:i + 1]), i + 1
    while k < len(stages):
        e = stage_of(rid, stages[k])
        if e["grupo"] != g or e.get("pedido"):
            break
        if not e.get("se_tem"):
            stays.append(stages[k])
        k += 1
    return stays + list(stages[k:])


def empty(rid, eid, did_find):
    """A linha que o app escreve numa etapa que leu e cuja resposta veio sem texto: achou None é a leitura que não deu."""
    e = stage_of(rid, eid)
    if did_find is None:
        return f"Não consegui ler o {e['nome_app']} agora."
    zero, one, several = EMPTY.get(e.get("grupo"), (f"Nada encontrado no {e['nome_app']}.", "resultado", "resultados"))
    return zero if did_find == 0 else f"{did_find} {one if did_find == 1 else several} no {e['nome_app']}."


def tidy(text, rid, eid, where, ask=True, empty=None):
    """A resposta da IA numa etapa, arrumada para ler: a pergunta que a IA repete sai do texto, uma lista numa linha só («: - a - b») vira
    uma linha por item, e a pergunta da etapa vem no fim, em negrito (perguntar=False: sem ela)."""
    p = question(rid, eid, where)
    t = str(text or "").replace("\r\n", "\n")
    t = re.sub(r"\s*[«\"“*]*" + re.escape(p) + r"[»\"”*]*", "", t)
    t = re.sub(r"\s*(Você )?[Pp]ode(mos)? (seguir|ir|passar|avançar) para a próxima( etapa| pergunta)?[.!]?", "", t)  # a tela já tem o Próxima
    t = re.sub(r"(?<=[:.;])[ \t]+[-•–][ \t]+(?=\S)", "\n- ", t)       # o primeiro item, depois de «:»
    rows = []
    for l in t.split("\n"):
        if re.match(r"\s*[-•–]\s+", l):  # os outros itens da mesma linha
            l = re.sub(r"[ \t]+[-•–][ \t]+(?=[A-ZÀ-Ú0-9])", "\n- ", re.sub(r"^\s*[-•–]\s+", "- ", l))
            last = l.split("\n")
            m = re.match(r"(- .+?[.!?])\s+([A-ZÀ-Ú].+)$", last[-1])  # a frase que vem depois do último item
            if m and len(last) > 1:
                last[-1:] = [m.group(1).rstrip("."), "", m.group(2)]
            rows += last
        else:
            rows.append(l.strip())
    out = []
    for l in rows:  # a lista num parágrafo só dela (a tela desenha como lista)
        item = l.startswith("- ")
        if out and out[-1] and l and item != out[-1].startswith("- "):
            out.append("")
        out.append(l)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip() or empty or ""
    return (body + "\n\n" if body else "") + f"*{p}*" if ask else body or "Nada por aqui."
