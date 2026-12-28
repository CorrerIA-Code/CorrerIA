"""O aplicativo do relógio (a pasta apk/relogio): o dia da pessoa, a lista de compras e a pergunta falada, no tamanho de um relógio. Os dados e o
Feito são os das ferramentas dos apps, como nas telas do Claude (telas_ia.py); a pergunta é a Conversa de sempre, com o Sim da mudança que está em
cima dele. O relógio pede pelo site (site/app/lib/relogio.js), que diz quem é a pessoa: aqui vale o que ela abre, como em qualquer tela.

O toque diz como o item fica (feito ou não), nunca «troque»: o mesmo pedido duas vezes dá no mesmo. E só vale para o que está no dia ou na lista
daquela pessoa agora: um id de conta, de outra pessoa ou de ontem não passa. Dinheiro não aparece no pulso."""
import datetime
import re
import threading
import time

from ai import telas_ia as T
from integrations.casa import dobrar
from board import house

DESFAZER_SEG = 10 * 60  # a tarefa feita sai do resumo do ResolvIA: por esse tempo ela continua no relógio, com o Desfazer
CURTA = "(A pessoa perguntou pelo relógio e vai ouvir a resposta: diga em até duas frases curtas, sem lista, tabela nem link.)"
LETRAS = 320
DINHEIRO = "A resposta tem valores em dinheiro. Veja na Conversa, no celular."
SEM_SIM = "Nada espera o seu Sim aqui. Diga o que você quer."
SAIU = "Isto não está mais na sua lista. Atualize e confira."
VIROU = "O dia virou. Atualize e confira de novo."
DINHEIRO_RE = re.compile(r"[$€£]|\b(?:reais|real|centavos?|d[oó]lar(?:es)?|euros?)\b|\d,\d{2}(?![\d%])", re.I)
VALOR_RE = re.compile(r"\s*(?:\bde\s+)?(?:R\$|US\$|€)\s*\d[\d.,]*\d?|\s*(?:\bde\s+)?\b\d[\d.,]*\s*(?:reais|real)\b", re.I)
LINK_RE = re.compile(r"\(?https?://\S+", re.I)
APPS = {"cronologia": "CronologIA", "resolvia": "ResolvIA", "economia": "EconomIA"}


def _nomes(v):
    return [dobrar(n) for n in re.split(r"\s*,\s*|\s+e\s+", str(v or "")) if n.strip()]


def do_outro(de, eu, outros):
    """É só de outra pessoa que entra nos apps? O da casa, o de ninguém e o de quem não tem login (uma criança, o cachorro) ficam: alguém os vê."""
    n = _nomes(de)
    return bool(n) and dobrar(de) != "casa" and dobrar(eu) not in n and all(x in outros for x in n)


def dela(cron, reso, eu, outros):
    """O cronologia_resumo e o resolvia_resumo só com o que é da pessoa."""
    fica = lambda de: not do_outro(de, eu, outros)  # noqa: E731
    c, r = dict(cron or {}), dict(reso or {})
    c["compromissos"] = {"hoje": [x for x in (c.get("compromissos") or {}).get("hoje") or [] if fica(x.get("de"))]}
    for k in ("remedios_hoje", "rotinas_hoje"):
        c[k] = [x for x in c.get(k) or [] if fica(x.get("quem") or x.get("vez_de"))]
    donos = {x.get("nome"): x.get("de") for x in r.get("listas") or [] if isinstance(x, dict)}
    for k in ("atrasadas", "vencem_hoje"):
        r[k] = [x for x in r.get(k) or [] if fica(x.get("de_quem") or donos.get(x.get("lista")))]
    return (c if cron else None), (r if reso else None)


def sem_valor(t):
    return " ".join(VALOR_RE.sub("", str(t or "")).split())


def curta(texto, inteira=False):
    """A resposta sem as marcas e os links, até umas três frases. (texto, se ficou alguma coisa de fora)."""
    t = LINK_RE.sub("", re.sub(r"[*_~`#>]+", "", str(texto or "")))
    t = re.sub(r"[ \t]+", " ", re.sub(r"\n\s*(?:[-•]\s*)?", "\n", t)).strip()
    if inteira or len(t) <= LETRAS:
        return t, False
    corte = max((m.end() for m in re.finditer(r"[.!?…](?=\s)|\n", t[:LETRAS])), default=0)
    return (t[:corte].strip() if corte > 40 else t[:LETRAS - 1].rsplit(" ", 1)[0] + "…"), True


class Relogio:
    """ferr e apps: os do CorrerIA (só o que a pessoa abre: quem limpa é o pedido da tela). gente: as pessoas da casa. conversar(corpo, pessoa,
    login): a Conversa. ia: Usar IA está ligado. sim(texto): a frase é um Sim. erro(texto): o erro de um app em palavras de gente."""

    def __init__(self, ferr, apps, gente, conversar, ia, sim, erro=str, hoje=datetime.date.today, agora=time.time):
        self.ferr, self.apps, self.gente, self.conversar, self.ia, self.sim, self.erro, self.data, self.agora = ferr, apps, gente, conversar, ia, sim, erro, hoje, agora
        self.feitos = {}  # login -> {o id: (quando, o grupo, o item)}: o que saiu do dia por aqui há pouco
        self.travas, self.trava = {}, threading.Lock()

    def atender(self, rota, metodo, corpo, pessoa, login):
        """(status, resposta) de uma rota; ValueError com a frase para a pessoa."""
        faz = {("hoje", "GET"): lambda: self.hoje(pessoa, login), ("compras", "GET"): lambda: self.compras(pessoa),
               ("feito", "POST"): lambda: self.feito(corpo, pessoa, login), ("comprei", "POST"): lambda: self.comprei(corpo, pessoa, login),
               ("perguntar", "POST"): lambda: self.perguntar(corpo, pessoa, login)}.get((rota, metodo))
        if not faz:
            return 404, {"erro": "Não achei."}
        if not login:  # sem quem é a pessoa, não há dia de ninguém
            return 403, {"erro": "Não sei quem é você. Ligue o relógio de novo pelo celular."}
        return 200, faz()

    # ---- a leitura
    def _ler(self, fid, pessoa, avisos):
        """O texto de uma ferramenta de leitura; None quando não veio, com o porquê nos avisos ([app, frase])."""
        app = fid.split("_")[0]
        f = self.ferr.achar(fid)
        if f:
            texto, erro = self.ferr.usar(f, {}, pessoa, "Relógio")
            if not erro:
                return texto
            avisos.append((app, self.erro(texto)))
        else:
            fechado = any(a == APPS[app] for a in self.apps().fechados())
            avisos.append((app, self.ferr.mudo(fid) or (f"O {APPS[app]} não abre para você." if fechado else f"O {APPS[app]} não está ligado ao CorrerIA.")))
        return None

    def _pode(self):
        todas = self.ferr.todas()

        def pode(fid, campo=None):
            f = self.ferr.achar(fid, todas)
            return bool(f) and (not campo or campo in (f["entrada"].get("properties") or {}))
        return pode

    def _grupos(self, t, detalhe=True):
        """Os grupos do telas_ia, cada item com o id que o toque manda de volta e sem valor nenhum."""
        out = []
        for g in t["grupos"]:
            itens = []
            for i in g["itens"]:
                a = i.get("liga") or i.get("desliga")
                itens.append({"id": f"{a['nome'].split('_')[0]}|{a['args'].get('id') or a['args'].get('produto')}" if a else "", "nome": sem_valor(i["nome"]) or "Sem nome",
                              "detalhe": sem_valor(i["detalhe"]) if detalhe else "", "feito": i["feito"], "tom": i.get("tom") or "", "liga": i.get("liga"), "desliga": i.get("desliga")})
            out.append({"titulo": g["titulo"], "itens": itens})
        return out

    def _dia(self, pessoa, login):
        """(o título, os grupos, os avisos) do dia da pessoa, com o que ela fez há pouco por aqui."""
        avisos, hoje, pode = [], self.data(), self._pode()
        c, r = house._json_de(self._ler("cronologia_resumo", pessoa, avisos)), house._json_de(self._ler("resolvia_resumo", pessoa, avisos))
        for nome in (c or {}).get("calendarios_sem_resposta") or []:
            avisos.append(("cronologia", f"A agenda {nome} não respondeu."))
        eu = str(pessoa.get("nome") or "")
        outros = {dobrar(p["nome"]) for p in self.gente() if p.get("usuario") and p["usuario"] != login}
        t = T.dia(*dela(c, r, eu, outros), hoje, pode)
        grupos = self._grupos(t)
        tem = {i["id"] for g in grupos for i in g["itens"]}
        for ident, (_, titulo, item) in self._recentes(login).items():
            if ident not in tem:
                g = next((g for g in grupos if g["titulo"] == titulo), None)
                if not g:
                    grupos.append(g := {"titulo": titulo, "itens": []})
                g["itens"].append(item)
        return t["titulo"], grupos, avisos

    def _lista(self, pessoa):
        avisos = []
        t = T.compras(self._ler("economia_lista", pessoa, avisos), self.data(), self._pode())
        return t["titulo"], self._grupos(t, detalhe=False), avisos

    def _tela(self, titulo, grupos, avisos, vazio):
        """O que vai para o relógio. pode: o toque marca (ou, no que está feito, volta atrás). volta: depois de feito, dá para desfazer."""
        mostra = [{"titulo": g["titulo"], "itens": [{**{k: i[k] for k in ("id", "nome", "detalhe", "feito", "tom")}, "pode": bool(i["desliga"] if i["feito"] else i["liga"]),
                                                     "volta": bool(i["desliga"])} for i in g["itens"]]} for g in grupos]
        frases = list(dict.fromkeys(f for _, f in avisos))
        return {"titulo": titulo, "dia": self.data().isoformat(), "em": int(self.agora() * 1000), "grupos": mostra, "avisos": frases,
                "vazio": "" if mostra or frases else vazio}

    def hoje(self, pessoa, login):
        return {**self._tela(*self._dia(pessoa, login), "Nada para hoje."), "nome": str(pessoa.get("nome") or ""), "ia": bool(self.ia())}

    def compras(self, pessoa):
        return self._tela(*self._lista(pessoa), "A lista está vazia.")

    # ---- o toque
    def _recentes(self, login):
        antes = self.agora() - DESFAZER_SEG
        with self.trava:
            for k in [k for k, v in self.feitos.items() if all(q < antes for q, _, _ in v.values())]:
                del self.feitos[k]
            return {i: x for i, x in self.feitos.get(login, {}).items() if x[0] >= antes}

    def _marcar(self, corpo, pessoa, login, ler):
        ident, feito = str(corpo.get("id") or ""), corpo.get("feito")
        if not ident or not isinstance(feito, bool):
            raise ValueError("Pedido inválido.")
        if corpo.get("dia") != self.data().isoformat():  # o que esperou a rede até o dia seguinte é de outro dia
            raise ValueError(VIROU)
        with self.trava:
            minha = self.travas.setdefault(login, threading.Lock())
        with minha:  # o segundo toque lê o que o primeiro deixou
            _, grupos, avisos = ler()
            grupo, item = next(((g["titulo"], i) for g in grupos for i in g["itens"] if i["id"] == ident), ("", None))
            if not item:
                raise ValueError(next((f for a, f in avisos if a == ident.split("|")[0]), SAIU))
            if item["feito"] == feito:
                return {"feito": feito}
            acao = item["liga"] if feito else item["desliga"]  # o item só tem id quando este existe
            f = self.ferr.achar(acao["nome"])
            texto, erro = self.ferr.usar(f, acao["args"], pessoa, "Relógio") if f else (self.ferr.mudo(acao["nome"]) or SAIU, True)
            if erro:
                raise ValueError(self.erro(texto))
            with self.trava:
                dele = self.feitos.setdefault(login, {})
                dele.pop(ident, None)
                if feito and not ident.startswith("economia|"):  # o comprado continua na lista do EconomIA
                    dele[ident] = (self.agora(), grupo, {**item, "feito": True, "tom": ""})
        return {"feito": feito}

    def feito(self, corpo, pessoa, login):
        return self._marcar(corpo, pessoa, login, lambda: self._dia(pessoa, login))

    def comprei(self, corpo, pessoa, login):
        return self._marcar(corpo, pessoa, login, lambda: self._lista(pessoa))

    # ---- a pergunta
    def perguntar(self, corpo, pessoa, login):
        """{texto, mais: o resto está na Conversa, mudanca: o código da mudança que espera o Sim}. O Sim e o Não voltam com o código dela."""
        if not corpo.get("mudanca") and self.sim(str(corpo.get("texto") or "")):  # um «sim» falado não vale para o que só o celular mostrou
            return {"texto": SEM_SIM, "mais": False}
        r = self.conversar({"texto": corpo.get("texto"), "pedido": corpo.get("pedido"), "mudanca": corpo.get("mudanca"), "relogio": True}, pessoa, login)
        if r.get("aviso"):  # o Sim era de uma mudança que já foi trocada, ou que não espera mais
            return {"texto": r["aviso"], "mais": False}
        m = next((m for m in reversed(r.get("mensagens") or []) if m.get("papel") == "ia"), None) or {}
        espera = bool(m.get("confirmar") and m.get("mudanca"))
        if DINHEIRO_RE.search(str(m.get("texto") or "")):  # o Sim fica onde a pessoa lê o valor
            return {"texto": DINHEIRO, "mais": False}
        texto, mais = curta(m.get("texto"), inteira=espera)  # o que pede o Sim é lido inteiro
        return {"texto": texto or "Não veio resposta. Pergunte de novo.", "mais": mais, **({"mudanca": m["mudanca"]} if espera else {})}
