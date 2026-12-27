"""Read-only answers calculated from the authenticated user's visible records."""
import re


ALLOWED=set("""
how many much what s is are was were have has i ve we did do my our the a of for this in
so far to date month year today all time lifetime overall total totals money amount on
hold held stuck blocked pending withheld average rating ratings assessment score earned
earn earnings income revenue spend spent expenditure expenses completed finished done
jobs tasks work services show tell me please give count number been you can got made
kept accumulated till now
""".split())


def metric(text, role, now, selected=None):
    words=" ".join(re.sub(r"[^a-z0-9 ]"," ",text.lower()).split())
    # Leave individual jobs, comparisons, unsupported time windows and policies to the assistant.
    if not set(words.split()) <= ALLOWED:
        return
    if re.search(r"\b(month|year)\b",words) and "this " not in words:
        return
    if len({"month","year","today"} & set(words.split()))>1:
        return
    period=(now[:7] if "month" in words else now[:4] if "year" in words else
            now[:10] if "today" in words else "")
    if re.search(r"\b(hold|held|stuck|blocked|withheld)\b",words) and ("money" in words or "amount" in words or "how much" in words) and not period:
        return "held",""
    if "average" in words and re.search(r"\b(ratings?|assessment|score)\b",words):
        return "rating",period
    if re.search(r"\b(many|count|number)\b",words) and re.search(r"\b(completed|finished|done)\b",words):
        return "count",period
    match=r"\b(earned|earn|earnings|income|revenue)\b" if role=="provider" else r"\b(spend|spent|expenditure|expenses)\b"
    if re.search(match,words) and not re.search(r"\b(pending|and|held|hold|average)\b",words):
        if not period and not re.search(r"\b(all|total|overall|lifetime|far|date)\b",words):
            period=selected or now[:7]
        return role,period


def answer(query, rows):
    kind,period=query
    if kind=="held":
        held=sum(j["pay"] for j in rows if j["status"]=="On hold")
        return f"Amount on hold is {held} rupees."
    completed=[j for j in rows if j["status"]=="Completed" and j.get("completed_at")
               and j["completed_at"].startswith(period)]
    label=" for "+period if period else " overall"
    if kind=="count":
        return f"Completed jobs{label}: {len(completed)}."
    if kind=="rating":
        ratings=[j["rating"] for j in completed if j.get("rating")]
        return (f"Average rating{label}: {sum(ratings)/len(ratings):.1f} stars."
                if ratings else "No ratings"+label+".")
    total=sum(j["pay"] for j in completed)
    subject="Earnings" if kind=="provider" else "Cost of completed work"
    return f"{subject}{label}: {total} rupees."
