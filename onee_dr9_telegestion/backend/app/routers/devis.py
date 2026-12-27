"""
Router Demandes de devis en ligne.
Formulaire public (POST /api/devis) + notification e-mail à chaque demande,
back-office réservé aux profils ADMINISTRATEUR / EXPLOITANT.
"""

import ipaddress
import logging
import re
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.config import settings
from backend.app.database import get_db_connection
from backend.app.security import log_audit, verify_access_token
from backend.app.services.email_service import EmailService, build_email_service_from_settings

def _utc_now() -> datetime:
    """Horodatage UTC naïf, au format déjà utilisé par le reste de la base."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


logger = logging.getLogger("onee.devis")

router = APIRouter(prefix="/api/devis", tags=["Demandes de devis"])

ROLES_BACK_OFFICE = {"ADMINISTRATEUR", "EXPLOITANT"}
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[+0-9 ().-]{6,25}$")
CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")
# Texte multiligne : retours à la ligne et tabulations admis, autres caractères de contrôle refusés.
MULTILINE_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


# =========================================================================
# Limitation de débit (mémoire, par adresse IP)
# =========================================================================
class RateLimiter:
    """Fenêtre glissante par clé (IP). Les clés inactives sont purgées périodiquement."""

    def __init__(self):
        self._hits: Dict[str, deque] = {}
        self._lock = threading.Lock()
        self._last_sweep = None

    def _sweep(self, now: float, window_seconds: int) -> None:
        for key in [k for k, hits in self._hits.items() if not hits or now - hits[-1] >= window_seconds]:
            del self._hits[key]
        self._last_sweep = now

    def allow(self, key: str, limit: int, window_seconds: int, now: Optional[float] = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            if self._last_sweep is None:
                self._last_sweep = now
            elif now - self._last_sweep >= window_seconds:
                self._sweep(now, window_seconds)

            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= window_seconds:
                hits.popleft()
            if len(hits) >= limit:
                return False
            hits.append(now)
            return True

    def tracked_keys(self) -> int:
        with self._lock:
            return len(self._hits)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
            self._last_sweep = None


rate_limiter = RateLimiter()


def _trusted_proxies() -> set:
    return {p.strip() for p in settings.DEVIS_TRUSTED_PROXIES.split(",") if p.strip()}


def _valid_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False


def client_ip(request: Request) -> str:
    """IP du client. X-Forwarded-For n'est lu que si la connexion vient d'un proxy de confiance
    (DEVIS_TRUSTED_PROXIES) : sinon l'en-tête est falsifiable et ignoré. La liste est lue de droite
    à gauche en sautant les proxys de confiance ; une valeur invalide retombe sur l'IP du pair."""
    peer = request.client.host if request.client else "inconnue"
    trusted = _trusted_proxies()
    if peer not in trusted:
        return peer
    forwarded = [ip.strip() for ip in request.headers.get("x-forwarded-for", "").split(",") if ip.strip()]
    for candidate in reversed(forwarded):
        if candidate in trusted:
            continue
        return candidate if _valid_ip(candidate) else peer
    return peer


# =========================================================================
# Modèle de saisie
# =========================================================================
class DevisCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    nom: str = Field(min_length=2, max_length=120)
    societe: Optional[str] = Field(None, max_length=160)
    email: str = Field(max_length=254)
    telephone: Optional[str] = Field(None, max_length=25)
    objet: str = Field(min_length=3, max_length=150)
    secteur: Optional[str] = Field(None, max_length=80)
    description: str = Field(min_length=10, max_length=5000)
    consentement: bool
    # Champ piège : invisible pour un humain, nom choisi pour ne pas être autorempli par les navigateurs.
    ref_dossier: Optional[str] = Field(None, max_length=500)

    @field_validator("societe", "telephone", "secteur", "ref_dossier", mode="before")
    @classmethod
    def vide_vers_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("nom", "societe", "email", "telephone", "objet", "secteur")
    @classmethod
    def une_seule_ligne(cls, v):
        if v is not None and CONTROL_RE.search(v):
            raise ValueError("caractères de contrôle ou retours à la ligne interdits")
        return v

    @field_validator("description")
    @classmethod
    def description_sans_controle(cls, v):
        if MULTILINE_CONTROL_RE.search(v):
            raise ValueError("caractères de contrôle interdits dans la description")
        return v

    @field_validator("email")
    @classmethod
    def email_valide(cls, v):
        if not EMAIL_RE.fullmatch(v):
            raise ValueError("adresse e-mail invalide")
        return v

    @field_validator("telephone")
    @classmethod
    def telephone_valide(cls, v):
        if v is not None and not PHONE_RE.fullmatch(v):
            raise ValueError("numéro de téléphone invalide")
        return v

    @field_validator("consentement")
    @classmethod
    def consentement_requis(cls, v):
        if v is not True:
            raise ValueError("le consentement au traitement des données (Loi 09-08) est requis")
        return v


# =========================================================================
# Dépendances
# =========================================================================
def get_email_service() -> EmailService:
    return build_email_service_from_settings()


def require_back_office(authorization: Optional[str] = Header(None)) -> Dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Session expirée ou absente.")
    payload = verify_access_token(authorization[len("Bearer "):])
    if not payload:
        raise HTTPException(status_code=401, detail="Jeton de session invalide.")
    if payload.get("role") not in ROLES_BACK_OFFICE:
        raise HTTPException(status_code=403, detail="Profil non autorisé à consulter les demandes de devis.")
    return payload


def _fetch_devis(devis_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM devis_requests WHERE id = ?;", (devis_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def _notify_and_record(devis_id: int, service: EmailService) -> Dict[str, Any]:
    devis = _fetch_devis(devis_id)
    result = service.send_devis_notification(devis)
    conn = get_db_connection()
    conn.execute("UPDATE devis_requests SET email_status = ?, email_error = ? WHERE id = ?;",
                 (result["status"], result["error"], devis_id))
    conn.commit()
    conn.close()
    return result


# =========================================================================
# Formulaire public
# =========================================================================
@router.post("", status_code=201)
def creer_demande_devis(
    data: DevisCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    service: EmailService = Depends(get_email_service),
):
    ip = client_ip(request)
    if not rate_limiter.allow(ip, settings.DEVIS_RATE_LIMIT, settings.DEVIS_RATE_WINDOW_SECONDS):
        raise HTTPException(status_code=429, detail="Trop de demandes. Merci de réessayer plus tard.")

    message = "Votre demande de devis a bien été enregistrée."
    if data.ref_dossier:
        # Robot détecté : réponse identique, rien n'est enregistré ni envoyé. Journalisé pour
        # repérer d'éventuels faux positifs (champ rempli par un vrai visiteur).
        logger.warning("[DEVIS] Demande ignorée : champ piège rempli (ip=%s)", ip)
        return {"id": None, "reference": None, "message": message}

    now = _utc_now()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO devis_requests (created_at, nom, societe, email, telephone, objet, secteur,
                                    description, ip_address)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """,
        (now.isoformat(timespec="seconds"), data.nom, data.societe, data.email, data.telephone,
         data.objet, data.secteur, data.description, ip),
    )
    devis_id = cursor.lastrowid
    reference = f"DEV-{now:%Y%m%d}-{devis_id:04d}"
    cursor.execute("UPDATE devis_requests SET reference = ? WHERE id = ?;", (reference, devis_id))
    conn.commit()
    conn.close()

    log_audit("public", "VISITEUR", ip, "DEMANDE_DEVIS", "DEVIS", "SUCCES", reference)
    background_tasks.add_task(_notify_and_record, devis_id, service)

    return {"id": devis_id, "reference": reference, "message": message}


# =========================================================================
# Back-office
# =========================================================================
@router.get("")
def lister_demandes_devis(
    statut: Optional[str] = Query(None, pattern="^(NOUVEAU|TRAITE)$"),
    limit: int = Query(50, ge=1, le=200),
    user: Dict[str, Any] = Depends(require_back_office),
):
    conn = get_db_connection()
    if statut:
        rows = conn.execute("SELECT * FROM devis_requests WHERE statut = ? ORDER BY id DESC LIMIT ?;",
                            (statut, limit)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM devis_requests ORDER BY id DESC LIMIT ?;", (limit,)).fetchall()
    conn.close()
    demandes = [dict(r) for r in rows]
    return {"total": len(demandes), "demandes": demandes}


@router.post("/{devis_id}/renvoyer-email")
def renvoyer_email_devis(
    devis_id: int,
    request: Request,
    user: Dict[str, Any] = Depends(require_back_office),
    service: EmailService = Depends(get_email_service),
):
    if not _fetch_devis(devis_id):
        raise HTTPException(status_code=404, detail="Demande de devis introuvable.")
    result = _notify_and_record(devis_id, service)
    log_audit(user.get("sub", "?"), user.get("role", "?"), client_ip(request), "RENVOI_EMAIL_DEVIS", "DEVIS",
              "SUCCES" if result["status"] == "ENVOYE" else "ECHEC", f"devis_id={devis_id}")
    return {"id": devis_id, "email_status": result["status"], "email_error": result["error"]}


@router.post("/{devis_id}/traiter")
def traiter_demande_devis(devis_id: int, request: Request,
                          user: Dict[str, Any] = Depends(require_back_office)):
    if not _fetch_devis(devis_id):
        raise HTTPException(status_code=404, detail="Demande de devis introuvable.")
    conn = get_db_connection()
    conn.execute("UPDATE devis_requests SET statut = 'TRAITE' WHERE id = ?;", (devis_id,))
    conn.commit()
    conn.close()
    log_audit(user.get("sub", "?"), user.get("role", "?"), client_ip(request), "TRAITEMENT_DEVIS", "DEVIS",
              "SUCCES", f"devis_id={devis_id}")
    return {"id": devis_id, "statut": "TRAITE"}
