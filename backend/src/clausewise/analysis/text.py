import re
import unicodedata

_TOKEN = re.compile(r"[a-z0-9]+")
_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ý0-9(\"“])")

STOPWORDS = frozenset(
    """
    a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela para com sem sob sobre e ou que se
    ao aos à às este esta estes estas esse essa isso isto ser sera serao sao foi como mais menos nao qual quais
    the of and or to in on for by with without a an is are be will shall this that these those as at from it its
    any all such which who may must not no
    """.split()
)


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


def tokens(text: str) -> list[str]:
    return [token for token in _TOKEN.findall(fold(text)) if token not in STOPWORDS and len(token) > 1]


def sentences(text: str) -> list[str]:
    flat = re.sub(r"\s+", " ", text).strip()
    return [part.strip() for part in _SENTENCE.split(flat) if part.strip()]


_PORTUGUESE_MARKERS = frozenset({"de", "que", "para", "com", "contrato", "clausula", "partes", "pela", "pelo"})
_ENGLISH_MARKERS = frozenset({"the", "and", "shall", "agreement", "party", "parties", "of", "with"})


def detect_language(text: str) -> str:
    words = _TOKEN.findall(fold(text[:20000]))
    portuguese = sum(word in _PORTUGUESE_MARKERS for word in words)
    english = sum(word in _ENGLISH_MARKERS for word in words)
    return "pt" if portuguese >= english else "en"
