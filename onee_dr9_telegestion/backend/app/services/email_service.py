"""
Service de notification e-mail des demandes de devis en ligne.
Pilotes interchangeables (SMTP relais interne / console), sur le modèle de la
passerelle SMS (sms_service.py). Bibliothèque standard uniquement (On-Premise).
"""

import html
import logging
import re
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any, Callable, Dict, List, Optional, Tuple

from backend.app.config import settings
from backend.app.database import get_db_connection

def _utc_now() -> datetime:
    """Horodatage UTC naïf, au format déjà utilisé par le reste de la base."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


logger = logging.getLogger("onee.devis.email")

_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]+")

FIELD_LABELS = [
    ("reference", "Référence"),
    ("created_at", "Reçue le (UTC)"),
    ("nom", "Nom"),
    ("societe", "Société"),
    ("email", "E-mail"),
    ("telephone", "Téléphone"),
    ("objet", "Objet"),
    ("secteur", "Secteur / site"),
    ("description", "Description"),
]


def _one_line(value: Any) -> str:
    """Supprime CR/LF et caractères de contrôle : empêche l'injection d'en-têtes."""
    return _CONTROL_CHARS.sub(" ", str(value or "")).strip()


def _render_bodies(devis: Dict[str, Any]) -> Tuple[str, str]:
    lines = []
    rows = []
    for key, label in FIELD_LABELS:
        value = devis.get(key) or "—"
        lines.append(f"{label} : {value}")
        rows.append(
            f"<tr><th align='left' style='padding:4px 12px 4px 0'>{html.escape(label)}</th>"
            f"<td style='padding:4px 0;white-space:pre-wrap'>{html.escape(str(value))}</td></tr>"
        )
    text = "Nouvelle demande de devis reçue via le formulaire en ligne.\n\n" + "\n".join(lines) + "\n"
    html_body = (
        "<html><body style='font-family:Arial,sans-serif'>"
        "<h2>Nouvelle demande de devis</h2>"
        f"<table>{''.join(rows)}</table>"
        "</body></html>"
    )
    return text, html_body


def build_devis_email(devis: Dict[str, Any], sender: str, recipient: str) -> EmailMessage:
    """Construit l'e-mail de notification interne pour une demande de devis."""
    msg = EmailMessage()
    msg["From"] = _one_line(sender)
    msg["To"] = _one_line(recipient)
    reply_to = _one_line(devis.get("email"))
    if reply_to:
        msg["Reply-To"] = reply_to
    msg["Subject"] = _one_line(
        f"[Devis {devis.get('reference', '')}] {devis.get('objet', '')} - {devis.get('nom', '')}"
    )
    text, html_body = _render_bodies(devis)
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    return msg


def build_accuse_reception_email(devis: Dict[str, Any], sender: str) -> EmailMessage:
    """Accusé de réception envoyé au demandeur (optionnel)."""
    msg = EmailMessage()
    msg["From"] = _one_line(sender)
    msg["To"] = _one_line(devis.get("email"))
    msg["Subject"] = _one_line(f"Votre demande de devis {devis.get('reference', '')} a bien été reçue")
    msg.set_content(
        f"Bonjour {_one_line(devis.get('nom'))},\n\n"
        f"Nous avons bien reçu votre demande de devis « {_one_line(devis.get('objet'))} ».\n"
        f"Référence : {devis.get('reference', '')}\n\n"
        "Nos équipes reviendront vers vous dans les meilleurs délais.\n\n"
        "ONEE - Branche Eau, DR9\n"
        "(Message automatique, merci de ne pas y répondre.)\n"
    )
    return msg


class ConsoleDriver:
    """Pilote de développement : n'envoie rien, journalise et conserve les messages."""

    def __init__(self):
        self.sent: List[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.sent.append(message)
        logger.info("[EMAIL-CONSOLE] To=%s Subject=%s", message["To"], message["Subject"])


class SmtpDriver:
    """Pilote SMTP vers le relais de messagerie interne (STARTTLS optionnel)."""

    def __init__(self, host: str, port: int = 587, user: str = "", password: str = "",
                 starttls: bool = True, timeout: int = 10):
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.starttls = starttls
        self.timeout = timeout

    def send(self, message: EmailMessage) -> None:
        with smtplib.SMTP(self.host, self.port, timeout=self.timeout) as smtp:
            if self.starttls:
                smtp.starttls(context=ssl.create_default_context())
            if self.user:
                smtp.login(self.user, self.password)
            smtp.send_message(message)


class EmailService:
    def __init__(self, driver, sender: str, recipient: str, accuse_reception: bool = False):
        self.driver = driver
        self.sender = sender
        self.recipient = recipient
        self.accuse_reception = accuse_reception

    def _deliver(self, build: Callable[[], EmailMessage], devis_id: Optional[int], kind: str,
                 fallback_recipient: str) -> Optional[str]:
        """Construit, envoie et journalise un message. Retourne l'erreur éventuelle (jamais levée).

        Toute erreur (configuration d'adresse invalide, bogue du pilote, réseau) est
        convertie en statut ECHEC : la demande ne doit jamais rester bloquée en EN_ATTENTE.
        """
        error = None
        recipient, subject = fallback_recipient, ""
        try:
            message = build()
            recipient, subject = str(message["To"]), str(message["Subject"])
            self.driver.send(message)
        except Exception as exc:  # noqa: BLE001 - toute erreur doit aboutir à un statut ECHEC journalisé
            error = f"{type(exc).__name__}: {exc}"
            logger.error("[EMAIL] Échec d'envoi %s (devis %s) : %s", kind, devis_id, error)

        try:
            conn = get_db_connection()
            try:
                conn.execute(
                    """
                    INSERT INTO email_logs (timestamp, devis_id, recipient, subject, kind, status, error)
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (_utc_now().isoformat(), devis_id, recipient, subject,
                     kind, "ECHEC" if error else "ENVOYE", error),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:  # noqa: BLE001 - le journal ne doit pas masquer le statut d'envoi
            logger.exception("[EMAIL] Impossible de journaliser l'envoi %s (devis %s)", kind, devis_id)
        return error

    def send_devis_notification(self, devis: Dict[str, Any]) -> Dict[str, Any]:
        """Notifie le service interne ; le statut retourné ne dépend que de cette notification."""
        devis_id = devis.get("id")
        error = self._deliver(lambda: build_devis_email(devis, self.sender, self.recipient),
                              devis_id, "NOTIFICATION", self.recipient)

        if self.accuse_reception and devis.get("email"):
            self._deliver(lambda: build_accuse_reception_email(devis, self.sender),
                          devis_id, "ACCUSE_RECEPTION", str(devis.get("email")))

        return {"status": "ECHEC" if error else "ENVOYE", "error": error}


def build_email_service_from_settings() -> EmailService:
    if settings.SMTP_HOST:
        driver = SmtpDriver(
            host=settings.SMTP_HOST,
            port=settings.SMTP_PORT,
            user=settings.SMTP_USER,
            password=settings.SMTP_PASSWORD,
            starttls=settings.SMTP_STARTTLS,
            timeout=settings.SMTP_TIMEOUT_SECONDS,
        )
    else:
        driver = ConsoleDriver()
    return EmailService(
        driver=driver,
        sender=settings.DEVIS_FROM,
        recipient=settings.DEVIS_TO,
        accuse_reception=settings.DEVIS_ACCUSE_RECEPTION,
    )
