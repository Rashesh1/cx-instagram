import re

MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"

RULES = [
    ("rate/price quoted", re.compile(
        r"₹|\brs\.?\s*\d|\binr\s*\d|\d\s*/-|\d\s*(rupe|rupay|rupaye|rupees)"
        r"|\d\s*(/|per)\s*(tonne|ton|mt|kg|sq\.?\s?ft|box)\b", re.I)),
    ("fixed delivery date", re.compile(
        rf"\d{{1,2}}(st|nd|rd|th)?\s+{MONTHS}\b.*\b(deliver|arrive|pahunch|milega|hoga|tak)|"
        rf"\b(deliver|arrive|pahunch|milega)\w*.*\b\d{{1,2}}(st|nd|rd|th)?\s+{MONTHS}\b", re.I)),
    ("absolute guarantee", re.compile(r"\bguarantee|100\s*%|no damage|zero damage|cheapest|sabse sasta", re.I)),
]


def post_text(post) -> str:
    parts = [post.caption]
    for s in post.slides:
        parts += [s.get("title", ""), s.get("body", "")]
        parts += s.get("bullets", [])
    return "\n".join(p for p in parts if p)


def check_post(post) -> list[str]:
    text = post_text(post)
    return [f"guard: {name}" for name, rx in RULES if rx.search(text)]
