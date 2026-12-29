"""O OpenRouter respondendo a Conversa, com as ferramentas dos apps no formato da OpenAI. Vão só as dos apps da pergunta (o tool_scope.py), como no
Gemini: os modelos grátis se perdem com muitas. O que lê, o que espera o «sim» e as guardas continuam com o ia.Agente.

O modelo que devolve um pedido torto (os argumentos que não abrem, a ferramenta escrita no meio do texto, a resposta vazia) ganha uma segunda
chance por mensagem; sem conserto, a Conversa diz o que houve e segue."""
import json
import re
import time

from ai import direct
from ai import ai_correria as ia
from ai import openrouter
from ai import provider_apis as P

# a ferramenta escrita como texto, de quem não sabe chamar: <tool_call>…, <function=…> ou {"name": "gerencia__resumo"…
WRITTEN_CALL_RE = re.compile(r'<\|?/?tool_call|<function=|^\s*(?:```(?:json)?\s*)?\{\s*"(?:name|tool|function)"\s*:\s*"[\w-]+"', re.I)
TRY_AGAIN = ("(Nota do CorrerIA: a sua resposta não serviu: {why}. Responda de novo. Para usar uma ferramenta, chame pelo recurso de ferramentas, "
             "com os argumentos em JSON válido; senão, responda à pessoa em texto.)")
GAVE_UP = f"O modelo do OpenRouter não conseguiu usar os módulos, também na segunda tentativa. Pergunte de novo ou escolha outro modelo em {openrouter.PLACE}."


class OpenRouter(direct.Claude):
    """O motor do ia.Agente para o OpenRouter (POST /chat/completions). A conversa vai inteira a cada rodada."""
    nome = "o OpenRouter API"
    sobre_ferramentas = ia.DIRETO_GEMINI

    def __init__(self, key, model, registrar=None, log=print, tipo="conversa:openrouter"):
        super().__init__(key, model, registrar=registrar, log=log, tipo=tipo)
        self.tried_again = False

    def busca_web(self, canal):
        return False

    def escolher(self, todas, historico, anexo, foco):
        """Nada de especial: vale o tool_scope.py."""

    def atualizar(self, lista):
        """As ferramentas desta rodada (o correria_mais_ferramentas pode ter trazido as de outro app)."""
        self.de_nome, self.para_nome = direct.nomes(lista)
        self.tools = [{"type": "function", "function": {"name": self.para_nome[f["id"]], "description": direct.descricao(f), "parameters": direct.esquema(f)}}
                      for f in sorted(lista, key=lambda x: self.para_nome[x["id"]])]

    def comecar(self, lista, historico, sistema, nota, canal="correria"):
        self.atualizar(lista)
        self.msgs = [{"role": "system", "content": self.trocar(sistema)}]
        self.msgs += [{"role": m["role"], "content": "\n".join(b["text"] for b in m["content"])} for m in direct.mensagens(historico, nota, self.trocar)]
        self.ids, self.rodadas, self.fontes, self.tried_again = [], 0, [], False

    def _pedir(self):
        self.letras = len(json.dumps([self.msgs, self.tools], ensure_ascii=False))
        start = time.time()
        try:
            answer = openrouter.chat(self.chave, self.modelo, self.msgs, self.tools)
        except P.ErroProvedor as e:
            self.registrar(self.tipo, self.modelo, e.uso, time.time() - start, e.tecnico)
            raise
        used = openrouter.usage(answer, self.modelo)
        self.registrar(self.tipo, used["modelo"], used, time.time() - start, None)
        self.log(f"OpenRouter ({used['modelo']}): {used['entrada']} tokens de entrada, {used['cache_lida']} lidos do cache, {used['saida']} de saída, {len(self.tools)} ferramentas.")
        return answer

    def _resultados(self, devolver, ultima):
        """Uma mensagem tool para cada chamada da resposta anterior, e as notas das guardas numa mensagem da pessoa depois."""
        by_id, notes = self._juntar(devolver)
        out = [{"role": "tool", "tool_call_id": i, "content": ("Erro: " if by_id[i][1] else "") + (by_id[i][0] or "(vazio)")} for i in self.ids]
        notes = [self.trocar(n) for n in notes] + ([direct.ULTIMA] if ultima else [])
        return out + ([{"role": "user", "content": "\n".join(notes)}] if notes else []) or [{"role": "user", "content": direct.SEM_TEXTO}]

    def rodada(self, devolver, ultima):
        if self.rodadas:
            self.msgs += self._resultados(devolver, ultima)
        elif ultima:
            self.msgs.append({"role": "user", "content": direct.ULTIMA})
        self.rodadas += 1
        result, why = self._read(self._pedir())
        if why and not self.tried_again:
            self.tried_again = True
            self.log(f"OpenRouter: {why}; vai de novo.")
            self.msgs.append({"role": "user", "content": TRY_AGAIN.format(why=why)})
            result, why = self._read(self._pedir())
        if why:
            self.log(f"OpenRouter: {why}; a pergunta fica sem resposta.")
            return {"chamar": [], "resposta": GAVE_UP}
        return result

    def _read(self, answer):
        """({chamar, resposta}, ""), e a resposta entra na conversa; ou (None, o que veio torto), e ela fica de fora."""
        text, raw_calls, stop = openrouter.read_answer(answer)
        self.ids = []
        if stop == "content_filter":
            return {"chamar": [], "resposta": f"{openrouter.REFUSED} Tente perguntar de outro jeito."}, ""
        if stop == "length":  # a chamada pode ter vindo pela metade
            return {"chamar": [], "resposta": text + ("\n\n(A resposta foi cortada: era grande demais.)" if text else direct.CORTADA)}, ""
        calls, echo = [], []
        for n, call in enumerate(raw_calls):
            function = call["function"] if isinstance(call.get("function"), dict) else {}
            name, args = str(function.get("name") or ""), self._arguments(function.get("arguments"))
            if not name or args is None:
                return None, f"os argumentos da ferramenta {name or 'sem nome'} não abrem"
            i = str(call.get("id") or f"call_{self.rodadas}_{n}")
            echo.append({"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}})
            calls.append({"ferramenta": self.de_nome.get(name, name), "resumo": str(args.pop(direct.RESUMO, "") or "").strip(), "argumentos": args, "_id": i})
        if not calls and (not text or WRITTEN_CALL_RE.search(text)):
            return None, "a ferramenta veio escrita no texto" if text else "a resposta veio vazia"
        self.ids = [c["_id"] for c in calls]
        self.msgs.append({"role": "assistant", "content": text or None, **({"tool_calls": echo} if echo else {})})
        return {"chamar": calls, "resposta": text}, ""

    @staticmethod
    def _arguments(raw):
        """O objeto dos argumentos; None: não abre. Sem argumento nenhum, vazio."""
        try:
            args = json.loads(raw) if isinstance(raw, str) and raw.strip() else raw or {}
        except ValueError:
            return None
        return dict(args) if isinstance(args, dict) else None
