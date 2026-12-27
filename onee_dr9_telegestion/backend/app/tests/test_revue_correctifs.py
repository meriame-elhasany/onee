"""
Tests de non-régression des problèmes relevés par la revue de code du formulaire de devis.
"""

import logging
import threading

import pytest

from backend.app import database
from backend.app.config import settings
from backend.app.database import get_db_connection, init_db
from backend.app.routers.devis import RateLimiter
from backend.app.security import log_audit, verify_audit_log_integrity
from backend.app.services import email_service as email_module
from backend.app.services.email_service import EmailService
# Fixtures et utilitaires partagés avec les tests de l'API devis
from backend.app.tests.test_devis import auth_header, client, driver, fetch_devis, payload  # noqa: F401


class BrokenDriver:
    """Pilote qui lève une erreur inattendue (ni SMTP ni réseau)."""

    def send(self, message):
        raise RuntimeError("bogue inattendu du pilote")


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_FILE", str(tmp_path / "revue.db"))
    init_db()


def count_devis():
    conn = get_db_connection()
    n = conn.execute("SELECT COUNT(*) AS n FROM devis_requests;").fetchone()["n"]
    conn.close()
    return n


def last_audit(action):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM audit_log WHERE action = ? ORDER BY id DESC LIMIT 1;", (action,)).fetchone()
    conn.close()
    return row


# ---------------------------------------------------------------------------
# 1. Écritures d'audit concurrentes : la chaîne de hachage reste intacte
# ---------------------------------------------------------------------------

def test_log_audit_concurrent_garde_la_chaine_intacte(isolated_db):
    threads_count, per_thread = 16, 10
    barrier = threading.Barrier(threads_count)

    def worker(i):
        barrier.wait()
        for j in range(per_thread):
            log_audit("public", "VISITEUR", "203.0.113.9", "DEMANDE_DEVIS", "DEVIS", "SUCCES", f"{i}-{j}")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(threads_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    ok, count, message = verify_audit_log_integrity()
    assert ok, message
    assert count == threads_count * per_thread


# ---------------------------------------------------------------------------
# 2. IP client derrière un reverse proxy de confiance
# ---------------------------------------------------------------------------

def test_proxy_de_confiance_limite_par_ip_reelle(client, monkeypatch):
    monkeypatch.setattr(settings, "DEVIS_TRUSTED_PROXIES", "testclient")
    monkeypatch.setattr(settings, "DEVIS_RATE_LIMIT", 2)
    visiteur_a = {"X-Forwarded-For": "203.0.113.1"}

    assert client.post("/api/devis", json=payload(), headers=visiteur_a).status_code == 201
    assert client.post("/api/devis", json=payload(), headers=visiteur_a).status_code == 201
    assert client.post("/api/devis", json=payload(), headers=visiteur_a).status_code == 429

    res = client.post("/api/devis", json=payload(), headers={"X-Forwarded-For": "203.0.113.2"})
    assert res.status_code == 201
    assert fetch_devis(res.json()["id"])["ip_address"] == "203.0.113.2"


def test_x_forwarded_for_ignore_sans_proxy_de_confiance(client, monkeypatch):
    monkeypatch.setattr(settings, "DEVIS_TRUSTED_PROXIES", "")
    monkeypatch.setattr(settings, "DEVIS_RATE_LIMIT", 2)

    for ip in ("203.0.113.1", "203.0.113.2"):
        assert client.post("/api/devis", json=payload(), headers={"X-Forwarded-For": ip}).status_code == 201
    res = client.post("/api/devis", json=payload(), headers={"X-Forwarded-For": "203.0.113.3"})
    assert res.status_code == 429  # l'en-tête falsifiable ne contourne pas la limite


def test_x_forwarded_for_invalide_retombe_sur_ip_du_proxy(client, monkeypatch):
    monkeypatch.setattr(settings, "DEVIS_TRUSTED_PROXIES", "testclient")
    res = client.post("/api/devis", json=payload(), headers={"X-Forwarded-For": "pas-une-ip"})
    assert res.status_code == 201
    assert fetch_devis(res.json()["id"])["ip_address"] == "testclient"


# ---------------------------------------------------------------------------
# 3. Le limiteur de débit purge les IP inactives
# ---------------------------------------------------------------------------

def test_rate_limiter_purge_les_ip_expirees():
    limiter = RateLimiter()
    for i in range(500):
        limiter.allow(f"10.0.{i // 256}.{i % 256}", 5, 600, now=0.0)
    assert limiter.tracked_keys() == 500

    limiter.allow("198.51.100.1", 5, 600, now=601.0)

    assert limiter.tracked_keys() == 1


def test_rate_limiter_conserve_les_ip_encore_actives():
    limiter = RateLimiter()
    limiter.allow("10.0.0.1", 1, 600, now=0.0)
    limiter.allow("10.0.0.2", 1, 600, now=500.0)
    limiter.allow("10.0.0.3", 1, 600, now=700.0)

    assert limiter.tracked_keys() == 2
    assert limiter.allow("10.0.0.2", 1, 600, now=701.0) is False


# ---------------------------------------------------------------------------
# 4. Erreur hors SMTP : la demande passe en ECHEC, jamais bloquée en EN_ATTENTE
# ---------------------------------------------------------------------------

def test_erreur_inattendue_du_pilote_journalisee_en_echec(isolated_db):
    service = EmailService(driver=BrokenDriver(), sender="noreply@onee.test", recipient="devis@onee.test")
    result = service.send_devis_notification({"id": 1, "reference": "DEV-1", "email": "a@example.com"})

    assert result["status"] == "ECHEC"
    assert "RuntimeError" in result["error"]


def test_erreur_de_construction_du_message_journalisee_en_echec(isolated_db, monkeypatch):
    def boom(*args, **kwargs):
        raise ValueError("adresse de configuration invalide")

    monkeypatch.setattr(email_module, "build_devis_email", boom)
    service = EmailService(driver=BrokenDriver(), sender="noreply@onee.test", recipient="devis@onee.test")
    result = service.send_devis_notification({"id": 1, "reference": "DEV-1"})

    assert result["status"] == "ECHEC"
    assert "ValueError" in result["error"]


def test_api_erreur_inattendue_marque_la_demande_en_echec(client):
    client.email_holder["service"] = EmailService(
        driver=BrokenDriver(), sender="noreply@onee.test", recipient="devis@onee.test")

    res = client.post("/api/devis", json=payload())

    assert res.status_code == 201
    row = fetch_devis(res.json()["id"])
    assert row["email_status"] == "ECHEC"
    assert "RuntimeError" in row["email_error"]


def test_renvoi_avec_erreur_inattendue_repond_200_echec(client):
    client.email_holder["service"] = EmailService(
        driver=BrokenDriver(), sender="noreply@onee.test", recipient="devis@onee.test")
    devis_id = client.post("/api/devis", json=payload()).json()["id"]

    res = client.post(f"/api/devis/{devis_id}/renvoyer-email", headers=auth_header("ADMINISTRATEUR"))

    assert res.status_code == 200
    assert res.json()["email_status"] == "ECHEC"


# ---------------------------------------------------------------------------
# 5. Champ piège : nom peu sujet à l'autoremplissage, rejets journalisés
# ---------------------------------------------------------------------------

def test_champ_piege_journalise_le_rejet(client, driver, caplog):
    with caplog.at_level(logging.WARNING, logger="onee.devis"):
        res = client.post("/api/devis", json=payload(ref_dossier="rempli-par-un-robot"))

    assert res.status_code == 201
    assert count_devis() == 0
    assert driver.sent == []
    assert any("champ piège" in r.getMessage() for r in caplog.records)


def test_page_utilise_un_champ_piege_non_autoremplissable(client):
    html = client.get("/devis").text
    assert 'name="ref_dossier"' in html
    assert 'name="site_web"' not in html
    assert 'autocomplete="off"' in html


# ---------------------------------------------------------------------------
# 6. Journal d'audit back-office : IP réelle de l'agent
# ---------------------------------------------------------------------------

def test_audit_traitement_enregistre_ip_reelle(client):
    devis_id = client.post("/api/devis", json=payload()).json()["id"]
    client.post(f"/api/devis/{devis_id}/traiter", headers=auth_header("EXPLOITANT"))
    assert last_audit("TRAITEMENT_DEVIS")["ip_address"] == "testclient"


def test_audit_renvoi_enregistre_ip_reelle(client):
    devis_id = client.post("/api/devis", json=payload()).json()["id"]
    client.post(f"/api/devis/{devis_id}/renvoyer-email", headers=auth_header("ADMINISTRATEUR"))
    assert last_audit("RENVOI_EMAIL_DEVIS")["ip_address"] == "testclient"


# ---------------------------------------------------------------------------
# 7. Description : caractères de contrôle refusés, retours à la ligne acceptés
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("controle", ["\x00", "\x1b[31m", "\x07", "\x7f"])
def test_description_caracteres_de_controle_refuses(client, controle):
    res = client.post("/api/devis", json=payload(description=f"Besoin de compteurs {controle} urgent"))
    assert res.status_code == 422
    assert count_devis() == 0


def test_description_multiligne_acceptee(client):
    res = client.post("/api/devis", json=payload(description="Ligne 1\r\nLigne 2\n\tdétail"))
    assert res.status_code == 201
