# Stock Analysis Skill

這個 repo 收錄一個 Codex skill：`stock-analysis`。

它適合用在台股線索推理情境，能根據使用者提供的模糊股票代碼、產業敘述、近期事件、股價或成交量線索，從 TWSE 上市股票資料中找出最可能的股票代碼，並說明推理依據。

## Skill 功能

### 1. 推理模糊股票代碼

當使用者提供：

- 模糊代碼，例如 `x7xx`、`37xx`、`?7??`
- 產業、公司業務、產品、供應鏈角色或近期狀態
- 股價、漲跌、成交量、突破、整理等行情線索

skill 會：

- 從 TWSE ISIN 上市證券頁面建立股票代碼、名稱與產業候選清單
- 嚴格套用模糊代碼規則
- 使用 TWSE 每日成交資訊比對收盤價、漲跌與成交量
- 依代碼、產業/名稱、營運線索、股價/量能線索排序候選
- 輸出最可能的幾個股票代碼、信心等級與分析原因

### 2. 使用官方資料來源輔助判斷

skill 內含 helper script：

```bash
python3 stock-analysis/scripts/infer_twse_stock_code.py \
  --code-pattern "x7xx" \
  --clues "半導體 最近約200元 成交量大"
```

script 會使用：

- TWSE ISIN 上市證券資料：股票代碼、名稱、ISIN、市場別、產業別
- TWSE `STOCK_DAY_ALL` CSV：每日收盤價、漲跌、成交量、成交金額

行情資料屬於官方每日資料，不等同即時報價。當使用者問「今天」、「最新」、「目前」等時間敏感問題時，skill 會要求標示資料日期與來源。

## 安裝方式

將 skill 資料夾複製到 Codex skills 目錄：

```bash
git clone https://github.com/bevan222/stock-analysis-skill.git
mkdir -p ~/.codex/skills
cp -R stock-analysis-skill/stock-analysis ~/.codex/skills/
```

安裝後，skill 路徑應該像這樣：

```text
~/.codex/skills/stock-analysis/SKILL.md
~/.codex/skills/stock-analysis/agents/openai.yaml
~/.codex/skills/stock-analysis/scripts/infer_twse_stock_code.py
~/.codex/skills/stock-analysis/references/data-sources.md
```

重新開啟或刷新 Codex 後，就可以使用：

```text
$stock-analysis
```

## 使用範例

### 範例 1：根據模糊代碼與產業線索推理

```text
$stock-analysis

我想找一檔股票，代碼像 x7xx，產業是半導體，最近股價大約 200 元，成交量有放大。
```

預期輸出會包含：

- 最可能候選股票代碼與公司名稱
- 是否符合模糊代碼
- TWSE 產業分類與線索匹配原因
- 收盤價、漲跌、成交量與資料日期
- 信心等級與其他可能候選

### 範例 2：根據題材敘述與股價區間推理

```text
$stock-analysis

先進製程供不應求，X7XX，股價不到 100 元，最近線型剛整理突破。可能是哪家公司？
```

skill 會先找出符合 `X7XX` 的上市股票，再交叉比對產業、公司業務、題材敘述與 TWSE 每日成交資料。若題材屬於半導體材料但 TWSE 分類不是半導體業，skill 會避免只用產業分類排除候選。

## 輸出風格

好的回答應該：

- 用繁體中文簡潔列出最可能候選
- 明確區分「已由資料來源確認」與「推測」
- 標示行情資料來源與日期
- 說明為什麼某些候選較弱
- 避免把推理結果說成保證正確
- 不主動提供買賣建議、目標價或投資保證

例如：

```text
最可能候選：
1. 1727 中華化 - high
   - 代碼符合：x7xx
   - 線索：電子級硫酸 / 先進製程材料，符合半導體材料題材
   - 行情：收盤價 72.3（TWSE 每日成交資訊，日期：115年05月08日）
   - 判斷：同時符合代碼、題材與股價不到 100 元線索

其他可能：
- 6770 力積電 - medium：符合代碼、半導體與股價線索，但產線/材料敘述較不吻合
```

## Repo 結構

```text
stock-analysis-skill/
├── README.md
└── stock-analysis/
    ├── SKILL.md
    ├── agents/
    │   └── openai.yaml
    ├── references/
    │   └── data-sources.md
    └── scripts/
        └── infer_twse_stock_code.py
```

## 適合使用情境

- 台股模糊代碼推理
- 根據產業、題材、供應鏈或公司狀態找股票
- 根據股價區間、收盤價、漲跌或成交量縮小候選
- 需要從官方 TWSE 資料建立候選並保留推理依據
- 需要分辨市場傳言、媒體敘述與官方可驗證資料
