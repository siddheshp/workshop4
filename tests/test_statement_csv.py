import csv
from io import StringIO

from fastapi.testclient import TestClient

from medclaim import db
from medclaim.api import app
from medclaim.billing.statement_csv import render_statement_csv
from medclaim.claims import void_claim
from medclaim.models import Statement, StatementLine


def test_statement_csv_endpoint(client, seed):
    active = seed.claim("P-2001", 12505, 801, service_date="2024-01-02")
    voided = seed.claim("P-2001", 9999, service_date="2024-01-03")
    void_claim(voided.id, reason="duplicate")
    with db.connect() as conn:
        conn.execute(
            "insert into remittances (id, claim_id, paid_cents, posted_date) "
            "values (?, ?, ?, ?)",
            ("R-test", active.id, 1000, "2024-01-04"),
        )
        conn.commit()

    response = TestClient(app).get("/patients/P-2001/statement.csv")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="statement.csv"'
    assert response.headers["cache-control"] == "no-store"
    assert list(csv.reader(StringIO(response.text))) == [
        ["claim_id", "service_date", "charge", "is_voided",
         "total_charges", "total_adjustments", "balance"],
        [active.id, "2024-01-02", "125.05", "false", "", "", ""],
        ["Totals", "", "", "", "125.05", "8.01", "107.04"],
    ]


def test_statement_csv_includes_legacy_active_claims(client):
    response = TestClient(app).get("/patients/P-1042/statement.csv")
    rows = list(csv.DictReader(StringIO(response.text)))
    assert {row["claim_id"] for row in rows[:-1]} == {"C-1042-01", "C-1042-02"}
    assert all(row["is_voided"] == "false" for row in rows[:-1])


def test_statement_csv_empty_patient(client):
    response = TestClient(app).get("/patients/not-found/statement.csv")
    rows = list(csv.DictReader(StringIO(response.text)))
    assert response.status_code == 200
    assert rows == [{
        "claim_id": "Totals", "service_date": "", "charge": "", "is_voided": "",
        "total_charges": "0.00", "total_adjustments": "0.00", "balance": "0.00",
    }]


def test_statement_csv_escapes_text_and_formats_negative_cents():
    statement = Statement(
        patient_id="P",
        total_charges_cents=5,
        total_adjustments_cents=6,
        balance_cents=-1,
        lines=[StatementLine('=1+1,"x"', " @danger", 5, True)],
    )
    rows = list(csv.reader(StringIO(render_statement_csv(statement))))
    assert rows[1] == ['\'=1+1,"x"', "' @danger", "0.05", "true", "", "", ""]
    assert rows[2] == ["Totals", "", "", "", "0.05", "0.06", "-0.01"]
