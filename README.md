# FB Marketplace Autonomous Buying Agent

An autonomous Python agent that evaluates Facebook Marketplace listings through a four-stage decision pipeline: fraud detection, mechanical safety vetting, discovery flagging, and price negotiation. The agent enforces strict buying rules, composes opening offers, escalates high-value listings for human review, and produces a structured markdown report on every run.

---

## How It Works

The agent processes each listing sequentially through four stages. A listing that fails any stage is immediately removed from further processing, and the reason is logged and included in the final report.

```
fetch_listings()
      |
      v
[1] Fraud Detection      -- hard kill on new accounts, digital payment requests,
      |                     shipping-only listings, out-of-radius sellers
      v
[2] Mechanical Vetting   -- hard kill on cracked frames, bent forks, for-parts listings,
      |                     and any other safety-critical language
      v
[3] Discovery Flagging   -- flag to user without messaging (Santa Cruz Reserve wheels,
      |                     XTR Di2, RTX 5090/5080, baby running strollers)
      v
[4] Negotiation          -- compute 40% below asking, compose opening message,
                           escalate to user if asking price > $800
```

---

## Features

**Fraud Detection** classifies listings across multiple signal categories: seller account age (hard kill under 30 days), digital payment demands (Zelle, Venmo, CashApp, PayPal, Apple Pay, Google Pay), shipping-only language, location mismatch, and other hard fraud patterns such as wire transfer or deposit requests. Any single hard flag kills the listing immediately.

**Mechanical Vetting** scans listing text for safety-critical language including cracked frames, bent forks, delaminated carbon, structural damage, and for-parts disclosures. A listing with any of these signals is walked away from regardless of price.

**Discovery Flagging** identifies high-interest items (Santa Cruz Reserve wheels, Shimano XTR Di2, RTX 5090/5080 GPUs, baby running strollers) and surfaces them to the user without sending any automated message. These require a deliberate human decision before engagement.

**Negotiation** computes an opening offer at 40% below asking price, rounded to the nearest dollar, and composes a warm, specific opening message that includes cash payment, Saturday morning pickup availability, and an offer to travel to the seller's location anywhere within the 50-mile radius. No digital payment methods are ever mentioned.

**Escalation** stops automatically and notifies the user when a listing's asking price exceeds $800. No message is sent until the user authorizes the engagement.

**Reporting** writes a full structured markdown report to `reports/report_YYYY-MM-DD.md` and a timestamped log to `logs/agent_YYYY-MM-DD.log` on every run.

---

## Configuration

All key parameters are defined as constants at the top of `agent.py` and can be adjusted without touching pipeline logic.

| Parameter | Default | Description |
|---|---|---|
| `ESCALATION_THRESHOLD` | `$800` | Listings above this price are escalated to the user |
| `OFFER_DISCOUNT` | `0.40` | Opening offer is this percentage below asking price |
| `MAX_RADIUS_MILES` | `50` | Maximum seller distance from home location |
| `HOME_CITY` | `Camarillo, CA` | Center point for radius calculations |
| `DISCOVERY_KEYWORDS` | see source | Items flagged for user review without auto-messaging |
| `DIGITAL_PAYMENT_KEYWORDS` | see source | Payment methods that trigger a fraud kill |
| `FRAUD_HARD_FLAGS` | see source | Text patterns that trigger an immediate fraud kill |
| `MECHANICAL_SAFETY_FAILURES` | see source | Text patterns that trigger a mechanical kill |

---

## Output

Each run produces two files.

**Markdown report** (`reports/report_YYYY-MM-DD.md`) contains a run summary table, full details on every fraud kill and mechanical kill with reasons, discovery flag listings with descriptions and URLs, escalation listings with the computed 40% offer for reference, and the complete opening message for every active negotiation.

**Log file** (`logs/agent_YYYY-MM-DD.log`) contains timestamped entries for every pipeline decision, written simultaneously to stdout and file.

---

## Running the Agent

```bash
cd fb-marketplace-agent
python3.11 agent.py
```

No external dependencies are required beyond the Python standard library.

---

## Live Scraper Integration

`fetch_listings()` is currently a stub that returns a synthetic dataset covering every pipeline branch (fraud kills, mechanical kills, discovery flags, escalations, and clean negotiation candidates). This is an intentional design seam.

To connect a live data source, replace `fetch_listings()` with a function that returns `list[Listing]`. The `Listing` dataclass fields are:

```python
@dataclass
class Listing:
    listing_id:      str
    title:           str
    asking_price:    float
    description:     str
    seller_name:     str
    seller_age_days: int      # days since account creation
    location:        str
    distance_miles:  float
    payment_notes:   str
    photos:          list
    url:             str
```

A Playwright or Selenium session authenticated to a Facebook account can populate these fields from live Marketplace search results. The entire downstream pipeline requires no changes.

---

## Buying Rules (Enforced in Code)

- Cash only. No Zelle, Venmo, CashApp, PayPal, Apple Pay, or Google Pay under any circumstances.
- Saturday morning pickup, with an offer to travel to the seller's location anywhere within the 50-mile radius.
- Opening offer is always 40% below asking price.
- Listings above $800 are never messaged without explicit user authorization.
- Discovery items are never messaged automatically regardless of price or condition.

---

## Project Structure

```
fb-marketplace-agent/
├── agent.py          # Main agent: pipeline, report generation, entry point
├── reports/          # Markdown reports (one per run, gitignored)
├── logs/             # Log files (one per run, gitignored)
└── README.md
```

---

## License

MIT
