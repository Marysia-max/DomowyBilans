
"""Logika finansowa: salda, prognozy, limity, cele i symulacje."""

import calendar
import math
from datetime import date, timedelta

from sqlalchemy import func

from extensions import db
from models import Budget, Member, Planned, RecurringPayment, SavingsGoal, Transaction


CATEGORIES = [
    "Mieszkanie", "Żywność", "Transport", "Edukacja",
    "Zdrowie", "Rozrywka", "Wynagrodzenie", "Inne"
]

EXPENSE_CATEGORIES = [c for c in CATEGORIES if c != "Wynagrodzenie"]
FIXED_CATEGORIES = {"Mieszkanie"}
MONTHS = [
    "sty", "lut", "mar", "kwi", "maj", "cze",
    "lip", "sie", "wrz", "paź", "lis", "gru"
]


# ---------- POMOCNICZE ----------

def r2(x):
    return round(float(x or 0), 2)


def pln(value):
    if value is None:
        return "–"
    return (
        f"{value:,.2f}"
        .replace(",", " ")
        .replace(".", ",")
        .replace("-", "−")
        + " zł"
    )


def fmt(d):
    return d.strftime("%d.%m.%Y")


def add_months(d, n):
    """Dodaje określoną liczbę miesięcy do daty."""
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1

    return date(
        y,
        m,
        min(d.day, calendar.monthrange(y, m)[1])
    )

def clamp_day(y, m, day):
    return date(y, m, min(day, calendar.monthrange(y, m)[1]))


def month_label(d):
    return f"{MONTHS[d.month - 1]} {d.year % 100:02d}"


def parse_amount(raw):
    try:
        v = round(
            float(str(raw).strip().replace(",", ".").replace(" ", "")),
            2
        )
    except (ValueError, TypeError):
        return None

    return v if 0 < v < 1_000_000 else None


def parse_date(raw):
    try:
        return date.fromisoformat(raw)
    except (ValueError, TypeError):
        return None


def _sum(kind, start=None, end=None):
    q = (
        db.session.query(func.coalesce(func.sum(Transaction.amount), 0))
        .filter(Transaction.kind == kind)
    )

    if start:
        q = q.filter(Transaction.date >= start)

    if end:
        q = q.filter(Transaction.date < end)

    return r2(q.scalar())


# ---------- SALDA I PODSUMOWANIA ----------

def savings_total():
    return r2(
        db.session.query(
            func.coalesce(func.sum(SavingsGoal.saved), 0)
        ).scalar()
    )


def balance():
    """Środki do dyspozycji: dochody - wydatki - oszczędności."""
    return r2(
        _sum("income") - _sum("expense") - savings_total()
    )


def summary():
    start = date.today().replace(day=1)
    end = add_months(start, 1)

    return {
        "income": _sum("income", start, end),
        "expense": _sum("expense", start, end),
        "balance": balance(),
        "savings": savings_total()
    }


def monthly_series(n=6):
    first = add_months(date.today().replace(day=1), -(n - 1))

    out = {
        "labels": [],
        "income": [],
        "expense": []
    }

    for i in range(n):
        s = add_months(first, i)
        e = add_months(s, 1)

        out["labels"].append(month_label(s))
        out["income"].append(_sum("income", s, e))
        out["expense"].append(_sum("expense", s, e))

    return out


def averages(n=3):
    """Średnie miesięczne z ostatnich n pełnych miesięcy."""
    cur = date.today().replace(day=1)
    s = add_months(cur, -n)

    inc = _sum("income", s, cur) / n
    exp = _sum("expense", s, cur) / n

    return {
        "income": r2(inc),
        "expense": r2(exp),
        "surplus": r2(inc - exp)
    }


def row(t):
    return {
        "id": t.id,
        "iso_date": t.date.isoformat(),
        "date": fmt(t.date),
        "description": t.description or t.category,
        "category": t.category,
        "member": t.member.name if t.member else "–",
        "nature": t.nature,
        "kind": t.kind,
        "amount": r2(t.amount)
    }



def transactions_with_running_balance(query=None):
    """Dodaje saldo wspólne i osobiste narastająco po każdej transakcji."""

    base_query = query if query is not None else Transaction.query
    all_rows = base_query.all()

    # Wszystkie transakcje, niezależnie od filtrów na liście.
    all_transactions = Transaction.query.order_by(
        Transaction.date.asc(),
        Transaction.id.asc()
    ).all()

    shared_running = 0.0
    personal_running = {}

    balances = {}

    for tx in all_transactions:
        amount = (
            tx.amount if tx.kind == "income"
            else -tx.amount
        )

        # Saldo wszystkich domowników.
        shared_running += amount

        # Saldo konkretnego domownika.
        member_id = tx.member_id

        if member_id not in personal_running:
            personal_running[member_id] = 0.0

        personal_running[member_id] += amount

        balances[tx.id] = {
            "shared_balance": r2(shared_running),
            "personal_balance": r2(personal_running[member_id])
        }

    result = []

    for tx in all_rows:
        item = row(tx)

        item["shared_balance"] = balances.get(
            tx.id, {}
        ).get("shared_balance", 0)

        item["personal_balance"] = balances.get(
            tx.id, {}
        ).get("personal_balance", 0)

        item["running_balance"] = item["shared_balance"]

        result.append(item)

    return result



def recent_transactions(n=6):
    return transactions_with_running_balance(
        Transaction.query
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(n)
    )


def filter_transactions(args):
    q = Transaction.query

    if parse_date(args.get("from")):
        q = q.filter(
            Transaction.date >= parse_date(args["from"])
        )

    if parse_date(args.get("to")):
        q = q.filter(
            Transaction.date <= parse_date(args["to"])
        )

    if parse_amount(args.get("min")):
        q = q.filter(
            Transaction.amount >= parse_amount(args["min"])
        )

    if parse_amount(args.get("max")):
        q = q.filter(
            Transaction.amount <= parse_amount(args["max"])
        )

    if args.get("category"):
        q = q.filter(
            Transaction.category == args["category"]
        )

    if args.get("kind") in ("income", "expense"):
        q = q.filter(
            Transaction.kind == args["kind"]
        )

    if args.get("member"):
        q = q.join(Member).filter(
            Member.name == args["member"]
        )

    return q.order_by(
        Transaction.date.desc(),
        Transaction.id.desc()
    )


# ---------- PŁATNOŚCI CYKLICZNE ----------

def advance_due(due, frequency, anchor_day=None):
    """Oblicza kolejny termin płatności."""

    if frequency == "weekly":
        return due + timedelta(days=7)

    months = (
        3 if frequency == "quarterly"
        else 12 if frequency == "yearly"
        else 1
    )

    target = add_months(due.replace(day=1), months)

    return clamp_day(
        target.year,
        target.month,
        anchor_day or due.day
    )


def recurring_amount(item, due):
    """
    Zwraca kwotę obowiązującą w konkretnym terminie.

    Uwzględnia:
    - standardową kwotę,
    - zaplanowaną zmianę kwoty od wybranego dnia,
    - kwotę promocyjną w okresie promocji.
    """

    amount = item.amount

    # Zmiana kwoty od wskazanej daty.
    if (
        item.scheduled_amount is not None
        and item.scheduled_amount_from is not None
        and due >= item.scheduled_amount_from
    ):
        amount = item.scheduled_amount

    # Promocja ma pierwszeństwo przed zaplanowaną zmianą.
    if (
        item.promo_amount is not None
        and item.promo_until is not None
        and due <= item.promo_until
    ):
        return r2(item.promo_amount)

    return r2(amount)
def process_recurring_payments(today=None):
    """
    Dopisuje należne płatności cykliczne do historii.
    Każdy termin jest przetwarzany tylko raz.
    Kwota promocyjna obowiązuje do daty promo_until włącznie.
    Po tej dacie automatycznie stosowana jest zwykła kwota.
    """
    today = today or date.today()
    changed = False

    items = RecurringPayment.query.filter_by(active=True).all()

    for item in items:
        due = item.next_due

        while (
            due <= today
            and (item.end_date is None or due <= item.end_date)
        ):
            existing = Transaction.query.filter_by(
                recurring_id=item.id,
                occurrence_date=due
            ).first()

            if not existing:
                amount = recurring_amount(item, due)

                tx = Transaction(
                    kind=item.kind,
                    amount=amount,
                    date=due,
                    category=item.category,
                    description=item.name,
                    nature="stały",
                    member=item.member,
                    recurring_id=item.id,
                    occurrence_date=due
                )

                db.session.add(tx)
                changed = True

            due = advance_due(
                due,
                item.frequency,
                item.start_date.day
            )

        if item.next_due != due:
            item.next_due = due
            changed = True

        if (
            item.end_date
            and item.next_due > item.end_date
            and item.active
        ):
            item.active = False
            changed = True

    if changed:
        db.session.commit()


def recurring_items():
    """Przygotowuje płatności do wyświetlenia na stronie."""

    rows = []
    today = date.today()

    payments = RecurringPayment.query.order_by(
        RecurringPayment.active.desc(),
        RecurringPayment.next_due
    ).all()

    for p in payments:

        days_to_end = (
            (p.end_date - today).days
            if p.end_date
            else None
        )

        promo_active = bool(
            p.promo_amount is not None
            and p.promo_until is not None
            and p.promo_until >= today
        )

        rows.append({
            "id": p.id,
            "kind": p.kind,
            "name": p.name,
            "amount": r2(p.amount),
            "category": p.category,
            "frequency": p.frequency,
            "start": fmt(p.start_date),

            "end": (
                fmt(p.end_date)
                if p.end_date
                else "Bez daty końcowej"
            ),

            # Daty w formacie YYYY-MM-DD do formularza HTML.
            "end_iso": (
                p.end_date.isoformat()
                if p.end_date
                else ""
            ),

            "next": fmt(p.next_due),
            "next_amount": recurring_amount(p, p.next_due),

            "renewal_months": p.renewal_months,

            "member": (
                p.member.name
                if p.member
                else "Wspólne"
            ),

            "active": p.active,

            "promo_active": promo_active,

            "promo_amount": (
                r2(p.promo_amount)
                if p.promo_amount is not None
                else None
            ),

            "promo_until": (
                fmt(p.promo_until)
                if p.promo_until
                else None
            ),

            "promo_until_iso": (
                p.promo_until.isoformat()
                if p.promo_until
                else ""
            ),
                        "scheduled_amount": (
                r2(p.scheduled_amount)
                if p.scheduled_amount is not None
                else None
            ),

            "scheduled_amount_from": (
                fmt(p.scheduled_amount_from)
                if p.scheduled_amount_from
                else None
            ),

            "scheduled_amount_from_iso": (
                p.scheduled_amount_from.isoformat()
                if p.scheduled_amount_from
                else ""
            ),
            "can_renew": bool(
                p.end_date
                and (
                    not p.active
                    or p.end_date < today
                )
            ),

            "days_to_end": days_to_end,

            "end_warning": bool(
                p.end_date
                and 0 <= days_to_end <= 30
                and p.active
            )
        })

    return rows


# ---------- STATYSTYKI DOMOWNIKÓW ----------

def member_statistics(member_id):
    member = db.session.get(Member, member_id)

    if not member:
        return None

    today = date.today()
    start = add_months(today.replace(day=1), -5)

    txs = Transaction.query.filter_by(
        member_id=member_id
    ).all()

    income = r2(
        sum(t.amount for t in txs if t.kind == "income")
    )

    expense = r2(
        sum(t.amount for t in txs if t.kind == "expense")
    )

    labels = []
    incomes = []
    expenses = []

    for i in range(6):
        month = add_months(start, i)
        end = add_months(month, 1)

        labels.append(month_label(month))

        incomes.append(
            _sum_member(member_id, "income", month, end)
        )

        expenses.append(
            _sum_member(member_id, "expense", month, end)
        )

    cats = {}

    for t in txs:
        if t.kind == "expense":
            cats[t.category] = (
                cats.get(t.category, 0) + t.amount
            )

    category_chart = {
        "labels": list(cats.keys()),
        "values": [r2(v) for v in cats.values()]
    }

    return {
        "member": member,
        "income": income,
        "expense": expense,
        "balance": r2(income - expense),

        "chart": {
            "labels": labels,
            "income": incomes,
            "expense": expenses
        },

        "category_chart": category_chart,

        "transactions": transactions_with_running_balance(
            Transaction.query
            .filter_by(member_id=member_id)
            .order_by(
                Transaction.date.desc(),
                Transaction.id.desc()
            )
            .limit(30)
        )
    }


def _sum_member(member_id, kind, start, end):
    value = (
        db.session.query(
            func.coalesce(func.sum(Transaction.amount), 0)
        )
        .filter(
            Transaction.member_id == member_id,
            Transaction.kind == kind,
            Transaction.date >= start,
            Transaction.date < end
        )
        .scalar()
    )

    return r2(value)


# ---------- KALENDARZ I PROGNOZA ----------

def next_date(day, today=None):
    today = today or date.today()

    d = clamp_day(
        today.year,
        today.month,
        day
    )

    if d < today:
        n = add_months(today.replace(day=1), 1)
        d = clamp_day(n.year, n.month, day)

    return d


def upcoming_events(days=30):
    """Zwraca nadchodzące rachunki i stałe płatności."""

    today = date.today()
    out = []

    for p in Planned.query.all():

        d = next_date(p.day, today)

        if (d - today).days <= days:
            out.append({
                "sort": d,
                "date": d.strftime("%d.%m"),
                "name": p.name,
                "kind": p.kind,
                "amount": r2(p.amount)
            })

    horizon = today + timedelta(days=days)

    for p in RecurringPayment.query.filter_by(active=True).all():

        d = p.next_due

        while (
            d <= horizon
            and (
                p.end_date is None
                or d <= p.end_date
            )
        ):

            if d >= today:
                out.append({
                    "sort": d,
                    "date": d.strftime("%d.%m"),
                    "name": p.name,
                    "kind": p.kind,
                    "amount": recurring_amount(p, d)
                })

            d = advance_due(
                d,
                p.frequency,
                p.start_date.day
            )

    out.sort(key=lambda e: e["sort"])

    for e in out:
        del e["sort"]

    return out


def forecast():
    """Prognozowane saldo na koniec miesiąca."""

    if (
        not Transaction.query.count()
        and not Planned.query.count()
        and not RecurringPayment.query.count()
    ):
        return None

    today = date.today()

    last = calendar.monthrange(
        today.year,
        today.month
    )[1]

    inc_left = 0.0
    bills_left = 0.0
    bills_total = 0.0

    for p in Planned.query.all():

        if p.kind == "expense":
            bills_total += p.amount

        if clamp_day(
            today.year,
            today.month,
            p.day
        ) > today:

            if p.kind == "income":
                inc_left += p.amount
            else:
                bills_left += p.amount

    month_end = clamp_day(
        today.year,
        today.month,
        last
    )

    for p in RecurringPayment.query.filter_by(active=True).all():

        due = p.next_due

        while (
            due <= month_end
            and (
                p.end_date is None
                or due <= p.end_date
            )
        ):

            if due > today:

                amount = recurring_amount(p, due)

                if p.kind == "income":
                    inc_left += amount
                else:
                    bills_left += amount

                if p.kind == "expense":
                    bills_total += amount

            due = advance_due(
                due,
                p.frequency,
                p.start_date.day
            )

    variable = max(
        averages()["expense"] - bills_total,
        0
    )

    var_left = variable / last * (last - today.day)

    end = balance() + inc_left - bills_left - var_left

    return {
        "end_balance": r2(end),
        "available": r2(end),
        "safe": end >= 0,
        "income_left": r2(inc_left),
        "bills_left": r2(bills_left),
        "variable_left": r2(var_left)
    }


# ---------- LIMITY ----------

def budget_overview():
    today = date.today()
    start = today.replace(day=1)

    days = calendar.monthrange(
        today.year,
        today.month
    )[1]

    def by_cat(s, e):
        q = (
            db.session.query(
                Transaction.category,
                func.sum(Transaction.amount)
            )
            .filter(
                Transaction.kind == "expense",
                Transaction.date >= s,
                Transaction.date < e
            )
            .group_by(Transaction.category)
        )

        return {
            c: r2(v)
            for c, v in q
        }

    spent = by_cat(
        start,
        add_months(start, 1)
    )

    avg = {
        c: r2(v / 3)
        for c, v in by_cat(
            add_months(start, -3),
            start
        ).items()
    }

    limits = {
        b.category: b
        for b in Budget.query.all()
    }

    rows = []

    for c in sorted(
        set(spent) | set(avg) | set(limits)
    ):

        s = spent.get(c, 0)
        a = avg.get(c, 0)

        lim = (
            r2(limits[c].limit)
            if c in limits
            else None
        )

        projected = r2(s / today.day * days)

        pct = round(s / lim * 100) if lim else None
        left = r2(lim - s) if lim else None

        suggested = None
        saving = None

        if a >= 20 and c not in FIXED_CATEGORIES:
            suggested = float(
                round(a * 0.9 / 10) * 10
            )
            saving = r2(a - suggested)

        if lim is None:
            status = "none"
        elif s > lim:
            status = "over"
        elif projected > lim or pct >= 80:
            status = "warn"
        else:
            status = "ok"

        rows.append({
            "id": limits[c].id if c in limits else None,
            "category": c,
            "spent": s,
            "avg": a,
            "limit": lim,
            "pct": pct,
            "left": left,

            "daily": (
                r2(left / (days - today.day + 1))
                if lim and left > 0
                else None
            ),

            "projected": projected,
            "suggested": suggested,
            "saving": saving or 0,
            "status": status
        })

    rows.sort(
        key=lambda r: (
            r["limit"] is None,
            -r["spent"]
        )
    )

    return {
        "rows": rows,
        "potential": r2(
            sum(r["saving"] for r in rows)
        )
    }


# ---------- CELE OSZCZĘDNOŚCIOWE ----------

STATUS_LABELS = {
    "done": "Osiągnięty",
    "late": "Po terminie",
    "tight": "Zagrożony",
    "ok": "Na dobrej drodze"
}


def goals_overview():
    today = date.today()

    surplus = max(
        averages()["surplus"],
        0
    )

    goals = []
    need_total = 0

    q = SavingsGoal.query.order_by(
        SavingsGoal.deadline.is_(None),
        SavingsGoal.deadline
    )

    for g in q:

        target = r2(g.target)
        saved = r2(g.saved)

        remaining = max(
            r2(target - saved),
            0
        )

        months_left = None
        need = None
        late = False

        if remaining > 0 and g.deadline:

            late = g.deadline <= today

            months_left = (
                1 if late
                else max(
                    1,
                    math.ceil(
                        (g.deadline - today).days / 30.4
                    )
                )
            )

            need = r2(
                remaining / months_left
            )

            need_total += need

        eta = (
            fmt(
                add_months(
                    today,
                    math.ceil(remaining / surplus)
                )
            )
            if remaining > 0 and surplus > 0
            else None
        )

        goals.append({
            "id": g.id,
            "name": g.name,
            "target": target,
            "saved": saved,
            "remaining": remaining,

            "pct": (
                min(round(saved / target * 100), 100)
                if target
                else 0
            ),

            "deadline": (
                fmt(g.deadline)
                if g.deadline
                else None
            ),

            "months_left": months_left,
            "need": need,
            "eta": eta,
            "late": late
        })

    shortfall = need_total - surplus

    for g in goals:

        g["status"] = (
            "done"
            if g["remaining"] == 0
            else "late"
            if g["late"]
            else "tight"
            if shortfall > 0 and g["need"]
            else "ok"
        )

        g["status_label"] = STATUS_LABELS[
            g["status"]
        ]

    tips = []

    if need_total > 0:

        if shortfall > 0:

            tips.append(
                f"Żeby zdążyć ze wszystkimi celami, trzeba odkładać "
                f"ok. {pln(need_total)} miesięcznie, a Wasza średnia "
                f"nadwyżka to {pln(surplus)}. Brakuje ok. "
                f"{pln(shortfall)} miesięcznie."
            )

            cuts = sorted(
                (
                    r for r in budget_overview()["rows"]
                    if r["saving"] > 0
                ),
                key=lambda r: -r["saving"]
            )[:3]

            if cuts:

                total_cut = sum(
                    r["saving"] for r in cuts
                )

                tips.append(
                    "Zacznijcie od ograniczenia wydatków: "
                    + ", ".join(
                        f"{r['category']} o {pln(r['saving'])}"
                        for r in cuts
                    )
                    + f". Razem ok. {pln(total_cut)} miesięcznie."
                )

                if total_cut < shortfall:
                    tips.append(
                        "To nie pokryje całej różnicy. Rozważcie "
                        "przesunięcie terminu jednego z celów "
                        "albo dodatkowe źródło dochodu."
                    )

        else:

            tips.append(
                f"Wasza średnia nadwyżka ({pln(surplus)}) "
                f"pokrywa wszystkie cele. Po odłożeniu "
                f"{pln(need_total)} zostanie ok. "
                f"{pln(-shortfall)} miesięcznie zapasu."
            )

    elif goals and surplus > 0 and any(
        g["remaining"] > 0 for g in goals
    ):

        tips.append(
            f"Ustawcie terminy celów, a podpowiem, ile odkładać "
            f"miesięcznie. Średnia nadwyżka: {pln(surplus)}."
        )

    return {
        "goals": goals,
        "tips": tips,
        "surplus": surplus,
        "need_total": r2(need_total)
    }


def deposit(goal_id, amount):
    g = db.session.get(
        SavingsGoal,
        goal_id
    )

    if not g:
        return "Nie znaleziono celu."

    if amount > balance():
        return (
            f"Na koncie jest tylko {pln(balance())} wolnych środków."
        )

    g.saved = r2(g.saved) + amount

    db.session.commit()

    return None


# ---------- SYMULACJE ----------

def irregular_monthly_averages():
    """Średnie nieregularnych transakcji z maksymalnie 12 pełnych miesięcy."""

    current_month = date.today().replace(day=1)
    window_start = add_months(current_month, -12)

    earliest = db.session.query(
        func.min(Transaction.date)
    ).scalar()

    if earliest is None:
        return {
            "income": 0,
            "expense": 0,
            "months": 0
        }

    start = max(
        window_start,
        earliest.replace(day=1)
    )

    months = (
        (current_month.year - start.year) * 12
        + current_month.month - start.month
    )

    if months <= 0:
        return {
            "income": 0,
            "expense": 0,
            "months": 0
        }

    fixed_names = {
        (p.kind, p.name.casefold())
        for p in Planned.query.filter_by(regular=True).all()
    }

    totals = {
        "income": 0.0,
        "expense": 0.0
    }

    rows = Transaction.query.filter(
        Transaction.date >= start,
        Transaction.date < current_month,
        Transaction.nature == "zmienny"
    ).all()

    for t in rows:

        name = (t.description or "").strip()

        if (
            name.casefold() == "saldo początkowe"
            or (t.kind, name.casefold()) in fixed_names
        ):
            continue

        if t.kind not in totals:
            continue

        amount = r2(t.amount)

        totals[t.kind] += amount


    return {
        "income": r2(totals["income"] / months),
        "expense": r2(totals["expense"] / months),
        "months": months
    }



def recurring_occurrences_in_month(item, month_start, month_end):
    """
    Zwraca terminy płatności cyklicznej przypadające
    w podanym miesiącu prognozy.

    Uwzględnia częstotliwość, datę rozpoczęcia,
    datę zakończenia i aktualny next_due.
    """

    # Jeśli płatność nie jest aktywna, nie uwzględniamy jej.
    if not item.active:
        return []

    # Pierwszy termin prognozy nie może być wcześniejszy
    # niż aktualny next_due ani data rozpoczęcia umowy.
    due = max(item.next_due, item.start_date)

    occurrences = []

    # Przesuwamy termin do analizowanego miesiąca.
    while due < month_start:
        due = advance_due(
            due,
            item.frequency,
            item.start_date.day
        )

    # Zbieramy wszystkie terminy przypadające w miesiącu.
    while due <= month_end:

        if item.end_date is not None and due > item.end_date:
            break

        if due >= item.start_date:
            occurrences.append(due)

        due = advance_due(
            due,
            item.frequency,
            item.start_date.day
        )

    return occurrences



def simulate(source_ids, loss_months, expense, horizon):
    """
    Symulacja budżetu na podstawie aktywnych płatności cyklicznych.

    Uwzględnia:
    - rzeczywiste kwoty płatności cyklicznych,
    - częstotliwość płatności,
    - daty rozpoczęcia i zakończenia,
    - promocje,
    - zaplanowane zmiany kwot,
    - utratę wybranego źródła dochodu,
    - jednorazowy niespodziewany wydatek.
    """

    today = date.today()

    start = balance()

    # Płatności cykliczne tworzą część stałą prognozy.
    payments = RecurringPayment.query.filter_by(
        active=True
    ).all()
    irregular_history = irregular_monthly_averages()
    irregular_income_average = r2(irregular_history["income"])
    irregular_expense_average = r2(irregular_history["expense"])

   
    # Pobieramy wszystkie wybrane źródła dochodu.
    if isinstance(source_ids, (int, str)):
        source_ids = [source_ids]

    lost_payments = [
        db.session.get(RecurringPayment, int(sid))
        for sid in source_ids
    ]

    lost_payments = [
        item for item in lost_payments
        if item is not None
        and item.kind == "income"
        and item.active
    ]

    lost_ids = {item.id for item in lost_payments}

    rows = []

    base = start
    scen = start

    total_income = 0.0
    total_income_after = 0.0
    total_recurring_income = 0.0
    total_expense = 0.0
    total_recurring_expense = 0.0

    for m in range(1, horizon + 1):

        month_start = add_months(
            today.replace(day=1),
            m
        )

        month_end = add_months(
            month_start,
            1
        ) - timedelta(days=1)

        month_income = 0.0
        month_recurring_expense = 0.0
        lost_income = 0.0

        for item in payments:

            occurrences = recurring_occurrences_in_month(
                item,
                month_start,
                month_end
            )

            for due in occurrences:

                amount = recurring_amount(item, due)

                if item.kind == "income":

                    month_income += amount

                    if item.id in lost_ids and (
                        loss_months is None or m <= loss_months
                    ):
                        lost_income += amount

                elif item.kind == "expense":
                    month_recurring_expense += amount

        month_recurring_income = r2(month_income)
        month_income = r2(
            month_recurring_income + irregular_income_average
        )
        month_recurring_expense = r2(month_recurring_expense)
        month_expense = r2(
            month_recurring_expense + irregular_expense_average
        )
        lost_income = r2(lost_income)

        income_after_loss = r2(
            month_income - lost_income
        )

        base += month_income - month_expense

        scen += (
            income_after_loss
            - month_expense
            - (expense if m == 1 else 0)
        )

        total_income += month_income
        total_income_after += income_after_loss
        total_recurring_income += month_recurring_income
        total_expense += month_expense
        total_recurring_expense += month_recurring_expense

        rows.append({
            "label": month_label(month_start),
            "base": r2(base),
            "scen": r2(scen),
            "income": month_income,
            "expense": month_expense,
            "lost_income": lost_income
        })

    lowest = min(rows, key=lambda r: r["scen"])

    neg = next(
        (r for r in rows if r["scen"] < 0),
        None
    )

    average_income = r2(total_income / horizon)
    average_income_after = r2(total_income_after / horizon)
    average_recurring_income = r2(total_recurring_income / horizon)
    average_recurring_expense = r2(total_recurring_expense / horizon)
    average_expense = r2(total_expense / horizon)

    tips = []

    if lost_payments:

        duration = (
            "bezterminowo"
            if loss_months is None
            else f"przez {loss_months} mies."
        )

        lost_names = ", ".join(
            f"{item.member.name} ({item.name})"
            if item.member
            else item.name
            for item in lost_payments
        )

        tips.append(
            f"Symulujesz utratę dochodu: {lost_names} "
            f"{duration}. Z prognozy usunięto kwoty "
            f"wszystkich wybranych płatności."
        )

    if expense:
        tips.append(
            f"W pierwszym miesiącu uwzględniono dodatkowy "
            f"jednorazowy wydatek w wysokości {pln(expense)}."
        )

    if neg:

        cut = math.ceil(
            max(
                [0] + [
                    -r["scen"] / i
                    for i, r in enumerate(rows, 1)
                ]
            )
        )

        tips.append(
            f"Aby uniknąć ujemnego salda, ograniczajcie wydatki "
            f"o około {pln(cut)} miesięcznie w całym okresie."
        )

        savings = savings_total()

        if savings:
            covers = (
                "pokryją"
                if savings + lowest["scen"] >= 0
                else "pokryją część"
            )

            tips.append(
                f"Odłożone oszczędności ({pln(savings)}) "
                f"{covers} niedobór, ale oddalą Was od celów."
            )

    elif lost_payments or expense:
        tips.append(
            "W wybranym scenariuszu saldo nie spada poniżej zera."
        )

    return {
        "params": {
            "source_ids": source_ids,
            "loss_months": loss_months,
            "indefinite": loss_months is None,
            "expense": expense,
            "horizon": horizon
        },

        "basis": {
            "recurring_income": average_recurring_income,
            "irregular_income": irregular_income_average,
            "total_income": average_income,
            "recurring_expense": average_recurring_expense,
            "irregular_expense": irregular_expense_average,
            "total_expense": average_expense,
            "history_months": irregular_history["months"]
        },

        "rows": rows,

        "labels": [r["label"] for r in rows],
        "base": [r["base"] for r in rows],
        "scen": [r["scen"] for r in rows],

        "start": start,
        "lowest": lowest["scen"],
        "lowest_label": lowest["label"],
        "end": rows[-1]["scen"],

        "diff": r2(
            rows[-1]["scen"] - rows[-1]["base"]
        ),

        "income_after": average_income_after,
        "safe": neg is None,

        "headline": (
            "Budżet wytrzyma ten scenariusz"
            if not neg
            else f"Saldo spadnie poniżej zera w {neg['label']}"
        ),

        "tips": tips
    }


    
