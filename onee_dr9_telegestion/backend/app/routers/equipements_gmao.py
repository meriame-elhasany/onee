"""
Router Parc d'Équipements et GMAO (Modules M7 & M12).
Gestion des dataloggers, étalonnages, campagnes préventives (10 sem) et SLAs curatifs (48h / 6j).
"""

from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from backend.app.database import get_db_connection
from backend.app.services.calculations import calculate_maintenance_penalties
from backend.app.config import settings
from backend.app.security import log_audit

router = APIRouter(prefix="/api/gmao", tags=["Parc Matériel & GMAO"])

class TicketCreateRequest(BaseModel):
    site_id: int
    type: str             # 'PREVENTIF' ou 'CURATIF'
    category: str         # 'INGENIEUR' ou 'TECHNICIEN'
    reported_channel: str # 'FAX', 'EMAIL', 'SYSTEME'
    description: str
    technician_name: str

class TicketResolveRequest(BaseModel):
    ticket_id: int
    actions_taken: str
    parts_replaced: Optional[str] = "Aucune"
    actual_arrival: Optional[str] = None
    actual_repair: Optional[str] = None

# =========================================================================
# M7 : PARC D'ÉQUIPEMENTS ET INSTRUMENTATION
# =========================================================================
@router.get("/equipements-inventaire")
def get_equipements_inventaire(category: Optional[str] = None, site_id: Optional[int] = None):
    conn = get_db_connection()
    cursor = conn.cursor()

    conditions = []
    params = []

    if category:
        conditions.append("e.category = ?")
        params.append(category)
    if site_id:
        conditions.append("e.site_id = ?")
        params.append(site_id)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    cursor.execute(f"""
    SELECT e.*, s.name as site_name, s.code as site_code, s.sector, s.battery_level, s.gsm_csq, s.firmware_version
    FROM equipements e
    JOIN sites s ON s.id = e.site_id
    {where_clause}
    ORDER BY e.next_calib_date ASC;
    """, params)
    rows = cursor.fetchall()
    conn.close()

    result = []
    today_str = datetime.utcnow().strftime("%Y-%m-%d")

    for r in rows:
        d = dict(r)
        # Calcul du statut d'étalonnage
        next_calib = d["next_calib_date"]
        d_calib = datetime.strptime(next_calib, "%Y-%m-%d")
        d_now = datetime.strptime(today_str, "%Y-%m-%d")
        days_left = (d_calib - d_now).days

        if days_left < 0:
            d["calib_status"] = "EXPIRE"
            d["calib_color"] = "#ef4444"
        elif days_left <= 30:
            d["calib_status"] = "A_RENOUVELER_URGENT"
            d["calib_color"] = "#f59e0b"
        else:
            d["calib_status"] = "VALIDE"
            d["calib_color"] = "#10b981"

        d["days_until_calib"] = days_left
        result.append(d)

    return result

# =========================================================================
# M12 : GMAO - CAMPAGNE PRÉVENTIVE (10 SEMAINES = 8 + 2)
# =========================================================================
@router.get("/campagne-preventive-planning")
def get_campagne_preventive_planning():
    """Planning annuel validé de la campagne préventive (10 semaines)."""
    weeks_schedule = []
    sectors = ["Secteur Tanger", "Secteur Tétouan", "Secteur Larache", "Secteur Al Hoceima"]

    # Semaines 1 à 8 : Travaux de terrain par secteur
    for w in range(1, 9):
        sec = sectors[(w - 1) // 2]
        weeks_schedule.append({
            "semaine_num": w,
            "type_phase": "TERRAIN_8_SEMAINES",
            "secteur_cible": sec,
            "taches": [
                "Nettoyage crépines et chambres de comptage",
                "Contrôle étanchéité presse-étoupe et raccords",
                "Étalonnage in-situ capteurs de pression et qualité",
                "Contrôle tension pile lithium / batterie 24V",
                "Test radio GSM / niveau signal CSQ"
            ],
            "avancement_pct": 100.0 if w <= 4 else (60.0 if w == 5 else 0.0),
            "statut": "TERMINE" if w <= 4 else ("EN_COURS" if w == 5 else "A_VENIR")
        })

    # Semaines 9 et 10 : Vérification, sauvegardes bases de données et rapports
    weeks_schedule.append({
        "semaine_num": 9,
        "type_phase": "AUDIT_ET_RAPPORTS_2_SEMAINES",
        "secteur_cible": "DR9 Tanger (Central)",
        "taches": [
            "Sauvegarde complète immuable des bases de données",
            "Mises à jour logicielles de sécurité et patchs OS",
            "Vérification de l'intégrité de la chaîne d'audit DGSSI",
            "Audit croisé des bilans volumétriques SRM"
        ],
        "avancement_pct": 0.0,
        "statut": "A_VENIR"
    })
    weeks_schedule.append({
        "semaine_num": 10,
        "type_phase": "AUDIT_ET_RAPPORTS_2_SEMAINES",
        "secteur_cible": "DR9 Tanger & ONEE Direction",
        "taches": [
            "Édition du rapport annuel de maintenance préventive",
            "Délivrance contradictoire des certificats d'étalonnage",
            "Réunion de clôture de campagne avec la Direction Régionale"
        ],
        "avancement_pct": 0.0,
        "statut": "A_VENIR"
    })

    return {
        "marche_reference": "88/DR9/C/I/2026 - Maintenance 5 ans",
        "duree_totale_semaines": 10,
        "decomposition": "8 semaines terrain + 2 semaines vérification et rapports",
        "planning": weeks_schedule
    }

# =========================================================================
# M12 : GMAO - TICKETS CURATIFS, SLAs (48h / 6j) ET CALCUL DES PÉNALITÉS
# =========================================================================
@router.get("/tickets")
def list_tickets(status: Optional[str] = None):
    conn = get_db_connection()
    cursor = conn.cursor()

    where_clause = "WHERE g.status = ?" if status else ""
    params = (status,) if status else ()

    cursor.execute(f"""
    SELECT g.*, s.name as site_name, s.code as site_code, s.sector
    FROM gmao_tickets g
    JOIN sites s ON s.id = g.site_id
    {where_clause}
    ORDER BY g.id DESC;
    """, params)
    rows = cursor.fetchall()
    conn.close()

    return [dict(r) for r in rows]

@router.post("/tickets/creer")
def creer_ticket(req: TicketCreateRequest):
    conn = get_db_connection()
    cursor = conn.cursor()

    now = datetime.utcnow()
    now_str = now.strftime("%Y-%m-%d %H:%M:%S")

    # Calcul automatique des délais SLA stricts du CPS
    # Arrivée sur site <= 48 h
    deadline_arrival = (now + timedelta(hours=48)).strftime("%Y-%m-%d %H:%M:%S")
    # Réparation <= 6 jours calendaires (144 h)
    deadline_repair = (now + timedelta(days=6)).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("SELECT COUNT(*) FROM gmao_tickets;")
    count = cursor.fetchone()[0] + 1
    ticket_code = f"TICK-2026-{count:03d}"

    cursor.execute("""
    INSERT INTO gmao_tickets (
        ticket_code, site_id, type, category, reported_channel, reported_date,
        arrival_deadline, repair_deadline, description, technician_name, status
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OUVERT');
    """, (
        ticket_code, req.site_id, req.type, req.category, req.reported_channel,
        now_str, deadline_arrival, deadline_repair, req.description, req.technician_name
    ))
    ticket_id = cursor.lastrowid
    conn.commit()
    conn.close()

    log_audit(req.technician_name, "TECHNICIEN", "127.0.0.1", "CREATION_TICKET_GMAO", "M12_GMAO", "SUCCES", f"Ticket {ticket_code} ouvert (SLA: 48h arrivée, 6j réparation)")

    return {
        "status": "SUCCESS",
        "ticket_id": ticket_id,
        "ticket_code": ticket_code,
        "arrival_deadline": deadline_arrival,
        "repair_deadline": deadline_repair
    }

@router.post("/tickets/resoudre")
def resoudre_ticket(req: TicketResolveRequest):
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM gmao_tickets WHERE id = ?;", (req.ticket_id,))
    ticket = cursor.fetchone()
    if not ticket:
        conn.close()
        raise HTTPException(status_code=404, detail="Ticket introuvable.")

    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    arrival_time_str = req.actual_arrival or now_str
    repair_time_str = req.actual_repair or now_str

    # Calcul des dépassements SLA en heures
    t_report = datetime.strptime(ticket["reported_date"], "%Y-%m-%d %H:%M:%S")
    t_arrival = datetime.strptime(arrival_time_str, "%Y-%m-%d %H:%M:%S")
    t_repair = datetime.strptime(repair_time_str, "%Y-%m-%d %H:%M:%S")

    heures_ecoulees_arrivee = (t_arrival - t_report).total_seconds() / 3600.0
    heures_retard_arrivee = max(0, int(heures_ecoulees_arrivee - settings.SLA_ARRIVEE_SITE_CURATIF_HEURES))

    jours_ecoules_reparation = (t_repair - t_report).total_seconds() / 86400.0
    heures_retard_reparation = max(0, int((jours_ecoules_reparation - settings.SLA_REPARATION_CURATIF_JOURS) * 24.0))

    # Coût unitaire d'intervention pour la pénalité (selon catégorie Ingénieur ou Technicien)
    cout_intervention = 6200.0 if ticket["category"] == "INGENIEUR" else 2900.0

    # Calcul via le moteur contractuel Section 6 (3%/j, 2%/h, plafond 10%)
    pen_calc = calculate_maintenance_penalties(
        montant_global_maintenance_ttc=settings.MONTANT_ESTIMATIF_MAINTENANCE_TTC,
        montant_intervention_concernee_ht=cout_intervention,
        heures_retard_reponse_curative=heures_retard_arrivee,
        heures_retard_reparation_curative=heures_retard_reparation
    )

    penalty_amount = pen_calc["penalite_reelle_appliquee"]
    justification = f"Retard arrivée: {heures_retard_arrivee}h | Retard réparation: {heures_retard_reparation}h | Pénalité: {penalty_amount:.2f} DH"

    cursor.execute("""
    UPDATE gmao_tickets SET
        status = 'CLOTURE',
        actual_arrival = ?,
        actual_repair = ?,
        actions_taken = ?,
        parts_replaced = ?,
        penalty_amount_dh = ?,
        penalty_justification = ?
    WHERE id = ?;
    """, (arrival_time_str, repair_time_str, req.actions_taken, req.parts_replaced, penalty_amount, justification, req.ticket_id))
    conn.commit()
    conn.close()

    log_audit("system", "TECHNICIEN", "127.0.0.1", "CLOTURE_TICKET_GMAO", "M12_GMAO", "SUCCES", f"Ticket #{req.ticket_id} clôturé. {justification}")

    return {
        "status": "SUCCESS",
        "ticket_id": req.ticket_id,
        "sla_respecte": (heures_retard_arrivee == 0 and heures_retard_reparation == 0),
        "heures_retard_arrivee": heures_retard_arrivee,
        "heures_retard_reparation": heures_retard_reparation,
        "penalites_maintenance_dh": penalty_amount,
        "details_calcul": pen_calc
    }
