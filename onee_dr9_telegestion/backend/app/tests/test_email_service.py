"""
Tests unitaires du service e-mail (notification des demandes de devis).
Pilotes interchangeables, sur le modèle de la passerelle SMS (sms_service.py).
"""

import smtplib

import pytest

from backend.app import database
from backend.app.database import init_db, get_db_connection
from backend.app.services.email_service import (
    ConsoleDriver,
    EmailService,
    SmtpDriver,
    build_devis_email,
    build_email_service_from_settings,
)


SENDER = "devis-noreply@onee.test"
RECIPIENT = "service-commercial@onee.test"


def sample_devis(**overrides):
    devis = {
        "id": 7,
        "reference": "DEV-20261210-0007",
        "created_at": "2026-12-10T10:00:00",
        "nom": "Amina Benali",
        "societe": "Société Hydro Nord",
        "email": "amina.benali@example.com",
        "telephone": "+212 6 12 34 56 78",
        "objet": "Installation de dataloggers",
        "secteur": "Secteur Tétouan",
        "description": "Nous souhaitons équiper 4 postes SRM de dataloggers GSM.",
    }
    devis.update(overrides)
    return devis


class RecordingDriver:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)


class FailingDriver:
    def send(self, message):
        raise smtplib.SMTPServerDisconnected("Connexion au relais SMTP perdue")


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_FILE", str(tmp_path / "test_email.db"))
    init_db()


# ---------------------------------------------------------------------------
# Construction du message
# ---------------------------------------------------------------------------

def test_message_adresse_au_service_avec_reply_to_du_demandeur():
    msg = build_devis_email(sample_devis(), sender=SENDER, recipient=RECIPIENT)

    assert msg["To"] == RECIPIENT
    assert msg["From"] == SENDER
    assert msg["Reply-To"] == "amina.benali@example.com"
    assert "DEV-20261210-0007" in msg["Subject"]
    assert "Installation de dataloggers" in msg["Subject"]


def test_corps_texte_contient_tous_les_champs():
    msg = build_devis_email(sample_devis(), sender=SENDER, recipient=RECIPIENT)
    texte = msg.get_body(preferencelist=("plain",)).get_content()

    for valeur in ("Amina Benali", "Société Hydro Nord", "amina.benali@example.com",
                   "+212 6 12 34 56 78", "Secteur Tétouan", "4 postes SRM"):
        assert valeur in texte


def test_injection_en_tete_neutralisee():
    devis = sample_devis(
        nom="Pirate\r\nBcc: victime@example.com",
        objet="Devis\nBcc: autre@example.com",
    )
    msg = build_devis_email(devis, sender=SENDER, recipient=RECIPIENT)

    assert msg["Bcc"] is None
    assert "\n" not in msg["Subject"] and "\r" not in msg["Subject"]
    headers = msg.as_string().split("\n\n", 1)[0].lower()
    assert "\nbcc:" not in headers


def test_partie_html_echappe_le_contenu_utilisateur():
    devis = sample_devis(description="<script>alert('x')</script>")
    msg = build_devis_email(devis, sender=SENDER, recipient=RECIPIENT)
    html = msg.get_body(preferencelist=("html",)).get_content()

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


# ---------------------------------------------------------------------------
# Service : envoi, journalisation, gestion d'échec
# ---------------------------------------------------------------------------

def test_envoi_reussi_journalise_envoye(isolated_db):
    driver = RecordingDriver()
    service = EmailService(driver=driver, sender=SENDER, recipient=RECIPIENT)

    result = service.send_devis_notification(sample_devis())

    assert result["status"] == "ENVOYE"
    assert result["error"] is None
    assert len(driver.sent) == 1

    conn = get_db_connection()
    row = conn.execute("SELECT * FROM email_logs ORDER BY id DESC LIMIT 1;").fetchone()
    conn.close()
    assert row["status"] == "ENVOYE"
    assert row["recipient"] == RECIPIENT
    assert row["devis_id"] == 7


def test_echec_smtp_ne_leve_pas_et_journalise_echec(isolated_db):
    service = EmailService(driver=FailingDriver(), sender=SENDER, recipient=RECIPIENT)

    result = service.send_devis_notification(sample_devis())

    assert result["status"] == "ECHEC"
    assert "SMTP" in result["error"]

    conn = get_db_connection()
    row = conn.execute("SELECT * FROM email_logs ORDER BY id DESC LIMIT 1;").fetchone()
    conn.close()
    assert row["status"] == "ECHEC"
    assert "SMTP" in row["error"]


def test_accuse_reception_envoye_au_demandeur_si_active(isolated_db):
    driver = RecordingDriver()
    service = EmailService(driver=driver, sender=SENDER, recipient=RECIPIENT,
                           accuse_reception=True)

    result = service.send_devis_notification(sample_devis())

    assert result["status"] == "ENVOYE"
    assert [m["To"] for m in driver.sent] == [RECIPIENT, "amina.benali@example.com"]
    assert "DEV-20261210-0007" in driver.sent[1]["Subject"]


def test_pas_d_accuse_reception_par_defaut(isolated_db):
    driver = RecordingDriver()
    EmailService(driver=driver, sender=SENDER, recipient=RECIPIENT).send_devis_notification(sample_devis())
    assert len(driver.sent) == 1


def test_echec_accuse_reception_ne_marque_pas_la_notification_en_echec(isolated_db):
    class FailSecond(RecordingDriver):
        def send(self, message):
            if self.sent:
                raise smtplib.SMTPRecipientsRefused({})
            super().send(message)

    service = EmailService(driver=FailSecond(), sender=SENDER, recipient=RECIPIENT,
                           accuse_reception=True)
    result = service.send_devis_notification(sample_devis())

    assert result["status"] == "ENVOYE"


# ---------------------------------------------------------------------------
# Pilotes
# ---------------------------------------------------------------------------

class FakeSMTP:
    instances = []

    def __init__(self, host, port, timeout=None):
        self.host, self.port, self.timeout = host, port, timeout
        self.calls = []
        FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append(("login", user))

    def send_message(self, message):
        self.calls.append("send_message")


def test_smtp_driver_starttls_login_et_envoi(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    driver = SmtpDriver(host="relais.onee.local", port=587, user="svc-devis",
                        password="secret", starttls=True, timeout=10)

    driver.send(build_devis_email(sample_devis(), sender=SENDER, recipient=RECIPIENT))

    smtp = FakeSMTP.instances[0]
    assert (smtp.host, smtp.port, smtp.timeout) == ("relais.onee.local", 587, 10)
    assert smtp.calls == ["starttls", ("login", "svc-devis"), "send_message"]


def test_smtp_driver_sans_identifiants_ni_tls(monkeypatch):
    FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    driver = SmtpDriver(host="relais.onee.local", port=25, user="", password="",
                        starttls=False)

    driver.send(build_devis_email(sample_devis(), sender=SENDER, recipient=RECIPIENT))

    assert FakeSMTP.instances[0].calls == ["send_message"]


def test_console_driver_conserve_les_messages():
    driver = ConsoleDriver()
    driver.send(build_devis_email(sample_devis(), sender=SENDER, recipient=RECIPIENT))
    assert len(driver.sent) == 1


def test_fabrique_choisit_console_sans_hote_smtp(monkeypatch):
    from backend.app.config import settings
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    assert isinstance(build_email_service_from_settings().driver, ConsoleDriver)


def test_fabrique_choisit_smtp_avec_hote(monkeypatch):
    from backend.app.config import settings
    monkeypatch.setattr(settings, "SMTP_HOST", "relais.onee.local")
    service = build_email_service_from_settings()
    assert isinstance(service.driver, SmtpDriver)
    assert service.driver.host == "relais.onee.local"
