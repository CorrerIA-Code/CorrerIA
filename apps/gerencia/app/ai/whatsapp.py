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

QUESTION_RE = re.compile(r"\?|^(quanto|quantos|quantas|qual|quais|quando|onde|como|o que|que|por que|porque|tem|é|e)\b", re.I)


MAX_CORRERIA_FILE = 6  # As fotos e os PDFs de uma mensagem do CorrerIA


def correria_files(body):
    """Os arquivos que o CorrerIA mandou: os anexos (todos da mensagem) ou o anexo (um só), os que têm o b64."""
    item_list = body.get("anexos") if isinstance(body.get("anexos"), list) and body.get("anexos") else [body.get("anexo")]
    return [a for a in item_list if isinstance(a, dict) and a.get("b64")][:MAX_CORRERIA_FILE]


def read_correria_files(item_list, the_what="lancamentos"):
    """
    as fotos juntas numa leitura (as páginas de uma fatura, várias notas) e cada PDF na dele; o que a IA achou, somado."""
    photos, pdfs = [], []
    for a in item_list:
        try:
            b = base64.b64decode(str(a["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        (pdfs if reading.attachment_mime(b) == "application/pdf" else photos).append(a)
    groups = ([{"anexos": [{"b64": a["b64"]} for a in photos], "nome_arquivo": str(photos[0].get("nome") or "")[:120]}] if photos else [])
    groups += [{"anexo": {"b64": a["b64"]}, "nome_arquivo": str(a.get("nome") or "")[:120]} for a in pdfs]
    together = {}
    for g in groups:
        if the_what == "beneficios":
            try:
                r = benefits.benefits_read(g)
            except ValueError as e:
                if "não achou" not in str(e) and "ignorou" not in str(e):
                    raise
                r = {}
        else:
            r = reading.ai_read({"modo": "auto", "dica": "caixa", **g})
        for k, v in (r or {}).items():
            if isinstance(v, list):
                together.setdefault(k, []).extend(v)
            else:
                together.setdefault(k, v)
    return together


def correria_conversation(body):
    """Uma pergunta que veio pelo WhatsApp (o CorrerIA manda a conversa daquela pessoa): só a resposta, sem ações e sem
    mexer na conversa do app. Com um anexo (foto ou PDF), lê com a IA e o que achar fica para conferir no Início."""
    d = store.read_correctly()
    if correria_files(body):
        return attachment_conversation(body)
    text = str(body.get("texto") or "").strip()[:chat.MAX_TEXT]
    if not text:
        raise ValueError("Escreva uma mensagem.")
    hist = [m for m in body.get("historico") or [] if isinstance(m, dict)][-chat.MAX_HISTORY:]
    history_log = [{"papel": "ia" if m.get("papel") == "ia" else "eu", "texto": str(m.get("texto") or "")[:chat.MAX_TEXT]} for m in hist]
    history_log.append({"papel": "eu", "texto": text})
    person = body.get("pessoa") if isinstance(body.get("pessoa"), dict) else {}
    name = str(person.get("nome") or "")[:60]
    if settings.IA_MOCK:
        usage.record_usage("whatsapp", "ai_task.simulada", 2000, 200, 0, 0.3, "ok")
        raw = chat.mocked(text, d)
    else:
        channel = "correria" if body.get("canal") == "correria" else "whatsapp"
        payload = {"task_name": "GerencIA: CorrerIA" if channel == "correria" else "GerencIA: WhatsApp",
                   "instructions": chat.whatsapp_instructions(d, history_log, name, channel=channel, assets=apps.assets_state(d), extras=conversation.chat_extras(d),
                                                            of_manual=chat.of_manual(history_log, lambda: apps.what_is_enabled(d)))}
        ent = requests.ai_entity(d)
        if ent:
            payload["entity_id"] = ent
        try:
            res = requests.ai_call("whatsapp", payload, 0, timeout=120)
        except home_assistant.HaError as e:
            raise ValueError(str(e)) from None
        raw = ((res or {}).get("service_response") or {}).get("data")
        if raw is None:
            raise ValueError("A IA não devolveu resposta.")
        if isinstance(raw, str):
            try:
                raw = prompts.extract_json(raw)
            except ValueError:
                pass  # respondeu só com texto: vale como resposta
    response, _ = chat.separate(raw)
    settings.log("CorrerIA: pergunta de", name or "alguém", "respondida")
    return {"resposta": response or "Não entendi. Pode dizer de outro jeito?"}


def _read_lines(entry, invs):
    out = [f"- {x.get('descricao') or 'Sem descrição'}: {calc.fmt_brl(float(x.get('valor') or 0))}"
           + (f" ({x['parcela_atual']}/{x['parcelas_total']})" if x.get("parcelas_total") else "") for x in entry[:8]]
    out += [f"- {x.get('nome') or 'Investimento'}: {calc.fmt_brl(float(x.get('valor') or x.get('aporte') or 0))}" for x in invs[:5]]
    if len(entry) > 8:
        out.append(f"- e mais {len(entry) - 8}")
    return "\n".join(out)


def attachment_conversation(body):
    """Uma foto ou um PDF pelo WhatsApp: a IA lê como no Ler com IA (o PDF com senha abre com as Senhas dos PDFs). O que
    achar fica para conferir no Início, como as faturas por e-mail (nada é lançado sozinho). Com uma pergunta junto
    ("quanto deu essa nota?"), a IA responde com o que leu."""
    text = str(body.get("texto") or "").strip()[:chat.MAX_TEXT]
    person = body.get("pessoa") if isinstance(body.get("pessoa"), dict) else {}
    name = str(person.get("nome") or "")[:60]
    item_list, mimes = [], []  # Todas as fotos e os PDFs da mensagem (os que não são foto nem PDF ficam de fora)
    for attachment in correria_files(body):
        try:
            raw = base64.b64decode(str(attachment["b64"]).split(",", 1)[-1], validate=True)
        except (ValueError, TypeError):
            raise ValueError("Arquivo inválido.") from None
        mime = reading.attachment_mime(raw)
        if mime:
            item_list.append({"nome": attachment.get("nome"), "b64": f"data:{mime};base64," + base64.b64encode(raw).decode()})
            mimes.append(mime)
    if not item_list:
        return {"resposta": "Esse tipo de arquivo eu não leio. Mande uma foto ou um PDF."}
    file = str(item_list[0].get("nome") or "").strip()[:120] if len(item_list) == 1 else f"{len(item_list)} arquivos"
    try:
        r = read_correria_files(item_list)
    except pdf_passwords.PdfPasswordError:
        return {"resposta": "Esse PDF tem senha, e nenhuma das senhas cadastradas abre. Cadastre a senha no GerencIA "
                            "(Mais › Configurações › Integrações › Senhas dos PDFs) e mande de novo."}
    entry, invs = r.get("lancamentos") or [], r.get("investimentos") or []
    if len(item_list) > 1:
        what = f"as {len(item_list)} fotos" if "application/pdf" not in mimes else f"os {len(item_list)} arquivos"
    else:
        what = "o PDF" if mimes[0] == "application/pdf" else "a foto"
    if entry or invs:
        it = pending_whatsapp(name, text, file or ("PDF" if mimes[0] == "application/pdf" else "Foto"), {"lancamentos": entry, "investimentos": invs})
        read_data = f"Li {bill_emails._statement_summary(it)} n{what}:\n{_read_lines(entry, invs)}"
        end = "Para lançar, confira no GerencIA: está nos Avisos da Agora."
    else:
        read_data, end = f"Não encontrei gastos nem recebimentos n{what}.", ""
    if text and QUESTION_RE.search(text):
        context = f"{text}\n\n(A pessoa mandou {what} junto. {read_data})"
        response = correria_conversation({"texto": context, "historico": body.get("historico"), "pessoa": person, "canal": body.get("canal")})["resposta"]
        return {"resposta": response + (f"\n\n{end}" if end else "")}
    return {"resposta": read_data + (f"\n\n{end}" if end else "")}


def pending_whatsapp(name, text, file, result):
    """O que a IA leu de uma foto ou PDF do WhatsApp fica para conferir no Início (junto das faturas por e-mail)."""
    it = {"id": secrets.token_hex(6), "origem": "whatsapp", "chave": "", "de": name or "WhatsApp", "assunto": text[:200],
          "data": settings.now_iso(), "recebido_em": settings.now_iso(), "arquivo": file, "estado": "conferir", "erro": "", "resultado": result}
    with bill_emails._emails_lock:
        e = bill_emails.read_emails()
        e["itens"].insert(0, it)
        for stale in e["itens"][bill_emails.EMAILS_MAX:]:
            bill_emails._email_delete_pdf(stale["id"])
        e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
        bill_emails._write_emails(e)
    settings.log("CorrerIA: o que veio de", name or "alguém", "pelo WhatsApp ficou para conferir")
    return it
