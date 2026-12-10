"""
Service de double transmission simultanée et moteur de réconciliation.
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences Section 3 du CPS.
"""

from datetime import datetime
import json
import sqlite3
from typing import Dict, Any, Optional
from backend.app.database import get_db_connection

class DoubleIngestionService:
    def __init__(self):
        # Buffers temporaires simulant les deux frontaux réseau distincts
        self.buffer_secteur: Dict[str, Dict[str, Any]] = {}
        self.buffer_dr9: Dict[str, Dict[str, Any]] = {}

    def receive_packet_secteur(self, packet: Dict[str, Any]) -> Dict[str, Any]:
        """Réception d'une trame par le Frontal Secteur local."""
        site_id = packet["site_id"]
        ts = packet["timestamp"]
        key = f"{site_id}_{ts}"
        
        packet["rx_secteur_time"] = datetime.utcnow().isoformat()
        self.buffer_secteur[key] = packet
        return self._reconcile_key(key)

    def receive_packet_dr9(self, packet: Dict[str, Any]) -> Dict[str, Any]:
        """Réception d'une trame par le Frontal Centralisé DR9 Tanger."""
        site_id = packet["site_id"]
        ts = packet["timestamp"]
        key = f"{site_id}_{ts}"
        
        packet["rx_dr9_time"] = datetime.utcnow().isoformat()
        self.buffer_dr9[key] = packet
        return self._reconcile_key(key)

    def _reconcile_key(self, key: str) -> Dict[str, Any]:
        """Moteur d'appariement et réconciliation des flux."""
        has_sec = key in self.buffer_secteur
        has_dr9 = key in self.buffer_dr9
        
        sec_pkt = self.buffer_secteur.get(key)
        dr9_pkt = self.buffer_dr9.get(key)

        ref_pkt = sec_pkt or dr9_pkt
        site_id = ref_pkt["site_id"]
        packet_time = ref_pkt["timestamp"]

        status = "EN_ATTENTE"
        time_delta_ms = 0
        flow_sec = sec_pkt.get("flow_rate") if sec_pkt else None
        flow_dr9 = dr9_pkt.get("flow_rate") if dr9_pkt else None

        if has_sec and has_dr9:
            # Calcul de l'écart de latence de transmission
            t_sec = datetime.fromisoformat(sec_pkt["rx_secteur_time"])
            t_dr9 = datetime.fromisoformat(dr9_pkt["rx_dr9_time"])
            time_delta_ms = int(abs((t_dr9 - t_sec).total_seconds() * 1000))

            # Vérification de l'intégrité des mesures (débit)
            if abs(flow_sec - flow_dr9) < 0.01:
                status = "PARFAIT"
            else:
                status = "ECART_VALEUR"

            # Enregistrement dans la table de télémesure consolidée
            self._save_telemetrie(ref_pkt, source="RECONCILED")
        elif has_sec and not has_dr9:
            status = "PERTE_DR9"
            self._save_telemetrie(ref_pkt, source="SECTEUR")
        elif has_dr9 and not has_sec:
            status = "PERTE_SECTEUR"
            self._save_telemetrie(ref_pkt, source="DR9")

        # Enregistrement dans l'historique de réconciliation
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO reconciliation_log (
            packet_time, site_id, secteur_received, secteur_time,
            dr9_received, dr9_time, time_delta_ms, flow_secteur, flow_dr9, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            packet_time, site_id, 1 if has_sec else 0,
            sec_pkt.get("rx_secteur_time") if sec_pkt else None,
            1 if has_dr9 else 0,
            dr9_pkt.get("rx_dr9_time") if dr9_pkt else None,
            time_delta_ms, flow_sec, flow_dr9, status
        ))
        conn.commit()
        conn.close()

        return {
            "key": key,
            "site_id": site_id,
            "status": status,
            "has_secteur": has_sec,
            "has_dr9": has_dr9,
            "time_delta_ms": time_delta_ms
        }

    def _save_telemetrie(self, pkt: Dict[str, Any], source: str):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO telemetrie (
            site_id, timestamp, flow_rate, total_index, pressure,
            turbidity, chlorine, battery_level, gsm_csq, status, source
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            pkt["site_id"], pkt["timestamp"], pkt["flow_rate"],
            pkt["total_index"], pkt["pressure"], pkt.get("turbidity", 0.0),
            pkt.get("chlorine", 0.0), pkt.get("battery_level", 100.0),
            pkt.get("gsm_csq", 28), pkt.get("status", "OK"), source
        ))
        
        # Mettre à jour l'état du site
        cursor.execute("""
        UPDATE sites SET
            last_seen = ?,
            battery_level = ?,
            gsm_csq = ?,
            comm_status = 'ONLINE'
        WHERE id = ?;
        """, (pkt["timestamp"], pkt.get("battery_level", 100.0), pkt.get("gsm_csq", 28), pkt["site_id"]))
        
        conn.commit()
        conn.close()

double_ingestion = DoubleIngestionService()
