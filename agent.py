"""
Facebook Marketplace Autonomous Buying Agent
============================================
Playbook spec:
  - Location  : Camarillo, CA — 50-mile radius
  - Pipeline  : fraud detection → mechanical vetting → negotiation (40% below asking)
                → escalate if counter/asking > $800
  - Pickup    : cash only, Saturday morning, travel to seller anywhere in 50-mile radius
  - No digital payments (Zelle / Venmo / CashApp) under any circumstances
  - Discovery : Santa Cruz Reserve wheels, XTR Di2, RTX 5090/5080, baby running strollers
                → flag to user only, do NOT auto-message
  - fetch_listings() is a stub; replace with live FB Marketplace scraper when available
  - Reports   : /home/ubuntu/marketplace-agent/reports/report_YYYY-MM-DD.md
  - Logs      : /home/ubuntu/marketplace-agent/logs/agent_YYYY-MM-DD.log
"""

import json
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

# ──────────────────────────────────────────────
# Paths
# ──────────────────────────────────────────────
BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
LOGS_DIR    = os.path.join(BASE_DIR, "logs")
TODAY       = date.today().isoformat()

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR,    exist_ok=True)

LOG_FILE    = os.path.join(LOGS_DIR,    f"agent_{TODAY}.log")
REPORT_FILE = os.path.join(REPORTS_DIR, f"report_{TODAY}.md")

# ──────────────────────────────────────────────
# Logging
# ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("marketplace-agent")

# ──────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────
ESCALATION_THRESHOLD = 800.00          # USD — escalate to user if price > this
OFFER_DISCOUNT       = 0.40            # 40% below asking
MAX_RADIUS_MILES     = 50
HOME_CITY            = "Camarillo, CA"

DISCOVERY_KEYWORDS = [
    "santa cruz reserve",
    "xtr di2",
    "rtx 5090",
    "rtx 5080",
    "baby running stroller",
    "jogging stroller",
    "running stroller",
]

DIGITAL_PAYMENT_KEYWORDS = ["zelle", "venmo", "cashapp", "cash app", "paypal", "apple pay", "google pay"]

FRAUD_HARD_FLAGS = [
    "new account",
    "no profile photo",
    "location mismatch",
    "ships only",
    "shipping only",
    "no local pickup",
    "western union",
    "wire transfer",
    "gift card",
    "google wallet",
    "cryptocurrency",
    "crypto",
    "bitcoin",
    "send deposit",
    "pay deposit first",
    "too good to be true",
]

MECHANICAL_SAFETY_FAILURES = [
    "cracked frame",
    "bent fork",
    "cracked carbon",
    "delaminated",
    "structural damage",
    "frame damage",
    "fork damage",
    "cracked rim",
    "seized",
    "no brakes",
    "brake failure",
    "unsafe",
    "not safe",
    "parts only",
    "for parts",
    "salvage",
]

# ──────────────────────────────────────────────
# Data model
# ──────────────────────────────────────────────
@dataclass
class Listing:
    listing_id:    str
    title:         str
    asking_price:  float
    description:   str
    seller_name:   str
    seller_age_days: int          # days since account creation
    location:      str
    distance_miles: float
    payment_notes: str = ""
    photos:        list = field(default_factory=list)
    url:           str = ""

@dataclass
class PipelineResult:
    listing:             Listing
    fraud_killed:        bool  = False
    fraud_reasons:       list  = field(default_factory=list)
    mech_killed:         bool  = False
    mech_reasons:        list  = field(default_factory=list)
    discovery_flagged:   bool  = False
    discovery_reasons:   list  = field(default_factory=list)
    escalated:           bool  = False
    escalation_reason:   str   = ""
    offer_sent:          bool  = False
    offer_amount:        float = 0.0
    opening_message:     str   = ""
    status:              str   = "pending"   # pending | fraud_kill | mech_kill | discovery | escalated | negotiating

# ──────────────────────────────────────────────
# STUB: fetch_listings
# Replace this function with a live FB Marketplace scraper when available.
# The scraper should return a list[Listing] for all target search terms
# within MAX_RADIUS_MILES of HOME_CITY.
# ──────────────────────────────────────────────
def fetch_listings() -> list[Listing]:
    """
    STUB — returns a representative synthetic dataset that exercises every
    pipeline branch:
      • fraud kills (new account, ships-only, Zelle request)
      • mechanical kills (cracked frame, for-parts)
      • discovery flags (Santa Cruz Reserve, RTX 5090, jogging stroller)
      • escalation (asking > $800 after 40% discount still leaves counter > $800)
      • clean negotiation candidates (asking ≤ $800 range)
    """
    log.warning("fetch_listings() is running in STUB mode — no live FB Marketplace data.")
    return [
        # ── Clean negotiation candidate 1 ──────────────────────────────────
        Listing(
            listing_id    = "FB-001",
            title         = "Trek FX 3 Hybrid Bike — 2021, 54cm",
            asking_price  = 550.00,
            description   = (
                "Great condition Trek FX 3, barely used. Shimano drivetrain, "
                "hydraulic disc brakes. A few minor scratches on the frame but "
                "mechanically perfect. Selling because I upgraded. "
                "Cash only, local pickup only."
            ),
            seller_name      = "Marcus T.",
            seller_age_days  = 730,
            location         = "Oxnard, CA",
            distance_miles   = 8.2,
            payment_notes    = "cash",
            url              = "https://www.facebook.com/marketplace/item/FB-001",
        ),
        # ── Clean negotiation candidate 2 ──────────────────────────────────
        Listing(
            listing_id    = "FB-002",
            title         = "Specialized Rockhopper 29 Mountain Bike 2020",
            asking_price  = 480.00,
            description   = (
                "Solid trail bike, 1x drivetrain, dropper post. "
                "Some trail wear on tires but frame is solid. "
                "Cash preferred, can meet in Ventura area."
            ),
            seller_name      = "Jenna R.",
            seller_age_days  = 1200,
            location         = "Ventura, CA",
            distance_miles   = 14.5,
            payment_notes    = "cash preferred",
            url              = "https://www.facebook.com/marketplace/item/FB-002",
        ),
        # ── Fraud kill — new account + Zelle request ───────────────────────
        Listing(
            listing_id    = "FB-003",
            title         = "Giant Defy Advanced Road Bike 2022",
            asking_price  = 1200.00,
            description   = (
                "Brand new in box, never ridden. Selling due to relocation. "
                "Serious buyers only. Send Zelle deposit to hold. "
                "Can ship nationwide."
            ),
            seller_name      = "user_9x2kq",
            seller_age_days  = 3,
            location         = "Los Angeles, CA",
            distance_miles   = 68.0,
            payment_notes    = "zelle deposit required",
            url              = "https://www.facebook.com/marketplace/item/FB-003",
        ),
        # ── Fraud kill — ships only, no local pickup ────────────────────────
        Listing(
            listing_id    = "FB-004",
            title         = "Cannondale SuperSix EVO Carbon Road Bike",
            asking_price  = 900.00,
            description   = (
                "Shipping only — no local pickup. Will ship via FedEx. "
                "PayPal invoice sent after payment confirmed."
            ),
            seller_name      = "CycleDeals2024",
            seller_age_days  = 12,
            location         = "Unknown",
            distance_miles   = 0.0,
            payment_notes    = "paypal",
            url              = "https://www.facebook.com/marketplace/item/FB-004",
        ),
        # ── Mechanical kill — cracked frame ────────────────────────────────
        Listing(
            listing_id    = "FB-005",
            title         = "Scott Scale 930 Mountain Bike — CHEAP",
            asking_price  = 200.00,
            description   = (
                "Selling as-is. Cracked frame near the bottom bracket — "
                "selling for parts or repair project. Everything else works fine."
            ),
            seller_name      = "Dave L.",
            seller_age_days  = 900,
            location         = "Thousand Oaks, CA",
            distance_miles   = 12.0,
            payment_notes    = "cash",
            url              = "https://www.facebook.com/marketplace/item/FB-005",
        ),
        # ── Mechanical kill — for parts ────────────────────────────────────
        Listing(
            listing_id    = "FB-006",
            title         = "Cervelo R3 Road Bike — For Parts",
            asking_price  = 350.00,
            description   = (
                "Cervelo R3 for parts only. Bent fork from crash. "
                "Groupset is intact, frame is not rideable."
            ),
            seller_name      = "Phil A.",
            seller_age_days  = 450,
            location         = "Santa Barbara, CA",
            distance_miles   = 38.0,
            payment_notes    = "cash",
            url              = "https://www.facebook.com/marketplace/item/FB-006",
        ),
        # ── Discovery flag — Santa Cruz Reserve wheels ──────────────────────
        Listing(
            listing_id    = "FB-007",
            title         = "Santa Cruz Reserve 30 Carbon Wheelset 29\"",
            asking_price  = 1100.00,
            description   = (
                "Santa Cruz Reserve 30 carbon wheels, 29 inch, centerlock. "
                "Excellent condition, less than 200 miles. "
                "Includes skewers and rotor. Cash or Venmo."
            ),
            seller_name      = "Kyle M.",
            seller_age_days  = 600,
            location         = "Malibu, CA",
            distance_miles   = 42.0,
            payment_notes    = "cash or venmo",
            url              = "https://www.facebook.com/marketplace/item/FB-007",
        ),
        # ── Discovery flag — RTX 5090 ───────────────────────────────────────
        Listing(
            listing_id    = "FB-008",
            title         = "NVIDIA RTX 5090 Founders Edition — Sealed",
            asking_price  = 2800.00,
            description   = (
                "Brand new sealed RTX 5090 FE. Bought two, keeping one. "
                "Cash only, local pickup in Camarillo."
            ),
            seller_name      = "TechReseller_805",
            seller_age_days  = 180,
            location         = "Camarillo, CA",
            distance_miles   = 0.5,
            payment_notes    = "cash only",
            url              = "https://www.facebook.com/marketplace/item/FB-008",
        ),
        # ── Discovery flag — baby running stroller ──────────────────────────
        Listing(
            listing_id    = "FB-009",
            title         = "BOB Revolution Flex 3.0 Jogging Stroller",
            asking_price  = 320.00,
            description   = (
                "BOB Revolution Flex 3.0 running stroller, excellent condition. "
                "Used maybe 10 times. Includes rain cover and snack tray. "
                "Cash or Venmo, pickup in Simi Valley."
            ),
            seller_name      = "Sarah K.",
            seller_age_days  = 800,
            location         = "Simi Valley, CA",
            distance_miles   = 22.0,
            payment_notes    = "cash or venmo",
            url              = "https://www.facebook.com/marketplace/item/FB-009",
        ),
        # ── Escalation — asking price > $800 ───────────────────────────────
        Listing(
            listing_id    = "FB-010",
            title         = "Yeti SB130 Full Suspension Mountain Bike 2022",
            asking_price  = 3200.00,
            description   = (
                "Yeti SB130 TURQ, size large. Fox suspension, SRAM XX1 Eagle. "
                "Barely ridden, less than 300 miles. Cash only, serious buyers."
            ),
            seller_name      = "Brett H.",
            seller_age_days  = 1500,
            location         = "Moorpark, CA",
            distance_miles   = 9.0,
            payment_notes    = "cash only",
            url              = "https://www.facebook.com/marketplace/item/FB-010",
        ),
        # ── Clean negotiation candidate 3 — borderline $800 ────────────────
        Listing(
            listing_id    = "FB-011",
            title         = "Surly Long Haul Trucker Touring Bike 54cm",
            asking_price  = 750.00,
            description   = (
                "Classic Surly LHT, fully loaded touring setup. "
                "Shimano 105 drivetrain, Brooks saddle, Tubus racks. "
                "Ready to ride. Cash only, Camarillo area."
            ),
            seller_name      = "Nina P.",
            seller_age_days  = 980,
            location         = "Camarillo, CA",
            distance_miles   = 3.1,
            payment_notes    = "cash only",
            url              = "https://www.facebook.com/marketplace/item/FB-011",
        ),
        # ── Discovery flag — XTR Di2 ────────────────────────────────────────
        Listing(
            listing_id    = "FB-012",
            title         = "Shimano XTR Di2 M9070 11-Speed Groupset",
            asking_price  = 950.00,
            description   = (
                "Complete XTR Di2 M9070 groupset, 11-speed. "
                "Removed from a 2021 build, excellent condition. "
                "Includes derailleurs, shifters, battery, junction box. "
                "Cash or Zelle."
            ),
            seller_name      = "Rodrigo V.",
            seller_age_days  = 720,
            location         = "Newbury Park, CA",
            distance_miles   = 11.0,
            payment_notes    = "cash or zelle",
            url              = "https://www.facebook.com/marketplace/item/FB-012",
        ),
        # ── Fraud kill — location mismatch + Venmo ──────────────────────────
        Listing(
            listing_id    = "FB-013",
            title         = "Pivot Mach 4 SL Carbon Mountain Bike",
            asking_price  = 4500.00,
            description   = (
                "Pivot Mach 4 SL, size medium, XTR build. "
                "Located in Camarillo but can ship. "
                "Venmo payment preferred."
            ),
            seller_name      = "pivot_deals_west",
            seller_age_days  = 7,
            location         = "Camarillo, CA",  # claims local but ships = mismatch
            distance_miles   = 1.0,
            payment_notes    = "venmo preferred",
            url              = "https://www.facebook.com/marketplace/item/FB-013",
        ),
        # ── RTX 5080 discovery ──────────────────────────────────────────────
        Listing(
            listing_id    = "FB-014",
            title         = "NVIDIA GeForce RTX 5080 — Like New",
            asking_price  = 1400.00,
            description   = (
                "RTX 5080 used for 2 months, excellent condition. "
                "Upgrading to 5090. Cash only, Thousand Oaks."
            ),
            seller_name      = "GamerGear805",
            seller_age_days  = 400,
            location         = "Thousand Oaks, CA",
            distance_miles   = 12.5,
            payment_notes    = "cash only",
            url              = "https://www.facebook.com/marketplace/item/FB-014",
        ),
    ]


# ──────────────────────────────────────────────
# Pipeline stage 1: Fraud Detection
# ──────────────────────────────────────────────
def run_fraud_detection(listing: Listing) -> tuple[bool, list[str]]:
    """
    Returns (killed: bool, reasons: list[str]).
    Hard flags trigger an immediate kill.
    """
    reasons = []
    text = (listing.title + " " + listing.description + " " + listing.payment_notes).lower()

    # New / very young account
    if listing.seller_age_days < 30:
        reasons.append(f"Seller account is only {listing.seller_age_days} day(s) old (< 30-day threshold)")

    # Location mismatch: claims local but description says ships
    ships_keywords = ["ships only", "shipping only", "no local pickup", "will ship", "can ship"]
    if any(kw in text for kw in ships_keywords):
        reasons.append("Listing indicates shipping-only / no local pickup (location mismatch)")

    # Digital payment demands
    for kw in DIGITAL_PAYMENT_KEYWORDS:
        if kw in text:
            reasons.append(f"Digital payment method detected in listing: '{kw}'")

    # Other hard fraud signals
    for flag in FRAUD_HARD_FLAGS:
        if flag in text and flag not in ["new account"]:  # already handled above
            reasons.append(f"Hard fraud flag detected: '{flag}'")

    # Distance outside radius
    if listing.distance_miles > MAX_RADIUS_MILES:
        reasons.append(
            f"Seller location ({listing.location}) is {listing.distance_miles:.1f} miles away "
            f"— outside the {MAX_RADIUS_MILES}-mile radius"
        )

    # Deduplicate
    reasons = list(dict.fromkeys(reasons))
    killed = len(reasons) > 0
    return killed, reasons


# ──────────────────────────────────────────────
# Pipeline stage 2: Mechanical Vetting
# ──────────────────────────────────────────────
def run_mechanical_vetting(listing: Listing) -> tuple[bool, list[str]]:
    """
    Returns (killed: bool, reasons: list[str]).
    Any safety-critical failure triggers a walk-away.
    """
    reasons = []
    text = (listing.title + " " + listing.description).lower()

    for failure in MECHANICAL_SAFETY_FAILURES:
        if failure in text:
            reasons.append(f"Safety-critical mechanical issue detected: '{failure}'")

    reasons = list(dict.fromkeys(reasons))
    killed = len(reasons) > 0
    return killed, reasons


# ──────────────────────────────────────────────
# Pipeline stage 3: Discovery Flagging
# ──────────────────────────────────────────────
def run_discovery_check(listing: Listing) -> tuple[bool, list[str]]:
    """
    Returns (flagged: bool, matched_keywords: list[str]).
    Discovery items are flagged to the user only — no auto-message.
    """
    matched = []
    text = (listing.title + " " + listing.description).lower()

    for kw in DISCOVERY_KEYWORDS:
        if kw in text:
            matched.append(kw)

    return bool(matched), matched


# ──────────────────────────────────────────────
# Pipeline stage 4: Negotiation
# ──────────────────────────────────────────────
def compute_offer(asking_price: float) -> float:
    """40% below asking, rounded to nearest dollar."""
    return round(asking_price * (1 - OFFER_DISCOUNT))


def build_opening_message(listing: Listing, offer: float) -> str:
    """
    Craft a warm, specific opening message per the playbook:
      - Cash payment
      - Saturday morning pickup
      - Offer to travel to seller's location (anywhere in 50-mile radius)
      - No mention of digital payments
    """
    seller_first = listing.seller_name.split()[0] if listing.seller_name else "there"
    return (
        f"Hi {seller_first}! Is this still available? "
        f"I've been looking for a {listing.title.split('—')[0].strip()} and yours looks great. "
        f"I'd like to offer ${offer:,.0f} cash — I know that's below your asking price, "
        f"but I'm a serious buyer and can make it easy for you. "
        f"I'm available Saturday morning and happy to drive out to {listing.location} "
        f"to pick it up at your convenience — cash in hand, no hassle. "
        f"Let me know if that works for you!"
    )


def run_negotiation(listing: Listing) -> tuple[bool, float, str, bool, str]:
    """
    Returns:
      (offer_sent, offer_amount, opening_message, escalated, escalation_reason)

    Escalation rule: if asking_price > ESCALATION_THRESHOLD, stop and notify user.
    """
    if listing.asking_price > ESCALATION_THRESHOLD:
        reason = (
            f"Asking price ${listing.asking_price:,.2f} exceeds the "
            f"${ESCALATION_THRESHOLD:,.0f} escalation threshold — manual override required."
        )
        return False, 0.0, "", True, reason

    offer = compute_offer(listing.asking_price)
    msg   = build_opening_message(listing, offer)
    return True, offer, msg, False, ""


# ──────────────────────────────────────────────
# Master pipeline runner
# ──────────────────────────────────────────────
def run_pipeline(listings: list[Listing]) -> list[PipelineResult]:
    results = []

    for listing in listings:
        log.info(f"Processing listing {listing.listing_id}: {listing.title!r} @ ${listing.asking_price:,.2f}")
        result = PipelineResult(listing=listing)

        # Stage 1 — Fraud detection
        fraud_killed, fraud_reasons = run_fraud_detection(listing)
        result.fraud_killed  = fraud_killed
        result.fraud_reasons = fraud_reasons
        if fraud_killed:
            result.status = "fraud_kill"
            log.warning(f"  [FRAUD KILL] {listing.listing_id}: {'; '.join(fraud_reasons)}")
            results.append(result)
            continue

        # Stage 2 — Mechanical vetting
        mech_killed, mech_reasons = run_mechanical_vetting(listing)
        result.mech_killed  = mech_killed
        result.mech_reasons = mech_reasons
        if mech_killed:
            result.status = "mech_kill"
            log.warning(f"  [MECH KILL] {listing.listing_id}: {'; '.join(mech_reasons)}")
            results.append(result)
            continue

        # Stage 3 — Discovery check
        disc_flagged, disc_reasons = run_discovery_check(listing)
        result.discovery_flagged = disc_flagged
        result.discovery_reasons = disc_reasons
        if disc_flagged:
            result.status = "discovery"
            log.info(f"  [DISCOVERY FLAG] {listing.listing_id}: matched keywords {disc_reasons}")
            results.append(result)
            continue

        # Stage 4 — Negotiation
        offer_sent, offer_amount, opening_msg, escalated, esc_reason = run_negotiation(listing)
        result.offer_sent        = offer_sent
        result.offer_amount      = offer_amount
        result.opening_message   = opening_msg
        result.escalated         = escalated
        result.escalation_reason = esc_reason

        if escalated:
            result.status = "escalated"
            log.warning(f"  [ESCALATED] {listing.listing_id}: {esc_reason}")
        else:
            result.status = "negotiating"
            log.info(
                f"  [OFFER QUEUED] {listing.listing_id}: "
                f"offer ${offer_amount:,.0f} on asking ${listing.asking_price:,.2f}"
            )

        results.append(result)

    return results


# ──────────────────────────────────────────────
# Report generation
# ──────────────────────────────────────────────
def generate_report(results: list[PipelineResult]) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    fraud_kills  = [r for r in results if r.status == "fraud_kill"]
    mech_kills   = [r for r in results if r.status == "mech_kill"]
    discoveries  = [r for r in results if r.status == "discovery"]
    escalations  = [r for r in results if r.status == "escalated"]
    negotiating  = [r for r in results if r.status == "negotiating"]

    lines = []
    lines.append(f"# Facebook Marketplace Agent Run — {TODAY}")
    lines.append(f"\n**Generated:** {now}  ")
    lines.append(f"**Location:** {HOME_CITY} — {MAX_RADIUS_MILES}-mile radius  ")
    lines.append(f"**Listings processed:** {len(results)}  ")
    lines.append(f"**Escalation threshold:** ${ESCALATION_THRESHOLD:,.0f}  ")
    lines.append(f"**Offer discount:** {int(OFFER_DISCOUNT * 100)}% below asking  ")
    lines.append(f"**Payment policy:** Cash only — no Zelle / Venmo / CashApp  ")
    lines.append(f"**Pickup policy:** Saturday morning, travel to seller anywhere within {MAX_RADIUS_MILES} miles  ")

    lines.append("\n---\n")

    # Summary table
    lines.append("## Run Summary\n")
    lines.append("| Category | Count |")
    lines.append("|---|---|")
    lines.append(f"| Total listings evaluated | {len(results)} |")
    lines.append(f"| Fraud kills | {len(fraud_kills)} |")
    lines.append(f"| Mechanical kills | {len(mech_kills)} |")
    lines.append(f"| Discovery flags (user review) | {len(discoveries)} |")
    lines.append(f"| Escalations (manual override needed) | {len(escalations)} |")
    lines.append(f"| Active negotiations (offer queued) | {len(negotiating)} |")

    # ── Fraud Kills ────────────────────────────────────────────────────────
    lines.append("\n---\n")
    lines.append("## Fraud Kills\n")
    if fraud_kills:
        for r in fraud_kills:
            l = r.listing
            lines.append(f"### {l.listing_id} — {l.title}")
            lines.append(f"- **Asking price:** ${l.asking_price:,.2f}")
            lines.append(f"- **Seller:** {l.seller_name} (account age: {l.seller_age_days} days)")
            lines.append(f"- **Location:** {l.location} ({l.distance_miles:.1f} mi)")
            lines.append(f"- **URL:** {l.url}")
            lines.append(f"- **Fraud flags:**")
            for reason in r.fraud_reasons:
                lines.append(f"  - {reason}")
            lines.append("")
    else:
        lines.append("_No fraud kills this run._\n")

    # ── Mechanical Kills ───────────────────────────────────────────────────
    lines.append("---\n")
    lines.append("## Mechanical Kills\n")
    if mech_kills:
        for r in mech_kills:
            l = r.listing
            lines.append(f"### {l.listing_id} — {l.title}")
            lines.append(f"- **Asking price:** ${l.asking_price:,.2f}")
            lines.append(f"- **Seller:** {l.seller_name}")
            lines.append(f"- **Location:** {l.location} ({l.distance_miles:.1f} mi)")
            lines.append(f"- **URL:** {l.url}")
            lines.append(f"- **Mechanical issues:**")
            for reason in r.mech_reasons:
                lines.append(f"  - {reason}")
            lines.append("")
    else:
        lines.append("_No mechanical kills this run._\n")

    # ── Discovery Flags ────────────────────────────────────────────────────
    lines.append("---\n")
    lines.append("## Discovery Flags — User Review Required\n")
    lines.append(
        "> These listings matched discovery keywords. "
        "**No message has been sent.** Review and decide manually.\n"
    )
    if discoveries:
        for r in discoveries:
            l = r.listing
            lines.append(f"### {l.listing_id} — {l.title}")
            lines.append(f"- **Asking price:** ${l.asking_price:,.2f}")
            lines.append(f"- **Seller:** {l.seller_name} (account age: {l.seller_age_days} days)")
            lines.append(f"- **Location:** {l.location} ({l.distance_miles:.1f} mi)")
            lines.append(f"- **URL:** {l.url}")
            lines.append(f"- **Matched keywords:** {', '.join(r.discovery_reasons)}")
            lines.append(f"- **Description excerpt:** {l.description[:200]}...")
            lines.append("")
    else:
        lines.append("_No discovery flags this run._\n")

    # ── Escalations ────────────────────────────────────────────────────────
    lines.append("---\n")
    lines.append("## Escalations — Manual Override Required\n")
    lines.append(
        "> These listings passed fraud and mechanical checks but the asking price "
        f"exceeds the ${ESCALATION_THRESHOLD:,.0f} threshold. **No message has been sent.**\n"
    )
    if escalations:
        for r in escalations:
            l = r.listing
            lines.append(f"### {l.listing_id} — {l.title}")
            lines.append(f"- **Asking price:** ${l.asking_price:,.2f}")
            lines.append(f"- **40% offer would be:** ${compute_offer(l.asking_price):,.0f}")
            lines.append(f"- **Seller:** {l.seller_name} (account age: {l.seller_age_days} days)")
            lines.append(f"- **Location:** {l.location} ({l.distance_miles:.1f} mi)")
            lines.append(f"- **URL:** {l.url}")
            lines.append(f"- **Escalation reason:** {r.escalation_reason}")
            lines.append(f"- **Description:** {l.description[:300]}")
            lines.append("")
    else:
        lines.append("_No escalations this run._\n")

    # ── Active Negotiations ────────────────────────────────────────────────
    lines.append("---\n")
    lines.append("## Active Negotiations — Offers Queued\n")
    lines.append(
        "> Opening messages have been composed at 40% below asking. "
        "In live mode these would be sent via the FB Marketplace API / browser automation.\n"
    )
    if negotiating:
        for r in negotiating:
            l = r.listing
            lines.append(f"### {l.listing_id} — {l.title}")
            lines.append(f"- **Asking price:** ${l.asking_price:,.2f}")
            lines.append(f"- **Offer (40% below):** ${r.offer_amount:,.0f}")
            lines.append(f"- **Seller:** {l.seller_name} (account age: {l.seller_age_days} days)")
            lines.append(f"- **Location:** {l.location} ({l.distance_miles:.1f} mi)")
            lines.append(f"- **URL:** {l.url}")
            lines.append(f"- **Opening message:**")
            lines.append(f"  > {r.opening_message}")
            lines.append("")
    else:
        lines.append("_No active negotiations this run._\n")

    # ── Footer ─────────────────────────────────────────────────────────────
    lines.append("---\n")
    lines.append(
        "_Report generated by the Facebook Marketplace Autonomous Buying Agent. "
        "fetch_listings() is running in **STUB mode** — replace with live scraper for production._"
    )

    return "\n".join(lines)


# ──────────────────────────────────────────────
# Console summary (mirrors the report, condensed)
# ──────────────────────────────────────────────
def print_summary(results: list[PipelineResult]) -> None:
    fraud_kills  = [r for r in results if r.status == "fraud_kill"]
    mech_kills   = [r for r in results if r.status == "mech_kill"]
    discoveries  = [r for r in results if r.status == "discovery"]
    escalations  = [r for r in results if r.status == "escalated"]
    negotiating  = [r for r in results if r.status == "negotiating"]

    print("\n" + "="*70)
    print("  MARKETPLACE AGENT — RUN SUMMARY")
    print("="*70)
    print(f"  Total listings evaluated : {len(results)}")
    print(f"  Fraud kills              : {len(fraud_kills)}")
    print(f"  Mechanical kills         : {len(mech_kills)}")
    print(f"  Discovery flags          : {len(discoveries)}")
    print(f"  Escalations              : {len(escalations)}")
    print(f"  Active negotiations      : {len(negotiating)}")
    print("="*70)

    if fraud_kills:
        print("\n  FRAUD KILLS:")
        for r in fraud_kills:
            print(f"    • [{r.listing.listing_id}] {r.listing.title} — ${r.listing.asking_price:,.2f}")
            for reason in r.fraud_reasons:
                print(f"        ↳ {reason}")

    if mech_kills:
        print("\n  MECHANICAL KILLS:")
        for r in mech_kills:
            print(f"    • [{r.listing.listing_id}] {r.listing.title} — ${r.listing.asking_price:,.2f}")
            for reason in r.mech_reasons:
                print(f"        ↳ {reason}")

    if discoveries:
        print("\n  DISCOVERY FLAGS (no message sent — user review required):")
        for r in discoveries:
            print(f"    • [{r.listing.listing_id}] {r.listing.title} — ${r.listing.asking_price:,.2f}")
            print(f"        ↳ Keywords: {', '.join(r.discovery_reasons)}")
            print(f"        ↳ URL: {r.listing.url}")

    if escalations:
        print("\n  ESCALATIONS (manual override required):")
        for r in escalations:
            print(f"    • [{r.listing.listing_id}] {r.listing.title} — ${r.listing.asking_price:,.2f}")
            print(f"        ↳ {r.escalation_reason}")
            print(f"        ↳ URL: {r.listing.url}")

    if negotiating:
        print("\n  ACTIVE NEGOTIATIONS (offers queued):")
        for r in negotiating:
            print(
                f"    • [{r.listing.listing_id}] {r.listing.title} "
                f"— asking ${r.listing.asking_price:,.2f} → offer ${r.offer_amount:,.0f}"
            )
            print(f"        ↳ Seller: {r.listing.seller_name} @ {r.listing.location}")
            print(f"        ↳ URL: {r.listing.url}")

    print(f"\n  Report saved to: {REPORT_FILE}")
    print(f"  Log saved to   : {LOG_FILE}")
    print("="*70 + "\n")


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────
def main():
    log.info("="*60)
    log.info("Facebook Marketplace Autonomous Buying Agent — START")
    log.info(f"Date: {TODAY}  |  Location: {HOME_CITY}  |  Radius: {MAX_RADIUS_MILES} mi")
    log.info("="*60)

    log.info("Step 1/3 — Fetching listings...")
    listings = fetch_listings()
    log.info(f"  Fetched {len(listings)} listing(s).")

    log.info("Step 2/3 — Running pipeline (fraud → mech → discovery → negotiation)...")
    results = run_pipeline(listings)

    log.info("Step 3/3 — Generating report...")
    report_md = generate_report(results)
    with open(REPORT_FILE, "w") as fh:
        fh.write(report_md)
    log.info(f"  Report written to {REPORT_FILE}")

    print_summary(results)
    log.info("Agent run complete.")


if __name__ == "__main__":
    main()
