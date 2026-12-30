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
    name = "o OpenRouter API"
    about_tools = ia.DIRECT_GEMINI

    def __init__(self, key, model, record=None, log=print, kind="conversa:openrouter"):
        super().__init__(key, model, record=record, log=log, kind=kind)
        self.tried_again = False

    def web_search(self, channel):
        return False

    def choose(self, every_one, history_log, attachment, focus):
        """Nada de especial: vale o tool_scope.py."""

    def refresh(self, item_list):
        """As ferramentas desta rodada (o correria_mais_ferramentas pode ter trazido as de outro app)."""
        self.of_name, self.to_name = direct.names(item_list)
        self.tools = [{"type": "function", "function": {"name": self.to_name[f["id"]], "description": direct.description(f), "parameters": direct.schema(f)}}
                      for f in sorted(item_list, key=lambda x: self.to_name[x["id"]])]

    def start(self, item_list, history_log, system, note, channel="correria"):
        self.refresh(item_list)
        self.msgs = [{"role": "system", "content": self.replace(system)}]
        self.msgs += [{"role": m["role"], "content": "\n".join(b["text"] for b in m["content"])} for m in direct.messages(history_log, note, self.replace)]
        self.ids, self.iterations, self.sources, self.tried_again = [], 0, [], False

    def _ask_for(self):
        self.letters = len(json.dumps([self.msgs, self.tools], ensure_ascii=False))
        start = time.time()
        try:
            answer = openrouter.chat(self.key, self.model, self.msgs, self.tools)
        except P.ProviderError as e:
            self.record(self.kind, self.model, e.usage, time.time() - start, e.technical)
            raise
        used = openrouter.usage(answer, self.model)
        self.record(self.kind, used["modelo"], used, time.time() - start, None)
        self.log(f"OpenRouter ({used['modelo']}): {used['entrada']} tokens de entrada, {used['cache_lida']} lidos do cache, {used['saida']} de saída, {len(self.tools)} ferramentas.")
        return answer

    def _results(self, give_back, last):
        """Uma mensagem tool para cada chamada da resposta anterior, e as notas das guardas numa mensagem da pessoa depois."""
        by_id, notes = self._merge_all(give_back)
        out = [{"role": "tool", "tool_call_id": i, "content": ("Erro: " if by_id[i][1] else "") + (by_id[i][0] or "(vazio)")} for i in self.ids]
        notes = [self.replace(n) for n in notes] + ([direct.LAST] if last else [])
        return out + ([{"role": "user", "content": "\n".join(notes)}] if notes else []) or [{"role": "user", "content": direct.NO_TEXT}]

    def iteration(self, give_back, last):
        if self.iterations:
            self.msgs += self._results(give_back, last)
        elif last:
            self.msgs.append({"role": "user", "content": direct.LAST})
        self.iterations += 1
        result, why = self._read_answer(self._ask_for())
        if why and not self.tried_again:
            self.tried_again = True
            self.log(f"OpenRouter: {why}; vai de novo.")
            self.msgs.append({"role": "user", "content": TRY_AGAIN.format(why=why)})
            result, why = self._read_answer(self._ask_for())
        if why:
            self.log(f"OpenRouter: {why}; a pergunta fica sem resposta.")
            return {"chamar": [], "resposta": GAVE_UP}
        return result

    def _read_answer(self, answer):
        """({chamar, resposta}, ""), e a resposta entra na conversa; ou (None, o que veio torto), e ela fica de fora."""
        text, raw_calls, stop = openrouter.read_answer(answer)
        self.ids = []
        if stop == "content_filter":
            return {"chamar": [], "resposta": f"{openrouter.REFUSED} Tente perguntar de outro jeito."}, ""
        if stop == "length":  # a chamada pode ter vindo pela metade
            return {"chamar": [], "resposta": text + ("\n\n(A resposta foi cortada: era grande demais.)" if text else direct.TRUNCATED)}, ""
        calls, echo = [], []
        for n, call in enumerate(raw_calls):
            function = call["function"] if isinstance(call.get("function"), dict) else {}
            name, args = str(function.get("name") or ""), self._arguments(function.get("arguments"))
            if not name or args is None:
                return None, f"os argumentos da ferramenta {name or 'sem nome'} não abrem"
            i = str(call.get("id") or f"call_{self.iterations}_{n}")
            echo.append({"id": i, "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}})
            calls.append({"ferramenta": self.of_name.get(name, name), "resumo": str(args.pop(direct.SUMMARY, "") or "").strip(), "argumentos": args, "_id": i})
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
