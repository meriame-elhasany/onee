"""
Moteur de détection précoce des anomalies hydrauliques, index et fraudes (Module M5).
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences Section 5 M5 du CPS.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from backend.app.database import get_db_connection
from backend.app.services.sms_service import sms_gateway

class AnomalyDetector:
    def analyze_measurement(
        self,
        site_id: int,
        flow_rate: float,
        total_index: float,
        pressure: float,
        turbidity: float,
        chlorine: float,
        battery_level: float,
        cabinet_door_open: bool = False,
        sensor_disconnected: bool = False
    ) -> List[Dict[str, Any]]:
        """Analyse multidimensionnelle d'une mesure de télérelève."""
        conn = get_db_connection()
        cursor = conn.cursor()

        # Récupération des paramètres nominaux du site
        cursor.execute("SELECT * FROM sites WHERE id = ?;", (site_id,))
        site = cursor.fetchone()
        if not site:
            conn.close()
            return []

        # Récupération de la dernière mesure pour comparaison d'index
        cursor.execute("""
        SELECT * FROM telemetrie WHERE site_id = ? ORDER BY id DESC LIMIT 1;
        """, (site_id,))
        last_measure = cursor.fetchone()
        conn.close()

        alarms_raised = []
        now_iso = datetime.utcnow().isoformat()
        q_nominal = site["q_nominal"] or 150.0
        p_nominal = site["p_nominal"] or 6.5
        site_name = site["name"]
        sector = site["sector"]

        # 1. Détection de Casse Brute (Surdébit + Chute brutale de pression)
        if pressure < (p_nominal * 0.45) and flow_rate > (q_nominal * 1.4):
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="HYD_CASSE",
                al_type="CASSE",
                severity="CRITIQUE",
                message=f"Rupture majeure de conduite suspectée sur {site_name} (P={pressure:.2f} bar, Q={flow_rate:.1f} m³/h)",
                recommendation="Alerter immédiatement l'équipe d'astreinte, isoler le tronçon via la vanne de sectionnement amont."
            ))

        # 2. Détection de Fuite par Débit Nocturne Minimal (MNF 02h - 05h)
        current_hour = datetime.utcnow().hour
        if 2 <= current_hour <= 5 and flow_rate > (q_nominal * 0.50):
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="HYD_FUITE_MNF",
                al_type="FUITE",
                severity="MAJEURE",
                message=f"Débit nocturne minimal (MNF) anormalement élevé sur {site_name} ({flow_rate:.1f} m³/h)",
                recommendation="Programmer une campagne de recherche acoustique de fuite sur le réseau aval."
            ))

        # 3. Anomalies d'index
        if last_measure:
            prev_index = last_measure["total_index"]
            delta_index = total_index - prev_index

            # a. Index qui recule
            if delta_index < -0.05:
                alarms_raised.append(self._create_alarm(
                    site_id=site_id,
                    code="IDX_REGRESSION",
                    al_type="ANOMALIE_INDEX",
                    severity="CRITIQUE",
                    message=f"Régression d'index détectée sur {site_name} : {prev_index:.2f} m³ -> {total_index:.2f} m³",
                    recommendation="Vérifier le sens de montage de la tête émettrice et le clapet anti-retour."
                ))

            # b. Saut incohérent
            max_15min_vol = (q_nominal * 2.5) * 0.25 # 2.5 fois le débit max sur 15 min
            if delta_index > max_15min_vol:
                alarms_raised.append(self._create_alarm(
                    site_id=site_id,
                    code="IDX_SAUT",
                    al_type="ANOMALIE_INDEX",
                    severity="MAJEURE",
                    message=f"Saut d'index invraisemblable sur {site_name} (+{delta_index:.2f} m³ en 15 min)",
                    recommendation="Contrôler les rebonds électriques sur l'entrée TOR ou parasites Modbus."
                ))

        # 4. Détection de Fraude / Sabotage
        if cabinet_door_open:
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="SEC_INTRUSION",
                al_type="FRAUDE",
                severity="CRITIQUE",
                message=f"Effraction / Ouverture anormale du coffret de comptage sur {site_name}",
                recommendation="Déclencher vérification physique de sécurité sur site et constater les scellés."
            ))

        if sensor_disconnected:
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="SEC_DECONNEXION",
                al_type="FRAUDE",
                severity="CRITIQUE",
                message=f"Rupture de liaison capteur / boucle 4-20mA déconnectée sur {site_name}",
                recommendation="Vérifier le câble de raccordement et l'intégrité de la tête émettrice / transmetteur."
            ))

        # 5. Dépassements Qualité d'Eau (Turbidité > 2.0 NTU / Chlore hors plage 0.2 - 1.2 mg/l)
        if turbidity > 2.0:
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="QUAL_TURBIDITE",
                al_type="QUALITE",
                severity="MAJEURE" if turbidity < 5.0 else "CRITIQUE",
                message=f"Dépassement du seuil de turbidité sur {site_name} : {turbidity:.2f} NTU (Norme <= 2 NTU)",
                recommendation="Vérifier la filtration de la station de traitement amont et purger le piquage."
            ))

        if chlorine < 0.20 or chlorine > 1.20:
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="QUAL_CHLORE",
                al_type="QUALITE",
                severity="MAJEURE",
                message=f"Teneur en chlore résiduel non conforme sur {site_name} : {chlorine:.2f} mg/L (Plage 0,2-1,2 mg/L)",
                recommendation="Ajuster le dosage de neutralisation / chloration au poste de réinjection."
            ))

        # 6. Alarme Pile / Batterie faible
        if battery_level < 15.0:
            alarms_raised.append(self._create_alarm(
                site_id=site_id,
                code="BAT_FAIBLE",
                al_type="BATTERIE",
                severity="MINEURE" if battery_level > 8.0 else "MAJEURE",
                message=f"Niveau critique de la batterie/pile sur {site_name} ({battery_level:.1f} %)",
                recommendation="Planifier le remplacement de la pile lithium interchangeable IP68."
            ))

        return alarms_raised

    def _create_alarm(
        self,
        site_id: int,
        code: str,
        al_type: str,
        severity: str,
        message: str,
        recommendation: str
    ) -> Dict[str, Any]:
        """Crée l'alarme, notifie et déclenche le SMS instantané (Section 5 M6)."""
        now_iso = datetime.utcnow().isoformat()
        conn = get_db_connection()
        cursor = conn.cursor()

        # Éviter les doublons si une alarme identique est déjà active
        cursor.execute("""
        SELECT id FROM alarmes 
        WHERE site_id = ? AND code = ? AND status IN ('APPARUE', 'NOTIFIEE')
        LIMIT 1;
        """, (site_id, code))
        existing = cursor.fetchone()

        if existing:
            conn.close()
            return {"id": existing["id"], "type": al_type, "code": code, "severity": severity, "status": "DEJA_EXISTANTE"}

        # Création de l'alarme
        cursor.execute("""
        INSERT INTO alarmes (
            site_id, code, type, severity, message, recommendation,
            timestamp_raised, timestamp_notified, status, sms_sent
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'NOTIFIEE', 1);
        """, (site_id, code, al_type, severity, message, recommendation, now_iso, now_iso))
        alarm_id = cursor.lastrowid
        
        # Récupération du secteur du site pour SMS
        cursor.execute("SELECT sector, name FROM sites WHERE id = ?;", (site_id,))
        st = cursor.fetchone()
        sector = st["sector"] if st else "DR9 Tanger"
        conn.commit()
        conn.close()

        # Émission du SMS instantané via la passerelle
        sms_gateway.send_instant_alarm_sms(
            recipient_name=f"Astreinte {sector}",
            phone_number="+212600000000",
            sector=sector,
            message=f"[ALERTE ONEE DR9] {severity} - {message}",
            trigger_alarm_id=alarm_id
        )

        return {
            "id": alarm_id,
            "site_id": site_id,
            "code": code,
            "type": al_type,
            "severity": severity,
            "message": message,
            "recommendation": recommendation,
            "timestamp_raised": now_iso,
            "status": "NOTIFIEE"
        }

anomaly_detector = AnomalyDetector()
