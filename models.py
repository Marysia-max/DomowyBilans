"""Modele bazy danych aplikacji Domowy Bilans."""

import datetime as dt

from extensions import db


def money():
    """Kwoty z dokładnością do groszy."""
    return db.Numeric(10, 2, asdecimal=False)


class Member(db.Model):
    """Domownik."""
    __tablename__ = "member"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)


class Transaction(db.Model):
    """Zarejestrowany dochód lub wydatek."""
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    amount = db.Column(money(), nullable=False)
    date = db.Column(db.Date, nullable=False, default=dt.date.today)
    category = db.Column(db.String(40), nullable=False)
    description = db.Column(db.String(120), default="")
    nature = db.Column(db.String(10), default="zmienny")

    member_id = db.Column(db.Integer, db.ForeignKey("member.id"))
    member = db.relationship("Member")

    recurring_id = db.Column(
        db.Integer,
        db.ForeignKey("recurring_payment.id"),
        nullable=True
    )
    occurrence_date = db.Column(db.Date, nullable=True)


class Planned(db.Model):
    """Cykliczny wpływ lub rachunek."""
    __tablename__ = "planned"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    amount = db.Column(money(), nullable=False)
    day = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(40), default="Inne")
    regular = db.Column(db.Boolean, default=True)

    member_id = db.Column(db.Integer, db.ForeignKey("member.id"))
    member = db.relationship("Member")


class Budget(db.Model):
    """Miesięczny limit wydatków."""
    __tablename__ = "budget"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(40), unique=True, nullable=False)
    limit = db.Column(money(), nullable=False)


class SavingsGoal(db.Model):
    """Cel oszczędnościowy."""
    __tablename__ = "savings_goal"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(60), nullable=False)
    target = db.Column(money(), nullable=False)
    saved = db.Column(money(), nullable=False, default=0)
    deadline = db.Column(db.Date)
    created = db.Column(db.Date, default=dt.date.today)


class RecurringPayment(db.Model):
    """Płatność lub wpływ cykliczny z okresem obowiązywania umowy."""
    __tablename__ = "recurring_payment"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False)
    name = db.Column(db.String(80), nullable=False)

    # Zwykła kwota – obowiązuje również po zakończeniu promocji.
    amount = db.Column(money(), nullable=False)

    category = db.Column(db.String(40), nullable=False, default="Inne")
    frequency = db.Column(db.String(12), nullable=False, default="monthly")

    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date)
    next_due = db.Column(db.Date, nullable=False)

    renewal_months = db.Column(db.Integer, nullable=False, default=24)
    active = db.Column(db.Boolean, nullable=False, default=True)

    member_id = db.Column(db.Integer, db.ForeignKey("member.id"))
    member = db.relationship("Member")

    # Promocja czasowa.
    promo_amount = db.Column(money(), nullable=True)
    promo_until = db.Column(db.Date, nullable=True)

    scheduled_amount = db.Column(money(), nullable=True)
    scheduled_amount_from = db.Column(db.Date, nullable=True)