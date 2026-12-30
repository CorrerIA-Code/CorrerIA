"""As opções do campo Modelo vêm do Google, da Anthropic e da OpenAI, não de uma lista fixa.

O que cada um serve fica em /data/modelos.json, fora do backup (a casa lê de novo): {provedor: {em, lista: [{id, nome, linha?, criado?}], sem_pensar?: [ids],
servidos: [ids], tipos: {tipo: número}, saiu?: {de, para, em}, novos?: [{id, avisado}], troca?: {de, para, em, visto?}, tentou?: {id,
em}, fim?: {id, dia, avisado, visto}}}. A lista é lida no Salvar e testar, ao ligar o app, a cada 12 horas e quando um pedido responde que o modelo não existe. Sem
internet ou com a resposta vazia, vale a última que veio ou a do provider_apis.py.

- Do Claude: o mais novo de cada linha (Fable, Opus, Sonnet, Haiku) que faz o que os apps pedem: o esforço, a resposta no formato, a foto
e o PDF.
- Do Gemini: os que conversam e pensam, um por família (o de número maior), sem os de uso especial, as prévias e os 2.x.
- Do ChatGPT: o de número maior de cada linha (Astra, Sol, Terra, Luna). A lista da OpenAI só traz o id: o que é de uso especial (a foto,
a voz, o cyber…) sai pelo nome.
- Do OpenRouter: o automático e os grátis; os pagos, só com a opção do cartão ligada. A lista dele muda toda semana: nenhum conta como novo.

Um modelo novo é avisado uma vez só, até alguém abrir a lista; O mais novo troca sozinho para o do mesmo tipo (a linha ou a família), com
o preço de antes e o de depois quando muda."""
import re
import threading
import time
from datetime import date, datetime

from ai import central as C
from ai import openrouter as O
from ai import provider_apis as P
from ai import starting_models
from shared import model_lifecycle, safe_files

VALID_FOR = 12 * 3600
AGAIN = 20 * 3600  # O modelo que não respondeu ao teste do O mais novo espera o dia seguinte
WARNS_BEFORE = 30  # dias: quanto antes a tela e o celular dizem que o modelo escolhido vai sair do ar
NOTIFIES_BY = 30 * 86400  # o aviso do modelo que saiu do ar, se a pessoa não escolhe outro (ficar com o que entrou não dispara nada)
RECURRINGS = {"gemini": P.GEMINI_MODELS, "claude": P.CLAUDE_MODELS, "chatgpt": P.CHATGPT_MODELS, "openrouter": O.MODELS}
BEGINNING = {"gemini": "gemini", "claude": "claude", "chatgpt": "gpt"}  # como começa o id de cada um
OWNER = {"gemini": "do Google", "claude": "da Anthropic", "chatgpt": "da OpenAI", "openrouter": "do OpenRouter"}
ROWS = ("fable", "opus", "sonnet", "haiku")  # do Claude, na ordem do campo: do mais capaz ao mais barato
# do Gemini: os de uso especial, as prévias e os que têm versão no fim do id; e os que saem do ar ou têm outro no lugar
OUT_RE = re.compile(r"(?:^|-)(?:image|nano-banana|tts|live|translate|audio|embedding|robotics|computer-use|preview|exp|experimental|latest|customtools|omni[\d.]*)(?:-|$)|-\d{3,}$")
HIDDEN_RE = re.compile(r"^gemini-(?:4-argon|4-hydrogen|2(?:\.\d+)?(?:-.*)?)$")
FAMILY_RE = re.compile(r"^gemini-(\d+(?:\.\d+)*)(?:-(.+))?$")
COMPARES = {"gemini-4-carbon": "o mais capaz", "gemini-3.5-flash-lite": "o mais barato"}
# A lista do Google traz o mesmo modelo com o número (gemini-4-helium) e sem ele (gemini-helium): o campo mostra um só
NO_NUMBER = {"gemini-helium": (4,)}
# do ChatGPT: a linha e o número (gpt-6.2-sol); sem a linha (gpt-5.5), com o que vem depois dela (gpt-6-astra-law) ou de uso especial, fora
GPT_RE = re.compile(r"^gpt-(\d+(?:\.\d+)*)-([a-z]+)$")
GPT_OUT = {"audio", "chat", "codex", "cyber", "image", "instruct", "latest", "live", "mini", "nano", "preview", "pro", "realtime", "research", "rosalind",
            "search", "transcribe", "translate", "tts", "turbo", "whisper"}


def leaving_text(soon):
    """«O Claude Opus 4.5 sai do ar em 22/01/2027. No lugar entra o Claude Opus 5.6.»"""
    return f"O {soon['de']} sai do ar em {'/'.join(reversed(soon['dia'].split('-')))}." + (f" No lugar entra o {soon['para']}." if soon["para"] else " Escolha outro modelo.")


def default_model(prov):
    """O modelo de uma chave nova enquanto a lista da empresa não veio."""
    return starting_models.DEFAULT.get(prov, O.FREE)


def is_valid(prov, model):
    """O id tem o formato dos modelos do provedor: o que o config.json aceita, mesmo sem estar na lista."""
    if prov == "openrouter":
        return O.is_model_id(model)
    return isinstance(model, str) and re.fullmatch(BEGINNING[prov] + r"-[a-z0-9.\-]{1,80}", model) is not None


def row(model):
    """A linha de um Claude pelo id (claude-opus-5-5 → opus; claude-3-5-sonnet-20241022 → sonnet)."""
    return next((p for p in str(model).split("-")[1:] if p.isalpha()), "")


def version(prov, model):
    """(o tipo, o número) de um modelo: claude-opus-5-6 → ("opus", [5, 6]); gemini-3.8-flash → ("flash", [3, 8]); sem número
    (o Helium), a família é o nome dele."""
    i = P.without_date(model)
    if prov == "openrouter":  # cada um é o seu próprio tipo: nenhum entra sozinho no lugar de outro
        return str(model), []
    if prov == "claude":
        return row(i), [int(p) for p in i.split("-") if p.isdigit()]
    if prov == "chatgpt":  # gpt-6.2-sol → ("sol", [6, 2])
        g = re.match(r"^gpt-(\d+(?:\.\d+)*)(?:-(.+))?$", i)
        return (g.group(2) or "", [int(n) for n in g.group(1).split(".")]) if g else (i.removeprefix("gpt-"), [])
    f = FAMILY_RE.match(i)
    return (f.group(2) or "", [int(n) for n in f.group(1).split(".")]) if f else (i.removeprefix("gemini-"), list(NO_NUMBER.get(i, ())))


def short(name):
    """O nome sem o do provedor: Claude Opus 5.6 → Opus 5.6 (o do ChatGPT, GPT-6.2 Sol, fica inteiro)."""
    return re.sub(r"^(?:Claude|Gemini) ", "", name)


def do_merge(names):
    """o A · o A e o B · o A, o B e o C"""
    x = [f"o {n}" for n in names]
    return " e ".join([", ".join(x[:-1])] * (len(x) > 1) + x[-1:])


def dollar(v):
    return "US$\u00a0" + (f"{v:.0f}" if v == int(v) else f"{v:.2f}").replace(".", ",")


def name_from_id(model):
    """O nome de um modelo que nenhuma lista tem mais: claude-opus-5-5 → Claude Opus 5.5; gemini-xenon → Gemini Xenon; gpt-6.2-sol
    → GPT-6.2 Sol; z-ai/glm-5.3:free → glm-5.3."""
    if "/" in str(model):
        return O.name_from_id(model)
    if str(model).startswith("gpt-"):
        number, *rest = P.without_date(model)[4:].split("-")
        return " ".join(["GPT-" + number, *(p[:1].upper() + p[1:] for p in rest)])
    t = re.sub(r"(?<=\d)-(?=\d)", ".", P.without_date(model))
    return " ".join(p[:1].upper() + p[1:] for p in t.split("-")).replace("Flash Lite", "Flash-Lite")


def _name(v, model):
    t = " ".join(str(v).split())[:60] if isinstance(v, str) else ""
    return t or name_from_id(model)


def from_claude(raw_items):
    """(a lista do campo, tudo o que ainda responde), do que a Anthropic mandou."""
    def has(m, *full_path):
        v = m.get("capabilities")
        if v is None:  # sem as capacidades na resposta, aceita: o teste do modelo confere
            return True
        for k in full_path:
            v = v.get(k) if isinstance(v, dict) else None
        return isinstance(v, dict) and v.get("supported") is True
    mine_list = [m for m in raw_items if is_valid("claude", m.get("id"))]
    fit = [m for m in mine_list if m.get("lifecycle") in (None, "active") and has(m, "effort", "medium") and has(m, "structured_outputs")
              and has(m, "image_input") and has(m, "pdf_input")]
    fit.sort(key=lambda m: str(m.get("created_at") or ""), reverse=True)
    out, sights = [], set()
    for m in fit:
        li = m["line"] if isinstance(m.get("line"), str) and m["line"] else ""
        if (li or m["id"]) not in sights:
            sights.add(li or m["id"])
            out.append({"id": m["id"], "nome": _name(m.get("display_name"), m["id"]), **({"linha": li} if li else {}),
                        **({"criado": str(m["created_at"])[:40]} if m.get("created_at") else {})})
    out.sort(key=lambda x: ROWS.index(x["linha"]) if x.get("linha") in ROWS else len(ROWS))
    return out, [m["id"] for m in mine_list if m.get("lifecycle") != "retired"]


def from_gemini(raw_items):
    """(a lista do campo, tudo o que ainda responde), do que o Google mandou."""
    mine_list = [(str(m.get("name") or "").removeprefix("models/"), m) for m in raw_items]
    mine_list = [(i, m) for i, m in mine_list if is_valid("gemini", i)]
    families, order = {}, [i for i, _ in P.GEMINI_MODELS]
    for i, m in mine_list:
        methods = m.get("supportedGenerationMethods")
        if m.get("thinking") is not True or "generateContent" not in (methods if isinstance(methods, list) else ()) or OUT_RE.search(i) or HIDDEN_RE.match(i):
            continue
        family, number = version("gemini", i)
        before = families.get(family)
        if not before or (number, i in order) > (before[0], before[1]["id"] in order):  # com o mesmo número, o que o app conhece
            families[family] = (number, {"id": i, "nome": _name(m.get("displayName"), i)})
    out = sorted(families.values(), key=lambda x: x[0], reverse=True)  # os que o app não conhece vêm antes, o número maior primeiro
    out.sort(key=lambda x: order.index(x[1]["id"]) if x[1]["id"] in order else -1)
    return [x for _, x in out], [i for i, _ in mine_list]


def from_chatgpt(raw_items):
    """(a lista do campo, tudo o que ainda responde), do que a OpenAI mandou. O que já tem dia para sair do ar (shutdown_date) não
    entra no campo."""
    mine_list = [m for m in raw_items if is_valid("chatgpt", m.get("id"))]
    known = [version("chatgpt", i)[0] for i, _ in P.CHATGPT_MODELS]
    rows = {}
    for m in mine_list:
        g = GPT_RE.match(m["id"])
        if not g or g.group(2) in GPT_OUT or m.get("shutdown_date"):
            continue
        li, number = version("chatgpt", m["id"])
        if li not in rows or number > rows[li][0]:
            rows[li] = (number, dict({"id": m["id"], "nome": name_from_id(m["id"]), "linha": li}))
    generation = max((n[0] for n, _ in rows.values()), default=0)
    out = [(li, x) for li, (n, x) in rows.items() if n[0] == generation or li in known]
    out.sort(key=lambda x: known.index(x[0]) if x[0] in known else -1)  # as linhas novas primeiro
    return [x for _, x in out], [m["id"] for m in mine_list]


READ = {"claude": from_claude, "gemini": from_gemini, "chatgpt": from_chatgpt, "openrouter": O.read_models}


def compare(prov, items):
    """«o mais capaz» e «o mais barato» nas opções, só quando o app conhece todas (a lista que vem não diz qual é qual). No OpenRouter, se
    lê fotos e se é pago."""
    if prov == "openrouter":
        return [dict(x, compara=" · ".join(brand)) if (brand := ["pago"] * bool(x.get("pago")) + ["lê fotos"] * bool(x.get("fotos"))) else x for x in items]
    if len(items) < 2:
        return items
    if prov == "gemini":
        if all(x["id"] in dict(P.GEMINI_MODELS) for x in items):
            return [dict(x, compara=COMPARES[x["id"]]) if x["id"] in COMPARES else x for x in items]
        return items
    if prov == "chatgpt":
        order = [version(prov, i)[0] for i, _ in P.CHATGPT_MODELS]
        mine_list = [version(prov, x["id"])[0] for x in items]
        brand = {order[0]: "o mais capaz", order[-1]: "o mais barato"} if set(mine_list) <= set(order) else {}
        return [dict(x, compara=brand[li]) if li in brand and mine_list.index(li) == n else x for n, (x, li) in enumerate(zip(items, mine_list))]
    rows = [row(x["id"]) for x in items]
    if not set(rows) <= set(ROWS):
        return items
    brand = {rows.index("fable" if "fable" in rows else "opus"): "o mais capaz"} if {"fable", "opus"} & set(rows) else {}
    if "haiku" in rows:
        brand[rows.index("haiku")] = "o mais barato"
    return [dict(x, compara=brand[i]) if i in brand else x for i, x in enumerate(items)]


class Models:
    def __init__(self, file, log=print, now=time.time):
        self.file, self.log, self.now = file, log, now
        self.lock = threading.Lock()

    def _part(self, prov):
        """O que está guardado de um provedor, só com o que vale (o arquivo pode ter estragado)."""
        d = safe_files.read_dict(self.file).get(prov)
        d = d if isinstance(d, dict) else {}
        item_list = [x for x in (d["lista"] if isinstance(d.get("lista"), list) else ()) if isinstance(x, dict) and is_valid(prov, x.get("id")) and isinstance(x.get("nome"), str) and x["nome"]]
        part = lambda k: d[k] if isinstance(d.get(k), dict) else {}  # noqa: E731
        number = lambda n: isinstance(n, list) and all(isinstance(x, int) for x in n)  # noqa: E731
        has_left, swap, did_try, end = part("saiu"), part("troca"), part("tentou"), part("fim")
        new_ones = [{"id": x["id"], "avisado": x.get("avisado") is True} for x in (d["novos"] if isinstance(d.get("novos"), list) else ())
                 if isinstance(x, dict) and is_valid(prov, x.get("id"))]
        return {"em": d.get("em"), "lista": item_list, "servidos": [i for i in (d["servidos"] if isinstance(d.get("servidos"), list) else ()) if is_valid(prov, i)],
                **({"tipos": t} if (t := {k: n for k, n in part("tipos").items() if number(n)}) else {}), **({"novos": new_ones} if new_ones else {}),
                **({"saiu": {k: has_left.get(k) for k in ("de", "para", "em")}} if is_valid(prov, has_left.get("de")) and is_valid(prov, has_left.get("para")) else {}),
                **({"troca": dict({k: swap.get(k) for k in ("de", "para", "em")}, visto=swap.get("visto") is True)} if is_valid(prov, swap.get("de")) and is_valid(prov, swap.get("para")) else {}),
                **({"sem_pensar": plain} if (plain := [i for i in (d["sem_pensar"] if isinstance(d.get("sem_pensar"), list) else ()) if is_valid(prov, i)]) else {}),
                **({"tentou": {k: did_try.get(k) for k in ("id", "em")}} if is_valid(prov, did_try.get("id")) else {}),
                **({"fim": {"id": end["id"], "dia": end.get("dia"), "avisado": end.get("avisado") is True, "visto": end.get("visto") is True}} if is_valid(prov, end.get("id")) else {})}

    def _write(self, prov, do_change):
        """A parte de um provedor de novo (mudar devolve ela, ou None para tirar); a do outro fica."""
        with self.lock:
            new_one = do_change(self._part(prov))
            d = {k: v for k, v in safe_files.read_dict(self.file).items() if k in RECURRINGS and k != prov}
            try:
                C._write_json(self.file, dict(d, **({prov: new_one} if new_one else {})))
            except OSError as e:
                self.log("Modelos: não consegui guardar a lista:", e)

    # ---------------------------------------------------------------- a lista
    def stash(self, prov, raw_items, other_key=False):
        """A lista que acabou de vir. Sem nenhum que sirva, fica a de antes. Devolve se guardou. other_key: a lista de uma chave
        que acabou de entrar pode ter modelos que a de antes não tinha, e nenhum conta como novo."""
        item_list, served = READ[prov](raw_items)
        if not item_list:
            self.log(f"Modelos: a lista do {C.AI_NAME[prov]} veio sem nenhum modelo que sirva aqui; fica a de antes.")
            return False
        def do_change(p):
            """Os novos são os de um tipo que a lista nunca mostrou ou de um número maior. O que o provedor já servia
            não é novo (o de antes, que volta quando o mais novo sai), nem nada da primeira leitura."""
            kinds = dict(p.get("tipos") or {version(prov, x["id"])[0]: version(prov, x["id"])[1] for x in p["lista"] if prov != "openrouter"})
            account, new_ones = bool(kinds) and not other_key and prov != "openrouter", [x for x in p.get("novos", ()) if x["id"] in [y["id"] for y in item_list]]
            for x in item_list if prov != "openrouter" else ():
                kind, number = version(prov, x["id"])
                if kind not in kinds or number > kinds[kind]:
                    kinds[kind] = number
                    if account and x["id"] not in p["servidos"]:
                        new_ones.append({"id": x["id"], "avisado": False})
            plain = [i for m in raw_items if prov == "gemini" and m.get("thinking") is not True and is_valid(prov, i := str(m.get("name") or "").removeprefix("models/"))]
            return dict({k: v for k, v in p.items() if k not in ("novos", "sem_pensar")}, **({"sem_pensar": plain} if plain else {}), em=self._time(), lista=item_list, servidos=served, tipos=kinds, **({"novos": new_ones} if new_ones else {}))
        self._write(prov, do_change)
        return True

    def _time(self):
        return datetime.fromtimestamp(self.now()).astimezone().isoformat(timespec="seconds")

    def _passed(self, at, seconds):
        """Já passou esse tempo, não há hora ou ela não se entende (o relógio do aparelho mudou)."""
        try:
            return not 0 <= self.now() - datetime.fromisoformat(at).timestamp() < seconds
        except (TypeError, ValueError, OverflowError, OSError):
            return True

    def stale(self, prov):
        """A lista tem mais de 12 horas, ou não há nenhuma."""
        return self._passed(self._part(prov)["em"], VALID_FOR)

    def delete(self, prov):
        """A chave saiu: a parte dela sai junto."""
        if safe_files.read_dict(self.file).get(prov) is not None:
            self._write(prov, lambda p: None)

    def item_list(self, prov, chosen="", paid_items=False):
        """As opções do campo Modelo: [{id, nome, compara?}]. O escolhido está sempre nelas: depois dos da linha dele (Claude e ChatGPT)
        ou no fim; se só muda a data no fim do id, é uma opção só, com o id do escolhido. pagos: também os do OpenRouter que gastam crédito."""
        recurrings = dict(RECURRINGS[prov])
        items = [{"id": x["id"], "nome": recurrings.get(P.without_date(x["id"])) or x["nome"], **{k: x[k] for k in ("fotos", "pago", "preco") if x.get(k)}}
                 for x in self._part(prov)["lista"] if paid_items or not x.get("pago")] or [{"id": i, "nome": n} for i, n in RECURRINGS[prov]]
        if chosen and chosen not in [x["id"] for x in items]:
            is_equal = next((x for x in items if P.without_date(x["id"]) == P.without_date(chosen)), None)
            if is_equal:
                is_equal["id"] = chosen
            else:
                rows = [version(prov, x["id"])[0] if prov != "gemini" else "" for x in items]
                where = max((i + 1 for i, li in enumerate(rows) if li and li == version(prov, chosen)[0]), default=len(items))
                items.insert(where, {"id": chosen, "nome": self.name(prov, chosen)})
        return compare(prov, items)

    def name(self, prov, model):
        """O nome para a tela: o do app, o que veio na lista ou, se ninguém tem mais, o tirado do id."""
        base = P.without_date(model)
        return dict(RECURRINGS[prov]).get(base) or next((x["nome"] for x in self._part(prov)["lista"] if P.without_date(x["id"]) == base), "") or name_from_id(model)

    def thinks(self, model):
        """O Gemini pensa? O que a lista do Google diz que não pensa não recebe o nível de raciocínio; de um que ela não traz, tenta."""
        return model not in self._part("gemini").get("sem_pensar", ())

    def reads_photos(self, prov, model):
        """O modelo lê fotos? Só o OpenRouter tem os que não leem; sem a lista, o teste do pedido confere."""
        return prov != "openrouter" or next((x.get("fotos") is True for x in self._part(prov)["lista"] if x["id"] == model), True)

    # ---------------------------------------------------------------- o que saiu do ar
    def serve(self, prov, model):
        return model in self._part(prov)["servidos"]

    def successor(self, prov, model):
        """Quem entra no lugar: o que a empresa manda usar, se a chave tem; o mais novo da mesma linha (Claude e ChatGPT) ou o padrão; sem
        eles, o primeiro que o app conhece, e só então o primeiro da lista. Vazio sem lista."""
        ids = [x["id"] for x in self._part(prov)["lista"] if not x.get("pago")]  # um pago nunca entra sozinho
        known_items = [i for i, _ in RECURRINGS[prov]]
        advised = (model_lifecycle.leaves(model) or {}).get("trocas", ()) if model else ()
        queue = [i for a in advised for i in ids if P.without_date(i) == P.without_date(a)] + [i for i in ids if prov != "gemini" and model and version(prov, i)[0] == version(prov, model)[0]] + [i for i in ids if P.without_date(i) == default_model(prov)] \
            + [i for i in ids if P.without_date(i) in known_items] + ids
        return next((i for i in queue if i != model), "")

    def default_value(self, prov):
        """O modelo de uma chave nova: o mais novo da linha do padrão (o Opus, o Helium, o Sol) que não tem dia para sair do ar; sem um na lista da chave, outro que
        o app conhece, também sem dia para sair."""
        first, known = default_model(prov), [i for i, _ in RECURRINGS[prov]]
        stay = [x["id"] for x in self._part(prov)["lista"] if not x.get("pago") and not model_lifecycle.leaves(x["id"])]
        line = [i for i in stay if prov != "openrouter" and version(prov, i)[0] == version(prov, first)[0]]
        return max(line, key=lambda i: version(prov, i)[1], default="") or next((i for i in stay if P.without_date(i) in (first, *known)), "") or self.successor(prov, "") or first

    def replaced(self, prov, src, to):
        """O modelo saiu do ar e outro entrou no lugar: a tela diz, até a pessoa escolher (ou por 30 dias)."""
        self._write(prov, lambda p: dict(p, saiu={"de": src, "para": to, "em": self._time()}))

    def chose(self, prov):
        """Outro modelo entrou: o aviso do que saiu do ar e o da troca do O mais novo eram do anterior."""
        if {"saiu", "troca"} & set(self._part(prov)):
            self._write(prov, lambda p: {k: v for k, v in p.items() if k not in ("saiu", "troca")})

    def has_left(self, prov, current):
        """{de, para} com os nomes, enquanto o que entrou no lugar é o modelo de agora; None: nada a dizer."""
        s = self._part(prov).get("saiu")
        return {k: self.name(prov, s[k]) for k in ("de", "para")} if s and s["para"] == current and not self._passed(s["em"], NOTIFIES_BY) else None

    # ---------------------------------------------------------------- o que vai sair
    def leaving(self, prov, current):
        """{de, dia, para} com os nomes, nos 30 dias antes de o modelo escolhido sair do ar; None: nada a dizer."""
        row = model_lifecycle.leaves(current) if prov != "openrouter" else None
        if not row:
            return None
        left = (date.fromisoformat(row["dia"]) - datetime.fromtimestamp(self.now()).date()).days
        following = self.successor(prov, current)
        return {"de": self.name(prov, current), "dia": row["dia"], "para": self.name(prov, following) if following else ""} if 0 < left <= WARNS_BEFORE else None

    def _leaving_line(self, prov, current, not_told):
        """A frase do que vai sair, até alguém abrir a lista (ou, com not_told, até o celular contar). O dia que muda conta de novo."""
        soon, told = self.leaving(prov, current), self._part(prov).get("fim") or {}
        if not soon or told.get("id") == current and told.get("dia") == soon["dia"] and told["avisado" if not_told else "visto"]:
            return ""
        return leaving_text(soon)

    def _told_leaving(self, prov, current, how):
        """how: «avisado» (o celular) ou «visto» (alguém abriu a lista)."""
        soon = self.leaving(prov, current)
        if soon:
            same = lambda p: (p.get("fim") or {}).get("id") == current and p["fim"]["dia"] == soon["dia"]  # noqa: E731
            self._write(prov, lambda p: dict(p, fim={**(p["fim"] if same(p) else {"id": current, "dia": soon["dia"], "avisado": False, "visto": False}), how: True}))

    # ---------------------------------------------------------------- O mais novo
    def newest(self, prov, model):
        """O mais novo do mesmo tipo que a lista oferece (Flash com Flash, Sonnet com Sonnet); sem outro, o próprio."""
        kind, number = version(prov, model)
        return next((x["id"] for x in self._part(prov)["lista"] if version(prov, x["id"])[0] == kind and version(prov, x["id"])[1] > number), model)

    def can_try(self, prov, model):
        """O que não respondeu ao teste espera o dia seguinte."""
        t = self._part(prov).get("tentou")
        return not t or t["id"] != model or self._passed(t["em"], AGAIN)

    def did_not_answer(self, prov, model):
        self._write(prov, lambda p: dict(p, tentou={"id": model, "em": self._time()}))

    def rose(self, prov, src, to):
        """O mais novo entrou sozinho no lugar do de antes."""
        self._write(prov, lambda p: dict({k: v for k, v in p.items() if k != "tentou"}, troca={"de": src, "para": to, "em": self._time()}))

    # ---------------------------------------------------------------- O que a tela e o celular contam
    def _swap_sentence(self, prov, t, new_item, day=None):
        """Com o preço diferente, o antes e o depois. O preço de um modelo que acabou de sair pode chegar no dia seguinte (o prices.py):
        até lá, a frase manda conferir no site e, com o preço na tabela, a frase dele aparece se for outro."""
        src, to, before, after = short(self.name(prov, t["de"])), self.name(prov, t["para"]), P.price(t["de"], day), P.price(t["para"], day)
        entered = f"O {to} entrou no lugar do {src}."
        if not before or not after:
            return "" if t["visto"] else f"{entered} Confira o preço no site {OWNER[prov]}."
        changed = [f"{the_what} de {dollar(a)} para {dollar(d)}" for the_what, a, d in zip(("para ler,", "para responder,"), before, after) if a != d]
        if changed:
            return f"{entered} O preço por milhão de tokens mudou: {' e '.join(changed)}."
        return f"Saiu o {to}, que já entrou no lugar do {src}." if new_item else ""

    def rows(self, prov, current, to_be_notified=False, day=None):
        """As frases de uma novidade, até alguém abrir a lista de modelos. to_be_notified: só com o que o celular não contou."""
        p = self._part(prov)
        new_ones = [x["id"] for x in p.get("novos", ()) if not (to_be_notified and x["avisado"])]
        t = p.get("troca") if (p.get("troca") or {}).get("para") == current else None
        sentence = self._swap_sentence(prov, t, t["para"] in new_ones, day) if t and (t["para"] in new_ones or not to_be_notified) else ""
        new_ones = [i for i in new_ones if not (sentence and i == t["para"])]
        end = self._leaving_line(prov, current, to_be_notified)
        return ([end] if end else []) + ([sentence] if sentence else []) + ([f"{'Saiu' if len(new_ones) == 1 else 'Saíram'} {do_merge([self.name(prov, i) for i in new_ones])}."] if new_ones else [])

    def did_notify(self, prov, current=""):
        """O celular já contou (ou o aviso está desligado): nenhum destes avisa depois."""
        self._told_leaving(prov, current, "avisado")
        if any(not x["avisado"] for x in self._part(prov).get("novos", ())):
            self._write(prov, lambda p: dict(p, novos=[dict(x, avisado=True) for x in p.get("novos", ())]))

    def saw(self, prov, current=""):
        """Alguém abriu a lista: as frases saem. A troca sem o preço na tabela fica guardada, para contar o preço quando ele vier."""
        self._told_leaving(prov, current, "visto")
        p = self._part(prov)
        if not p.get("novos") and not p.get("troca"):
            return
        no_price = p.get("troca") and not (P.price(p["troca"]["de"]) and P.price(p["troca"]["para"]))
        self._write(prov, lambda p: dict({k: v for k, v in p.items() if k not in ("novos", "troca")}, **({"troca": dict(p["troca"], visto=True)} if no_price and p.get("troca") else {})))
