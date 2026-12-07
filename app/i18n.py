"""English / Bengali. English text is the key; Bengali lives in translations_bn.py."""
from .translations_bn import BN

_lang = "en"


def set_language(code):
    global _lang
    _lang = "bn" if code == "bn" else "en"


def get_language():
    return _lang


def t(s):
    if s is None:
        return ""
    if _lang == "bn" and isinstance(s, str):
        return BN.get(s, s)
    return s
