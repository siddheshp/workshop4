"""CSV presentation of a patient statement."""
from __future__ import annotations

import csv
from io import StringIO

from medclaim.models import Statement


def _dollars(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}{dollars}.{remainder:02d}"


def _csv_text(value: str) -> str:
    if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def render_statement_csv(statement: Statement) -> str:
    """Render statement lines and totals without changing their cent values."""
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "claim_id", "service_date", "charge", "is_voided",
        "total_charges", "total_adjustments", "balance",
    ])
    for line in statement.lines:
        writer.writerow([
            _csv_text(line.claim_id), _csv_text(line.service_date),
            _dollars(line.charge_cents), str(line.is_voided).lower(), "", "", "",
        ])
    writer.writerow([
        "Totals", "", "", "", _dollars(statement.total_charges_cents),
        _dollars(statement.total_adjustments_cents), _dollars(statement.balance_cents),
    ])
    return output.getvalue()
