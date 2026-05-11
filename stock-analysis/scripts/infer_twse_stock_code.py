#!/usr/bin/env python3
"""Infer Taiwan listed stock codes from fuzzy code, industry, and price clues."""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
import re
import sys
import urllib.request
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from io import StringIO
from typing import Callable, Iterable


ISIN_URL = "https://isin.twse.com.tw/isin/C_public.jsp?strMode=2"
STOCK_DAY_ALL_URL = "https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL?response=csv"
KNOWN_CLUE_TERMS = (
    "半導體",
    "電子",
    "電腦",
    "週邊",
    "光電",
    "通信",
    "網路",
    "生技",
    "醫療",
    "金融",
    "保險",
    "食品",
    "化學",
    "塑膠",
    "紡織",
    "鋼鐵",
    "航運",
    "觀光",
    "營建",
    "汽車",
)


@dataclass(frozen=True)
class StockListing:
    code: str
    name: str
    isin: str = ""
    market: str = ""
    industry: str = ""


@dataclass(frozen=True)
class StockQuote:
    code: str
    name: str
    date: str = ""
    close: float | None = None
    change: float | None = None
    volume: int | None = None
    amount: int | None = None


@dataclass(frozen=True)
class RankedCandidate:
    listing: StockListing
    quote: StockQuote | None
    score: float
    confidence: str
    reasons: list[str]


class TableTextParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() == "tr":
            self._row = []
        elif tag.lower() == "td" and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "td" and self._row is not None and self._cell is not None:
            text = html.unescape("".join(self._cell))
            text = re.sub(r"\s+", " ", text).strip()
            self._row.append(text)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.rows.append(self._row)
            self._row = None


def compile_code_pattern(pattern: str | None) -> Callable[[str], bool]:
    if not pattern:
        return lambda code: bool(re.fullmatch(r"\d{4,6}", code))
    normalized = pattern.strip().lower().replace("？", "?").replace("＊", "*").replace("Ｘ", "x").replace("ｘ", "x")
    normalized = re.sub(r"[\s\-_.]", "", normalized)
    pieces: list[str] = []
    for char in normalized:
        if char.isdigit():
            pieces.append(re.escape(char))
        elif char in {"x", "?", "*"}:
            pieces.append(r"\d")
        else:
            raise ValueError(f"Unsupported stock code pattern character: {char!r}")
    regex = re.compile("^" + "".join(pieces) + "$")
    return lambda code: bool(regex.match(code))


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read()
    for encoding in ("utf-8-sig", "big5hkscs", "cp950"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_isin_html(text: str) -> list[StockListing]:
    parser = TableTextParser()
    parser.feed(text)
    listings: list[StockListing] = []
    seen: set[str] = set()
    for row in parser.rows:
        if not row:
            continue
        first = row[0].replace("\u3000", " ")
        match = re.match(r"^(\d{4,6})\s+(.+)$", first)
        if not match:
            continue
        code, name = match.group(1), match.group(2).strip()
        isin = row[1] if len(row) > 1 else ""
        market = row[3] if len(row) > 3 else ""
        industry = row[4] if len(row) > 4 else ""
        if code not in seen and re.fullmatch(r"\d{4,6}", code):
            listings.append(StockListing(code=code, name=name, isin=isin, market=market, industry=industry))
            seen.add(code)
    return listings


def parse_int(value: str | None) -> int | None:
    if not value:
        return None
    cleaned = value.replace(",", "").strip()
    if cleaned in {"", "--", "-"}:
        return None
    try:
        return int(float(cleaned))
    except ValueError:
        return None


def parse_float(value: str | None) -> float | None:
    if not value:
        return None
    cleaned = value.replace(",", "").replace("+", "").strip()
    if cleaned in {"", "--", "-"}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_stock_day_all_csv(text: str) -> dict[str, StockQuote]:
    parsed_rows = [row for row in csv.reader(StringIO(text)) if any(cell.strip() for cell in row)]
    date = parsed_rows[0][0].strip() if parsed_rows and parsed_rows[0] else ""
    header_index = None
    for index, row in enumerate(parsed_rows):
        if any(cell.strip().strip('"') == "證券代號" for cell in row):
            header_index = index
            break
    if header_index is None:
        return {}

    headers = [cell.strip().strip('"') for cell in parsed_rows[header_index]]
    quotes: dict[str, StockQuote] = {}
    for values in parsed_rows[header_index + 1 :]:
        row = dict(zip(headers, values))
        code = (row.get("證券代號") or row.get("Code") or "").strip().strip('"').lstrip("=").strip('"')
        if not re.fullmatch(r"\d{4,6}", code):
            continue
        quotes[code] = StockQuote(
            code=code,
            name=(row.get("證券名稱") or row.get("Name") or "").strip().strip('"'),
            date=date,
            close=parse_float(row.get("收盤價") or row.get("Closing Price")),
            change=parse_float(row.get("漲跌價差") or row.get("Change")),
            volume=parse_int(row.get("成交股數") or row.get("Trade Volume")),
            amount=parse_int(row.get("成交金額") or row.get("Trade Value")),
        )
    return quotes


def extract_price_targets(clues: str) -> list[float]:
    patterns = [
        r"(?:約|接近|大約|around|near)\s*(\d+(?:\.\d+)?)\s*(?:元|塊|ntd|twd)?",
        r"(\d+(?:\.\d+)?)\s*(?:元|塊|ntd|twd)",
    ]
    targets: list[float] = []
    for pattern in patterns:
        for match in re.finditer(pattern, clues, flags=re.IGNORECASE):
            target = float(match.group(1))
            if target not in targets:
                targets.append(target)
    return targets


def clue_keywords(clues: str) -> list[str]:
    raw = re.split(r"[\s,，。;；/、]+", clues.lower())
    stop = {"最近", "股價", "價格", "大約", "約", "接近", "可能", "股票", "代碼", "元", "塊"}
    keywords = [token for token in raw if token and token not in stop and not token.isdigit()]
    for term in KNOWN_CLUE_TERMS:
        if term.lower() in clues.lower() and term.lower() not in keywords:
            keywords.append(term.lower())
    return keywords


def rank_candidates(
    listings: Iterable[StockListing],
    quotes: dict[str, StockQuote],
    code_pattern: str | None,
    clues: str,
    limit: int = 8,
) -> list[RankedCandidate]:
    matcher = compile_code_pattern(code_pattern)
    clues_lower = clues.lower()
    keywords = clue_keywords(clues)
    price_targets = extract_price_targets(clues)
    volume_values = sorted(q.volume or 0 for q in quotes.values() if q.volume)
    high_volume_threshold = volume_values[int(len(volume_values) * 0.75)] if volume_values else None
    wants_volume = any(term in clues_lower for term in ("成交量", "量大", "爆量", "成交值", "volume"))

    ranked: list[RankedCandidate] = []
    for listing in listings:
        if not matcher(listing.code):
            continue
        quote = quotes.get(listing.code)
        score = 1.0
        reasons = ["code pattern matched"]
        searchable = f"{listing.code} {listing.name} {listing.industry}".lower()

        for keyword in keywords:
            if keyword and keyword in searchable:
                score += 4.0
                reasons.append(f"industry/name clue matched: {keyword}")

        for target in price_targets:
            if quote and quote.close:
                diff_ratio = abs(quote.close - target) / max(target, 1.0)
                if diff_ratio <= 0.03:
                    score += 5.0
                    reasons.append(f"price close to {target:g}: close={quote.close:g}")
                elif diff_ratio <= 0.08:
                    score += 3.0
                    reasons.append(f"price near {target:g}: close={quote.close:g}")
                elif diff_ratio <= 0.15:
                    score += 1.0
                    reasons.append(f"price loosely near {target:g}: close={quote.close:g}")

        if wants_volume and quote and quote.volume:
            score += min(3.0, math.log10(max(quote.volume, 1)) / 2)
            if high_volume_threshold and quote.volume >= high_volume_threshold:
                score += 2.0
                reasons.append(f"high relative trading volume: {quote.volume}")
            else:
                reasons.append(f"has trading volume data: {quote.volume}")

        confidence = "low"
        if score >= 10:
            confidence = "high"
        elif score >= 6:
            confidence = "medium"
        ranked.append(RankedCandidate(listing=listing, quote=quote, score=round(score, 2), confidence=confidence, reasons=reasons))

    ranked.sort(key=lambda item: (-item.score, item.listing.code))
    return ranked[:limit]


def load_text_arg(path: str | None, url: str) -> str:
    if path:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    return fetch_text(url)


def ranked_to_dict(item: RankedCandidate) -> dict:
    return {
        "listing": asdict(item.listing),
        "quote": asdict(item.quote) if item.quote else None,
        "score": item.score,
        "confidence": item.confidence,
        "reasons": item.reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Infer likely TWSE listed stocks from fuzzy clues.")
    parser.add_argument("--code-pattern", required=True, help="Fuzzy stock code pattern, e.g. x7xx or 37xx.")
    parser.add_argument("--clues", default="", help="Industry, company, price, volume, or recent-status clues.")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--isin-html", help="Optional local TWSE ISIN HTML fixture.")
    parser.add_argument("--stock-day-csv", help="Optional local TWSE STOCK_DAY_ALL CSV fixture.")
    parser.add_argument("--json", action="store_true", help="Print JSON instead of Markdown.")
    args = parser.parse_args(argv)

    listings = parse_isin_html(load_text_arg(args.isin_html, ISIN_URL))
    quotes = parse_stock_day_all_csv(load_text_arg(args.stock_day_csv, STOCK_DAY_ALL_URL))
    ranked = rank_candidates(listings, quotes, args.code_pattern, args.clues, args.limit)

    if args.json:
        print(json.dumps([ranked_to_dict(item) for item in ranked], ensure_ascii=False, indent=2))
        return 0

    print(f"Source: {ISIN_URL}")
    print(f"Quote source: {STOCK_DAY_ALL_URL}")
    print("Quote note: TWSE STOCK_DAY_ALL is daily after-market data, not real-time pricing.")
    for idx, item in enumerate(ranked, 1):
        quote = item.quote
        close = "n/a" if not quote or quote.close is None else f"{quote.close:g}"
        change = "n/a" if not quote or quote.change is None else f"{quote.change:g}"
        volume = "n/a" if not quote or quote.volume is None else f"{quote.volume:,}"
        date = "n/a" if not quote or not quote.date else quote.date
        print(f"\n{idx}. {item.listing.code} {item.listing.name} ({item.confidence}, score {item.score})")
        print(f"   Industry: {item.listing.industry or 'n/a'}")
        print(f"   Quote date: {date}")
        print(f"   Close/change/volume: {close} / {change} / {volume}")
        print("   Reasons: " + "; ".join(item.reasons))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
