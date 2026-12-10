"""
Router du Simulateur de Dataloggers et Console d'Injection d'Anomalies (Section 8 CPS).
Permet d'injecter en 1 clic des incidents pour la soutenance du Marché 88/DR9/C/I/2026.
"""

from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
from backend.app.database import get_db_connection
from backend.app.services.anomaly_detector import anomaly_detector
from backend.app.services.double_ingestion import double_ingestion
from backend.app.security import log_audit

router = APIRouter(prefix="/api/simulateur", tags=["Simulateur & Injection Soutenance"])

class IncidentInjectionRequest(BaseModel):
    site_id: int
    incident_type: str # 'FUITE', 'CASSE', 'INDEX_RECULE', 'FRAUDE_COFFRET', 'PERTE_GSM', 'PILE_FAIBLE', 'SEUIL_QUALITE', 'PANNE_FRONTAL', 'RESET_NOMINAL'

@router.post("/injecter-incident")
def injecter_incident(req: IncidentInjectionRequest):
    """Déclenche immédiatement une anomalie sur un poste pour démonstration."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM sites WHERE id = ?;", (req.site_id,))
    site = cursor.fetchone()
    if not site:
        conn.close()
        raise HTTPException(status_code=404, detail="Site introuvable.")

    cursor.execute("SELECT * FROM telemetrie WHERE site_id = ? ORDER BY id DESC LIMIT 1;", (req.site_id,))
    last_tel = cursor.fetchone()
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    current_idx = last_tel["total_index"] if last_tel else 85000.0
    q_nom = site["q_nominal"] or 180.0
    p_nom = site["p_nominal"] or 6.0

    incident = req.incident_type.upper()
    alarms_generated = []

    if incident == "CASSE":
        # Chute brutale de pression + surdébit massif
        p_val = 1.2
        q_val = q_nom * 1.65
        idx_val = current_idx + (q_val * 0.25)
        alarms_generated = anomaly_detector.analyze_measurement(
            site_id=req.site_id, flow_rate=q_val, total_index=idx_val,
            pressure=p_val, turbidity=1.2, chlorine=0.6, battery_level=95.0
        )
        double_ingestion.receive_packet_secteur({"site_id": req.site_id, "timestamp": now_iso, "flow_rate": q_val, "total_index": idx_val, "pressure": p_val})
        double_ingestion.receive_packet_dr9({"site_id": req.site_id, "timestamp": now_iso, "flow_rate": q_val, "total_index": idx_val, "pressure": p_val})

    elif incident == "FUITE":
        # Débit nocturne anormal
        p_val = p_nom * 0.85
        q_val = q_nom * 0.75 # Élevé pour un débit de nuit
        idx_val = current_idx + (q_val * 0.25)
        alarms_generated.append(anomaly_detector._create_alarm(
            site_id=req.site_id, code="HYD_FUITE_DEMO", al_type="FUITE", severity="MAJEURE",
            message=f"[DÉMO SOUTENANCE] Fuite continue détectée sur {site['name']} (Q_nocturne = {q_val:.1f} m³/h)",
            recommendation="Localiser la fuite par écoute électroacoustique / corrélation."
        ))

    elif incident == "INDEX_RECULE":
        # Anomalie d'index qui recule
        q_val = q_nom
        p_val = p_nom
        idx_val = current_idx - 150.0 # Baisse d'index anormale
        alarms_generated = anomaly_detector.analyze_measurement(
            site_id=req.site_id, flow_rate=q_val, total_index=idx_val,
            pressure=p_val, turbidity=0.5, chlorine=0.7, battery_level=95.0
        )

    elif incident == "FRAUDE_COFFRET":
        # Contact de porte coffret ouvert
        alarms_generated = anomaly_detector.analyze_measurement(
            site_id=req.site_id, flow_rate=q_nom, total_index=current_idx + 10.0,
            pressure=p_nom, turbidity=0.5, chlorine=0.7, battery_level=95.0,
            cabinet_door_open=True
        )

    elif incident == "PERTE_GSM":
        cursor.execute("UPDATE sites SET comm_status = 'OFFLINE', gsm_csq = 0 WHERE id = ?;", (req.site_id,))
        alarms_generated.append(anomaly_detector._create_alarm(
            site_id=req.site_id, code="COM_PERTE_SIGNAL", al_type="TELECOM", severity="MAJEURE",
            message=f"Rupture de communication GSM/GPRS avec le datalogger de {site['name']}",
            recommendation="Contrôler la couverture opérateur et l'antenne extérieure déportée."
        ))

    elif incident == "PILE_FAIBLE":
        cursor.execute("UPDATE sites SET battery_level = 6.2, battery_voltage = 3.12 WHERE id = ?;", (req.site_id,))
        alarms_generated = anomaly_detector.analyze_measurement(
            site_id=req.site_id, flow_rate=q_nom, total_index=current_idx + 10.0,
            pressure=p_nom, turbidity=0.5, chlorine=0.7, battery_level=6.2
        )

    elif incident == "SEUIL_QUALITE":
        # Dépassement critique turbidité et chute de chlore
        turb_val = 5.8
        cl_val = 0.08
        alarms_generated = anomaly_detector.analyze_measurement(
            site_id=req.site_id, flow_rate=q_nom, total_index=current_idx + 10.0,
            pressure=p_nom, turbidity=turb_val, chlorine=cl_val, battery_level=95.0
        )

    elif incident == "PANNE_FRONTAL":
        # Simulation d'un frontal qui ne reçoit plus les trames (perte réconciliation)
        cursor.execute("""
        INSERT INTO reconciliation_log (
            packet_time, site_id, secteur_received, secteur_time, dr9_received, dr9_time, time_delta_ms, flow_secteur, flow_dr9, status
        ) VALUES (datetime('now'), ?, 1, datetime('now'), 0, NULL, 0, 150.0, NULL, 'PERTE_DR9');
        """, (req.site_id,))

    elif incident == "RESET_NOMINAL":
        cursor.execute("""
        UPDATE sites SET 
            comm_status = 'ONLINE', 
            battery_level = 98.5, 
            battery_voltage = 3.62,
            gsm_csq = 29 
        WHERE id = ?;
        """, (req.site_id,))
        cursor.execute("""
        UPDATE alarmes SET status = 'CLOTUREE', timestamp_closed = datetime('now'), closed_by = 'simulateur'
        WHERE site_id = ? AND status IN ('APPARUE', 'NOTIFIEE');
        """, (req.site_id,))

    conn.commit()
    conn.close()

    log_audit("simulateur", "SIMULATEUR", "127.0.0.1", f"INJECTION_{incident}", "SIMULATEUR", "SUCCES", f"Incident {incident} injecté sur site #{req.site_id} ({site['name']})")

    return {
        "status": "SUCCESS",
        "site_id": req.site_id,
        "site_name": site["name"],
        "incident_injecte": incident,
        "alarmes_declenchees": alarms_generated,
        "timestamp": now_iso
    }

@router.get("/incidents-disponibles")
def get_incidents_disponibles():
    return [
        {"code": "CASSE", "label": "Casse brutale de conduite", "critique": True, "description": "Chute immédiate de pression + pic anormal de débit."},
        {"code": "FUITE", "label": "Fuite Débit Nocturne (MNF)", "critique": False, "description": "Surconsommation anormale entre 02h et 05h."},
        {"code": "INDEX_RECULE", "label": "Anomalie Index qui recule", "critique": True, "description": "L'index total décroît par rapport à la mesure précédente."},
        {"code": "FRAUDE_COFFRET", "label": "Tentative de fraude / Intrusion", "critique": True, "description": "Déclenchement du contact d'ouverture de porte coffret."},
        {"code": "PERTE_GSM", "label": "Perte de transmission cellulaire", "critique": False, "description": "Datalogger passe hors ligne avec signal CSQ = 0."},
        {"code": "PILE_FAIBLE", "label": "Décharge critique de la pile", "critique": False, "description": "Tension pile lithium < 3.2V, jauge < 10%."},
        {"code": "SEUIL_QUALITE", "label": "Pollution / Qualité eau dégradée", "critique": True, "description": "Turbidité > 2 NTU et Chlore < 0.2 mg/L."},
        {"code": "PANNE_FRONTAL", "label": "Panne d'un frontal (Désynchronisation)", "critique": False, "description": "Génère un écart de réconciliation entre Secteur et DR9."},
        {"code": "RESET_NOMINAL", "label": "Rétablir l'état nominal (OK)", "critique": False, "description": "Réinitialise tous les capteurs en mode normal."}
    ]
