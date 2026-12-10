"""
Tests unitaires pour les calculs contractuels du Marché N° 88/DR9/C/I/2026.
Conforme à la Section 6 du CPS et au livrable 5.
"""

from backend.app.config import settings
from backend.app.services.calculations import (
    calculate_marche_penalties,
    calculate_echeancier_decompte,
    calculate_maintenance_penalties
)

def test_penalites_execution_nominal():
    """Test retard normal 10 jours à 1/1000 par jour sur 12 000 000 DH."""
    montant = 12_000_000.00
    res = calculate_marche_penalties(montant_initial_ttc=montant, jours_retard_mise_en_service=10)
    # 10 * 1/1000 = 1% de 12 000 000 = 120 000 DH
    assert res["penalite_execution_appliquee"] == 120_000.00
    assert not res["resiliation_possible"]
    assert res["total_penalites"] == 120_000.00

def test_penalites_execution_plafond_8pct():
    """Test plafond strict de 8 % (90 jours à 1/1000 dépassent 8%)."""
    montant = 12_000_000.00
    res = calculate_marche_penalties(montant_initial_ttc=montant, jours_retard_mise_en_service=90)
    # 90 * 1/1000 = 9% brute -> plafonné à 8% = 960 000 DH
    assert res["penalite_execution_brute"] == 1_080_000.00
    assert res["plafond_penalite_execution_8pct"] == 960_000.00
    assert res["penalite_execution_appliquee"] == 960_000.00
    assert res["resiliation_possible"] is True

def test_penalites_recolement_1_sur_4000():
    """Test retard de remise de dossier de récolement (1/4000 par jour)."""
    montant = 12_000_000.00
    res = calculate_marche_penalties(montant_initial_ttc=montant, jours_retard_mise_en_service=0, jours_retard_recolement=4)
    # 4 * 1/4000 = 1/1000 = 12 000 DH
    assert res["penalite_recolement"] == 12_000.00
    assert res["total_penalites"] == 12_000.00

def test_echeancier_avance_et_retenue():
    """Test décompte : travaux 2 000 000 HT -> 2 400 000 TTC, précompte 12.5%, retenue 10%."""
    montant_marche = 12_000_000.00
    travaux_ht = 2_000_000.00
    res = calculate_echeancier_decompte(
        montant_marche_ttc=montant_marche,
        valeur_travaux_periode_ht=travaux_ht,
        cumul_avances_remboursees=0.0,
        cumul_retenues_garantie=0.0
    )
    # TTC = 2 400 000
    assert res["valeur_travaux_periode_ttc"] == 2_400_000.00
    # Précompte avance = 12.5% de 2 400 000 = 300 000 DH
    assert res["precompte_avance_applique"] == 300_000.00
    # Retenue garantie = 10% de 2 400 000 = 240 000 DH
    assert res["retenue_garantie_appliquee"] == 240_000.00
    # Net à payer = 2 400 000 - 300 000 - 240 000 = 1 860 000 DH
    assert res["net_a_payer_ttc"] == 1_860_000.00

def test_echeancier_plafond_retenue_7pct():
    """Test plafonnement strict de la retenue de garantie à 7 % du marché (840 000 DH)."""
    montant_marche = 12_000_000.00
    # Plafond = 7% * 12M = 840 000 DH. Si cumul déjà à 800 000 DH, marge restante = 40 000 DH.
    res = calculate_echeancier_decompte(
        montant_marche_ttc=montant_marche,
        valeur_travaux_periode_ht=1_000_000.00, # TTC = 1 200 000 -> 10% = 120 000 DH
        cumul_avances_remboursees=1_000_000.00,
        cumul_retenues_garantie=800_000.00
    )
    assert res["retenue_garantie_appliquee"] == 40_000.00
    assert res["plafond_retenue_atteint"] is True

def test_penalites_maintenance_sla():
    """Test pénalités de maintenance : 3%/j préventif, 2%/h curatif, plafond 10%."""
    montant_maintenance = 4_749_996.00
    intervention_ht = 10_000.00
    res = calculate_maintenance_penalties(
        montant_global_maintenance_ttc=montant_maintenance,
        montant_intervention_concernee_ht=intervention_ht,
        jours_retard_preventif=2,         # 2 jours * 3% = 6% = 600 DH
        heures_retard_reponse_curative=5, # 5 h * 2% = 10% = 1000 DH
        heures_retard_reparation_curative=10 # 10 h * 2% = 20% = 2000 DH
    )
    assert res["penalite_preventif"] == 600.00
    assert res["penalite_reponse_curative"] == 1000.00
    assert res["penalite_reparation_curative"] == 2000.00
    assert res["penalite_brute_totale"] == 3600.00
    assert res["penalite_reelle_appliquee"] == 3600.00

def test_penalites_maintenance_plafond_10pct():
    """Test plafond de 10 % sur le marché global de maintenance."""
    montant_maintenance = 4_749_996.00
    # Plafond 10% = 474 999.60 DH
    res = calculate_maintenance_penalties(
        montant_global_maintenance_ttc=montant_maintenance,
        montant_intervention_concernee_ht=1_000_000.00,
        heures_retard_reponse_curative=50, # 50 * 2% = 100% = 1 000 000 DH brute
        cumul_penalites_anciennes=400_000.00
    )
    assert res["plafond_global_10pct"] == 474_999.60
    # Marge restante = 474 999.60 - 400 000 = 74 999.60 DH
    assert res["penalite_reelle_appliquee"] == 74_999.60
    assert res["plafond_atteint"] is True
