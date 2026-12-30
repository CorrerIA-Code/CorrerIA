"""O capricho da resposta (Integrações › IA › Mais opções): quanto a IA pensa antes de responder e quantos tokens a resposta pode ter, nas quatro IAs com chave."""
# O capricho que a casa escolhe (Integrações › IA › Mais opções): o effort do Claude e do ChatGPT e o thinkingLevel do Gemini, o do OpenRouter (os grátis pensam no
# máximo, se ninguém diz nada, e a resposta demora) e o tamanho máximo da resposta, com o que a IA pensa antes dela
CARES = {"rapido": ("low", "low", 16000), "medio": ("medium", "low", 16000), "caprichado": ("high", "medium", 32000)}
CARE_NAMES = {"rapido": "Rápido", "medio": "Médio", "caprichado": "Caprichado"}
_care = {"now": "medio"}


def use_care(level):
    _care["now"] = level if level in CARES else "medio"


def care():
    return _care["now"]


def effort():
    return CARES[care()][0]


def max_tokens():
    return CARES[care()][2]
