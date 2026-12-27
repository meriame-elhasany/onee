"""
Tests d'intégration de l'API de demande de devis (formulaire public + notification e-mail).
"""

import re
import smtplib

import pytest
from fastapi.testclient import TestClient

from backend.app import database
from backend.app.database import init_db, get_db_connection
from backend.app.main import app
from backend.app.routers import devis as devis_router
from backend.app.security import create_access_token
from backend.app.services.email_service import EmailService


class RecordingDriver:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)


class FailingDriver:
    def send(self, message):
        raise smtplib.SMTPConnectError(421, "Relais SMTP indisponible")


@pytest.fixture
def driver():
    return RecordingDriver()


@pytest.fixture
def client(tmp_path, monkeypatch, driver):
    monkeypatch.setattr(database, "DB_FILE", str(tmp_path / "test_devis.db"))
    init_db()
    devis_router.rate_limiter.reset()

    holder = {"service": EmailService(driver=driver, sender="noreply@onee.test",
                                      recipient="devis@onee.test")}
    app.dependency_overrides[devis_router.get_email_service] = lambda: holder["service"]
    test_client = TestClient(app)
    test_client.email_holder = holder
    yield test_client
    app.dependency_overrides.clear()


def payload(**overrides):
    data = {
        "nom": "Amina Benali",
        "societe": "Société Hydro Nord",
        "email": "amina.benali@example.com",
        "telephone": "+212 6 12 34 56 78",
        "objet": "Installation de dataloggers",
        "secteur": "Secteur Tétouan",
        "description": "Nous souhaitons équiper 4 postes SRM de dataloggers GSM.",
        "consentement": True,
    }
    data.update(overrides)
    return data


def auth_header(role, username="agent"):
    token = create_access_token({"sub": username, "user_id": 1, "role": role, "sector": "DR9 Tanger"})
    return {"Authorization": f"Bearer {token}"}


def count_rows(table):
    conn = get_db_connection()
    n = conn.execute(f"SELECT COUNT(*) AS n FROM {table};").fetchone()["n"]
    conn.close()
    return n


def fetch_devis(devis_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM devis_requests WHERE id = ?;", (devis_id,)).fetchone()
    conn.close()
    return row


# ---------------------------------------------------------------------------
# Soumission publique
# ---------------------------------------------------------------------------

def test_demande_valide_enregistree_et_email_envoye(client, driver):
    res = client.post("/api/devis", json=payload())

    assert res.status_code == 201
    body = res.json()
    assert re.fullmatch(r"DEV-\d{8}-\d{4}", body["reference"])

    row = fetch_devis(body["id"])
    assert row["nom"] == "Amina Benali"
    assert row["statut"] == "NOUVEAU"
    assert row["email_status"] == "ENVOYE"
    assert len(driver.sent) == 1
    assert body["reference"] in driver.sent[0]["Subject"]


def test_champs_optionnels_absents_acceptes(client):
    res = client.post("/api/devis", json=payload(societe=None, telephone=None, secteur=None))
    assert res.status_code == 201


@pytest.mark.parametrize("champ,valeur", [
    ("email", "pas-un-email"),
    ("email", "a@b"),
    ("nom", "A"),
    ("description", "court"),
    ("description", "x" * 5001),
    ("telephone", "appelez-moi"),
    ("consentement", False),
    ("nom", "Pirate\r\nBcc: victime@example.com"),
    ("objet", "Devis\nBcc: autre@example.com"),
])
def test_saisie_invalide_rejetee_422(client, driver, champ, valeur):
    res = client.post("/api/devis", json=payload(**{champ: valeur}))

    assert res.status_code == 422
    assert count_rows("devis_requests") == 0
    assert driver.sent == []


@pytest.mark.parametrize("champ", ["nom", "email", "objet", "description"])
def test_champ_obligatoire_manquant_422(client, champ):
    data = payload()
    del data[champ]
    assert client.post("/api/devis", json=data).status_code == 422


def test_honeypot_rempli_ignore_silencieusement(client, driver):
    res = client.post("/api/devis", json=payload(ref_dossier="http://spam.example"))

    assert res.status_code == 201
    assert count_rows("devis_requests") == 0
    assert driver.sent == []


def test_echec_smtp_conserve_la_demande_en_echec(client):
    client.email_holder["service"] = EmailService(
        driver=FailingDriver(), sender="noreply@onee.test", recipient="devis@onee.test")

    res = client.post("/api/devis", json=payload())

    assert res.status_code == 201
    row = fetch_devis(res.json()["id"])
    assert row["email_status"] == "ECHEC"
    assert "SMTP" in row["email_error"]


def test_limite_de_debit_par_ip(client):
    from backend.app.config import settings
    limite = settings.DEVIS_RATE_LIMIT
    for _ in range(limite):
        assert client.post("/api/devis", json=payload()).status_code == 201

    res = client.post("/api/devis", json=payload())
    assert res.status_code == 429
    assert count_rows("devis_requests") == limite


def test_demande_tracee_dans_journal_audit(client):
    res = client.post("/api/devis", json=payload())
    conn = get_db_connection()
    row = conn.execute(
        "SELECT * FROM audit_log WHERE action = 'DEMANDE_DEVIS' ORDER BY id DESC LIMIT 1;").fetchone()
    conn.close()
    assert row is not None
    assert res.json()["reference"] in row["details"]


# ---------------------------------------------------------------------------
# Back-office (authentifié)
# ---------------------------------------------------------------------------

def test_liste_sans_jeton_401(client):
    assert client.get("/api/devis").status_code == 401


def test_liste_jeton_invalide_401(client):
    res = client.get("/api/devis", headers={"Authorization": "Bearer faux.jeton"})
    assert res.status_code == 401


def test_liste_role_non_autorise_403(client):
    assert client.get("/api/devis", headers=auth_header("TECHNICIEN")).status_code == 403


@pytest.mark.parametrize("role", ["ADMINISTRATEUR", "EXPLOITANT"])
def test_liste_roles_autorises(client, role):
    ref = client.post("/api/devis", json=payload()).json()["reference"]

    res = client.get("/api/devis", headers=auth_header(role))

    assert res.status_code == 200
    items = res.json()["demandes"]
    assert [d["reference"] for d in items] == [ref]


def test_renvoyer_email_apres_echec(client, driver):
    client.email_holder["service"] = EmailService(
        driver=FailingDriver(), sender="noreply@onee.test", recipient="devis@onee.test")
    devis_id = client.post("/api/devis", json=payload()).json()["id"]

    client.email_holder["service"] = EmailService(
        driver=driver, sender="noreply@onee.test", recipient="devis@onee.test")
    res = client.post(f"/api/devis/{devis_id}/renvoyer-email", headers=auth_header("ADMINISTRATEUR"))

    assert res.status_code == 200
    assert res.json()["email_status"] == "ENVOYE"
    assert fetch_devis(devis_id)["email_status"] == "ENVOYE"
    assert fetch_devis(devis_id)["email_error"] is None


def test_renvoyer_email_role_non_autorise_403(client):
    devis_id = client.post("/api/devis", json=payload()).json()["id"]
    res = client.post(f"/api/devis/{devis_id}/renvoyer-email", headers=auth_header("DIRECTION"))
    assert res.status_code == 403


def test_marquer_traite(client):
    devis_id = client.post("/api/devis", json=payload()).json()["id"]

    res = client.post(f"/api/devis/{devis_id}/traiter", headers=auth_header("EXPLOITANT"))

    assert res.status_code == 200
    assert fetch_devis(devis_id)["statut"] == "TRAITE"


@pytest.mark.parametrize("action", ["traiter", "renvoyer-email"])
def test_demande_inconnue_404(client, action):
    res = client.post(f"/api/devis/9999/{action}", headers=auth_header("ADMINISTRATEUR"))
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Page publique
# ---------------------------------------------------------------------------

def test_page_formulaire_servie(client):
    res = client.get("/devis")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert 'id="devis-form"' in res.text
    assert 'name="ref_dossier"' in res.text  # honeypot présent
