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

PROGRAMAS = ("claude", "agy", "codex")
NOMES = coding_helper.NOMES
VALE_CODIGO, SEM_SINAL, FOLGA = 15 * 60, 75, 10 * 60 * 1000
GUARDA, PASSOS, MAX_CORPO, MAX_MAQUINAS = 40, 120, 4_000_000, 5
VIVOS = ("fila", "fazendo", "pede")
SEM_PC = "Nenhum computador ligado. Ligue o computador do ajudante e tente de novo."
SUMIU = "Esse pedido não existe mais."
FECHOU = "O ajudante fechou no meio do pedido. Veja no computador o que ficou feito."


class ErroProgramar(ValueError):
    pass


class Programar:
    """opcoes: {ia: "auto" ou o programa, fora: [os projetos não liberados]}; avisar(pedido, titulo, texto): o aviso no celular de quem pediu."""

    def __init__(self, pasta, opcoes, log, avisar=None, relogio=time.time):
        self.arq, self.pasta, self.opcoes, self.log, self.avisar, self.relogio = os.path.join(pasta, "programar.json"), os.path.join(pasta, "programar"), opcoes, log, avisar or (lambda *a: None), relogio
        self.muda, self.codigos, self.vivo = threading.Condition(threading.RLock()), {}, {}
        try:
            with open(self.arq, encoding="utf-8") as f:
                v = json.load(f)
            self.maquinas, self.pedidos = dict(v["maquinas"]), list(v["pedidos"])
        except (OSError, ValueError, KeyError, TypeError):
            self.maquinas, self.pedidos = {}, []

    def _gravar(self):
        try:
            coding_helper.gravar(self.arq, {"maquinas": self.maquinas, "pedidos": self.pedidos})
        except OSError as e:
            self.log("Programar: não gravei:", type(e).__name__)

    # ---------- o computador
    def baixar(self, endereco):
        """O coding_helper.py com o endereço e o código dele escritos."""
        endereco = str(endereco or "").strip().rstrip("/")
        if not re.fullmatch(r"https?://[A-Za-z0-9.\-\[\]:]{3,250}", endereco):
            raise ErroProgramar("O endereço começa com http:// ou https://, sem nada depois da porta.")
        with self.muda:
            if len(self.maquinas) >= MAX_MAQUINAS:
                raise ErroProgramar(f"Já são {MAX_MAQUINAS} computadores. Tire um antes.")
            codigo, agora = secrets.token_urlsafe(18), self.relogio()
            self.codigos = {c: q for c, q in self.codigos.items() if q > agora}
            self.codigos[codigo] = agora + VALE_CODIGO
        def read(name):
            with open(os.path.join(os.path.dirname(os.path.abspath(coding_helper.__file__)), name + ".py"), encoding="utf-8") as f:
                return f.read()
        # um arquivo só: a parte que mora em outro entra no lugar da linha que a importa
        t = re.sub(r"(?m)^from integrations\.(coding_\w+) import .*\n", lambda m: read(m[1]), read("coding_helper"))
        return t.replace('\nENDERECO = ""', f'\nENDERECO = "{endereco}"', 1).replace('\nCODIGO = ""', f'\nCODIGO = "{codigo}"', 1)

    def entrar(self, corpo):
        """O código vira a chave deste computador; None quando não vale."""
        try:
            v = json.loads(corpo)
            codigo, nome = str(v["codigo"]), " ".join(str(v.get("nome") or "Computador").split())[:60]
        except (ValueError, KeyError, TypeError):
            return None
        with self.muda:
            agora = self.relogio()
            if self.codigos.pop(codigo, 0) <= agora:  # o código tem 144 bits e vale uma vez: um limite de erros só deixaria a pessoa para fora
                return None
            for i in [i for i, m in self.maquinas.items() if m["nome"] == nome]:  # o mesmo computador, baixado de novo
                self._tirar(i)
            mid, chave = secrets.token_hex(6), secrets.token_hex(32)
            self.maquinas[mid] = {"nome": nome, "chave": chave, "desde": int(agora)}
            self._gravar()
        self.log("Programar: computador ligado:", nome)
        return {"id": mid, "chave": chave}

    def _tirar(self, mid):
        self.maquinas.pop(mid, None)
        self.vivo.pop(mid, None)
        for p in self.pedidos:
            if p["maquina"] == mid and p["estado"] in VIVOS:
                self._acabou(p, "erro", erro="O computador saiu do CorrerIA.")

    def tirar(self, mid):
        with self.muda:
            if mid not in self.maquinas:
                raise ErroProgramar("Esse computador já saiu.")
            self._tirar(mid)
            self._gravar()
            self.muda.notify_all()

    def ligado(self, mid):
        return self.relogio() - (self.vivo.get(mid) or {}).get("visto", 0) < SEM_SINAL

    def tem(self):
        return bool(self.maquinas)

    # ---------- a ida e volta do ajudante: (status, corpo, assinatura)
    def vez(self, cabecalho, corpo):
        m = re.fullmatch(r"([0-9a-f]{12})\.(\d{10,16})\.([0-9a-f]{64})", str(cabecalho or ""))
        with self.muda:
            maq = self.maquinas.get(m.group(1)) if m else None
        if not maq:
            return 401, b"{}", ""
        mid, n, chave, agora = m.group(1), int(m.group(2)), bytes.fromhex(maq["chave"]), int(self.relogio() * 1000)
        if not secrets.compare_digest(m.group(3), coding_helper.assinar(chave, "pedido", "vez", n, corpo)):
            return 401, b"{}", ""
        with self.muda:
            v = self.vivo.setdefault(mid, {"n": 0, "programas": {}, "projetos": [], "foi": {}})
            if abs(n - agora) > FOLGA or n <= v["n"]:
                return 409, json.dumps({"agora": max(agora, v["n"] + 1)}).encode(), ""
            v["n"] = n
            try:
                c = json.loads(corpo)
                self._chegou(mid, v, c)
                espera = max(0, min(25, int(c.get("espera") or 0)))
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                self.log("Programar: não entendi o ajudante:", type(e).__name__)
                return 400, b"{}", ""
            fim = time.monotonic() + espera
            while True:
                r = self._o_que_fazer(mid, set(map(str, c.get("tenho") or [])))
                falta = fim - time.monotonic()
                if r or falta <= 0 or mid not in self.maquinas:
                    break
                self.muda.wait(falta)
                v["visto"] = self.relogio()
        out = json.dumps(r, ensure_ascii=False).encode()
        return 200, out, coding_helper.assinar(chave, "resposta", "vez", n, out)

    def _chegou(self, mid, v, c):
        v.update(visto=self.relogio(), velho=str(c.get("v")) != coding_helper.VERSAO,
                 programas={p: self._programa(c["programas"].get(p)) for p in PROGRAMAS if isinstance((c.get("programas") or {}).get(p), dict)},
                 projetos=[{"id": str(x["id"])[:20], "nome": str(x["nome"])[:80]} for x in (c.get("projetos") or [])[:200]])
        tenho, mexeu = set(map(str, c.get("tenho") or [])), False
        for e in c.get("eventos") or []:
            p = next((p for p in self.pedidos if p["id"] == e.get("id") and p["maquina"] == mid), None)
            if p and e["n"] > p["n"] and p["estado"] in VIVOS:
                p["n"], mexeu = e["n"], True
                self._evento(p, e)
        for p in self.pedidos:
            if p["maquina"] == mid and p["estado"] in VIVOS:
                if p["id"] in tenho:
                    if p["estado"] == "fila":
                        p["estado"], mexeu = "fazendo", True
                elif p["estado"] != "fila":  # o ajudante reiniciou: o pedido que estava nele não volta
                    self._acabou(p, "erro", erro=FECHOU)
                    mexeu = True
        if mexeu:
            self._gravar()

    @staticmethod
    def _programa(x):
        lim = {}
        for j in ("5h", "semana"):
            l = (x.get("limites") or {}).get(j)
            if isinstance(l, dict) and isinstance(l.get("resta"), (int, float)):
                lim[j] = {"resta": max(0, min(100, int(l["resta"]))), "volta": int(l.get("volta") or 0)}
        return {"tem": x.get("tem") is True, "versao": str(x.get("versao") or "")[:30], "logado": x.get("logado") is not False, "limites": lim, "unread": x.get("unread") is True}

    def _evento(self, p, e):
        t, texto = e.get("t"), str(e.get("texto") or "")
        if t in ("passo", "fala"):
            p["passos"] = (p["passos"] + [{"t": t, "texto": texto[:1300]}])[-PASSOS:]
        elif t == "pede":
            p.update(estado="pede", pede={"k": str(e["k"]), "motivo": str(e["motivo"])[:80], "comando": str(e["comando"])[:1500], "sim": None})
            self._avisa(p, f"{p['projeto_nome']}: posso {p['pede']['motivo']}?", p["pede"]["comando"][:200])
        elif t == "respondida":
            if p["pede"] and p["pede"]["k"] == e.get("k"):
                p.update(estado="fazendo", pede=None)
        elif t == "fim":
            arqs = [{"nome": str(a["nome"])[:300], "mais": int(a["mais"]), "menos": int(a["menos"])} for a in (e.get("mudou") or [])[:300]]
            dif = str(e.get("dif") or "")[:coding_helper.MAX_DIFF]
            if dif:
                try:
                    os.makedirs(self.pasta, exist_ok=True)
                    with os.fdopen(os.open(self._dif(p["id"]), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
                        f.write(dif)
                except OSError as x:
                    self.log("Programar: não guardei a diferença:", type(x).__name__)
            self._acabou(p, "parado" if e.get("parou") else "erro" if e.get("erro") else "pronto", texto=texto[:coding_helper.MAX_TEXTO], erro=str(e.get("erro") or "")[:700],
                         mudou=arqs, enviar=[{"repo": str(x["repo"])[:80], "n": int(x["n"])} for x in (e.get("enviar") or [])[:40]])

    def _acabou(self, p, estado, **d):
        p.update({"texto": "", "erro": "", "mudou": [], "enviar": []}, **d)
        p.update(estado=estado, pede=None, fim=int(self.relogio()), parar=False)
        if estado != "parado":
            self._avisa(p, f"{p['projeto_nome']}: " + ("não deu" if estado == "erro" else "pronto, posso enviar para o GitHub?" if p["enviar"] else "pronto"), (p["erro"] or p["texto"])[:200])

    def _avisa(self, p, titulo, texto):
        threading.Thread(target=self.avisar, args=(copy.deepcopy(p), titulo, texto), daemon=True).start()

    def _dif(self, pid):
        return os.path.join(self.pasta, f"{pid}.diff")

    def _o_que_fazer(self, mid, tenho):
        r, meus = {}, [p for p in self.pedidos if p["maquina"] == mid and p["estado"] in VIVOS]
        fazer = [{k: p[k] for k in ("id", "programa", "projeto", "texto", "conversa", "continua", "liberado")} for p in meus if p["estado"] == "fila" and p["id"] not in tenho and not p["parar"]]
        if fazer:
            r["fazer"] = [dict({k: v for k, v in x.items() if k != "liberado"}, enviar=x["liberado"]) for x in fazer]
        v = self.vivo.get(mid) or {}
        foi, agora = v.setdefault("foi", {}), self.relogio()  # o que já foi dito vai de novo a cada 5 segundos, até o ajudante confirmar
        novo = lambda k: agora - foi.get(k, 0) >= 5 and not foi.update({k: agora})
        dizer = [{"id": p["id"], "k": p["pede"]["k"], "sim": p["pede"]["sim"]} for p in meus if p["pede"] and p["pede"]["sim"] is not None and novo(p["pede"]["k"])]
        if dizer:
            r["dizer"] = dizer
        parar = [p["id"] for p in meus if p["parar"] and p["id"] in tenho and novo("parar " + p["id"])]
        if parar:
            r["parar"] = parar
        if v.pop("ler_limites", False):
            r["limites"] = True
        return r

    # ---------- o que a tela e a Conversa pedem
    def _projetos(self):
        """[(o computador, o projeto)] dos ligados, sem os não liberados."""
        fora = set(self.opcoes()["fora"])
        return [(m, x) for m in self.maquinas if self.ligado(m) for x in self.vivo[m]["projetos"] if x["id"] not in fora]

    def escolher(self, mid, ia=None):
        """A IA de início deste computador: a escolhida ou a que tem mais limite (vale o menor dos dois). ia="auto": a do limite."""
        ps = {p: x for p, x in (self.vivo.get(mid) or {}).get("programas", {}).items() if x["tem"] and x["logado"]}
        ia = ia or self.opcoes()["ia"]
        if ia in ps:
            return ia
        if not ps:
            raise ErroProgramar("Nenhum programa pronto nesse computador. Veja o que falta em Mais › Programar.")
        return max(ps, key=lambda p: (min([l["resta"] for l in ps[p]["limites"].values()] or [50]), -PROGRAMAS.index(p)))

    def pedir(self, texto, projeto, programa, pessoa):
        texto = str(texto or "").strip()
        if not texto:
            raise ErroProgramar("Escreva o que fazer.")
        if len(texto) > coding_helper.MAX_TEXTO:
            raise ErroProgramar(f"O pedido passou de {coding_helper.MAX_TEXTO} letras.")
        with self.muda:
            todos = self._projetos()
            if not todos:
                raise ErroProgramar(SEM_PC if not any(self.ligado(m) for m in self.maquinas) else "Nenhum projeto liberado. Escolha em Configurações › Programar.")
            achado = next(((m, x) for m, x in todos if x["id"] == projeto), None)
            if not achado:
                raise ErroProgramar("Escolha um projeto.")
            mid, proj = achado
            return self._novo(mid, proj, self._pode_usar(mid, programa), texto, pessoa)

    def _pode_usar(self, mid, programa):
        if programa in ("", None, "auto"):
            return self.escolher(mid)
        if programa == "limite":
            return self.escolher(mid, "auto")
        x = self.vivo[mid]["programas"].get(programa) if programa in PROGRAMAS else None
        if not x or not x["tem"]:
            raise ErroProgramar(f"O {NOMES.get(programa, 'programa')} não está instalado nesse computador.")
        if not x["logado"]:
            raise ErroProgramar(f"O {NOMES[programa]} está sem conta. No computador, rode: {coding_helper.ENTRAR[programa]}")
        return programa

    def _novo(self, mid, proj, programa, texto, pessoa, antes=None, liberado=False):
        if any(p["maquina"] == mid and p["projeto"] == proj["id"] and p["estado"] in VIVOS for p in self.pedidos):
            raise ErroProgramar(f"Já tem um pedido em andamento em {proj['nome']}. Espere ou pare esse.")
        pid = secrets.token_hex(6)
        p = {"id": pid, "maquina": mid, "projeto": proj["id"], "projeto_nome": proj["nome"], "programa": programa, "texto_pedido": texto, "texto": texto, "conversa": antes["conversa"] if antes else pid,
             "continua": bool(antes), "liberado": liberado, "estado": "fila", "passos": [], "pede": None, "parar": False, "n": 0, "pessoa": pessoa, "inicio": int(self.relogio()), "fim": 0, "erro": "", "mudou": [], "enviar": []}
        self.pedidos.append(p)
        for x in [x for x in self.pedidos if x["estado"] not in VIVOS][:max(0, len(self.pedidos) - GUARDA)]:
            self._esquecer(x)
        self._gravar()
        self.muda.notify_all()
        return pid

    def _esquecer(self, p):
        self.pedidos.remove(p)
        with contextlib.suppress(OSError):
            os.remove(self._dif(p["id"]))

    def _achar(self, pid):
        p = next((p for p in self.pedidos if p["id"] == pid), None)
        if not p:
            raise ErroProgramar(SUMIU)
        return p

    def continuar(self, pid, texto, pessoa, liberado=False):
        """Mais um pedido na mesma conversa do programa."""
        texto = str(texto or "").strip()
        if not texto:
            raise ErroProgramar("Escreva o que fazer.")
        with self.muda:
            a = self._achar(pid)
            if not self.ligado(a["maquina"]):
                raise ErroProgramar(SEM_PC)
            if not any(m == a["maquina"] and x["id"] == a["projeto"] for m, x in self._projetos()):
                raise ErroProgramar("Esse projeto não está mais liberado.")
            novo = self._novo(a["maquina"], {"id": a["projeto"], "nome": a["projeto_nome"]}, self._pode_usar(a["maquina"], a["programa"]), texto[:coding_helper.MAX_TEXTO], pessoa, a, liberado)
            a["enviar"] = []  # a pergunta do fim já foi respondida
            self._gravar()
            return novo

    def responder(self, pid, sim, pessoa, k=""):
        """O Sim ou o Não: do meio (k, o comando que o programa quer rodar) ou do fim (enviar para o GitHub)."""
        with self.muda:
            p = self._achar(pid)
            if p["estado"] == "pede":
                if p["pede"]["k"] != k or p["pede"]["sim"] is not None:
                    raise ErroProgramar("Essa pergunta já foi respondida.")
                p["pede"]["sim"] = sim is True
                self._gravar()
                self.muda.notify_all()
            elif p["enviar"] and p["estado"] == "pronto" and not k:
                if sim:
                    return self.continuar(pid, "Enviar para o GitHub", pessoa, True)
                p["enviar"] = []
                self._gravar()
            else:
                raise ErroProgramar("Essa pergunta já foi respondida.")
        return pid

    def parar(self, pid):
        with self.muda:
            p = self._achar(pid)
            if p["estado"] not in VIVOS:
                return
            if p["estado"] == "fila" or not self.ligado(p["maquina"]):
                self._acabou(p, "parado")
            else:
                p["parar"] = True
            self._gravar()
            self.muda.notify_all()

    def apagar(self, pid):
        with self.muda:
            p = self._achar(pid)
            if p["estado"] in VIVOS:
                raise ErroProgramar("Pare o pedido antes de apagar.")
            self._esquecer(p)
            self._gravar()

    def diferenca(self, pid):
        with self.muda:
            self._achar(pid)
        try:
            with open(self._dif(pid), encoding="utf-8") as f:
                return f.read()
        except OSError:
            return ""

    def ler_limites(self):
        with self.muda:
            for m in self.maquinas:
                if self.ligado(m):
                    self.vivo[m]["ler_limites"] = True
            self.muda.notify_all()

    def tela(self):
        with self.muda:
            return copy.deepcopy({
                "maquinas": [{"id": i, "nome": m["nome"], "ligado": self.ligado(i), "velho": bool((self.vivo.get(i) or {}).get("velho")), "programas": (self.vivo.get(i) or {}).get("programas") or {},
                              "projetos": (self.vivo.get(i) or {}).get("projetos") or []} for i, m in self.maquinas.items()],
                "pedidos": [dict({k: p[k] for k in ("id", "maquina", "projeto", "projeto_nome", "programa", "estado", "passos", "pede", "inicio", "fim", "erro", "mudou", "enviar")}, pedido=p["texto_pedido"], parando=bool(p["parar"]),
                                 texto=p["texto"] if p["estado"] not in VIVOS else "", tem_dif=bool(p["mudou"]), quem=(p["pessoa"] or {}).get("nome") or "") for p in reversed(self.pedidos)]})

    def resumo(self):
        """No estado do app: sem os passos."""
        with self.muda:
            return {"tem": bool(self.maquinas), "ligado": any(self.ligado(m) for m in self.maquinas), "andando": sum(p["estado"] in VIVOS for p in self.pedidos)}

    def para_ia(self):
        """O andamento e os limites, em texto, para a Conversa."""
        t, out = self.tela(), []
        for m in t["maquinas"]:
            out.append(f"Computador {m['nome']}: {'ligado' if m['ligado'] else 'desligado'}.")
            for p, x in m["programas"].items():
                lim = ", ".join(f"{'5 horas' if j == '5h' else 'semana'}: resta {l['resta']}%" for j, l in x["limites"].items())
                out.append(f"- {NOMES[p]}: " + ("não instalado" if not x["tem"] else "sem conta" if not x["logado"] else lim or ("não consegui ler o limite" if x.get("unread") else "limite desconhecido")))
        out.append("Projetos liberados: " + (", ".join(x["nome"] for _, x in self._projetos()) or "nenhum com o computador ligado") + ".")
        for p in t["pedidos"][:8]:
            est = {"fila": "na fila", "fazendo": "fazendo", "pede": "esperando o Sim", "pronto": "pronto", "erro": "não deu", "parado": "parado"}[p["estado"]]
            ult = p["erro"] or p["texto"] or (p["passos"][-1]["texto"] if p["passos"] else "")
            out.append(f"Pedido em {p['projeto_nome']} com o {NOMES[p['programa']]}, {est}: «{p['pedido'][:200]}». {ult[:600]}")
        return "\n".join(out)

    def por_nome(self, nome):
        """O id do projeto pelo nome que a pessoa disse."""
        chato = lambda t: re.sub(r"[^a-z0-9]", "", str(t or "").lower())
        todos = [x for _, x in self._projetos()]
        serve = [x for x in todos if chato(x["nome"]) == chato(nome)] or [x for x in todos if chato(nome) and chato(nome) in chato(x["nome"])]
        if len({x["id"] for x in serve}) != 1:
            raise ErroProgramar((f"Não achei o projeto «{nome}»." if not serve else f"Mais de um projeto parecido com «{nome}».") + " Os liberados: " + (", ".join(x["nome"] for x in serve or todos) or "nenhum") + "." if todos else SEM_PC)
        return serve[0]["id"]
