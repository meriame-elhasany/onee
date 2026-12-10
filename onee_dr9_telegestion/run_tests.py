"""
Exécuteur automatisé des jeux de tests unitaires et d'intégration (Livrable 5).
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences du CPS.
"""

import sys
import os

# Ajout du chemin du projet au PYTHONPATH
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

from backend.app.tests.test_calculations import (
    test_penalites_execution_nominal,
    test_penalites_execution_plafond_8pct,
    test_penalites_recolement_1_sur_4000,
    test_echeancier_avance_et_retenue,
    test_echeancier_plafond_retenue_7pct,
    test_penalites_maintenance_sla,
    test_penalites_maintenance_plafond_10pct
)
from backend.app.tests.test_integration import (
    test_double_transmission_et_reconciliation,
    test_detection_casse_et_alarme,
    test_detection_fraude_coffret,
    test_sms_gateway_logging,
    test_audit_log_cryptographic_integrity
)

def run_devis_pytest_suite():
    """Les tests du formulaire de devis utilisent des fixtures pytest (base isolée, client HTTP)."""
    import pytest
    tests_dir = os.path.join(current_dir, "backend", "app", "tests")
    code = pytest.main(["-q", "-p", "no:warnings",
                        os.path.join(tests_dir, "test_email_service.py"),
                        os.path.join(tests_dir, "test_devis.py")])
    assert code == 0, f"pytest a retourné le code {code}"

def run_all_tests():
    print("======================================================================")
    print("  ONEE DR9 - SUITE DE TESTS AUTOMATISÉS (MARCHÉ 88/DR9/C/I/2026)")
    print("  Vérification de 100% des règles contractuelles et techniques du CPS")
    print("======================================================================\n")

    test_suite = [
        ("Test Pénalités exécution nominal (1/1000 par jour)", test_penalites_execution_nominal),
        ("Test Pénalités exécution plafond strict 8% TTC (résiliation)", test_penalites_execution_plafond_8pct),
        ("Test Pénalités récolement / repliement (1/4000 par jour)", test_penalites_recolement_1_sur_4000),
        ("Test Décompte financier : Avance 10% (précompte 12.5%) & Retenue 10%", test_echeancier_avance_et_retenue),
        ("Test Retenue de garantie plafonnée à 7% du montant initial TTC", test_echeancier_plafond_retenue_7pct),
        ("Test Pénalités maintenance : 3%/j préventif et 2%/h curatif", test_penalites_maintenance_sla),
        ("Test Pénalités maintenance plafond général strict 10%", test_penalites_maintenance_plafond_10pct),
        ("Test Double transmission simultanée et réconciliation des trames", test_double_transmission_et_reconciliation),
        ("Test Détection automatique de casse hydraulique (Surdébit + Delta P)", test_detection_casse_et_alarme),
        ("Test Détection automatique de fraude coffret (Sabot d'intrusion)", test_detection_fraude_coffret),
        ("Test Passerelle SMS simulée avec pilote modem AT", test_sms_gateway_logging),
        ("Test Intégrité cryptographique SHA-256 du journal d'audit DGSSI", test_audit_log_cryptographic_integrity),
        ("Test Formulaire de devis en ligne & notification e-mail (pytest)", run_devis_pytest_suite),
    ]

    success_count = 0
    failure_count = 0

    for name, test_func in test_suite:
        try:
            test_func()
            print(f"  [PASS] {name}")
            success_count += 1
        except Exception as e:
            print(f"  [FAIL] {name} -> Erreur: {e}")
            failure_count += 1

    print("\n----------------------------------------------------------------------")
    print(f"  RÉSULTAT GLOBAL : {success_count} SUCCÈS / {failure_count} ÉCHECS (Total: {len(test_suite)})")
    if failure_count == 0:
        print("  STATUT : 100 % CONFORME AU CAHIER DES PRESCRIPTIONS SPÉCIALES")
    print("----------------------------------------------------------------------\n")
    return failure_count == 0

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
