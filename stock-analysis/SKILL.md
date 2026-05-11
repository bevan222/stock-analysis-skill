---
name: stock-analysis
description: Use when users ask to infer Taiwan listed stock codes from incomplete or fuzzy code patterns such as x7xx, industry/company clues, recent status, price, volume, or change clues, and need likely TWSE listed-stock candidates with evidence.
---

# Stock Analysis

Infer the most likely TWSE listed stocks from a fuzzy stock-code pattern plus business, industry, news, or market-price clues. Treat the result as evidence-ranked identification, not investment advice.

## Workflow

1. Extract clues:
   - Code pattern: accept `x`, `X`, `?`, or `*` as one digit, e.g. `x7xx` means the second digit is `7`.
   - Business clues: industry, company name fragments, products, supply chain role, customer names, or recent status.
   - Market clues: approximate price, close price, change, trading volume, turnover, "量大", "接近 200 元", or similar hints.
   - Time clues: identify whether the user means today, latest, a specific date, or a general recent period.

2. Build candidates from TWSE ISIN:
   - Use `scripts/infer_twse_stock_code.py` when possible.
   - The script fetches `https://isin.twse.com.tw/isin/C_public.jsp?strMode=2` for listed-stock code/name/industry candidates.
   - It also fetches `https://www.twse.com.tw/exchangeReport/STOCK_DAY_ALL?response=csv` for official daily after-market price fields.

3. Run the helper:

```bash
python3 /path/to/stock-analysis/scripts/infer_twse_stock_code.py \
  --code-pattern "x7xx" \
  --clues "半導體 最近約200元 成交量大"
```

Use `--json` if structured output is easier to post-process. Use `--isin-html` and `--stock-day-csv` with local files when network access is unavailable or when validating with fixtures.

4. Rank and verify:
   - Strictly filter by the fuzzy code pattern first.
   - Rank by matching industry/name/status clues, then by price/volume clues.
   - For "latest", "today", "currently", or recent market claims, verify the date and source before answering.
   - If real-time data is unavailable, say so and use the most recent delayed, after-market, or historical official data you can verify.

5. Answer with evidence:
   - List the most likely few stock codes, not every possible match.
   - Include confidence (`high`, `medium`, `low`), matched clues, price/volume evidence with data date, and why lower-ranked alternatives are less likely.
   - State uncertainty clearly when clues conflict or market data is stale.

## Data Sources

Read `references/data-sources.md` when source choice, field meaning, or freshness matters.

Prefer official sources:
   - TWSE ISIN listed securities page for code/name/industry candidate generation.
   - TWSE `STOCK_DAY_ALL` CSV or official TWSE historical pages for daily price fields.
   - TWSE information-service pages to distinguish real-time, delayed, after-market, and historical data.

## Output Shape

Use concise Chinese unless the user asks otherwise:

```text
最可能候選：
1. 3711 日月光投控 - high
   - 代碼符合：x7xx
   - 產業/線索：半導體業，符合「半導體」
   - 行情：收盤價 201.5、成交量 60,000（TWSE 盤後資料，日期：YYYY-MM-DD）
   - 判斷：同時符合代碼、產業與約 200 元價格線索

其他可能：
- 1707 葡萄王 - low：代碼符合，但產業與價格線索不吻合
```

Never present inferred candidates as guaranteed truth. Do not give buy/sell/target-price recommendations unless the user explicitly asks for broader investment analysis, and even then keep risk and source limitations visible.
