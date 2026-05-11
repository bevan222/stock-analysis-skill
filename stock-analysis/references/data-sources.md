# Data Sources

Use these sources when inferring TWSE listed stock codes from fuzzy clues.

## Candidate Source

- TWSE ISIN listed securities page: `https://isin.twse.com.tw/isin/C_public.jsp?strMode=2`
- Primary use: stock code, name, ISIN, market category, industry.
- Use this before market-price data so the fuzzy code pattern is applied to the authoritative listed universe.

## Price Source

- TWSE daily all-stock CSV: `https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL?response=csv`
- Primary fields: date, security code, security name, trade volume, trade value, opening price, high, low, closing price, price change, transaction count.
- Treat this as daily after-market data. Do not call it real-time.

## Freshness Rules

- If the user asks for "today", "latest", "currently", or gives a fresh price/volume clue, verify the newest available data date before answering.
- TWSE distinguishes real-time trading information, delayed trading information, after-market information, and historical trading information. State which one was used.
- If real-time data is required but unavailable without a licensed or external source, say that directly and use official delayed/after-market data only as a fallback.

## Analysis Rules

- Apply code-pattern matching before interpreting soft clues.
- Use price and volume clues as supporting evidence, not sole proof, unless only one candidate survives.
- Prefer candidates that satisfy multiple independent clue types: code pattern, industry/name, price area, and trading activity.
- Keep source URLs and data dates in the final answer when market data affects ranking.
