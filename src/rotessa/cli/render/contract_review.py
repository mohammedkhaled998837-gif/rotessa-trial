"""One contract's review, as text and as a payload."""

from __future__ import annotations

from rotessa.cli.render.base import listing
from rotessa.domain.contract_review import ContractReview


def review_payload(review: ContractReview) -> dict[str, object]:
    """The review, as the JSON body a script reads."""
    return {
        "funder_reference": review.funder_reference,
        "funder_name": review.funder_name,
        "as_of": review.as_of.isoformat(),
        "terms": None if review.terms is None else review.terms.effective_from.isoformat(),
        "minimum_weekly_minutes": None
        if review.terms is None
        else review.terms.minimum_weekly_minutes,
        "notice_days": None if review.terms is None else review.terms.notice_days,
        "uplift_bp": None if review.terms is None else review.terms.uplift_bp,
        "rate_cents": review.rate_cents,
        "weeks": [
            {
                "week_start": week.week_start.isoformat(),
                "minimum_minutes": week.minimum_minutes,
                "delivered_minutes": week.delivered_minutes,
                "shortfall_minutes": week.shortfall_minutes,
                "met": week.met,
            }
            for week in review.weeks
        ],
        "weeks_reviewed": review.weeks_reviewed,
        "weeks_short": review.weeks_short,
        "shortfall_minutes": review.shortfall_minutes,
        "overdue_cents": review.overdue_cents,
        "arrears_limit_cents": review.arrears_limit_cents,
        "blocked": review.blocked,
        "earliest_end": None if review.earliest_end is None else review.earliest_end.isoformat(),
    }


def review_text(review: ContractReview) -> str:
    """The contract first, then the weeks, then what leaving would take."""
    if review.terms is None:
        head = (
            f"{review.funder_reference} {review.funder_name}: no terms agreed, so there is no "
            "floor to judge the weeks against"
        )
    else:
        head = (
            f"{review.funder_reference} {review.funder_name}: floor "
            f"{review.terms.minimum_weekly_minutes} minutes a week, "
            f"{review.terms.notice_days} days notice, "
            f"{review.terms.uplift_bp / 100:.2f}% uplift, "
            f"{review.rate_cents / 100:.2f} an hour as of {review.as_of.isoformat()}"
        )
    body = listing(
        review.weeks,
        "  No delivered week in the window.",
        ["Week", "Floor", "Delivered", "Short by", "Met"],
        lambda week: [
            week.week_start.isoformat(),
            str(week.minimum_minutes),
            str(week.delivered_minutes),
            str(week.shortfall_minutes),
            "yes" if week.met else "no",
        ],
    )
    arrears = (
        f"{review.overdue_cents / 100:.2f} overdue"
        if review.arrears_limit_cents <= 0
        else f"{review.overdue_cents / 100:.2f} overdue against a "
        f"{review.arrears_limit_cents / 100:.2f} limit"
    )
    end = (
        "no terms, so no notice is owed"
        if review.earliest_end is None
        else f"notice served today would end it on {review.earliest_end.isoformat()}"
    )
    return (
        f"{head}\n{body}\n  {review.weeks_short} of {review.weeks_reviewed} weeks under the floor, "
        f"{review.shortfall_minutes} minutes short; {arrears}; {end}"
    )
