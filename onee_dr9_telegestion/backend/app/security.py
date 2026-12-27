"""
Sécurité, Chiffrement, TOTP 2FA et Journal d'Audit Inviolable.
Conforme aux exigences DGSSI, Loi 09-08 et Marché N° 88/DR9/C/I/2026.
"""

import hashlib
import hmac
import base64
import time
import os
import json
import threading
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
from backend.app.config import settings
from backend.app.database import get_db_connection

# Fallback pyotp si non installé
try:
    import pyotp
    HAS_PYOTP = True
except ImportError:
    HAS_PYOTP = False

# Hachage de mot de passe sécurisé (PBKDF2-HMAC-SHA256 avec sel aléatoire)
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return f"{salt.hex()}${key.hex()}"

def verify_password(stored_hash: str, provided_password: str) -> bool:
    try:
        salt_hex, key_hex = stored_hash.split('$')
        salt = bytes.fromhex(salt_hex)
        key = hashlib.pbkdf2_hmac('sha256', provided_password.encode('utf-8'), salt, 100000)
        return hmac.compare_digest(key.hex(), key_hex)
    except Exception:
        return False

# Gestion TOTP 2FA (RFC 6238)
def generate_totp_secret() -> str:
    if HAS_PYOTP:
        return pyotp.random_base32()
    # Fallback standard base32
    return base64.b32encode(os.urandom(10)).decode('utf-8').replace('=', '')

def verify_totp(secret: str, token: str) -> bool:
    token = str(token).strip()
    if HAS_PYOTP:
        totp = pyotp.TOTP(secret)
        return totp.verify(token, valid_window=1)
    
    # Pure Python RFC 6238 implementation
    try:
        current_time = int(time.time() // 30)
        for offset in (-1, 0, 1):
            t = current_time + offset
            secret_bytes = base64.b32decode(secret + '=' * ((8 - len(secret) % 8) % 8), casefold=True)
            msg = t.to_bytes(8, byteorder='big')
            hmac_hash = hmac.new(secret_bytes, msg, hashlib.sha1).digest()
            offset_idx = hmac_hash[-1] & 0x0F
            code = (int.from_bytes(hmac_hash[offset_idx:offset_idx + 4], byteorder='big') & 0x7FFFFFFF) % 1000000
            if f"{code:06d}" == token:
                return True
        return False
    except Exception:
        return False

def get_totp_uri(secret: str, username: str) -> str:
    return f"otpauth://totp/ONEE_DR9:{username}?secret={secret}&issuer=ONEE_DR9_SCADA"

# Gestion des jetons de session (Signés HMAC-SHA256)
def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire.isoformat()})
    payload_json = json.dumps(to_encode, sort_keys=True)
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode('utf-8')).decode('utf-8').rstrip('=')
    signature = hmac.new(settings.SECRET_KEY.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{signature}"

def verify_access_token(token: str) -> Optional[dict]:
    try:
        parts = token.split('.')
        if len(parts) != 2:
            return None
        payload_b64, signature = parts
        expected_sig = hmac.new(settings.SECRET_KEY.encode('utf-8'), payload_b64.encode('utf-8'), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected_sig):
            return None
        padding = '=' * ((4 - len(payload_b64) % 4) % 4)
        payload_json = base64.urlsafe_b64decode(payload_b64 + padding).decode('utf-8')
        data = json.loads(payload_json)
        exp = datetime.fromisoformat(data.get("exp"))
        if datetime.utcnow() > exp:
            return None
        return data
    except Exception:
        return None

# Journal d'Audit Inviolable avec chaînage cryptographique SHA-256 (Loi 09-08 / DGSSI)
_AUDIT_LOCK = threading.Lock()

def log_audit(username: str, role: str, ip: str, action: str, module: str, status: str, details: str = ""):
    # Lecture du dernier hash + insertion atomiques : sans cela, deux écritures
    # concurrentes reprennent le même prev_hash et rompent la chaîne.
    # Verrou de processus (threads) + BEGIN IMMEDIATE (plusieurs processus/workers).
    with _AUDIT_LOCK:
        conn = get_db_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            # Récupérer le hash du dernier enregistrement
            cursor.execute("SELECT current_hash FROM audit_log ORDER BY id DESC LIMIT 1;")
            last_row = cursor.fetchone()
            prev_hash = last_row["current_hash"] if last_row else "0000000000000000000000000000000000000000000000000000000000000000"

            now_iso = datetime.utcnow().isoformat()
            raw_payload = f"{prev_hash}|{now_iso}|{username}|{role}|{ip}|{action}|{module}|{status}|{details}"
            current_hash = hashlib.sha256(raw_payload.encode('utf-8')).hexdigest()

            cursor.execute("""
            INSERT INTO audit_log (timestamp, username, role, ip_address, action, module, status, details, prev_hash, current_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (now_iso, username, role, ip, action, module, status, details, prev_hash, current_hash))

            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

def verify_audit_log_integrity() -> Tuple[bool, int, str]:
    """Vérifie l'intégrité de la chaîne cryptographique du journal d'audit."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM audit_log ORDER BY id ASC;")
    rows = cursor.fetchall()
    conn.close()
    
    expected_prev = "0000000000000000000000000000000000000000000000000000000000000000"
    for r in rows:
        if r["prev_hash"] != expected_prev:
            return False, r["id"], f"Rupture de chaîne au log ID {r['id']}: prev_hash attendu {expected_prev}, trouvé {r['prev_hash']}"
        raw = f"{r['prev_hash']}|{r['timestamp']}|{r['username']}|{r['role']}|{r['ip_address']}|{r['action']}|{r['module']}|{r['status']}|{r['details']}"
        recalculated = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        if recalculated != r["current_hash"]:
            return False, r["id"], f"Altération détectée au log ID {r['id']}: hash falsifié"
        expected_prev = r["current_hash"]
        
    return True, len(rows), "Intégrité cryptographique 100% vérifiée (aucune altération détectée)"
