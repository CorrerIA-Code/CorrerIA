"""Os pedidos de programação. Quem trabalha é o coding_helper.py, no computador da pessoa, com o Claude Code, o Antigravity ou o Codex dela; aqui
ficam a fila, o andamento e o Sim.

O ajudante vem buscar (o CorrerIA nunca entra no computador): POST /ajudante/entrar troca o código do arquivo baixado pela chave, e POST
/ajudante/vez leva o que aconteceu e traz o que fazer. Os dois lados assinam o que mandam com a chave, que não anda mais pela rede."""
import copy
import json
import os
import re
import secrets
import threading
import time

from integrations import coding_helper
import contextlib
from shared.text_sizes import NAME

PROGRAMS = ("claude", "agy", "codex")
NAMES = coding_helper.NAMES
CODE_VALID, NO_SIGNAL, SLACK = 15 * 60, 75, 10 * 60 * 1000
STORES, STEPS, MAX_BODY, MAX_MACHINES = 40, 120, 12_000_000, 500  # na lista e à vista; os pedidos mais velhos e os outros passos ficam em arquivos
MAX_STEP = 20_000  # letras de um passo no arquivo; na lista, SHORT_STEP
SHORT_STEP = 1_300
ALIVE_ONES = ("fila", "fazendo", "pede")
NO_PC = "Nenhum computador ligado. Ligue o computador do ajudante e tente de novo."
GONE = "Esse pedido não existe mais."
CLOSED_EVENT = "O ajudante fechou no meio do pedido. Veja no computador o que ficou feito."


class CodingError(ValueError):
    pass


class Coding:
    """opcoes: {ia: "auto" ou o programa, fora: [os projetos não liberados]}; avisar(pedido, titulo, texto): o aviso no celular de quem pediu."""

    def __init__(self, folder, options, log, notify=None, clock=time.time):
        self.file, self.folder, self.options, self.log, self.notify, self.clock = os.path.join(folder, "programar.json"), os.path.join(folder, "programar"), options, log, notify or (lambda *a: None), clock
        self.change, self.codes, self.alive = threading.Condition(threading.RLock()), {}, {}
        try:
            with open(self.file, encoding="utf-8") as f:
                v = json.load(f)
            self.machines, self.requests = dict(v["maquinas"]), list(v["pedidos"])
        except (OSError, ValueError, KeyError, TypeError):
            self.machines, self.requests = {}, []

    def _write(self):
        try:
            coding_helper.write(self.file, {"maquinas": self.machines, "pedidos": self.requests})
        except OSError as e:
            self.log("Programar: não gravei:", type(e).__name__)

    # ---------- o computador
    def download(self, address):
        """O coding_helper.py com o endereço e o código dele escritos."""
        address = str(address or "").strip().rstrip("/")
        if not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]{3,250}", address):
            raise CodingError("O endereço começa com http:// ou https://, sem nada depois da porta.")
        with self.change:
            if len(self.machines) >= MAX_MACHINES:
                raise CodingError(f"Já são {MAX_MACHINES} computadores. Tire um antes.")
            code, now = secrets.token_urlsafe(18), self.clock()
            self.codes = {c: q for c, q in self.codes.items() if q > now}
            self.codes[code] = now + CODE_VALID
        def read(name):
            with open(os.path.join(os.path.dirname(os.path.abspath(coding_helper.__file__)), name + ".py"), encoding="utf-8") as f:
                return f.read()
        # um arquivo só: a parte que mora em outro entra no lugar da linha que a importa
        t = re.sub(r"(?m)^from integrations\.(coding_\w+) import .*\n", lambda m: read(m[1]), read("coding_helper"))
        return t.replace('\nADDRESS = ""', f'\nADDRESS = "{address}"', 1).replace('\nCODE = ""', f'\nCODE = "{code}"', 1)

    def enter(self, body):
        """O código vira a chave deste computador; None quando não vale."""
        try:
            v = json.loads(body)
            code, name = str(v["codigo"]), " ".join(str(v.get("nome") or "Computador").split())[:NAME]
        except (ValueError, KeyError, TypeError):
            return None
        with self.change:
            now = self.clock()
            if self.codes.pop(code, 0) <= now:  # o código tem 144 bits e vale uma vez: um limite de erros só deixaria a pessoa para fora
                return None
            for i in [i for i, m in self.machines.items() if m["nome"] == name]:  # o mesmo computador, baixado de novo
                self._remove(i)
            mid, key = secrets.token_hex(6), secrets.token_hex(32)
            self.machines[mid] = {"nome": name, "chave": key, "desde": int(now)}
            self._write()
        self.log("Programar: computador ligado:", name)
        return {"id": mid, "chave": key}

    def _remove(self, mid):
        self.machines.pop(mid, None)
        self.alive.pop(mid, None)
        for p in self.requests:
            if p["maquina"] == mid and p["estado"] in ALIVE_ONES:
                self._finished(p, "erro", erro="O computador saiu do CorrerIA.")

    def remove(self, mid):
        with self.change:
            if mid not in self.machines:
                raise CodingError("Esse computador já saiu.")
            self._remove(mid)
            self._write()
            self.change.notify_all()

    def is_enabled(self, mid):
        return self.clock() - (self.alive.get(mid) or {}).get("visto", 0) < NO_SIGNAL

    def has(self):
        return bool(self.machines)

    # ---------- a ida e volta do ajudante: (status, corpo, assinatura)
    def occasion(self, header, body):
        m = re.fullmatch(r"([0-9a-f]{12})\.(\d{10,16})\.([0-9a-f]{64})", str(header or ""))
        with self.change:
            maq = self.machines.get(m.group(1)) if m else None
        if not maq:
            return 401, b"{}", ""
        mid, n, key, now = m.group(1), int(m.group(2)), bytes.fromhex(maq["chave"]), int(self.clock() * 1000)
        if not secrets.compare_digest(m.group(3), coding_helper.sign(key, "pedido", "vez", n, body)):
            return 401, b"{}", ""
        with self.change:
            v = self.alive.setdefault(mid, {"n": 0, "programas": {}, "projetos": [], "foi": {}})
            if abs(n - now) > SLACK or n <= v["n"]:
                return 409, json.dumps({"agora": max(now, v["n"] + 1)}).encode(), ""
            v["n"] = n
            try:
                c = json.loads(body)
                self._arrived(mid, v, c)
                waits = max(0, min(25, int(c.get("espera") or 0)))
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                self.log("Programar: não entendi o ajudante:", type(e).__name__)
                return 400, b"{}", ""
            end = time.monotonic() + waits
            while True:
                r = self._what_to_make(mid, set(map(str, c.get("tenho") or [])))
                missing = end - time.monotonic()
                if r or missing <= 0 or mid not in self.machines:
                    break
                self.change.wait(missing)
                v["visto"] = self.clock()
        out = json.dumps(r, ensure_ascii=False).encode()
        return 200, out, coding_helper.sign(key, "resposta", "vez", n, out)

    def _arrived(self, mid, v, c):
        v.update(visto=self.clock(), velho=str(c.get("v")) != coding_helper.VERSION,
                 programas={p: self._program(c["programas"].get(p)) for p in PROGRAMS if isinstance((c.get("programas") or {}).get(p), dict)},
                 projetos=[{"id": str(x["id"])[:20], "nome": str(x["nome"])[:NAME]} for x in (c.get("projetos") or [])[:coding_helper.MAX_LIST]])
        i_have, has_touched = set(map(str, c.get("tenho") or [])), False
        for e in c.get("eventos") or []:
            p = next((p for p in self.requests if p["id"] == e.get("id") and p["maquina"] == mid), None)
            if p and e["n"] > p["n"] and p["estado"] in ALIVE_ONES:
                p["n"], has_touched = e["n"], True
                self._event(p, e)
        for p in self.requests:
            if p["maquina"] == mid and p["estado"] in ALIVE_ONES:
                if p["id"] in i_have:
                    if p["estado"] == "fila":
                        p["estado"], has_touched = "fazendo", True
                elif p["estado"] != "fila":  # o ajudante reiniciou: o pedido que estava nele não volta
                    self._finished(p, "erro", erro=CLOSED_EVENT)
                    has_touched = True
        if has_touched:
            self._write()

    @staticmethod
    def _program(x):
        lim = {}
        for j in ("5h", "semana"):
            l = (x.get("limites") or {}).get(j)
            if isinstance(l, dict) and isinstance(l.get("resta"), (int, float)):
                lim[j] = {"resta": max(0, min(100, int(l["resta"]))), "volta": int(l.get("volta") or 0)}
        return {"tem": x.get("tem") is True, "versao": str(x.get("versao") or "")[:30], "logado": x.get("logado") is not False, "limites": lim, "unread": x.get("unread") is True}

    def _event(self, p, e):
        t, text = e.get("t"), str(e.get("texto") or "")
        if t in ("passo", "fala"):
            p["passos"] = (p["passos"] + [{"t": t, "texto": text[:SHORT_STEP]}])[-STEPS:]
            p["passos_n"] = p.get("passos_n", 0) + 1
            self._store_step(p["id"], {"t": t, "texto": text[:MAX_STEP]})
        elif t == "pede":
            p.update(estado="pede", pede={"k": str(e["k"]), "motivo": str(e["motivo"])[:80], "comando": str(e["comando"])[:1500], "sim": None})
            self._notifies(p, f"{p['projeto_nome']}: posso {p['pede']['motivo']}?", p["pede"]["comando"][:200])
        elif t == "respondida":
            if p["pede"] and p["pede"]["k"] == e.get("k"):
                p.update(estado="fazendo", pede=None)
        elif t == "fim":
            file_list = [{"nome": str(a["nome"])[:300], "mais": int(a["mais"]), "menos": int(a["menos"])} for a in (e.get("mudou") or [])[:coding_helper.MAX_LIST]]
            diff = str(e.get("dif") or "")[:coding_helper.MAX_DIFF]
            if diff:
                try:
                    os.makedirs(self.folder, exist_ok=True)
                    with os.fdopen(os.open(self._diff(p["id"]), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                        f.write(diff)
                except OSError as x:
                    self.log("Programar: não guardei a diferença:", type(x).__name__)
            self._finished(p, "parado" if e.get("parou") else "erro" if e.get("erro") else "pronto", texto=text[:coding_helper.MAX_ANSWER], erro=str(e.get("erro") or "")[:700],
                         mudou=file_list, enviar=[{"repo": str(x["repo"])[:80], "n": int(x["n"])} for x in (e.get("enviar") or [])[:coding_helper.MAX_LIST]])

    def _finished(self, p, state, **d):
        p.update({"texto": "", "erro": "", "mudou": [], "enviar": []}, **d)
        p.update(estado=state, pede=None, fim=int(self.clock()), parar=False)
        if state != "parado":
            self._notifies(p, f"{p['projeto_nome']}: " + ("não deu" if state == "erro" else "pronto, posso enviar para o GitHub?" if p["enviar"] else "pronto"), (p["erro"] or p["texto"])[:200])

    def _notifies(self, p, title, text):
        threading.Thread(target=self.notify, args=(copy.deepcopy(p), title, text), daemon=True).start()

    def _diff(self, pid):
        return os.path.join(self.folder, f"{pid}.diff")

    def _what_to_make(self, mid, i_have):
        r, mine_list = {}, [p for p in self.requests if p["maquina"] == mid and p["estado"] in ALIVE_ONES]
        make = [{k: p[k] for k in ("id", "programa", "projeto", "texto", "conversa", "continua", "liberado")} for p in mine_list if p["estado"] == "fila" and p["id"] not in i_have and not p["parar"]]
        if make:
            r["fazer"] = [dict({k: v for k, v in x.items() if k != "liberado"}, enviar=x["liberado"]) for x in make]
        v = self.alive.get(mid) or {}
        was_done, now = v.setdefault("foi", {}), self.clock()  # o que já foi dito vai de novo a cada 5 segundos, até o ajudante confirmar
        new_item = lambda k: now - was_done.get(k, 0) >= 5 and not was_done.update({k: now})
        say = [{"id": p["id"], "k": p["pede"]["k"], "sim": p["pede"]["sim"]} for p in mine_list if p["pede"] and p["pede"]["sim"] is not None and new_item(p["pede"]["k"])]
        if say:
            r["dizer"] = say
        # também o que parou aqui com o computador sem sinal: ele volta e ainda está fazendo
        stopped = [p["id"] for p in self.requests if p["maquina"] == mid and (p["parar"] if p["estado"] in ALIVE_ONES else p["estado"] == "parado")]
        stop = [i for i in stopped if i in i_have and new_item("parar " + i)]
        if stop:
            r["parar"] = stop
        if v.pop("ler_limites", False):
            r["limites"] = True
        return r

    # ---------- o que a tela e a Conversa pedem
    def _projects(self):
        """[(o computador, o projeto)] dos ligados, sem os não liberados."""
        outside = set(self.options()["fora"])
        return [(m, x) for m in self.machines if self.is_enabled(m) for x in self.alive[m]["projetos"] if x["id"] not in outside]

    def choose(self, mid, ia=None):
        """A IA de início deste computador: a escolhida ou a que tem mais limite (vale o menor dos dois). ia="auto": a do limite."""
        ps = {p: x for p, x in (self.alive.get(mid) or {}).get("programas", {}).items() if x["tem"] and x["logado"]}
        ia = ia or self.options()["ia"]
        if ia in ps:
            return ia
        if not ps:
            raise CodingError("Nenhum programa pronto nesse computador. Veja o que falta em Mais › Programar.")
        return max(ps, key=lambda p: (min([l["resta"] for l in ps[p]["limites"].values()] or [50]), -PROGRAMS.index(p)))

    def ask_for(self, text, project, program, person):
        text = str(text or "").strip()
        if not text:
            raise CodingError("Escreva o que fazer.")
        if len(text) > coding_helper.MAX_TEXT:
            raise CodingError(f"O pedido passou de {coding_helper.MAX_TEXT} letras.")
        with self.change:
            all_items = self._projects()
            if not all_items:
                raise CodingError(NO_PC if not any(self.is_enabled(m) for m in self.machines) else "Nenhum projeto liberado. Escolha em Configurações › Programar.")
            found = next(((m, x) for m, x in all_items if x["id"] == project), None)
            if not found:
                raise CodingError("Escolha um projeto.")
            mid, proj = found
            return self._new(mid, proj, self._can_use(mid, program), text, person)

    def _can_use(self, mid, program):
        if program in ("", None, "auto"):
            return self.choose(mid)
        if program == "limite":
            return self.choose(mid, "auto")
        x = self.alive[mid]["programas"].get(program) if program in PROGRAMS else None
        if not x or not x["tem"]:
            raise CodingError(f"O {NAMES.get(program, 'programa')} não está instalado nesse computador.")
        if not x["logado"]:
            raise CodingError(f"O {NAMES[program]} está sem conta. No computador, rode: {coding_helper.ENTER[program]}")
        return program

    def _new(self, mid, proj, program, text, person, before=None, is_released=False):
        if any(p["maquina"] == mid and p["projeto"] == proj["id"] and p["estado"] in ALIVE_ONES for p in self.requests):
            raise CodingError(f"Já tem um pedido em andamento em {proj['nome']}. Espere ou pare esse.")
        pid = secrets.token_hex(6)
        p = {"id": pid, "maquina": mid, "projeto": proj["id"], "projeto_nome": proj["nome"], "programa": program, "texto_pedido": text, "texto": text, "conversa": before["conversa"] if before else pid,
             "continua": bool(before), "liberado": is_released, "estado": "fila", "passos": [], "pede": None, "parar": False, "n": 0, "pessoa": person, "inicio": int(self.clock()), "fim": 0, "erro": "", "mudou": [], "enviar": []}
        self.requests.append(p)
        for x in [x for x in self.requests if x["estado"] not in ALIVE_ONES][:max(0, len(self.requests) - STORES)]:  # os mais velhos saem da lista, e ficam em Ver os anteriores
            self._put_away(x)
        self._write()
        self.change.notify_all()
        return pid

    def _keep(self, p):
        """Grava o que mudou num pedido, da lista ou dos antigos."""
        if p in self.requests:
            self._write()
        else:
            coding_helper.write(self._old_file(p), p)

    # ---------- os pedidos mais velhos que os da lista: um arquivo cada, até alguém apagar
    def _old_file(self, p):
        return os.path.join(self.folder, f"{int(p['inicio']):012d}-{p['id']}.json")

    def _put_away(self, p):
        try:
            os.makedirs(self.folder, exist_ok=True)
            coding_helper.write(self._old_file(p), p)
        except OSError as e:  # sem lugar para guardar, ele continua na lista
            self.log("Programar: não guardei um pedido antigo:", type(e).__name__)
        else:
            self.requests.remove(p)

    def _old_ones(self):
        """Os nomes dos arquivos, do mais novo para o mais velho."""
        try:
            return sorted((n for n in os.listdir(self.folder) if re.fullmatch(r"\d{12}-[0-9a-f]{12}\.json", n)), reverse=True)
        except OSError:
            return []

    def _read_old(self, name):
        try:
            with open(os.path.join(self.folder, name), encoding="utf-8") as f:
                p = json.load(f)
            return p if isinstance(p, dict) and p.get("id") == name[13:25] else None
        except (OSError, ValueError):
            return None

    def older(self, after=""):
        """{pedidos, mais}: os STORES guardados antes do pedido `after`; sem ele, os primeiros."""
        with self.change:
            names = self._old_ones()
            k = next((n + 1 for n, name in enumerate(names) if name[13:25] == after), 0)
            page = names[k:k + STORES]
            return {"pedidos": [self._shown(p) for p in map(self._read_old, page) if p], "mais": len(names) > k + STORES}

    def _store_step(self, pid, step):
        with contextlib.suppress(OSError):
            os.makedirs(self.folder, exist_ok=True)
            with os.fdopen(os.open(self._steps(pid), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
                f.write(json.dumps(step, ensure_ascii=False) + "\n")

    def _steps(self, pid):
        return os.path.join(self.folder, f"{pid}.passos")

    def steps(self, pid):
        """Todos os passos de um pedido, na ordem."""
        with self.change:
            p = self._find(pid)
            out = []
            with contextlib.suppress(OSError), open(self._steps(p["id"]), encoding="utf-8") as f:
                for row in f:
                    with contextlib.suppress(ValueError):
                        out.append(json.loads(row))
            return out or p["passos"]  # o de uma versão de antes só tem os da lista

    def _forget(self, p):
        if p in self.requests:
            self.requests.remove(p)
        for file in (self._diff(p["id"]), self._steps(p["id"]), self._old_file(p)):
            with contextlib.suppress(OSError):
                os.remove(file)

    def _find(self, pid):
        p = next((p for p in self.requests if p["id"] == pid), None) or next((self._read_old(n) for n in self._old_ones() if n[13:25] == pid), None)
        if not p:
            raise CodingError(GONE)
        return p

    def resume(self, pid, text, person, is_released=False):
        """Mais um pedido na mesma conversa do programa."""
        text = str(text or "").strip()
        if not text:
            raise CodingError("Escreva o que fazer.")
        with self.change:
            a = self._find(pid)
            if not self.is_enabled(a["maquina"]):
                raise CodingError(NO_PC)
            if not any(m == a["maquina"] and x["id"] == a["projeto"] for m, x in self._projects()):
                raise CodingError("Esse projeto não está mais liberado.")
            new_item = self._new(a["maquina"], {"id": a["projeto"], "nome": a["projeto_nome"]}, self._can_use(a["maquina"], a["programa"]), text[:coding_helper.MAX_TEXT], person, a, is_released)
            a["enviar"] = []  # a pergunta do fim já foi respondida
            self._keep(a)
            return new_item

    def answer(self, pid, yes, person, k=""):
        """O Sim ou o Não: do meio (k, o comando que o programa quer rodar) ou do fim (enviar para o GitHub)."""
        with self.change:
            p = self._find(pid)
            if p["estado"] == "pede":
                if p["pede"]["k"] != k or p["pede"]["sim"] is not None:
                    raise CodingError("Essa pergunta já foi respondida.")
                p["pede"]["sim"] = yes is True
                self._write()
                self.change.notify_all()
            elif p["enviar"] and p["estado"] == "pronto" and not k:
                if yes:
                    return self.resume(pid, "Enviar para o GitHub", person, True)
                p["enviar"] = []
                self._keep(p)
            else:
                raise CodingError("Essa pergunta já foi respondida.")
        return pid

    def stop(self, pid):
        with self.change:
            p = self._find(pid)
            if p["estado"] not in ALIVE_ONES:
                return
            if p["estado"] == "fila" or not self.is_enabled(p["maquina"]):
                self._finished(p, "parado")
            else:
                p["parar"] = True
            self._write()
            self.change.notify_all()

    def delete(self, pid):
        with self.change:
            p = self._find(pid)
            if p["estado"] in ALIVE_ONES:
                raise CodingError("Pare o pedido antes de apagar.")
            self._forget(p)
            self._write()

    def difference(self, pid):
        with self.change:
            self._find(pid)
        try:
            with open(self._diff(pid), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def read_limits(self):
        with self.change:
            for m in self.machines:
                if self.is_enabled(m):
                    self.alive[m]["ler_limites"] = True
            self.change.notify_all()

    @staticmethod
    def _shown(p):
        """O pedido como a tela mostra."""
        return dict({k: p[k] for k in ("id", "maquina", "projeto", "projeto_nome", "programa", "estado", "passos", "pede", "inicio", "fim", "erro", "mudou", "enviar")}, pedido=p["texto_pedido"], parando=bool(p["parar"]),
                    texto=p["texto"] if p["estado"] not in ALIVE_ONES else "", tem_dif=bool(p["mudou"]), passos_n=p.get("passos_n") or len(p["passos"]), quem=(p["pessoa"] or {}).get("nome") or "")

    def screen(self):
        with self.change:
            return copy.deepcopy({
                "maquinas": [{"id": i, "nome": m["nome"], "ligado": self.is_enabled(i), "velho": bool((self.alive.get(i) or {}).get("velho")), "programas": (self.alive.get(i) or {}).get("programas") or {},
                              "projetos": (self.alive.get(i) or {}).get("projetos") or []} for i, m in self.machines.items()],
                "pedidos": [self._shown(p) for p in reversed(self.requests)], "antigos": bool(self._old_ones())})

    def summary(self):
        """No estado do app: sem os passos."""
        with self.change:
            return {"tem": bool(self.machines), "ligado": any(self.is_enabled(m) for m in self.machines), "andando": sum(p["estado"] in ALIVE_ONES for p in self.requests)}

    def for_ai(self):
        """O andamento e os limites, em texto, para a Conversa."""
        t, out = self.screen(), []
        for m in t["maquinas"]:
            out.append(f"Computador {m['nome']}: {'ligado' if m['ligado'] else 'desligado'}.")
            for p, x in m["programas"].items():
                lim = ", ".join(f"{'5 horas' if j == '5h' else 'semana'}: resta {l['resta']}%" for j, l in x["limites"].items())
                out.append(f"- {NAMES[p]}: " + ("não instalado" if not x["tem"] else "sem conta" if not x["logado"] else lim or ("não consegui ler o limite" if x.get("unread") else "limite desconhecido")))
        out.append("Projetos liberados: " + (", ".join(x["nome"] for _, x in self._projects()) or "nenhum com o computador ligado") + ".")
        for p in t["pedidos"][:8]:
            est = {"fila": "na fila", "fazendo": "fazendo", "pede": "esperando o Sim", "pronto": "pronto", "erro": "não deu", "parado": "parado"}[p["estado"]]
            last = p["erro"] or p["texto"] or (p["passos"][-1]["texto"] if p["passos"] else "")
            out.append(f"Pedido em {p['projeto_nome']} com o {NAMES[p['programa']]}, {est}: «{p['pedido'][:200]}». {last[:600]}")
        return "\n".join(out)

    def per_name(self, name):
        """O id do projeto pelo nome que a pessoa disse."""
        annoying = lambda t: re.sub(r"[^a-z0-9]", "", str(t or "").lower())
        all_items = [x for _, x in self._projects()]
        serve = [x for x in all_items if annoying(x["nome"]) == annoying(name)] or [x for x in all_items if annoying(name) and annoying(name) in annoying(x["nome"])]
        if len({x["id"] for x in serve}) != 1:
            raise CodingError((f"Não achei o projeto «{name}»." if not serve else f"Mais de um projeto parecido com «{name}».") + " Os liberados: " + (", ".join(x["nome"] for x in serve or all_items) or "nenhum") + "." if all_items else NO_PC)
        return serve[0]["id"]
