"""Versioned indicators. Only deterministic rules can assign points."""

from pathlib import Path
from decimal import Decimal
from statistics import median
import json
from .extraction import norm

policy = json.loads(
    (Path(__file__).resolve().parents[1] / "contracts/risk-policy.json").read_text()
)
rules = {r["id"]: r for r in policy["rules"]}


def evaluate(f, baseline=None, duplicate=None, history=()):
    hits = []
    b = baseline or {}

    def hit(code, why, field, other=None):
        rule = rules[code]
        src = [f"Page {f.get('sources', {}).get(field, 'unconfirmed')}"]
        if other:
            src.append(other)
        hits.append(
            dict(
                code=code,
                points=rule["points"],
                explanation=why,
                action=rule["action"],
                sources=src,
            )
        )

    if duplicate:
        hit(
            "repeat_number",
            "A prior invoice for this vendor has the same reference.",
            "number",
            str(duplicate),
        )
    if (
        f.get("account_match")
        and b.get("account_match")
        and f["account_match"] != b["account_match"]
    ):
        hit(
            "account_change",
            "The payment account differs from the recorded baseline.",
            "account_suffix",
            b.get("source", "Baseline"),
        )
    if f.get("urgent"):
        hit("urgent_override", "An urgent request asks to bypass approval.", "urgent")
    if f.get("unusual") and not b.get("unusual"):
        hit(
            "unusual_method",
            "The text requests gift cards or cryptocurrency. Check agreed terms.",
            "unusual",
        )
    if f.get("link_mismatch"):
        hit(
            "link_mismatch",
            "The printed and embedded link hosts differ on this page.",
            "link_mismatch",
        )
    if (
        f.get("vendor_id")
        and b.get("vendor_id")
        and norm(f["vendor_id"]) != norm(b["vendor_id"])
    ):
        hit(
            "vendor_conflict",
            "The vendor identifier differs from the recorded one.",
            "vendor_id",
            b.get("source", "Baseline"),
        )
    if (
        f.get("email")
        and b.get("email")
        and norm(f["email"].split("@")[-1]) != norm(b["email"].split("@")[-1])
    ):
        hit(
            "contact_domain",
            "The printed contact domain has changed.",
            "email",
            b.get("source", "Baseline"),
        )
    if f.get("date") and f.get("due") and f["date"] > f["due"]:
        hit("date_order", "The due date is earlier than the invoice date.", "due")
    if any(not f.get(k) for k in ("date", "number")):
        hit(
            "missing_field",
            "The invoice reference or issue date could not be confirmed.",
            "vendor",
        )
    if (
        all(f.get(k) for k in ("subtotal", "total", "tax", "currency"))
        and not f.get("tax_inclusive")
        and not set(f.get("ambiguous", [])) & {"discount", "shipping"}
    ):
        expected = (
            Decimal(f["subtotal"])
            + Decimal(f["tax"])
            + Decimal(f.get("shipping", "0"))
            - Decimal(f.get("discount", "0"))
        )
        if abs(expected - Decimal(f["total"])) > Decimal("0.01"):
            hit(
                "total_mismatch",
                f"Using the listed components gives {expected:.2f} {f['currency']} instead of {f['total']}. Check for omitted adjustments.",
                "total",
            )
    if len(history) == 5 and f.get("total"):
        mid = median(history)
        if mid > 0 and Decimal(f["total"]) > 3 * mid:
            hit(
                "amount_outlier",
                f"The amount exceeds three times the recent median of {mid:.2f}.",
                "total",
                "Five accepted records",
            )
    groups = set()
    total = 0
    for h in sorted(hits, key=lambda h: -h["points"]):
        group = rules[h["code"]]["group"]
        h["points"] = 0 if group in groups else min(100 - total, h["points"])
        groups.add(group)
        total += h["points"]
    if not all(f.get(k) for k in ("vendor", "total", "currency")) or (
        "ocr" in f.get("methods", []) and not f.get("confirmed")
    ):
        return None, None, []
    band = next(b["label"] for b in policy["bands"] if b["min"] <= total <= b["max"])
    return total, band, hits
