"""How numbers and labels are written, in one place."""
from html import escape

PRICES = ["1. Under 50", "2. 50-100", "3. 100-200", "4. 200-500", "5. 500 and over"]
USERS = ["Bought before", "New", "Visited before"]
BRANDS = ["Top 5 brands", "Other brands", "No brand recorded"]
SPANS = ["8-13 Nov", "18-23 Nov", "24-30 Nov"]
_NAMES = {"(none)": "No category recorded", "country_yard": "Country and yard", "Visited before": "Visited, never bought"}


def label(value):
    text = _NAMES.get(value, value)
    text = text[3:] if text[:1].isdigit() and text[1:3] == ". " else text
    return (text[:1].upper() + text[1:]).replace("-", "–")


def count(v):
    return f"{v:,.0f}"


def money(v):
    """A price to two decimals. The data does not state its currency."""
    return f"{v:,.2f}"


def pct(v, digits=0):
    return f"{100 * v:.{digits}f}%"


def short(v):
    return f"{v / 1e6:.1f}M" if v >= 1e6 else f"{v / 1e3:,.0f}k" if v >= 1e3 else f"{v:,.0f}"


def product_type(code):
    return "No category" if not isinstance(code, str) else label(code.split(".")[-1].replace("_", " "))


def brand(name):
    return escape(name[:1].upper() + name[1:]) if isinstance(name, str) else "Not recorded"
