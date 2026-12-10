"""
Tests d'intégration pour l'ingestion double, les alarmes et la sécurité DGSSI.
Marché N° 88/DR9/C/I/2026 - Conforme au livrable 5.
"""

from datetime import datetime
from backend.app.database import init_db, get_db_connection
from backend.app.seed_data import seed_all
from backend.app.services.double_ingestion import DoubleIngestionService
from backend.app.services.anomaly_detector import AnomalyDetector
from backend.app.services.sms_service import SmsGatewayService
from backend.app.security import log_audit, verify_audit_log_integrity

def setup_database():
    init_db()
    seed_all(force=False)

def test_double_transmission_et_reconciliation():
    """Test d'ingestion simultanée vers le frontal Secteur et le frontal DR9."""
    setup_database()
    svc = DoubleIngestionService()
    now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

    pkt_sec = {
        "site_id": 1,
        "timestamp": now_iso,
        "flow_rate": 210.5,
        "total_index": 92050.0,
        "pressure": 5.9,
        "turbidity": 0.45,
        "chlorine": 0.65
    }

    pkt_dr9 = {
        "site_id": 1,
        "timestamp": now_iso,
        "flow_rate": 210.5,
        "total_index": 92050.0,
        "pressure": 5.9,
        "turbidity": 0.45,
        "chlorine": 0.65
    }

    # Réception par frontal secteur
    res1 = svc.receive_packet_secteur(pkt_sec)
    assert res1["has_secteur"] is True
    assert res1["status"] in ("PERTE_DR9", "EN_ATTENTE")

    # Réception par frontal centralisé DR9
    res2 = svc.receive_packet_dr9(pkt_dr9)
    assert res2["has_dr9"] is True
    assert res2["status"] == "PARFAIT"

def test_detection_casse_et_alarme():
    """Test de détection de casse (chute brutale de pression + surdébit)."""
    detector = AnomalyDetector()
    # Pression normale = 6.2 bar, nominal = 280 m3/h
    # Injection casse : P=1.5 bar (< 45% nominal) et Q=450 m3/h (> 140% nominal)
    alarms = detector.analyze_measurement(
        site_id=1,
        flow_rate=450.0,
        total_index=95000.0,
        pressure=1.5,
        turbidity=0.5,
        chlorine=0.7,
        battery_level=98.0
    )

    types_alarms = [a.get("type") for a in alarms]
    assert "CASSE" in types_alarms

def test_detection_fraude_coffret():
    """Test de détection d'effraction coffret (contact sabot)."""
    detector = AnomalyDetector()
    alarms = detector.analyze_measurement(
        site_id=1,
        flow_rate=200.0,
        total_index=95000.0,
        pressure=6.0,
        turbidity=0.5,
        chlorine=0.7,
        battery_level=98.0,
        cabinet_door_open=True
    )
    types_alarms = [a.get("type") for a in alarms]
    assert "FRAUDE" in types_alarms

def test_sms_gateway_logging():
    """Test du déclenchement et de l'enregistrement de SMS d'alerte."""
    sms_svc = SmsGatewayService()
    res = sms_svc.send_instant_alarm_sms(
        recipient_name="Responsable Astreinte Tanger",
        phone_number="+212611223344",
        sector="Secteur Tanger",
        message="Alerte Casse Adducteur Charf"
    )
    assert res["status"] == "ENVOYE"
    assert "CMGS" in res["modem_response"]

def test_audit_log_cryptographic_integrity():
    """Test de vérification de l'intégrité de la chaîne SHA-256 du journal d'audit."""
    log_audit("test_user", "EXPLOITANT", "127.0.0.1", "TEST_ACTION", "TEST_MODULE", "SUCCES", "Détail test")
    is_valid, count, msg = verify_audit_log_integrity()
    assert is_valid is True
    assert count >= 1
