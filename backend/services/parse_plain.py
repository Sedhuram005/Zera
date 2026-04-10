import re
from dataclasses import dataclass

from schemas import ParsedLine, TxTypeEnum


@dataclass
class _Pattern:
    pattern: re.Pattern
    category: str
    suggested_type: TxTypeEnum = TxTypeEnum.expense


_PATTERNS = [
    _Pattern(re.compile(r"salary|payroll|income|freelance|bonus", re.I), "Income", TxTypeEnum.income),
    _Pattern(re.compile(r"rent|housing|emi\s*home|mortgage", re.I), "Housing"),
    _Pattern(re.compile(r"grocer|namma|big\s*basket|bigbasket|vegetable", re.I), "Groceries"),
    _Pattern(re.compile(r"metro|uber|ola|petrol|diesel|fuel|cab", re.I), "Transport"),
    _Pattern(re.compile(r"coffee|cafe|restaurant|zomato|swiggy|dining", re.I), "Dining"),
    _Pattern(re.compile(r"electric|water|internet|broadband|wifi|utility", re.I), "Utilities"),
    _Pattern(re.compile(r"invest|sip|mutual|stock|mf", re.I), "Investing", TxTypeEnum.expense),
]


def _extract_amount(chunk: str) -> float | None:
    m = re.search(r"₹?\s*([\d,]+(?:\.\d+)?)", chunk)
    if not m:
        return None
    return float(m.group(1).replace(",", ""))


def _classify(chunk: str) -> tuple[str, TxTypeEnum]:
    for p in _PATTERNS:
        if p.pattern.search(chunk):
            return p.category, p.suggested_type
    return "Misc", TxTypeEnum.expense


def _description(chunk: str, category: str) -> str:
    cleaned = re.sub(r"₹?\s*[\d,]+(?:\.\d+)?", "", chunk)
    cleaned = re.sub(r"\b(paid|spent|bought|for|to)\b", "", cleaned, flags=re.I)
    cleaned = " ".join(cleaned.split())
    if len(cleaned) > 2:
        return cleaned[0].upper() + cleaned[1:]
    return category


def parse_plain_language(text: str) -> list[ParsedLine]:
    if not text.strip():
        return []
    parts = re.split(r",|\band\b|&|\n", text)
    items: list[ParsedLine] = []
    for raw in parts:
        chunk = raw.strip()
        if not chunk:
            continue
        amt = _extract_amount(chunk)
        if amt is None:
            continue
        category, suggested_type = _classify(chunk)
        items.append(
            ParsedLine(
                amount=amt,
                category=category,
                description=_description(chunk, category),
                suggested_type=suggested_type,
            )
        )
    return items
