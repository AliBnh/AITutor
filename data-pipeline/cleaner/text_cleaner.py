"""UTF-8 normalization, HTML artifact stripping, whitespace canonicalization."""
import html as html_lib
import re
import sys
import unicodedata

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# common mojibake pairs (UTF-8 read as latin-1)
MOJIBAKE = {
    "Ã©": "é", "Ã¨": "è", "Ã ": "à", "Ã¹": "ù", "Ã¢": "â", "Ãª": "ê",
    "Ã®": "î", "Ã´": "ô", "Ã»": "û", "Ã«": "ë", "Ã¯": "ï", "Ã¼": "ü",
    "Ã§": "ç", "Å": "œ",
}

RESIDUAL_TAGS = re.compile(r"</?(?:p|div|span|br|b|i|strong|em|sup|sub)(?:\s+[^<>]*)?\s*/?>", re.I)
MULTISPACE = re.compile(r"  +")
MULTINEWLINE = re.compile(r"\n{3,}")


def fix_mojibake(text: str) -> str:
    for bad, good in MOJIBAKE.items():
        text = text.replace(bad, good)
    return text


def clean_text(text: str) -> str:
    """Full cleaning pipeline for a text block."""
    if not text:
        return ""
    text = fix_mojibake(text)
    # normalize unicode to NFC (canonical composition for French accents)
    text = unicodedata.normalize("NFC", text)
    # strip residual HTML tags (NOT content, just artifacts of extraction)
    text = RESIDUAL_TAGS.sub(" ", text)
    # unescape HTML entities
    text = html_lib.unescape(text)
    # normalize non-breaking spaces produced by &nbsp;
    text = text.replace("\u00a0", " ")
    # canonical whitespace
    text = MULTISPACE.sub(" ", text)
    text = MULTINEWLINE.sub("\n\n", text)
    return text.strip()


def clean_statement(text: str) -> str:
    """Cleaning for exercise statements: keep line structure, drop prof banners."""
    text = clean_text(text)
    lines = [l for l in text.split("\n")]
    # drop common author/banner lines
    drop_patterns = re.compile(
        r"(?i)^\s*(prof[\/\s:.]|www\.|https?://|page \d+|Niveau\s*:|TRONC COMMUN\s*[-–]\s*Cours\s*$)")
    kept = [l for l in lines if not drop_patterns.match(l.strip()) or len(l.strip()) > 60]
    return "\n".join(kept).strip()
