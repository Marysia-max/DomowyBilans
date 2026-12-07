"""Aplikacja Domowy Bilans."""
import csv
import io
from datetime import date, timedelta

from flask import Flask, flash, make_response, redirect, render_template, request, url_for

from config import Config
from extensions import db
from models import Budget, Member, Planned, RecurringPayment, SavingsGoal, Transaction
import services

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)


@app.template_filter("pln")
def pln(value):
    return services.pln(value)


@app.before_request
def update_recurring_transactions():
    services.process_recurring_payments()


def form_amount(field):
    return services.parse_amount(request.form.get(field))


def categories():
    return services.CATEGORIES


@app.route("/")
def index():
    return render_template("index.html", summary=services.summary(), forecast=services.forecast(),
                           chart=services.monthly_series(), events=services.upcoming_events(),
                           transactions=services.recent_transactions())


@app.route("/transakcje", methods=["GET", "POST"])
def transakcje():
    if request.method == "POST":
        amount, tx_date = form_amount("amount"), services.parse_date(request.form.get("date"))
        kind, category = request.form.get("kind"), request.form.get("category")
        member = Member.query.filter_by(name=request.form.get("member", "")).first()
        if not amount or not tx_date or kind not in ("income", "expense") or category not in categories() or not member:
            flash("Sprawdź kwotę, datę, kategorię i domownika.", "error")
        else:
            tx = Transaction(
    kind=kind,
    amount=amount,
    date=tx_date,
    category=category,
    description=request.form.get("description", "").strip()[:120],
    nature="zmienny",
    member=member
)
            db.session.add(tx)
            db.session.commit()
            flash("Transakcja została zapisana.", "success")
            return redirect(url_for("transakcje"))
    query = services.filter_transactions(request.args)
    if request.args.get("eksport") == "csv":
        output = io.StringIO()
        writer = csv.writer(output, delimiter=";")
        writer.writerow(["Data", "Rodzaj", "Opis", "Kategoria", "Domownik", "Regularność", "Kwota (zł)"])
        for tx in query.all():
            writer.writerow([tx.date.isoformat(), "Dochód" if tx.kind == "income" else "Wydatek", tx.description,
                             tx.category, tx.member.name if tx.member else "", tx.nature, f"{tx.amount:.2f}".replace(".", ",")])
        response = make_response("\ufeff" + output.getvalue())
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
        response.headers["Content-Disposition"] = "attachment; filename=transakcje.csv"
        return response
    members = [m.name for m in Member.query.order_by(Member.name)]
    tx_rows = services.transactions_with_running_balance(query)
    return render_template("transakcje.html", categories=categories(), members=members,
                           transactions=tx_rows, today=date.today().isoformat(),
                           current_balance=services.balance())


@app.route("/transakcje/<int:tx_id>/usun", methods=["POST"])
def usun_transakcje(tx_id):
    tx = db.session.get(Transaction, tx_id)
    if tx:
        db.session.delete(tx)
        db.session.commit()
        flash("Transakcja została usunięta.", "success")
    return redirect(url_for("transakcje", **request.args))


@app.route("/transakcje/stale/<int:item_id>/usun", methods=["POST"])
def usun_stala_pozycje(item_id):
    item = db.session.get(Planned, item_id)
    if item and item.regular:
        db.session.delete(item)
        db.session.commit()
        flash("Pozycja została usunięta z planu. Zapisane transakcje pozostają w historii.", "success")
    return redirect(url_for("transakcje"))


@app.route("/platnosci", methods=["GET", "POST"])
def platnosci():
    if request.method == "POST":
        kind = request.form.get("kind")
        amount = form_amount("amount")

        start = services.parse_date(request.form.get("start_date"))

        end_raw = request.form.get("end_date", "")
        end = services.parse_date(end_raw) if end_raw else None

        promo_amount_raw = request.form.get("promo_amount", "").strip()
        promo_amount = (
            services.parse_amount(promo_amount_raw)
            if promo_amount_raw
            else None
        )

        promo_until_raw = request.form.get("promo_until", "")
        promo_until = (
            services.parse_date(promo_until_raw)
            if promo_until_raw
            else None
        )

        member = Member.query.filter_by(
            name=request.form.get("member", "")
        ).first()

        frequency = request.form.get("frequency")
        category = request.form.get("category")
        name = request.form.get("name", "").strip()

        invalid_promo = (
            (promo_amount_raw and not promo_amount)
            or (promo_until_raw and not promo_until)
            or (promo_amount is not None and promo_until is None)
            or (promo_until is not None and promo_amount is None)
            or (promo_until and start and promo_until < start)
            or (promo_amount is not None and amount is not None
                and promo_amount > amount)
        )

        if (
            kind not in ("income", "expense")
            or not amount
            or not start
            or (end_raw and not end)
            or (end and end < start)
            or not member
            or frequency not in ("monthly", "quarterly", "yearly", "weekly")
            or category not in categories()
            or not name
            or invalid_promo
            or (promo_until and end and promo_until > end)
        ):
            flash(
                "Sprawdź dane płatności, kwoty i daty promocji oraz umowy.",
                "error"
            )
        else:
            item = RecurringPayment(
                kind=kind,
                name=name[:80],
                amount=amount,
                category=category,
                frequency=frequency,
                start_date=start,
                end_date=end,
                next_due=start,
                renewal_months=24,
                member=member,
                active=True,
                promo_amount=promo_amount,
                promo_until=promo_until
            )

            db.session.add(item)
            db.session.commit()

            services.process_recurring_payments()

            flash("Płatność cykliczna została dodana.", "success")
            return redirect(url_for("platnosci"))

    return render_template(
        "platnosci.html",
        categories=categories(),
        members=[m.name for m in Member.query.order_by(Member.name)],
        items=services.recurring_items(),
        today=date.today().isoformat()
    )



@app.route("/platnosci/<int:item_id>/edytuj", methods=["POST"])
def edytuj_platnosc(item_id):
    item = db.session.get(RecurringPayment, item_id)

    if not item:
        flash("Nie znaleziono płatności.", "error")
        return redirect(url_for("platnosci"))

    # Standardowa kwota
    new_amount = form_amount("amount")

    # Promocja
    promo_amount_raw = request.form.get("promo_amount", "").strip()
    promo_amount = (
        services.parse_amount(promo_amount_raw)
        if promo_amount_raw
        else None
    )

    promo_until_raw = request.form.get("promo_until", "").strip()
    promo_until = (
        services.parse_date(promo_until_raw)
        if promo_until_raw
        else None
    )

    # Data zakończenia umowy
    end_raw = request.form.get("end_date", "").strip()
    end_date = services.parse_date(end_raw) if end_raw else None

    # Zaplanowana zmiana kwoty
    scheduled_amount_raw = request.form.get(
        "scheduled_amount", ""
    ).strip()

    scheduled_amount = (
        services.parse_amount(scheduled_amount_raw)
        if scheduled_amount_raw
        else None
    )

    scheduled_from_raw = request.form.get(
        "scheduled_amount_from", ""
    ).strip()

    scheduled_from = (
        services.parse_date(scheduled_from_raw)
        if scheduled_from_raw
        else None
    )

    # Sprawdzanie poprawności promocji
    invalid_promo = (
        (promo_amount_raw and not promo_amount)
        or (promo_until_raw and not promo_until)
        or (promo_amount is not None and promo_until is None)
        or (promo_until is not None and promo_amount is None)
        or (
            promo_amount is not None
            and new_amount is not None
            and promo_amount > new_amount
        )
        or (promo_until and promo_until < item.start_date)
        or (promo_until and end_date and promo_until > end_date)
    )

    # Sprawdzanie zaplanowanej zmiany kwoty
    invalid_scheduled = (
        (scheduled_amount_raw and not scheduled_amount)
        or (scheduled_from_raw and not scheduled_from)
        or (
            bool(scheduled_amount_raw)
            != bool(scheduled_from_raw)
        )
        or (
            scheduled_from
            and scheduled_from < item.start_date
        )
        or (
            scheduled_from
            and end_date
            and scheduled_from > end_date
        )
    )

    if (
        not new_amount
        or (end_raw and not end_date)
        or (end_date and end_date < item.start_date)
        or invalid_promo
        or invalid_scheduled
    ):
        flash(
            "Sprawdź kwoty i daty. Nie zapisano zmian.",
            "error"
        )

    else:
        # Zmiana standardowej kwoty
        item.amount = new_amount

        # Ustawienia promocji
        item.promo_amount = promo_amount
        item.promo_until = promo_until

        # Zaplanowana zmiana kwoty
        # Jeśli pola są puste, harmonogram zostanie wyczyszczony.
        item.scheduled_amount = scheduled_amount
        item.scheduled_amount_from = scheduled_from

        # Data zakończenia umowy
        item.end_date = end_date

        if item.end_date and item.next_due > item.end_date:
            item.active = False

        db.session.commit()

        flash(
            "Zapisano zmiany płatności. Wcześniejsze transakcje pozostały bez zmian.",
            "success"
        )

    return redirect(url_for("platnosci"))



@app.route("/platnosci/<int:item_id>/odnow", methods=["POST"])
def odnow_platnosc(item_id):
    item = db.session.get(RecurringPayment, item_id)
    months = request.form.get("months", type=int) or (item.renewal_months if item else 24)
    if not item or months not in (6, 12, 24, 36, 60):
        flash("Nie można odnowić tej umowy. Sprawdź wybrany okres.", "error")
    else:
        new_start = (item.end_date + timedelta(days=1)) if item.end_date else item.next_due
        if not item.active and new_start < date.today():
            new_start = date.today()
        item.start_date = new_start
        item.end_date = services.add_months(new_start, months) - timedelta(days=1)
        item.next_due = new_start
        item.renewal_months = months
        item.active = True
        db.session.commit()
        services.process_recurring_payments()
        flash(f"Umowa została odnowiona na {months} miesięcy.", "success")
    return redirect(url_for("platnosci"))


@app.route("/platnosci/<int:item_id>/zatrzymaj", methods=["POST"])
def zatrzymaj_platnosc(item_id):
    item = db.session.get(RecurringPayment, item_id)
    if item:
        item.active = False
        db.session.commit()
        flash("Zatrzymano kolejne naliczanie. Historia transakcji pozostaje bez zmian.", "success")
    return redirect(url_for("platnosci"))


@app.route("/domownicy", methods=["GET", "POST"])
def domownicy():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name or len(name) > 40:
            flash("Podaj imię lub nazwę domownika (maksymalnie 40 znaków).", "error")
        elif Member.query.filter_by(name=name).first():
            flash("Taki domownik już istnieje.", "error")
        else:
            db.session.add(Member(name=name))
            db.session.commit()
            flash("Domownik został dodany.", "success")
            return redirect(url_for("domownicy"))
    household_members = Member.query.order_by(Member.name).all()
    return render_template(
        "domownicy.html",
        household_members=household_members,
        **_porownanie_domownikow_context()
    )



@app.route("/domownicy/<int:member_id>/usun", methods=["POST"])
def usun_domownika(member_id):
    member = db.session.get(Member, member_id)

    if not member:
        flash("Nie znaleziono domownika.", "error")
        return redirect(url_for("domownicy"))

    # Usuwamy wszystkie transakcje domownika
    Transaction.query.filter_by(member_id=member.id).delete(
        synchronize_session=False
    )

    # Usuwamy wszystkie płatności cykliczne domownika
    RecurringPayment.query.filter_by(member_id=member.id).delete(
        synchronize_session=False
    )

    # Usuwamy domownika
    db.session.delete(member)
    db.session.commit()

    flash(
        f"Domownik {member.name} oraz wszystkie jego transakcje "
        "i płatności zostały usunięte.",
        "success"
    )

    return redirect(url_for("domownicy"))


@app.route("/domownicy/<int:member_id>")
def statystyki_domownika(member_id):
    stats = services.member_statistics(member_id)

    if not stats:
        flash("Nie znaleziono domownika.", "error")
        return redirect(url_for("domownicy"))

    return render_template("statystyki_domownika.html", stats=stats)


@app.route("/budzet", methods=["GET", "POST"])
def budzet():
    if request.method == "POST":
        kind = request.form.get("form")
        if kind == "budget":
            category, amount = request.form.get("category"), form_amount("limit")
            if category not in services.EXPENSE_CATEGORIES or not amount:
                flash("Wybierz kategorię wydatku i poprawny limit.", "error")
            else:
                item = Budget.query.filter_by(category=category).first()
                if item:
                    item.limit = amount
                else:
                    db.session.add(Budget(category=category, limit=amount))
                db.session.commit()
                flash("Limit został zapisany.", "success")
                return redirect(url_for("budzet"))
        elif kind == "goal":
            name, target = request.form.get("name", "").strip(), form_amount("target")
            deadline_raw = request.form.get("deadline", "")
            deadline = services.parse_date(deadline_raw) if deadline_raw else None
            if not name or not target or (deadline_raw and not deadline):
                flash("Podaj nazwę, poprawną kwotę i prawidłowy termin celu.", "error")
            else:
                db.session.add(SavingsGoal(name=name[:60], target=target, deadline=deadline))
                db.session.commit()
                flash("Cel został dodany.", "success")
                return redirect(url_for("budzet"))
        elif kind == "deposit":
            amount = form_amount("amount")
            if not amount:
                flash("Podaj poprawną kwotę wpłaty.", "error")
            else:
                error = services.deposit(request.form.get("goal_id", type=int), amount)
                flash(error or "Wpłata została dodana do celu.", "error" if error else "success")
                if not error:
                    return redirect(url_for("budzet"))
    overview = services.budget_overview()
    goals = services.goals_overview()
    return render_template("budzet.html", categories=services.EXPENSE_CATEGORIES,
                           budgets=overview["rows"], potential=overview["potential"],
                           goals=goals["goals"], tips=goals["tips"], today=date.today().isoformat())
def _porownanie_domownikow_context():
    dzis = date.today()

    # Domownik "Wspólne" nie jest osobą do indywidualnego porównania.
    members = Member.query.filter(
        Member.name != "Wspólne"
    ).order_by(Member.name).all()

    # Wybór okresu.
    period = request.args.get("period", "month")
    periods = {
        "month": 1,
        "3months": 3,
        "6months": 6,
        "year": 12
    }

    if period == "custom":
        start_date = services.parse_date(
            request.args.get("start_date", "")
        )
        end_date = services.parse_date(
            request.args.get("end_date", "")
        )

        if not start_date or not end_date or start_date > end_date:
            flash("Wybierz prawidłowy zakres dat.", "error")
            period = "month"
            start_date = date(dzis.year, dzis.month, 1)
            end_date = dzis
    else:
        months_back = periods.get(period, 1)

        # Pierwszy dzień miesiąca początkowego.
        year = dzis.year
        month = dzis.month

        for _ in range(months_back - 1):
            month -= 1
            if month == 0:
                month = 12
                year -= 1

        start_date = date(year, month, 1)
        end_date = dzis

    # Wybrane osoby. Jeśli nie wybrano żadnej, pokazujemy wszystkich.
    selected_ids = request.args.getlist("member_ids")
    valid_ids = {
        str(member.id) for member in members
    }

    selected_ids = [
        member_id for member_id in selected_ids
        if member_id in valid_ids
    ]

    if selected_ids:
        selected_members = [
            member for member in members
            if str(member.id) in selected_ids
        ]
    else:
        selected_members = members

    # Liczba miesięcy w analizowanym okresie.
    months_count = (
        (end_date.year - start_date.year) * 12
        + end_date.month - start_date.month + 1
    )

    # Przygotowanie statystyk dla każdego domownika.
    stats = {}

    for member in selected_members:
        stats[member.id] = {
            "id": member.id,
            "name": member.name,
            "income": 0.0,
            "expense": 0.0,
            "balance": 0.0,
            "count": 0,
            "categories": {},
            "largest_expense": None,
            "monthly": {}
        }

    # Przygotowanie miesięcy do wykresu.
    month_names = [
        "Styczeń", "Luty", "Marzec", "Kwiecień",
        "Maj", "Czerwiec", "Lipiec", "Sierpień",
        "Wrzesień", "Październik", "Listopad", "Grudzień"
    ]

    monthly_rows = []
    current_year = start_date.year
    current_month = start_date.month

    while (
        current_year < end_date.year
        or (
            current_year == end_date.year
            and current_month <= end_date.month
        )
    ):
        month_key = f"{current_year}-{current_month:02d}"

        monthly_rows.append({
            "key": month_key,
            "label": f"{month_names[current_month - 1]} {current_year}",
            "amounts": [0.0 for _ in selected_members]
        })

        for member in selected_members:
            stats[member.id]["monthly"][month_key] = 0.0

        current_month += 1
        if current_month == 13:
            current_month = 1
            current_year += 1

    # Pobranie zapisanych transakcji z wybranego okresu.
    transactions = Transaction.query.filter(
        Transaction.date >= start_date,
        Transaction.date <= end_date
    ).order_by(Transaction.date).all()

    shared_income = 0.0
    shared_expense = 0.0

    category_totals = {}
    monthly_index = {
        row["key"]: index
        for index, row in enumerate(monthly_rows)
    }

    for tx in transactions:
        amount = float(tx.amount or 0)

        # Transakcje bez osoby lub przypisane do "Wspólne"
        # są traktowane jako wspólne.
        if (
            tx.member_id is None
            or (
                tx.member
                and tx.member.name == "Wspólne"
            )
        ):
            if tx.kind == "income":
                shared_income += amount
            else:
                shared_expense += amount
            continue

        # Pomijamy osoby, które nie zostały wybrane.
        if tx.member_id not in stats:
            continue

        person = stats[tx.member_id]
        person["count"] += 1

        if tx.kind == "income":
            person["income"] += amount
        else:
            person["expense"] += amount

            category = tx.category or "Inne"
            person["categories"][category] = (
                person["categories"].get(category, 0.0) + amount
            )

            if (
                person["largest_expense"] is None
                or amount > person["largest_expense"]["amount"]
            ):
                person["largest_expense"] = {
                    "amount": amount,
                    "description": tx.description or category,
                    "date": tx.date
                }

            month_key = f"{tx.date.year}-{tx.date.month:02d}"

            if month_key in person["monthly"]:
                person["monthly"][month_key] += amount

                index = monthly_index[month_key]
                member_index = next(
                    i for i, item in enumerate(selected_members)
                    if item.id == tx.member_id
                )
                monthly_rows[index]["amounts"][member_index] += amount

    # Końcowe obliczenia.
    comparison = []

    for member in selected_members:
        person = stats[member.id]
        person["balance"] = person["income"] - person["expense"]
        person["average"] = (
            person["expense"] / months_count
            if months_count else 0
        )

        comparison.append(person)

        for category, amount in person["categories"].items():
            if category not in category_totals:
                category_totals[category] = {}

            category_totals[category][member.id] = amount

    category_rows = []

    for category in sorted(
        category_totals,
        key=lambda name: sum(category_totals[name].values()),
        reverse=True
    ):
        category_rows.append({
            "name": category,
            "amounts": [
                category_totals[category].get(member.id, 0.0)
                for member in selected_members
            ]
        })

    # Automatyczne wnioski dla dwóch pierwszych wybranych osób.
    insights = []

    if len(comparison) >= 2:
        first = comparison[0]
        second = comparison[1]

        difference = abs(first["expense"] - second["expense"])

        if difference > 0:
            higher = (
                first if first["expense"] > second["expense"]
                else second
            )
            lower = second if higher is first else first

            insights.append(
                f'{higher["name"]} wydał(a) o {difference:.2f} zł '
                f'więcej niż {lower["name"]}.'
            )
        else:
            insights.append("Obie osoby wydały tyle samo.")

        if first["categories"] and second["categories"]:
            all_categories = (
                set(first["categories"]) | set(second["categories"])
            )

            differences = [
                (
                    abs(
                        first["categories"].get(category, 0)
                        - second["categories"].get(category, 0)
                    ),
                    category
                )
                for category in all_categories
            ]

            if differences:
                category_difference, category_name = max(differences)

                if category_difference > 0:
                    first_amount = first["categories"].get(
                        category_name, 0
                    )
                    second_amount = second["categories"].get(
                        category_name, 0
                    )

                    higher_name = (
                        first["name"]
                        if first_amount > second_amount
                        else second["name"]
                    )

                    insights.append(
                        f'{higher_name} wydał(a) więcej na kategorię '
                        f'"{category_name}" – różnica wynosi '
                        f'{category_difference:.2f} zł.'
                    )

        if first["count"] != second["count"]:
            higher_count = (
                first if first["count"] > second["count"]
                else second
            )
            insights.append(
                f'{higher_count["name"]} ma więcej zapisanych '
                f'transakcji ({higher_count["count"]}).'
            )

    return dict(
        members=members,
        selected_members=selected_members,
        selected_ids=[str(m.id) for m in selected_members],
        comparison=comparison,
        category_rows=category_rows,
        monthly_rows=monthly_rows,
        insights=insights,
        shared_income=shared_income,
        shared_expense=shared_expense,
        start_date=start_date,
        end_date=end_date,
        period=period,
        months_count=months_count
    )


@app.route("/porownaj")
def porownaj_domownikow():
    return redirect(url_for("domownicy"))


@app.route("/budzet/limity/<int:budget_id>/usun", methods=["POST"])
def usun_limit(budget_id):
    item = db.session.get(Budget, budget_id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Limit został usunięty.", "success")
    return redirect(url_for("budzet"))


@app.route("/budzet/cele/<int:goal_id>/usun", methods=["POST"])
def usun_cel(goal_id):
    item = db.session.get(SavingsGoal, goal_id)
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Cel został usunięty.", "success")
    return redirect(url_for("budzet"))



@app.route("/symulacje", methods=["GET", "POST"])
def symulacje():
    sources = RecurringPayment.query.filter_by(
        kind="income",
        active=True
    ).order_by(
        RecurringPayment.name
    ).all()

    result = None

    if request.method == "POST":
        scenario = request.form.get("scenario")
        duration = request.form.get("duration", "").strip()
        horizon = request.form.get("horizon", type=int) or 12
        amount = form_amount("amount") or 0

        source_ids = (
            request.form.getlist("source_ids")
            if scenario == "income_loss"
            else []
        )

        loss_months = (
            None
            if not duration
            else int(duration)
            if duration.isdigit()
            else 0
        )

        if scenario not in ("income_loss", "expense") or not 1 <= horizon <= 24 or (
            scenario == "income_loss"
            and loss_months is not None
            and not 1 <= loss_months <= 24
        ):
            flash(
                "Wybierz prawidłowy scenariusz i okres od 1 do 24 miesięcy.",
                "error"
            )

        elif scenario == "income_loss" and (
            not source_ids
            or not all(
                any(str(s.id) == str(source_id) for s in sources)
                for source_id in source_ids
            )
        ):
            flash(
                "Zaznacz przynajmniej jedno aktywne źródło dochodu.",
                "error"
            )

        elif scenario == "expense" and amount <= 0:
            flash(
                "Podaj kwotę niespodziewanego wydatku.",
                "error"
            )

        else:
            result = services.simulate(
                source_ids,
                loss_months if scenario == "income_loss" else 0,
                amount if scenario == "expense" else 0,
                horizon
            )

    return render_template(
        "symulacje.html",
        sources=sources,
        result=result
    )



with app.app_context():
    db.create_all()

    # Bezpieczna migracja istniejącej bazy SQLite.
    # Dodaje brakujące kolumny bez usuwania dotychczasowych danych.
    from sqlalchemy import inspect, text

    with db.engine.begin() as conn:
        # Kolumny tabeli transactions
        transaction_columns = {
            column["name"]
            for column in inspect(db.engine).get_columns("transactions")
        }

        if "recurring_id" not in transaction_columns:
            conn.execute(
                text("ALTER TABLE transactions ADD COLUMN recurring_id INTEGER")
            )

        if "occurrence_date" not in transaction_columns:
            conn.execute(
                text("ALTER TABLE transactions ADD COLUMN occurrence_date DATE")
            )

        # Kolumny tabeli recurring_payment
        recurring_columns = {
            column["name"]
            for column in inspect(db.engine).get_columns("recurring_payment")
        }

        if "promo_amount" not in recurring_columns:
            conn.execute(
                text("ALTER TABLE recurring_payment ADD COLUMN promo_amount NUMERIC(10, 2)")
            )

        if "promo_until" not in recurring_columns:
            conn.execute(
                text("ALTER TABLE recurring_payment ADD COLUMN promo_until DATE")
            )

        if "scheduled_amount" not in recurring_columns:
            conn.execute(
                text("ALTER TABLE recurring_payment ADD COLUMN scheduled_amount NUMERIC(10, 2)")
            )

        if "scheduled_amount_from" not in recurring_columns:
            conn.execute(
                text("ALTER TABLE recurring_payment ADD COLUMN scheduled_amount_from DATE")
            )
    from seed import seed_if_empty
    seed_if_empty()



if __name__ == "__main__":
    app.run(debug=True)
