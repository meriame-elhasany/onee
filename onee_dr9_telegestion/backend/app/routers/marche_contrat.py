"""
Router Suivi de Marché, BPDE et Rapports Réglementaires (Modules M11, M13, M14).
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger-Tétouan-Al Hoceima) - ONEE Branche Eau / BAD.
TOUS LES CALCULS RESPECTENT STRICTEMENT LA SECTION 6 ET LA SECTION 7 DU CPS.
"""

from fastapi import APIRouter, HTTPException, Query, Body, Response
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import io
import csv
from backend.app.database import get_db_connection
from backend.app.services.calculations import (
    calculate_marche_penalties,
    calculate_echeancier_decompte
)
from backend.app.config import settings
from backend.app.security import log_audit

router = APIRouter(prefix="/api/marche", tags=["Pilotage Contractuel & BPDE"])

class BpdeUpdateItem(BaseModel):
    item_code: str
    marche_type: str
    unit_price_ht: float
    quantity: Optional[float] = None

class SimulationPenaliteRequest(BaseModel):
    jours_retard_mise_en_service: int
    jours_retard_recolement: int = 0

class DecompteSimulateRequest(BaseModel):
    valeur_travaux_periode_ht: float
    cumul_avances_remboursees: float = 0.0
    cumul_retenues_garantie: float = 0.0
    penalites_deduites: float = 0.0

# =========================================================================
# M13 : SUIVI DU MARCHÉ (12 MOIS = 2+8+1+1, GANTT, PÉNALITÉS, ÉCHÉANCIER)
# =========================================================================
@router.get("/synthese-contractuelle")
def get_synthese_contractuelle():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM marche_jalons ORDER BY id ASC;")
    jalons = [dict(r) for r in cursor.fetchall()]

    # Calcul des totaux BPDE actuels
    cursor.execute("""
    SELECT 
        marche_type,
        SUM(total_ht) as tot_ht,
        SUM(tva_amount) as tot_tva,
        SUM(total_ttc) as tot_ttc
    FROM bpde_items
    GROUP BY marche_type;
    """)
    bpde_sums = {r["marche_type"]: dict(r) for r in cursor.fetchall()}
    conn.close()

    total_travaux_ttc = bpde_sums.get("TRAVAUX", {}).get("tot_ttc", settings.MONTANT_ESTIMATIF_TRAVAUX_TTC)
    total_maint_ttc = bpde_sums.get("MAINTENANCE", {}).get("tot_ttc", settings.MONTANT_ESTIMATIF_MAINTENANCE_TTC)

    # Paramètres légaux & garanties
    caution_def = round(total_travaux_ttc * settings.CAUTION_DEFINITIVE_POURCENT, 2)
    plafond_retenue = round(total_travaux_ttc * settings.PLAFOND_RETENUE_GARANTIE_POURCENT, 2)
    avance_10pct = round(total_travaux_ttc * settings.AVANCE_FORFAITAIRE_POURCENT, 2)

    return {
        "marche_details": {
            "numero": settings.MARCHE_NUM,
            "lot": settings.MARCHE_LOT,
            "maitre_ouvrage": settings.MAITRE_OUVRAGE,
            "financement": settings.FINANCEMENT,
            "objet": settings.OBJET,
            "regime_prix": "Prix fermes et non révisables",
            "delai_paiement": f"{settings.DELAI_PAIEMENT_JOURS} jours calendaires",
            "prolongation_intemperies": "STRICTEMENT INTERDITE (Section 6 CPS)"
        },
        "planning_12_mois": {
            "duree_globale_mois": 12,
            "decomposition": "Dossier d'exécution 2 mois + Travaux 8 mois + Marche semi-industrielle 1 mois + Essais industriels 1 mois",
            "jalons": jalons
        },
        "garanties_financieres": {
            "montant_marche_travaux_ttc": total_travaux_ttc,
            "montant_estimatif_cps": settings.MONTANT_ESTIMATIF_TRAVAUX_TTC,
            "cautionnement_provisoire_dh": settings.CAUTION_PROVISOIRE_DH,
            "cautionnement_definitif_3pct_dh": caution_def,
            "avance_forfaitaire_10pct_dh": avance_10pct,
            "taux_precompte_remboursement_avance": "12,5 % par acompte",
            "retenue_garantie_acompte": "10 % par acompte",
            "plafond_retenue_garantie_7pct_dh": plafond_retenue,
            "duree_garantie": "12 mois à compter du PV de réception provisoire"
        },
        "reception_provisoire_checklist": [
            {"condition": "Marche semi-industrielle 1 mois continu sans incident majeur", "obligatoire": True, "statut": "EN_COURS"},
            {"condition": "Dossier de récolement (DOE) en 5 exemplaires papier + 2 clés USB approuvé", "obligatoire": True, "statut": "NON_VALIDE"},
            {"condition": "Certificats d'étalonnage et de garantie complets fournis", "obligatoire": True, "statut": "VALIDE"},
            {"condition": "Remise en état des lieux et quitus d'évacuation des déchets", "obligatoire": True, "statut": "EN_ATTENTE"}
        ],
        "clause_sous_traitance": {
            "autorisee": False,
            "mention": "SOUS-TRAITANCE STRICTEMENT NON AUTORISÉE (Toute intervention sous-traitée est frappée de nullité contractuelle et bloquée par le système)."
        }
    }

@router.post("/calculer-penalites-retard")
def post_calculer_penalites(req: SimulationPenaliteRequest):
    """Calculateur dynamique des pénalités selon les taux exacts du CPS."""
    res = calculate_marche_penalties(
        montant_initial_ttc=settings.MONTANT_ESTIMATIF_TRAVAUX_TTC,
        jours_retard_mise_en_service=req.jours_retard_mise_en_service,
        jours_retard_recolement=req.jours_retard_recolement
    )
    return res

@router.post("/calculer-decompte")
def post_calculer_decompte(req: DecompteSimulateRequest):
    """Calculateur d'échéancier financier avec avance 10% (précompte 12.5%) et retenue 10% (max 7%)."""
    res = calculate_echeancier_decompte(
        montant_marche_ttc=settings.MONTANT_ESTIMATIF_TRAVAUX_TTC,
        valeur_travaux_periode_ht=req.valeur_travaux_periode_ht,
        cumul_avances_remboursees=req.cumul_avances_remboursees,
        cumul_retenues_garantie=req.cumul_retenues_garantie,
        penalites_deduites=req.penalites_deduites
    )
    return res

# =========================================================================
# M14 : BORDEREAU DES PRIX - DÉTAIL ESTIMATIF (BPDE 26 + 9 PRIX)
# =========================================================================
@router.get("/bpde-tableau")
def get_bpde_tableau(marche_type: Optional[str] = None):
    conn = get_db_connection()
    cursor = conn.cursor()

    where_clause = "WHERE marche_type = ?" if marche_type else ""
    params = (marche_type,) if marche_type else ()

    cursor.execute(f"""
    SELECT * FROM bpde_items
    {where_clause}
    ORDER BY marche_type DESC, CAST(item_code AS INTEGER) ASC, item_code ASC;
    """, params)
    rows = cursor.fetchall()

    # Totaux globaux
    cursor.execute("""
    SELECT 
        marche_type,
        SUM(total_ht) as total_ht,
        SUM(tva_amount) as total_tva,
        SUM(total_ttc) as total_ttc
    FROM bpde_items
    GROUP BY marche_type;
    """)
    totals = {r["marche_type"]: dict(r) for r in cursor.fetchall()}
    conn.close()

    items = [dict(r) for r in rows]

    return {
        "items": items,
        "totaux": totals,
        "estimatifs_cps": {
            "travaux_ttc": settings.MONTANT_ESTIMATIF_TRAVAUX_TTC,
            "maintenance_ttc": settings.MONTANT_ESTIMATIF_MAINTENANCE_TTC
        }
    }

@router.post("/bpde-modifier-prix")
def update_bpde_item(req: BpdeUpdateItem):
    """Permet de modifier un prix unitaire ou une quantité dans le BPDE interactif."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT * FROM bpde_items WHERE marche_type = ? AND item_code = ?;
    """, (req.marche_type, req.item_code))
    item = cursor.fetchone()

    if not item:
        conn.close()
        raise HTTPException(status_code=404, detail="Ligne de prix introuvable.")

    qty = req.quantity if req.quantity is not None else item["quantity"]
    pu_ht = req.unit_price_ht
    tot_ht = round(qty * pu_ht, 2)
    tva = round(tot_ht * 0.20, 2)
    tot_ttc = round(tot_ht + tva, 2)

    cursor.execute("""
    UPDATE bpde_items SET
        quantity = ?,
        unit_price_ht = ?,
        total_ht = ?,
        tva_amount = ?,
        total_ttc = ?
    WHERE marche_type = ? AND item_code = ?;
    """, (qty, pu_ht, tot_ht, tva, tot_ttc, req.marche_type, req.item_code))
    conn.commit()
    conn.close()

    log_audit("admin", "ADMINISTRATEUR", "127.0.0.1", "MODIFICATION_BPDE", "M14_BPDE", "SUCCES", f"Mise à jour Prix {req.item_code} ({req.marche_type}): PU={pu_ht:.2f} DH, Total TTC={tot_ttc:.2f} DH")

    return {
        "status": "SUCCESS",
        "item_code": req.item_code,
        "quantity": qty,
        "unit_price_ht": pu_ht,
        "total_ht": tot_ht,
        "total_ttc": tot_ttc
    }

# =========================================================================
# M11 : RAPPORTS ET EXPORTS (EXCEL, CSV, FORMATS D'EXPLOITATION)
# =========================================================================
@router.get("/exporter-csv-bilan")
def export_csv_bilan():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT s.sector, s.name, s.code, s.type, s.pipe_diameter_mm,
           t.flow_rate, t.total_index, t.pressure, t.turbidity, t.chlorine, t.timestamp
    FROM sites s
    JOIN telemetrie t ON t.id = (SELECT MAX(id) FROM telemetrie WHERE site_id = s.id)
    ORDER BY s.sector, s.name;
    """)
    rows = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow([
        "Secteur", "Code Site", "Nom Station", "Type", "Diametre (mm)",
        "Dernier Debit (m3/h)", "Index Total (m3)", "Pression (bar)",
        "Turbidite (NTU)", "Chlore Libre (mg/L)", "Horodatage Relève"
    ])

    for r in rows:
        writer.writerow([
            r["sector"], r["code"], r["name"], r["type"], r["pipe_diameter_mm"],
            str(r["flow_rate"]).replace('.', ','),
            str(r["total_index"]).replace('.', ','),
            str(r["pressure"]).replace('.', ','),
            str(r["turbidity"]).replace('.', ','),
            str(r["chlorine"]).replace('.', ','),
            r["timestamp"]
        ])

    csv_data = output.getvalue()
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ONEE_DR9_Bilan_Consommation.csv"}
    )
