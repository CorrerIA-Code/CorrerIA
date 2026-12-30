"""Um texto sem acento e em minúsculas, para comparar dois nomes escritos de jeitos diferentes. Escolha uma e não troque depois: o resultado pode ser a chave de algo já guardado."""
import re
import unicodedata

NOT_WORD = re.compile(r"[^a-z0-9]+")


def fold_keep_spaces(text):
    """Sem acento e em minúsculas, com os espaços como vieram."""
    return "".join(c for c in unicodedata.normalize("NFD", str(text or "")) if unicodedata.category(c) != "Mn").lower()


def fold(text):
    """O mesmo, com um espaço só entre as palavras."""
    return " ".join(fold_keep_spaces(text).split())


def fold_words(text):
    """Só as letras e os números: «Leite 1,5L (integral)» → «leite 1 5l integral»."""
    return NOT_WORD.sub(" ", fold_keep_spaces(text)).strip()


def fold_symbols(text):
    """Como o fold, e o símbolo vira o que ele quer dizer: «nº» → «no», «ﬁm» → «fim», «²» → «2»."""
    # minúsculas antes: o ™ vira «TM», maiúsculo, e assim o fold_symbols_words o tira do nome
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(text or "").lower()) if not unicodedata.combining(c)).split())


def fold_symbols_words(text):
    """Como o fold_words, e o símbolo vira o que ele quer dizer; o ™ sai."""
    return NOT_WORD.sub(" ", fold_symbols(text)).strip()
