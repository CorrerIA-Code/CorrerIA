"""O áudio em texto, pela fala para texto do Home Assistant: o microfone da Conversa grava em PCM de 16 kHz, 16 bits, mono ("wav"); o
WhatsApp do CorrerIA, em OGG/Opus ("ogg").

O motor do Home Assistant diz o que aceita (GET /api/stt/<motor>); o app usa o escolhido em Integrações › Falar ou, sem escolha, o
primeiro que aceita o formato, começando pelo do Home Assistant Cloud. O Gemini e o ChatGPT, com a chave do CorrerIA, são mais dois
motores da lista, só para quem os escolhe (nunca o automático)."""
import http.client
import json
import time
from urllib.parse import quote, urlparse

FAVORITES = ("stt.home_assistant_cloud",)
PCM_RATE = 16000
PCM_MIN = PCM_RATE * 2 * 0.4    # menos de 0,4 s: nada foi dito
PCM_MAX = PCM_RATE * 2 * 305    # um pouco mais de 5 minutos, o maior Falar por até
GEMINI = "correria.gemini"      # o Gemini e o ChatGPT na lista dos motores (os mesmos ids das caixas das IAs)
CHATGPT = "correria.chatgpt"
KEEP_S = 300  # os motores, pela idade da lista dos aparelhos em que eles estão


class SpeechError(Exception):
    """de_novo: foi o Home Assistant (ou o Gemini ou o ChatGPT) que falhou agora; o mesmo áudio, mandado de novo, pode dar certo."""
    def __init__(self, text, once_more=False):
        super().__init__(text)
        self.once_more = once_more


class Speech:
    def __init__(self, rest, token, log, simulated=False, example=None, hubs=None, states=None):
        """simulada: fora do Home Assistant (no computador e nos testes), com dois motores de mentira; exemplo: o texto que
        ela ouve (sem ele, uma pergunta do CorrerIA, uma para o WhatsApp e outra para o microfone); centrais: {GEMINI e
        CHATGPT: (o nome na lista, ou "" sem a chave; o áudio em texto por ele, com o formato)}, duas funções do app para cada um;
        states: a lista dos aparelhos que o app divide com as outras partes (read(idade máxima, espera) e forget()); sem ela, pedida aqui."""
        self.rest, self.token, self.log, self.simulated, self.example = rest.rstrip("/"), token, log, simulated, example
        self.hubs, self.states = hubs or {}, states
        self.cache = {}  # {formato: (de quando são os aparelhos, os motores)}

    def _ask_for(self, method, full_path, body=None, hdr=None, timeout=15):
        u = urlparse(self.rest)
        c = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(u.hostname, u.port, timeout=timeout)
        try:
            # o proxy do Supervisor só repassa o "X-Speech-Content" escrito assim: os cabeçalhos vão à mão
            c.putrequest(method, u.path.rstrip("/") + full_path, skip_accept_encoding=True)
            c.putheader("Authorization", f"Bearer {self.token}")
            for k, v in (hdr or {}).items():
                c.putheader(k, v)
            if body is not None:
                c.putheader("Content-Length", str(len(body)))
            c.endheaders()
            if body is not None:
                c.send(body)
            r = c.getresponse()
            return r.status, r.read()
        finally:
            c.close()

    def engine(self, fmt_kind="ogg", choice=""):
        """{id, nome, idioma, taxa} do motor que aceita o áudio ("ogg": o do WhatsApp; "wav": o do microfone da tela), ou
        {motivo} quando nenhum aceita. escolha (a fala para texto de Integrações › Falar): esse motor, se ele está no Home
        Assistant e aceita o áudio; senão, o automático (o primeiro, começando pelo do Home Assistant Cloud)."""
        c = next((x for x in self._hubs() if x["id"] == choice), None) if choice in self.hubs else None
        if c:
            return c
        r = self.all_items(fmt_kind)
        if not r.get("lista"):
            return {"motivo": r["motivo"]}
        return next((m for m in r["lista"] if choice and m["id"] == choice), r["lista"][0])

    def _hubs(self):
        """O Gemini e o ChatGPT, quando dá para usar: aceitam os dois áudios e só entram pela escolha da pessoa."""
        names = [(i, name()) for i, (name, _) in self.hubs.items()]
        return [{"id": i, "nome": n, "idioma": "pt-BR", "taxa": PCM_RATE} for i, n in names if n]

    def all_items(self, fmt_kind="ogg"):
        """{lista: os motores que aceitam o áudio, o automático primeiro} ou {lista: [], motivo}. Guardado por 5 minutos; sem a
        resposta do Home Assistant (fora: ele está reiniciando), por 30 segundos."""
        if self.simulated:
            return {"lista": [{"id": "stt.simulada", "nome": "Fala simulada (teste)", "idioma": "pt-BR", "taxa": 16000},
                              {"id": "stt.outra_simulada", "nome": "Outra fala simulada", "idioma": "pt-BR", "taxa": 16000}]}
        kept = self.cache.get(fmt_kind)
        if kept and time.time() - kept[0] < (30 if kept[1].get("fora") else KEEP_S):
            return kept[1]
        at, states = time.time(), None
        try:
            if self.token:
                states, at = self._house()
            r = self._engines(states, fmt_kind)
        except (OSError, http.client.HTTPException, ValueError) as e:
            if self.log:  # O erro técnico no registro; a tela diz o que fazer
                self.log(f"Fala para texto: não consegui falar com o Home Assistant ({e}).")
            at, r = time.time(), {"lista": [], "fora": True, "motivo": "Não consegui falar com o Home Assistant. Toque em Verificar de novo."}
        self.cache[fmt_kind] = (at, r)
        return r

    def forget(self, fmt_kind=""):
        """O Verificar de novo e, só neste formato, o motor que falhou: os aparelhos e os motores são pedidos outra vez."""
        for k in [k for k in self.cache if not fmt_kind or k == fmt_kind]:
            del self.cache[k]
        if self.states:
            self.states.forget()

    def _house(self):
        """(os aparelhos do Home Assistant, de quando são)"""
        if self.states:
            states, at = self.states.read(KEEP_S, 15)
        else:
            at, (st, body) = time.time(), self._ask_for("GET", "/states")
            states = json.loads(body) if st == 200 else f"resposta {st}"
        if not isinstance(states, list):  # um 502 do Supervisor não é um Home Assistant sem fala para texto
            raise ValueError(str(states)[:80])
        return states, at

    def _engines(self, states, fmt_kind):
        """Os motores que estão nessa lista de aparelhos e aceitam o áudio."""
        if not self.token:
            return {"lista": [], "motivo": "Fora do Home Assistant não há fala para texto."}
        ents = [e for e in states if isinstance(e, dict) and str(e.get("entity_id", "")).startswith("stt.")]
        if not ents:
            return {"lista": [], "sem_motor": True, "motivo": "O Home Assistant não tem fala para texto (Configurações › Assistentes de voz)."}
        ents.sort(key=lambda e: (e["entity_id"] not in FAVORITES, e["entity_id"]))
        names, item_list = [], []
        for e in ents:
            name = (e.get("attributes") or {}).get("friendly_name") or e["entity_id"]
            names.append(name)
            try:
                st, body = self._ask_for("GET", "/stt/" + quote(e["entity_id"]))
                info = json.loads(body) if st == 200 else {}
            except (OSError, http.client.HTTPException, ValueError):
                continue
            rates = info.get("sample_rates") or [16000]
            if fmt_kind == "wav":
                if "wav" not in (info.get("formats") or []) or "pcm" not in (info.get("codecs") or []) or PCM_RATE not in rates:
                    continue
            elif "ogg" not in (info.get("formats") or []) or "opus" not in (info.get("codecs") or []):
                continue
            langs = info.get("languages") or []
            language = "pt-BR" if "pt-BR" in langs else next((x for x in langs if str(x).lower().startswith("pt")), langs[0] if langs else "pt-BR")
            rate = 16000 if 16000 in rates else 48000 if 48000 in rates else rates[0]
            item_list.append({"id": e["entity_id"], "nome": name, "idioma": language, "taxa": rate})
        if item_list:
            return {"lista": item_list}
        src = "do microfone" if fmt_kind == "wav" else "do WhatsApp (OGG)"
        return {"lista": [], "motivo": f"A fala para texto do Home Assistant ({', '.join(names)}) não aceita o áudio {src}."}

    def status(self, fmt_kind="ogg", choice=""):
        """Pronta ou o motivo; com a lista para escolher, o automático (o nome do primeiro) e se a escolhida sumiu."""
        r, m = self.all_items(fmt_kind), self.engine(fmt_kind, choice)
        options = [{"id": x["id"], "nome": x["nome"]} for x in r["lista"] + self._hubs()]
        if not m.get("id"):
            # sem_motor: o Home Assistant responde, mas não tem fala para texto; a tela diz «Veja abaixo como ligar.» fora: ele não
            # respondeu; a tela não mostra o Como configurar, que não ajuda
            return {"pronta": False, "motivo": r["motivo"], "opcoes": options, "sem_motor": bool(r.get("sem_motor")), "fora": bool(r.get("fora"))}
        return {"pronta": True, "nome": m["nome"], "automatico": r["lista"][0]["nome"] if r["lista"] else "", "opcoes": options,
                "escolha_sumiu": bool(choice) and m["id"] != choice}

    def text(self, audio, fmt_kind="ogg", choice=""):
        """O áudio em texto: o do WhatsApp (OGG/Opus) ou o do microfone da tela ("wav": PCM de 16 kHz, 16 bits, mono)."""
        if fmt_kind == "wav":
            if len(audio) < PCM_MIN:
                raise SpeechError("Não ouvi nada. Toque no microfone e fale.")
            if len(audio) > PCM_MAX:
                raise SpeechError("Fale até 5 minutos de cada vez.")
        m = self.engine(fmt_kind, choice)
        if not m.get("id"):
            raise SpeechError(m["motivo"])
        if m["id"] in self.hubs:
            txt = self.hubs[m["id"]][1](audio, fmt_kind)
            if not txt:
                raise SpeechError("Não entendi o áudio.")
            return txt
        if self.simulated:
            return self.example or ("O que tem na agenda amanhã?" if fmt_kind == "wav" else "Quanto gastei com mercado este mês?")
        fmt = f"format=wav; codec=pcm; sample_rate={PCM_RATE}" if fmt_kind == "wav" else f"format=ogg; codec=opus; sample_rate={m['taxa']}"
        hdr = {"Content-Type": "application/octet-stream",
               "X-Speech-Content": f"{fmt}; bit_rate=16; channel=1; language={m['idioma']}"}
        try:
            st, body = self._ask_for("POST", "/stt/" + quote(m["id"]), audio, hdr, timeout=90)
        except (OSError, http.client.HTTPException) as e:
            self.log(f"Fala para texto ({m['id']}): sem resposta ({e})")
            raise SpeechError("O Home Assistant não respondeu. Espere um pouco e tente de novo.", once_more=True) from None
        if not 200 <= st < 300:
            self.forget(fmt_kind)
            self.log(f"Fala para texto ({m['id']}): {st} {body[:200]!r}")
            raise SpeechError("A fala para texto não aceitou o áudio. Tente de novo." if st in (400, 415)
                           else "A fala para texto do Home Assistant falhou. Tente de novo.", once_more=True)
        try:
            j = json.loads(body)
        except ValueError:
            j = {}
        txt = str(j.get("text") or "").strip()
        if j.get("result") != "success" or not txt:
            raise SpeechError("Não entendi o áudio.")
        return txt
