"""
Gestion de la base de données locale (SQLite WAL / PostgreSQL compatible)
Marché N° 88/DR9/C/I/2026 - Conforme aux exigences On-Premise DGSSI.
"""

import sqlite3
import json
import os
from datetime import datetime
from backend.app.config import settings

# ONEE_DB_FILE permet d'isoler la base (tests de bout en bout, environnements de recette).
DB_FILE = os.getenv("ONEE_DB_FILE") or os.path.join(os.path.dirname(settings.BASE_DIR), "onee_dr9_scada.db")

def get_db_connection():
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=30)
    conn.row_factory = sqlite3.Row
    # Activer WAL mode pour hautes performances et lectures/écritures concurrentes
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Utilisateurs & Authentification 2FA
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        hashed_password TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,              -- 'ADMINISTRATEUR', 'EXPLOITANT', 'TECHNICIEN', 'DIRECTION'
        sector TEXT NOT NULL,            -- 'DR9 Tanger', 'Secteur Tanger', 'Secteur Tétouan', 'Secteur Larache', 'Secteur Al Hoceima'
        totp_secret TEXT NOT NULL,
        backup_codes TEXT NOT NULL,      -- JSON list of strings
        failed_attempts INTEGER DEFAULT 0,
        locked_until TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2. Journal d'Audit Inviolable (Conformité DGSSI & Loi 09-08) avec chaînage SHA-256
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        username TEXT NOT NULL,
        role TEXT NOT NULL,
        ip_address TEXT NOT NULL,
        action TEXT NOT NULL,
        module TEXT NOT NULL,
        status TEXT NOT NULL,            -- 'SUCCES', 'ECHEC', 'ALERTE'
        details TEXT,
        prev_hash TEXT NOT NULL,
        current_hash TEXT NOT NULL
    );
    """)

    # 3. Postes de comptage (Sites satellites 24 par défaut)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        sector TEXT NOT NULL,
        type TEXT NOT NULL,              -- 'SRM', 'Adducteur', 'Réservoir'
        lat REAL NOT NULL,
        lon REAL NOT NULL,
        datalogger_type TEXT NOT NULL,   -- 'IP68_PILE' ou 'IP65_SECTEUR'
        comm_protocol TEXT NOT NULL,     -- 'TOR', 'Modbus RTU RS485', 'RS485 MAG 8000'
        pipe_diameter_mm INTEGER,
        q_nominal REAL,                  -- m3/h
        p_nominal REAL,                  -- bar
        sensor_p_range TEXT NOT NULL,    -- '0-16 bar' ou '0-25 bar'
        battery_level REAL DEFAULT 100.0,
        battery_voltage REAL DEFAULT 3.6,
        gsm_csq INTEGER DEFAULT 28,      -- 0-31
        comm_status TEXT DEFAULT 'ONLINE', -- 'ONLINE', 'WARNING', 'OFFLINE'
        last_seen TEXT,
        firmware_version TEXT DEFAULT 'v2.4.1-dr9',
        memory_used_pct REAL DEFAULT 18.5,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 4. Télémesures (Pas de 15 min - 90 jours d'historique)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS telemetrie (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        site_id INTEGER NOT NULL,
        timestamp TEXT NOT NULL,
        flow_rate REAL NOT NULL,         -- Débit instantané m3/h
        total_index REAL NOT NULL,       -- Index volumétrique cumulé m3
        pressure REAL NOT NULL,          -- Pression en bar
        turbidity REAL NOT NULL,         -- Turbidité en NTU (0-10 NTU)
        chlorine REAL NOT NULL,          -- Chlore libre en mg/l (0-2 mg/l)
        battery_level REAL DEFAULT 100.0,
        gsm_csq INTEGER DEFAULT 28,
        status TEXT DEFAULT 'OK',        -- 'OK', 'ALERTE', 'CRITIQUE'
        source TEXT DEFAULT 'RECONCILED',-- 'SECTEUR', 'DR9', 'RECONCILED'
        FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE CASCADE
    );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_telemetrie_site_time ON telemetrie (site_id, timestamp);")

    # 5. Réconciliation de la Double Transmission Simultanée
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS reconciliation_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        packet_time TEXT NOT NULL,
        site_id INTEGER NOT NULL,
        secteur_received INTEGER DEFAULT 0, -- 1 si reçu par frontal secteur
        secteur_time TEXT,
        dr9_received INTEGER DEFAULT 0,     -- 1 si reçu par frontal DR9
        dr9_time TEXT,
        time_delta_ms INTEGER DEFAULT 0,
        flow_secteur REAL,
        flow_dr9 REAL,
        status TEXT NOT NULL,              -- 'PARFAIT', 'ECART_VALEUR', 'PERTE_SECTEUR', 'PERTE_DR9'
        FOREIGN KEY (site_id) REFERENCES sites(id)
    );
    """)

    # 6. Alarmes & Cycle de vie
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS alarmes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        site_id INTEGER NOT NULL,
        code TEXT NOT NULL,
        type TEXT NOT NULL,              -- 'FUITE', 'CASSE', 'ANOMALIE_INDEX', 'FRAUDE', 'PRESSION', 'QUALITE', 'TELECOM', 'BATTERIE'
        severity TEXT NOT NULL,          -- 'CRITIQUE', 'MAJEURE', 'MINEURE'
        message TEXT NOT NULL,
        recommendation TEXT NOT NULL,
        timestamp_raised TEXT NOT NULL,
        timestamp_notified TEXT,
        timestamp_ack TEXT,
        ack_by TEXT,
        ack_comment TEXT,
        timestamp_closed TEXT,
        closed_by TEXT,
        status TEXT DEFAULT 'APPARUE',   -- 'APPARUE', 'NOTIFIEE', 'ACQUITTEE', 'CLOTUREE'
        sms_sent INTEGER DEFAULT 0,
        FOREIGN KEY (site_id) REFERENCES sites(id)
    );
    """)

    # 7. Passerelle SMS simulée
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS sms_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        recipient_name TEXT NOT NULL,
        phone_number TEXT NOT NULL,
        sector TEXT NOT NULL,
        message TEXT NOT NULL,
        trigger_alarm_id INTEGER,
        status TEXT DEFAULT 'ENVOYE',     -- 'ENVOYE', 'ECHEC'
        modem_at_response TEXT DEFAULT 'AT+CMGS OK'
    );
    """)

    # 8. Inventaire Équipements & Étalonnages
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS equipements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        site_id INTEGER NOT NULL,
        category TEXT NOT NULL,          -- 'DATALOGGER_PILE', 'DATALOGGER_SECTEUR', 'CAPTEUR_PRESSION', 'MAG8000', 'TURBIDIMETRE', 'CHLORE'
        brand_model TEXT NOT NULL,
        serial_number TEXT UNIQUE NOT NULL,
        install_date TEXT NOT NULL,
        warranty_end TEXT NOT NULL,
        last_calib_date TEXT NOT NULL,
        next_calib_date TEXT NOT NULL,
        status TEXT DEFAULT 'CONFORME',   -- 'CONFORME', 'A_ETALONNER', 'HORS_SERVICE'
        notes TEXT,
        FOREIGN KEY (site_id) REFERENCES sites(id)
    );
    """)

    # 9. GMAO (Maintenance Préventive & Curative avec SLAs exacts)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS gmao_tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_code TEXT UNIQUE NOT NULL,
        site_id INTEGER NOT NULL,
        type TEXT NOT NULL,              -- 'PREVENTIF', 'CURATIF'
        category TEXT NOT NULL,          -- 'INGENIEUR', 'TECHNICIEN'
        reported_channel TEXT NOT NULL,  -- 'FAX', 'EMAIL', 'SYSTEME'
        reported_date TEXT NOT NULL,
        arrival_deadline TEXT,           -- <= 48 h pour curatif
        actual_arrival TEXT,
        repair_deadline TEXT,            -- <= 6 jours calendaires pour curatif
        actual_repair TEXT,
        description TEXT NOT NULL,
        actions_taken TEXT,
        parts_replaced TEXT,
        technician_name TEXT,
        status TEXT DEFAULT 'OUVERT',    -- 'OUVERT', 'SUR_SITE', 'REPARE', 'CLOTURE'
        penalty_amount_dh REAL DEFAULT 0.0,
        penalty_justification TEXT,
        FOREIGN KEY (site_id) REFERENCES sites(id)
    );
    """)

    # 10. Suivi du Marché Contractuel (12 mois, Décomptes, Avance, Retenue)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS marche_jalons (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        code TEXT UNIQUE NOT NULL,
        phase TEXT NOT NULL,             -- 'DOSSIER_EXECUTION', 'TRAVAUX', 'SEMI_INDUSTRIEL', 'INDUSTRIEL'
        title TEXT NOT NULL,
        duration_months REAL NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        progress_pct REAL DEFAULT 0.0,
        status TEXT DEFAULT 'EN_COURS',  -- 'NON_DEMARRE', 'EN_COURS', 'VALIDE', 'RETARD'
        penalty_dh REAL DEFAULT 0.0
    );
    """)

    # 11. Décomptes et Échéancier Financier
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS decomptes_financiers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        decompte_num INTEGER NOT NULL,
        date_attachement TEXT NOT NULL,
        dossier_exec_val_ht REAL DEFAULT 0.0,
        materiel_livre_val_ht REAL DEFAULT 0.0,
        materiel_pose_val_ht REAL DEFAULT 0.0,
        chantier_val_ht REAL DEFAULT 0.0,
        total_travaux_ht REAL NOT NULL,
        tva_20 REAL NOT NULL,
        total_travaux_ttc REAL NOT NULL,
        precompte_avance_dh REAL NOT NULL,   -- 12,5 %
        retenue_garantie_dh REAL NOT NULL,   -- 10 % (plafonné à 7 % total)
        penalite_deduite_dh REAL DEFAULT 0.0,
        net_a_payer_ttc REAL NOT NULL,
        status TEXT DEFAULT 'ORDONNANCE'     -- 'SOUMIS', 'ORDONNANCE', 'PAYE'
    );
    """)

    # 12. Bordereau des Prix (26 Travaux + 9 Maintenance)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS bpde_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        marche_type TEXT NOT NULL,       -- 'TRAVAUX' ou 'MAINTENANCE'
        item_code TEXT NOT NULL,         -- '1' à '26' ou 'M1' à 'M9'
        composant TEXT NOT NULL,
        label TEXT NOT NULL,
        unit TEXT NOT NULL,              -- 'Ft', 'U', 'Jour'
        quantity REAL NOT NULL,
        unit_price_ht REAL DEFAULT 0.0,
        total_ht REAL DEFAULT 0.0,
        tva_amount REAL DEFAULT 0.0,
        total_ttc REAL DEFAULT 0.0
    );
    """)

    # 13. Formation (15 Agents, Seuil 75/100)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS formation_agents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        matricule TEXT UNIQUE NOT NULL,
        nom_prenom TEXT NOT NULL,
        entite TEXT NOT NULL,            -- 'DR9 Tanger', 'Secteur Tanger', 'Secteur Tétouan', etc.
        module_nom TEXT NOT NULL,        -- 'Exploitation (2 jours)' ou 'Maintenance (2 jours)'
        date_session TEXT NOT NULL,
        presence_jour1 INTEGER DEFAULT 1,
        presence_jour2 INTEGER DEFAULT 1,
        evaluation_score REAL DEFAULT 85.0,
        valide INTEGER DEFAULT 1,        -- 1 si score >= 75
        certificat_ref TEXT
    );
    """)

    # 14. HSE & Procédure Amiante-Ciment
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS amiante_permits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        permit_ref TEXT UNIQUE NOT NULL,
        site_id INTEGER NOT NULL,
        date_intervention TEXT NOT NULL,
        intervenant TEXT NOT NULL,
        regle1_decoupe_sec_interdite INTEGER DEFAULT 1,   -- 1 OBLIGATOIRE
        regle2_arrosage_permanent INTEGER DEFAULT 1,      -- 1 OBLIGATOIRE
        regle3_outils_lents_uniquement INTEGER DEFAULT 1, -- 1 OBLIGATOIRE
        regle4_epi_ffp3_combinaison INTEGER DEFAULT 1,    -- 1 OBLIGATOIRE
        regle5_dechets_sacs_scelles INTEGER DEFAULT 1,    -- 1 OBLIGATOIRE
        inspecteur_nom TEXT NOT NULL,
        validation_status TEXT DEFAULT 'AUTORISE',        -- 'AUTORISE', 'BLOQUE'
        FOREIGN KEY (site_id) REFERENCES sites(id)
    );
    """)

    # 15. Demandes de devis en ligne (formulaire public)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS devis_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        reference TEXT UNIQUE,
        created_at TEXT NOT NULL,
        nom TEXT NOT NULL,
        societe TEXT,
        email TEXT NOT NULL,
        telephone TEXT,
        objet TEXT NOT NULL,
        secteur TEXT,
        description TEXT NOT NULL,
        ip_address TEXT,
        statut TEXT DEFAULT 'NOUVEAU',           -- 'NOUVEAU', 'TRAITE'
        email_status TEXT DEFAULT 'EN_ATTENTE',  -- 'EN_ATTENTE', 'ENVOYE', 'ECHEC'
        email_error TEXT
    );
    """)

    # 16. Journal des e-mails émis (sur le modèle de sms_logs)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS email_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        devis_id INTEGER,
        recipient TEXT NOT NULL,
        subject TEXT NOT NULL,
        kind TEXT NOT NULL,                      -- 'NOTIFICATION', 'ACCUSE_RECEPTION'
        status TEXT NOT NULL,                    -- 'ENVOYE', 'ECHEC'
        error TEXT
    );
    """)

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("[OK] Base de données initialisée avec succès.")
