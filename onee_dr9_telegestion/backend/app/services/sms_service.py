"""
Passerelle SMS simulée avec pilote modem GSM / commandes AT interchangeables.
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences du Module M6 du CPS.
"""

from datetime import datetime
from typing import Dict, Any, Optional
from backend.app.database import get_db_connection

class GsmModemDriver:
    """Pilote de communication matériel GSM (commandes AT standard 3GPP)."""
    def __init__(self, port: str = "COM3", baudrate: int = 115200):
        self.port = port
        self.baudrate = baudrate
        self.is_connected = False

    def send_at_command(self, cmd: str) -> str:
        # Simulation d'interaction avec le modem matériel GSM/4G
        if "AT" in cmd and "CMGS" in cmd:
            return "+CMGS: 142\r\n\r\nOK"
        if "AT+CSQ" in cmd:
            return "+CSQ: 28,99\r\n\r\nOK"
        return "OK"

class SmsGatewayService:
    def __init__(self):
        self.modem = GsmModemDriver()

    def send_instant_alarm_sms(
        self,
        recipient_name: str,
        phone_number: str,
        sector: str,
        message: str,
        trigger_alarm_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Émet un SMS d'alarme instantanée (datalogger secteur / supervision)."""
        now_iso = datetime.utcnow().isoformat()
        
        # Envoi via le pilote matériel (commandes AT simulées ou réelles)
        at_resp = self.modem.send_at_command(f'AT+CMGS="{phone_number}"')
        
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO sms_logs (timestamp, recipient_name, phone_number, sector, message, trigger_alarm_id, status, modem_at_response)
        VALUES (?, ?, ?, ?, ?, ?, 'ENVOYE', ?);
        """, (now_iso, recipient_name, phone_number, sector, message, trigger_alarm_id, at_resp))
        sms_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {
            "sms_id": sms_id,
            "timestamp": now_iso,
            "recipient_name": recipient_name,
            "phone_number": phone_number,
            "sector": sector,
            "message": message,
            "status": "ENVOYE",
            "modem_response": at_resp
        }

sms_gateway = SmsGatewayService()
