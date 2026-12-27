"""
Configuration et constantes réglementaires pour l'application de télérelève et télégestion.
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger-Tétouan-Al Hoceima) - ONEE Branche Eau / BAD PDRAP.
TOUS LES CHIFFRES ET RÈGLES DE LA SECTION 6 SONT IMPLÉMENTÉS EXACTEMENT.
"""

import os
from typing import List

try:
    from pydantic_settings import BaseSettings
except ImportError:
    try:
        from pydantic import BaseModel as BaseSettings
    except ImportError:
        class BaseSettings:
            pass

class Settings(BaseSettings):
    # Informations Marché
    MARCHE_NUM: str = "88/DR9/C/I/2026"
    MARCHE_LOT: str = "Lot 3 (DR9 Tanger-Tétouan-Al Hoceima)"
    MAITRE_OUVRAGE: str = "ONEE - Branche Eau, Direction Régionale de Production (DR9)"
    FINANCEMENT: str = "BAD - PDRAP"
    OBJET: str = "Télérelève automatique et télégestion des débits, pressions et qualité de l'eau aux postes frontaliers SRM et adducteurs"

    # Chiffres contractuels exacts (Section 6 CPS)
    MONTANT_ESTIMATIF_TRAVAUX_TTC: float = 12_000_000.00
    MONTANT_ESTIMATIF_MAINTENANCE_TTC: float = 4_749_996.00
    TVA_TAUX: float = 0.20  # 20 % TVA marocaine

    # Délais (12 mois fermes dès OS, aucune prolongation pour intempéries)
    DELAI_GLOBAL_MOIS: int = 12
    DELAI_DOSSIER_EXECUTION_MOIS: int = 2
    DELAI_TRAVAUX_MOIS: int = 8
    DELAI_MARCHE_SEMI_INDUSTRIELLE_MOIS: int = 1
    DELAI_ESSAIS_INDUSTRIELS_MOIS: int = 1
    PROLONGATION_INTEMPERIES_AUTORISEE: bool = False  # Strictement interdite

    # Pénalités Marché Principal (Section 6 CPS)
    PENALITE_RETARD_EXECUTION_JOUR: float = 1.0 / 1000.0  # 1/1000 par jour calendaire
    PLAFOND_PENALITE_TRAVAUX_POURCENT: float = 0.08      # 8 % du montant initial TTC
    PENALITE_RETARD_RECOLEMENT_JOUR: float = 1.0 / 4000.0 # 1/4000 par jour calendaire

    # Cautions & Garanties (Section 6 CPS)
    CAUTION_PROVISOIRE_DH: float = 167_500.00
    CAUTION_DEFINITIVE_POURCENT: float = 0.03            # 3 % du montant initial TTC (sous 20 jours)
    RETENUE_GARANTIE_POURCENT: float = 0.10              # 10 % sur chaque acompte
    PLAFOND_RETENUE_GARANTIE_POURCENT: float = 0.07      # Plafonnée à 7 % du montant initial TTC
    DUREE_GARANTIE_MOIS: int = 12

    # Avance & Paiement (Section 6 CPS)
    AVANCE_FORFAITAIRE_POURCENT: float = 0.10            # 10 % du montant TTC
    PRECOMPTE_REMBOURSEMENT_AVANCE: float = 0.125        # 12,5 % sur chaque acompte
    DELAI_PAIEMENT_JOURS: int = 90                       # 90 jours calendaires
    PLAFOND_DOSSIER_EXECUTION_MARCHE: float = 0.015      # 1,5 % max du marché

    # Échéancier de paiement équipements (40 / 20 / 20 / 20)
    JALON_EQUIPEMENT_LIVRAISON: float = 0.40
    JALON_EQUIPEMENT_MONTAGE: float = 0.20
    JALON_EQUIPEMENT_SEMI_INDUS: float = 0.20
    JALON_EQUIPEMENT_RECEPTION_PROV: float = 0.20

    # Échéancier installation et repliement chantier (50 / 50)
    JALON_INSTALLATION_1ER_DECOMPTE: float = 0.50
    JALON_REPLIEMENT_FINAL: float = 0.50

    # Maintenance contractuelle (5 ans) (Section 6 CPS)
    DUREE_MAINTENANCE_ANNEES: int = 5
    DUREE_CAMPAGNE_PREVENTIVE_SEMAINES: int = 10         # 8 terrain + 2 vérif & rapports
    SLA_ARRIVEE_SITE_CURATIF_HEURES: int = 48            # Arrivée sur site <= 48 h
    SLA_REPARATION_CURATIF_JOURS: int = 6                # Réparation <= 6 jours calendaires
    PENALITE_RETARD_PREVENTIF_JOUR: float = 0.03         # 3 % du montant intervention / jour
    PENALITE_RETARD_REPONSE_CURATIVE_HEURE: float = 0.02 # 2 % par heure au-delà de 48 h
    PENALITE_RETARD_REPARATION_HEURE: float = 0.02       # 2 % par heure au-delà de 6 jours
    PLAFOND_PENALITE_MAINTENANCE_POURCENT: float = 0.10  # Plafond général 10 %

    # Clauses d'ordre public et HSE
    SOUS_TRAITANCE_AUTORISEE: bool = False               # Strictement non autorisée
    VITESSE_MAX_CHANTIER_KMH: int = 20                   # 20 km/h
    DECOUPE_A_SEC_AMIANTE: bool = False                  # Formellement INTERDITE

    # Formation (M15)
    NB_AGENTS_FORMATION: int = 15
    SEUIL_VALIDATION_FORMATION_SUR_100: int = 75

    # Découpage Territorial & Sites
    POSTES_DE_CONTROLE: List[str] = [
        "DR9 Tanger (Central)",
        "Secteur Tanger",
        "Secteur Tétouan",
        "Secteur Larache",
        "Secteur Al Hoceima"
    ]
    NB_SITES_DEFAUT: int = 24

    # Sécurité DGSSI / Loi 09-08
    SECRET_KEY: str = "ONEE_DR9_SECRET_SECURITY_KEY_2026_MARCHE_88"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_DURATION_MINUTES: int = 15

    # Formulaire de devis en ligne & notification e-mail
    # Valeurs lues depuis l'environnement : aucun secret SMTP dans le code.
    # SMTP_HOST vide => pilote console (aucun envoi réel, journalisation seule).
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_STARTTLS: bool = os.getenv("SMTP_STARTTLS", "true").lower() in ("1", "true", "yes", "oui")
    SMTP_TIMEOUT_SECONDS: int = int(os.getenv("SMTP_TIMEOUT_SECONDS", "10"))
    DEVIS_FROM: str = os.getenv("DEVIS_FROM", "devis-noreply@onee.local")
    DEVIS_TO: str = os.getenv("DEVIS_TO", "devis@onee.local")
    DEVIS_ACCUSE_RECEPTION: bool = os.getenv("DEVIS_ACCUSE_RECEPTION", "false").lower() in ("1", "true", "yes", "oui")
    DEVIS_RATE_LIMIT: int = int(os.getenv("DEVIS_RATE_LIMIT", "5"))
    DEVIS_RATE_WINDOW_SECONDS: int = int(os.getenv("DEVIS_RATE_WINDOW_SECONDS", "600"))
    # IP des reverse proxys de confiance (séparées par des virgules). Vide = X-Forwarded-For ignoré.
    DEVIS_TRUSTED_PROXIES: str = os.getenv("DEVIS_TRUSTED_PROXIES", "")

    # Chemins de données
    BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATABASE_URL: str = "sqlite:///./onee_dr9_scada.db"
    CERTS_DIR: str = os.path.join(os.path.dirname(BASE_DIR), "certs")

settings = Settings()
