"""As perguntas e os arquivos que chegam pelo WhatsApp, pelo CorrerIA."""
import base64
import re
import secrets

from services import calc
from ai import chat
from ai import conversation, prompts, reading, requests_gerencia as requests, usage
from data import store
from helpers import pdf_passwords
from integrations import apps, bill_emails, home_assistant
from services import benefits
import settings

PERGUNTA_RE = re.compile(r"\?|^(quanto|quantos|quantas|qual|quais|quando|onde|como|o que|que|por que|porque|tem|é|e)\b", re.I)


MAX_ARQ_CORRERIA = 6  # As fotos e os PDFs de uma mensagem do CorrerIA


def arquivos_correria(corpo):
    """Os arquivos que o CorrerIA mandou: os anexos (todos da mensagem) ou o anexo (um só), os que têm o b64."""
    lista = corpo.get("anexos") if isinstance(corpo.get("anexos"), list) and corpo.get("anexos") else [corpo.get("anexo")]
    return [a for a in lista if isinstance(a, dict) and a.get("b64")][:MAX_ARQ_CORRERIA]


def ler_arquivos_correria(lista, o_que="lancamentos"):
    """
    as fotos juntas numa leitura (as páginas de uma fatura, várias notas) e cada PDF na dele; o que a IA achou, somado."""
    fotos, pdfs = [], []
    for a in lista:
        try:
            b = base64.b64decode(str(a["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        (pdfs if reading.mime_anexo(b) == "application/pdf" else fotos).append(a)
    grupos = ([{"anexos": [{"b64": a["b64"]} for a in fotos], "nome_arquivo": str(fotos[0].get("nome") or "")[:120]}] if fotos else [])
    grupos += [{"anexo": {"b64": a["b64"]}, "nome_arquivo": str(a.get("nome") or "")[:120]} for a in pdfs]
    junto = {}
    for g in grupos:
        if o_que == "beneficios":
            try:
                r = benefits.beneficios_ler(g)
            except ValueError as e:
                if "não achou" not in str(e) and "ignorou" not in str(e):
                    raise
                r = {}
        else:
            r = reading.ia_ler({"modo": "auto", "dica": "caixa", **g})
        for k, v in (r or {}).items():
            if isinstance(v, list):
                junto.setdefault(k, []).extend(v)
            else:
                junto.setdefault(k, v)
    return junto


def conversa_correria(corpo):
    """Uma pergunta que veio pelo WhatsApp (o CorrerIA manda a conversa daquela pessoa): só a resposta, sem ações e sem
    mexer na conversa do app. Com um anexo (foto ou PDF), lê com a IA e o que achar fica para conferir no Início."""
    d = store.ler_certo()
    if arquivos_correria(corpo):
        return conversa_anexo(corpo)
    texto = str(corpo.get("texto") or "").strip()[:chat.MAX_TEXTO]
    if not texto:
        raise ValueError("Escreva uma mensagem.")
    hist = [m for m in corpo.get("historico") or [] if isinstance(m, dict)][-chat.MAX_HISTORICO:]
    historico = [{"papel": "ia" if m.get("papel") == "ia" else "eu", "texto": str(m.get("texto") or "")[:chat.MAX_TEXTO]} for m in hist]
    historico.append({"papel": "eu", "texto": texto})
    pessoa = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), dict) else {}
    nome = str(pessoa.get("nome") or "")[:60]
    if settings.IA_MOCK:
        usage.registrar_uso("whatsapp", "ai_task.simulada", 2000, 200, 0, 0.3, "ok")
        bruto = chat.simulado(texto, d)
    else:
        canal = "correria" if corpo.get("canal") == "correria" else "whatsapp"
        payload = {"task_name": "GerencIA: CorrerIA" if canal == "correria" else "GerencIA: WhatsApp",
                   "instructions": chat.instrucoes_whatsapp(d, historico, nome, canal=canal, bens=apps.bens_estado(d), extras=conversation.chat_extras(d),
                                                            do_manual=chat.do_manual(historico, lambda: apps.o_que_esta_ligado(d)))}
        ent = requests.ia_ent(d)
        if ent:
            payload["entity_id"] = ent
        try:
            res = requests.ia_chamar("whatsapp", payload, 0, timeout=120)
        except home_assistant.ErroHA as e:
            raise ValueError(str(e)) from None
        bruto = ((res or {}).get("service_response") or {}).get("data")
        if bruto is None:
            raise ValueError("A IA não devolveu resposta.")
        if isinstance(bruto, str):
            try:
                bruto = prompts.extrair_json(bruto)
            except ValueError:
                pass  # respondeu só com texto: vale como resposta
    resposta, _ = chat.separar(bruto)
    settings.log("CorrerIA: pergunta de", nome or "alguém", "respondida")
    return {"resposta": resposta or "Não entendi. Pode dizer de outro jeito?"}


def _linhas_lidas(lanc, invs):
    out = [f"- {x.get('descricao') or 'Sem descrição'}: {calc.fmt_brl(float(x.get('valor') or 0))}"
           + (f" ({x['parcela_atual']}/{x['parcelas_total']})" if x.get("parcelas_total") else "") for x in lanc[:8]]
    out += [f"- {x.get('nome') or 'Investimento'}: {calc.fmt_brl(float(x.get('valor') or x.get('aporte') or 0))}" for x in invs[:5]]
    if len(lanc) > 8:
        out.append(f"- e mais {len(lanc) - 8}")
    return "\n".join(out)


def conversa_anexo(corpo):
    """Uma foto ou um PDF pelo WhatsApp: a IA lê como no Ler com IA (o PDF com senha abre com as Senhas dos PDFs). O que
    achar fica para conferir no Início, como as faturas por e-mail (nada é lançado sozinho). Com uma pergunta junto
    ("quanto deu essa nota?"), a IA responde com o que leu."""
    texto = str(corpo.get("texto") or "").strip()[:chat.MAX_TEXTO]
    pessoa = corpo.get("pessoa") if isinstance(corpo.get("pessoa"), dict) else {}
    nome = str(pessoa.get("nome") or "")[:60]
    lista, mimes = [], []  # Todas as fotos e os PDFs da mensagem (os que não são foto nem PDF ficam de fora)
    for anexo in arquivos_correria(corpo):
        try:
            bruto = base64.b64decode(str(anexo["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        mime = reading.mime_anexo(bruto)
        if mime:
            lista.append({"nome": anexo.get("nome"), "b64": f"data:{mime};base64," + base64.b64encode(bruto).decode()})
            mimes.append(mime)
    if not lista:
        return {"resposta": "Esse tipo de arquivo eu não leio. Mande uma foto ou um PDF."}
    arquivo = str(lista[0].get("nome") or "").strip()[:120] if len(lista) == 1 else f"{len(lista)} arquivos"
    try:
        r = ler_arquivos_correria(lista)
    except pdf_passwords.ErroSenhaPdf:
        return {"resposta": "Esse PDF tem senha, e nenhuma das senhas cadastradas abre. Cadastre a senha no GerencIA "
                            "(Mais › Configurações › Integrações › Senhas dos PDFs) e mande de novo."}
    lanc, invs = r.get("lancamentos") or [], r.get("investimentos") or []
    if len(lista) > 1:
        oque = f"as {len(lista)} fotos" if "application/pdf" not in mimes else f"os {len(lista)} arquivos"
    else:
        oque = "o PDF" if mimes[0] == "application/pdf" else "a foto"
    if lanc or invs:
        it = pendente_whatsapp(nome, texto, arquivo or ("PDF" if mimes[0] == "application/pdf" else "Foto"), {"lancamentos": lanc, "investimentos": invs})
        lido = f"Li {bill_emails._resumo_fatura(it)} n{oque}:\n{_linhas_lidas(lanc, invs)}"
        fim = "Para lançar, confira no GerencIA: está nos Avisos da Agora."
    else:
        lido, fim = f"Não encontrei gastos nem recebimentos n{oque}.", ""
    if texto and PERGUNTA_RE.search(texto):
        contexto = f"{texto}\n\n(A pessoa mandou {oque} junto. {lido})"
        resposta = conversa_correria({"texto": contexto, "historico": corpo.get("historico"), "pessoa": pessoa, "canal": corpo.get("canal")})["resposta"]
        return {"resposta": resposta + (f"\n\n{fim}" if fim else "")}
    return {"resposta": lido + (f"\n\n{fim}" if fim else "")}


def pendente_whatsapp(nome, texto, arquivo, resultado):
    """O que a IA leu de uma foto ou PDF do WhatsApp fica para conferir no Início (junto das faturas por e-mail)."""
    it = {"id": secrets.token_hex(6), "origem": "whatsapp", "chave": "", "de": nome or "WhatsApp", "assunto": texto[:200],
          "data": settings.agora_iso(), "recebido_em": settings.agora_iso(), "arquivo": arquivo, "estado": "conferir", "erro": "", "resultado": resultado}
    with bill_emails._trava_emails:
        e = bill_emails.emails_ler()
        e["itens"].insert(0, it)
        for velho in e["itens"][bill_emails.EMAILS_MAX:]:
            bill_emails._email_apagar_pdf(velho["id"])
        e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
        bill_emails._emails_gravar(e)
    settings.log("CorrerIA: o que veio de", nome or "alguém", "pelo WhatsApp ficou para conferir")
    return it
