import re
import unicodedata


def slugify(text: str) -> str:
    """Turn "Chloé Nomade" into "chloe-nomade" for use in a URL."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    # Drop apostrophes first, so "L'Homme" becomes "lhomme" and not "l-homme".
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower().replace("'", "")).strip("-")
