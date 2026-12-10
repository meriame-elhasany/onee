"""
Moteur de calcul contractuel conforme aux chiffres exacts de la Section 6 du CPS.
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9) - ONEE Branche Eau / BAD PDRAP.
"""

from typing import Dict, Any
from backend.app.config import settings

def calculate_marche_penalties(
    montant_initial_ttc: float,
    jours_retard_mise_en_service: int,
    jours_retard_recolement: int = 0
) -> Dict[str, Any]:
    """
    Calcul des pénalités de retard d'exécution et de récolement selon la Section 6 :
    - Retard d'exécution / mise en service : 1/1000 par jour calendaire.
    - Plafond : 8 % du montant initial TTC (au-delà, résiliation possible aux torts du titulaire).
    - Retard de remise du dossier de récolement / repliement : 1/4000 par jour calendaire.
    """
    montant_initial_ttc = float(montant_initial_ttc)
    jours_retard_mise_en_service = max(0, int(jours_retard_mise_en_service))
    jours_retard_recolement = max(0, int(jours_retard_recolement))

    # Taux contractuels
    taux_execution_jour = settings.PENALITE_RETARD_EXECUTION_JOUR  # 1/1000
    taux_recolement_jour = settings.PENALITE_RETARD_RECOLEMENT_JOUR # 1/4000
    plafond_taux = settings.PLAFOND_PENALITE_TRAVAUX_POURCENT       # 8 %

    penalite_execution_brute = montant_initial_ttc * (jours_retard_mise_en_service * taux_execution_jour)
    plafond_penalite_execution = montant_initial_ttc * plafond_taux

    penalite_execution_appliquee = min(penalite_execution_brute, plafond_penalite_execution)
    resiliation_possible = penalite_execution_brute >= plafond_penalite_execution

    penalite_recolement = montant_initial_ttc * (jours_retard_recolement * taux_recolement_jour)
    total_penalites = penalite_execution_appliquee + penalite_recolement

    return {
        "montant_initial_ttc": montant_initial_ttc,
        "jours_retard_mise_en_service": jours_retard_mise_en_service,
        "penalite_execution_brute": round(penalite_execution_brute, 2),
        "plafond_penalite_execution_8pct": round(plafond_penalite_execution, 2),
        "penalite_execution_appliquee": round(penalite_execution_appliquee, 2),
        "resiliation_possible": resiliation_possible,
        "jours_retard_recolement": jours_retard_recolement,
        "penalite_recolement": round(penalite_recolement, 2),
        "total_penalites": round(total_penalites, 2),
        "net_apres_penalites": round(max(0.0, montant_initial_ttc - total_penalites), 2)
    }

def calculate_echeancier_decompte(
    montant_marche_ttc: float,
    valeur_travaux_periode_ht: float,
    cumul_avances_remboursees: float = 0.0,
    cumul_retenues_garantie: float = 0.0,
    penalites_deduites: float = 0.0
) -> Dict[str, Any]:
    """
    Calcul des décomptes selon les règles financières exactes de la Section 6 :
    - Montant des travaux TTC (TVA 20 %).
    - Avance 10 % TTC remboursée par précompte de 12,5 % sur chaque acompte.
    - Retenue de garantie : 10 % sur chaque acompte, plafonnée à 7 % du montant initial TTC.
    """
    montant_marche_ttc = float(montant_marche_ttc)
    valeur_travaux_periode_ht = float(valeur_travaux_periode_ht)
    
    valeur_travaux_periode_ttc = round(valeur_travaux_periode_ht * 1.20, 2)
    
    # Avance totale = 10 % du montant du marché TTC
    montant_avance_totale = round(montant_marche_ttc * settings.AVANCE_FORFAITAIRE_POURCENT, 2)
    avance_restante_a_rembourser = max(0.0, montant_avance_totale - cumul_avances_remboursees)

    # Précompte de 12,5 % sur l'acompte TTC
    precompte_theorique = round(valeur_travaux_periode_ttc * settings.PRECOMPTE_REMBOURSEMENT_AVANCE, 2)
    precompte_avance_applique = min(precompte_theorique, avance_restante_a_rembourser)

    # Retenue de garantie : 10 % plafonnée à 7 % du montant initial TTC
    plafond_retenue_totale = round(montant_marche_ttc * settings.PLAFOND_RETENUE_GARANTIE_POURCENT, 2)
    marge_retenue_disponible = max(0.0, plafond_retenue_totale - cumul_retenues_garantie)
    retenue_theorique = round(valeur_travaux_periode_ttc * settings.RETENUE_GARANTIE_POURCENT, 2)
    retenue_garantie_appliquee = min(retenue_theorique, marge_retenue_disponible)

    # Net à payer
    net_a_payer_ttc = round(
        valeur_travaux_periode_ttc - precompte_avance_applique - retenue_garantie_appliquee - penalites_deduites,
        2
    )

    return {
        "valeur_travaux_periode_ht": valeur_travaux_periode_ht,
        "tva_20": round(valeur_travaux_periode_ht * 0.20, 2),
        "valeur_travaux_periode_ttc": valeur_travaux_periode_ttc,
        "precompte_avance_applique": precompte_avance_applique,
        "retenue_garantie_appliquee": retenue_garantie_appliquee,
        "penalites_deduites": round(penalites_deduites, 2),
        "net_a_payer_ttc": net_a_payer_ttc,
        "cumul_avance_remboursee_apres": round(cumul_avances_remboursees + precompte_avance_applique, 2),
        "cumul_retenue_apres": round(cumul_retenues_garantie + retenue_garantie_appliquee, 2),
        "plafond_retenue_atteint": (cumul_retenues_garantie + retenue_garantie_appliquee) >= plafond_retenue_totale
    }

def calculate_maintenance_penalties(
    montant_global_maintenance_ttc: float,
    montant_intervention_concernee_ht: float,
    jours_retard_preventif: int = 0,
    heures_retard_reponse_curative: int = 0,
    heures_retard_reparation_curative: int = 0,
    cumul_penalites_anciennes: float = 0.0
) -> Dict[str, Any]:
    """
    Calcul des pénalités du marché de maintenance (5 ans) selon la Section 6 :
    - Retard préventif : 3 % du montant de l'intervention par jour calendaire.
    - Retard de réponse curative (> 48 h) : 2 % par heure de retard.
    - Retard de réparation (> 6 jours / 144 h) : 2 % par heure sur le délai imparti.
    - Plafond général : 10 % du montant global du marché de maintenance.
    """
    montant_global = float(montant_global_maintenance_ttc)
    montant_interv = float(montant_intervention_concernee_ht)
    jours_retard_preventif = max(0, int(jours_retard_preventif))
    heures_retard_reponse_curative = max(0, int(heures_retard_reponse_curative))
    heures_retard_reparation_curative = max(0, int(heures_retard_reparation_curative))

    # 1. Pénalité préventif (3 % / jour)
    penalite_preventif = montant_interv * (jours_retard_preventif * settings.PENALITE_RETARD_PREVENTIF_JOUR)

    # 2. Pénalité réponse curative (2 % / heure de dépassement de 48h)
    penalite_reponse = montant_interv * (heures_retard_reponse_curative * settings.PENALITE_RETARD_REPONSE_CURATIVE_HEURE)

    # 3. Pénalité réparation curative (2 % / heure de dépassement des 6 jours)
    penalite_reparation = montant_interv * (heures_retard_reparation_curative * settings.PENALITE_RETARD_REPARATION_HEURE)

    penalite_brute_totale = penalite_preventif + penalite_reponse + penalite_reparation

    # Plafond global 10 %
    plafond_global_10pct = round(montant_global * settings.PLAFOND_PENALITE_MAINTENANCE_POURCENT, 2)
    marge_penalite_restante = max(0.0, plafond_global_10pct - cumul_penalites_anciennes)

    penalite_reelle_appliquee = min(penalite_brute_totale, marge_penalite_restante)
    plafond_atteint = (cumul_penalites_anciennes + penalite_reelle_appliquee) >= plafond_global_10pct

    return {
        "penalite_preventif": round(penalite_preventif, 2),
        "penalite_reponse_curative": round(penalite_reponse, 2),
        "penalite_reparation_curative": round(penalite_reparation, 2),
        "penalite_brute_totale": round(penalite_brute_totale, 2),
        "plafond_global_10pct": plafond_global_10pct,
        "penalite_reelle_appliquee": round(penalite_reelle_appliquee, 2),
        "cumul_penalites_total": round(cumul_penalites_anciennes + penalite_reelle_appliquee, 2),
        "plafond_atteint": plafond_atteint
    }
