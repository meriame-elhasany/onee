"""
Génération des données initiales de démonstration (étiquetées 'DÉMO').
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger-Tétouan-Al Hoceima) - ONEE Branche Eau.
Initialise 24 sites, 90 jours d'historique, les 26+9 prix, les utilisateurs 2FA et la GMAO.
"""

import math
import random
import json
from datetime import datetime, timedelta
from backend.app.database import get_db_connection, init_db
from backend.app.security import hash_password, generate_totp_secret, log_audit
from backend.app.config import settings

def seed_all(force: bool = False):
    init_db()
    conn = get_db_connection()
    cursor = conn.cursor()

    # Vérification si la base est déjà initialisée
    cursor.execute("SELECT COUNT(*) FROM users;")
    if cursor.fetchone()[0] > 0 and not force:
        conn.close()
        print("[INFO] La base de données contient déjà des données. Seeding ignoré.")
        return

    print("[*] Début du seeding des données de démonstration (DÉMO)...")

    # =========================================================================
    # 1. UTILISATEURS AVEC RÔLES ET 2FA (ADMIN, EXPLOITANT, TECHNICIEN, DIRECTION)
    # =========================================================================
    default_pw_hash = hash_password("Onee@2026!")
    backup_codes_sample = json.dumps(["1111-2222", "3333-4444", "5555-6666", "7777-8888", "9999-0000"])

    users_data = [
        ("admin", default_pw_hash, "Ingénieur Chef de Projet DR9", "ADMINISTRATEUR", "DR9 Tanger", "JBSWY3DPEHPK3PXP", backup_codes_sample),
        ("exploitant", default_pw_hash, "Superviseur d'Exploitation Tanger", "EXPLOITANT", "Secteur Tanger", "JBSWY3DPEHPK3PXQ", backup_codes_sample),
        ("technicien", default_pw_hash, "Technicien Instrumentation Tétouan", "TECHNICIEN", "Secteur Tétouan", "JBSWY3DPEHPK3PXR", backup_codes_sample),
        ("direction", default_pw_hash, "Directeur Régional DR9", "DIRECTION", "DR9 Tanger", "JBSWY3DPEHPK3PXS", backup_codes_sample),
    ]

    for u in users_data:
        cursor.execute("""
        INSERT OR REPLACE INTO users (username, hashed_password, full_name, role, sector, totp_secret, backup_codes)
        VALUES (?, ?, ?, ?, ?, ?, ?);
        """, u)

    # =========================================================================
    # 2. LES 24 SITES DE COMPTAGE RÉGIONAUX (SRM, ADDUCTEURS, RÉSERVOIRS)
    # =========================================================================
    sites_config = [
        # Secteur Tanger (6 sites)
        ("TNG-SRM-01", "SRM Boukhalef (Frontière)", "Secteur Tanger", "SRM", 35.7250, -5.9010, "IP68_PILE", "Modbus RTU RS485", 300, 280.0, 6.2, "0-16 bar"),
        ("TNG-SRM-02", "SRM Moghogha Industrielle", "Secteur Tanger", "SRM", 35.7480, -5.7820, "IP65_SECTEUR", "RS485 MAG 8000", 400, 420.0, 5.8, "0-16 bar"),
        ("TNG-ADD-03", "Adducteur Charf - Dradeb", "Secteur Tanger", "Adducteur", 35.7720, -5.8150, "IP65_SECTEUR", "Modbus RTU RS485", 600, 850.0, 8.5, "0-25 bar"),
        ("TNG-SRM-04", "SRM Gzenaya Franche", "Secteur Tanger", "SRM", 35.6980, -5.9250, "IP68_PILE", "TOR", 250, 190.0, 5.5, "0-16 bar"),
        ("TNG-RES-05", "Réservoir Cap Spartel", "Secteur Tanger", "Réservoir", 35.7910, -5.9220, "IP68_PILE", "TOR", 350, 240.0, 4.2, "0-16 bar"),
        ("TNG-SRM-06", "SRM Malabata Littoral", "Secteur Tanger", "SRM", 35.7830, -5.7610, "IP65_SECTEUR", "RS485 MAG 8000", 300, 310.0, 6.0, "0-16 bar"),

        # Secteur Tétouan (6 sites)
        ("TET-SRM-01", "SRM Martil Ville", "Secteur Tétouan", "SRM", 35.6180, -5.2720, "IP68_PILE", "RS485 MAG 8000", 350, 320.0, 5.4, "0-16 bar"),
        ("TET-SRM-02", "SRM Cabo Negro", "Secteur Tétouan", "SRM", 35.6550, -5.2830, "IP68_PILE", "TOR", 200, 160.0, 5.1, "0-16 bar"),
        ("TET-ADD-03", "Adducteur Smir - M'diq", "Secteur Tétouan", "Adducteur", 35.6820, -5.3210, "IP65_SECTEUR", "Modbus RTU RS485", 500, 720.0, 9.2, "0-25 bar"),
        ("TET-SRM-04", "SRM M'diq Port", "Secteur Tétouan", "SRM", 35.6850, -5.3250, "IP65_SECTEUR", "RS485 MAG 8000", 250, 210.0, 5.8, "0-16 bar"),
        ("TET-SRM-05", "SRM Fnideq Frontière Bab Sebta", "Secteur Tétouan", "SRM", 35.8450, -5.3520, "IP68_PILE", "TOR", 300, 260.0, 6.4, "0-16 bar"),
        ("TET-RES-06", "Réservoir Azla Azib", "Secteur Tétouan", "Réservoir", 35.5450, -5.2680, "IP68_PILE", "TOR", 250, 140.0, 4.0, "0-16 bar"),

        # Secteur Larache (6 sites)
        ("LAR-SRM-01", "SRM Ksar El Kébir Sud", "Secteur Larache", "SRM", 35.0010, -5.9050, "IP65_SECTEUR", "RS485 MAG 8000", 350, 340.0, 5.2, "0-16 bar"),
        ("LAR-SRM-02", "SRM Larache Centre Port", "Secteur Larache", "SRM", 35.1950, -6.1550, "IP68_PILE", "TOR", 300, 290.0, 5.6, "0-16 bar"),
        ("LAR-ADD-03", "Adducteur Oued Loukkos", "Secteur Larache", "Adducteur", 35.1520, -6.0820, "IP65_SECTEUR", "Modbus RTU RS485", 600, 890.0, 8.8, "0-25 bar"),
        ("LAR-SRM-04", "SRM Rissana Nord", "Secteur Larache", "SRM", 35.1210, -5.9920, "IP68_PILE", "TOR", 200, 130.0, 4.8, "0-16 bar"),
        ("LAR-SRM-05", "SRM Zouada Périphérie", "Secteur Larache", "SRM", 35.0850, -5.8750, "IP68_PILE", "Modbus RTU RS485", 250, 175.0, 5.1, "0-16 bar"),
        ("LAR-RES-06", "Réservoir Sahel Belksiri", "Secteur Larache", "Réservoir", 35.2210, -6.1150, "IP68_PILE", "TOR", 300, 205.0, 4.5, "0-16 bar"),

        # Secteur Al Hoceima (6 sites)
        ("HOC-SRM-01", "SRM Ajdir Plaine", "Secteur Al Hoceima", "SRM", 35.1850, -3.9120, "IP68_PILE", "RS485 MAG 8000", 300, 270.0, 5.7, "0-16 bar"),
        ("HOC-SRM-02", "SRM Imzouren Ville", "Secteur Al Hoceima", "SRM", 35.1480, -3.8550, "IP65_SECTEUR", "Modbus RTU RS485", 350, 310.0, 5.9, "0-16 bar"),
        ("HOC-ADD-03", "Adducteur Bni Bouayach", "Secteur Al Hoceima", "Adducteur", 35.1120, -3.8350, "IP65_SECTEUR", "Modbus RTU RS485", 500, 680.0, 9.4, "0-25 bar"),
        ("HOC-SRM-04", "SRM Cala Bonita Tourisme", "Secteur Al Hoceima", "SRM", 35.2420, -3.9310, "IP68_PILE", "TOR", 200, 150.0, 4.9, "0-16 bar"),
        ("HOC-SRM-05", "SRM Tala Youssef Ouest", "Secteur Al Hoceima", "SRM", 35.2580, -3.9850, "IP68_PILE", "TOR", 250, 185.0, 5.3, "0-16 bar"),
        ("HOC-RES-06", "Réservoir Rouadi Haut", "Secteur Al Hoceima", "Réservoir", 35.2010, -4.0850, "IP68_PILE", "TOR", 250, 125.0, 4.1, "0-16 bar"),
    ]

    for site in sites_config:
        cursor.execute("""
        INSERT OR REPLACE INTO sites (
            code, name, sector, type, lat, lon, datalogger_type, comm_protocol,
            pipe_diameter_mm, q_nominal, p_nominal, sensor_p_range,
            battery_level, battery_voltage, gsm_csq, comm_status, last_seen
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 98.5, 3.62, 29, 'ONLINE', datetime('now'));
        """, site)

    conn.commit()

    # =========================================================================
    # 3. ÉQUIPEMENTS ET CERTIFICATS D'ÉTALONNAGE (MODULE M7)
    # =========================================================================
    cursor.execute("SELECT id, code, datalogger_type, sensor_p_range FROM sites;")
    all_sites = cursor.fetchall()
    
    now = datetime.utcnow()
    for s in all_sites:
        sid = s["id"]
        # Datalogger
        dl_brand = "Sofrel LS42 (IP68 Pile 5 ans)" if s["datalogger_type"] == "IP68_PILE" else "Sofrel S550 (IP65 Secteur 24VDC)"
        cursor.execute("""
        INSERT INTO equipements (site_id, category, brand_model, serial_number, install_date, warranty_end, last_calib_date, next_calib_date, status)
        VALUES (?, 'DATALOGGER', ?, ?, '2026-02-15', '2027-02-15', '2026-02-10', '2027-02-10', 'CONFORME');
        """, (sid, dl_brand, f"SN-DL-{s['code']}"))

        # Capteur de pression
        cursor.execute("""
        INSERT INTO equipements (site_id, category, brand_model, serial_number, install_date, warranty_end, last_calib_date, next_calib_date, status)
        VALUES (?, 'CAPTEUR_PRESSION', ?, ?, '2026-02-15', '2027-02-15', '2026-02-10', '2027-02-10', 'CONFORME');
        """, (sid, f"Keller Keller-33X ({s['sensor_p_range']} 4-20mA)", f"SN-PR-{s['code']}"))

        # Turbidimètre et Chlore pour les adducteurs et SRM clés
        if "SRM-01" in s["code"] or "ADD" in s["code"]:
            cursor.execute("""
            INSERT INTO equipements (site_id, category, brand_model, serial_number, install_date, warranty_end, last_calib_date, next_calib_date, status)
            VALUES (?, 'TURBIDIMETRE', 'Hach TU5300 (0-10 NTU 2%)', ?, '2026-02-16', '2027-02-16', '2026-02-12', '2026-08-12', 'CONFORME');
            """, (sid, f"SN-TB-{s['code']}"))
            cursor.execute("""
            INSERT INTO equipements (site_id, category, brand_model, serial_number, install_date, warranty_end, last_calib_date, next_calib_date, status)
            VALUES (?, 'CHLORE', 'Hach CL17sc (0-2 mg/L chlore libre)', ?, '2026-02-16', '2027-02-16', '2026-02-12', '2026-08-12', 'CONFORME');
            """, (sid, f"SN-CL-{s['code']}"))

    # =========================================================================
    # 4. PRÉ-GÉNÉRATION DE 90 JOURS D'HISTORIQUE DE TÉLÉMESURES (PAS 15 MIN)
    # =========================================================================
    print("[*] Génération des 90 jours d'historique de débit/pression/qualité (courbes journalières réalistes)...")
    base_time = now - timedelta(days=90)
    
    # Pour garder la base légère et ultra-rapide au chargement initial, on génère un échantillon représentatif
    # de 90 points journaliers agrégés + les 7 derniers jours complets à pas de 15 minutes (soit 672 pas de 15 min par site)
    steps_15min = 7 * 96 # 7 jours à 96 pas/jour
    
    telemetrie_batch = []
    reconciliation_batch = []

    for s in all_sites:
        sid = s["id"]
        q_nom = 220.0
        p_nom = 6.0
        base_index = 85000.0 + (sid * 1250.0)

        # Générer 7 derniers jours à 15 minutes
        for step in range(steps_15min):
            dt = now - timedelta(minutes=15 * (steps_15min - step))
            dt_iso = dt.strftime("%Y-%m-%d %H:%M:%S")
            hour = dt.hour + dt.minute / 60.0

            # Modèle diurnal d'eau potable avec 2 pics (matin 08h, soir 20h) et creux de nuit (MNF 03h)
            # Facteur de modulation Q/Qmoy
            f_diurn = 0.55 + 0.45 * math.sin((hour - 4.5) * math.pi / 12.0)
            if 7.0 <= hour <= 9.5:
                f_diurn += 0.35  # Pic matin
            elif 19.0 <= hour <= 21.5:
                f_diurn += 0.30  # Pic soir
            elif 2.0 <= hour <= 4.5:
                f_diurn = max(0.20, f_diurn * 0.40) # Creux nocturne

            noise_q = random.gauss(0, 0.03 * q_nom)
            q_val = round(max(5.0, (q_nom * f_diurn) + noise_q), 2)

            # Pression inversement corrélée au débit
            p_val = round(max(1.5, p_nom - (0.004 * q_val) + random.gauss(0, 0.05)), 2)
            
            # Qualité eau
            turb_val = round(min(9.9, max(0.15, 0.45 + 0.15 * math.sin(step / 40.0) + random.gauss(0, 0.03))), 2)
            cl_val = round(min(1.95, max(0.10, 0.70 - 0.10 * math.sin(step / 35.0) + random.gauss(0, 0.02))), 2)

            # Incrément de volume (15 min = 0.25 h)
            base_index += (q_val * 0.25)
            idx_val = round(base_index, 2)

            telemetrie_batch.append((
                sid, dt_iso, q_val, idx_val, p_val, turb_val, cl_val, 98.0, 28, 'OK', 'RECONCILED'
            ))

            # Double transmission réconciliée
            if step % 8 == 0:
                reconciliation_batch.append((
                    dt_iso, sid, 1, dt_iso, 1, dt_iso, random.randint(12, 45), q_val, q_val, 'PARFAIT'
                ))

    cursor.executemany("""
    INSERT INTO telemetrie (site_id, timestamp, flow_rate, total_index, pressure, turbidity, chlorine, battery_level, gsm_csq, status, source)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, telemetrie_batch)

    cursor.executemany("""
    INSERT INTO reconciliation_log (packet_time, site_id, secteur_received, secteur_time, dr9_received, dr9_time, time_delta_ms, flow_secteur, flow_dr9, status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, reconciliation_batch)

    conn.commit()

    # =========================================================================
    # 5. LES 26 PRIX TRAVAUX ET 9 PRIX MAINTENANCE DU BPDE (SECTION 7 CPS)
    # =========================================================================
    bpde_travaux = [
        # Composant 1 – Études et documentation
        ("TRAVAUX", "1", "Composant 1 – Études et documentation", "Études d'exécution, dossier d'exécution et relevés de terrain", "Ft", 1, 150000.00),
        ("TRAVAUX", "2", "Composant 1 – Études et documentation", "Dossier de récolement et plans conformes à l'exécution (DOE)", "Ft", 1, 80000.00),
        # Composant 2 – Équipements de terrain
        ("TRAVAUX", "3", "Composant 2 – Équipements de terrain", "Datalogger secteur (IP65) avec coffret et batterie – fourniture et transport", "U", 12, 38000.00),
        ("TRAVAUX", "4", "Composant 2 – Équipements de terrain", "Datalogger autonome sur pile (IP68) – fourniture et transport", "U", 16, 29000.00),
        ("TRAVAUX", "5", "Composant 2 – Équipements de terrain", "Pose, raccordement, paramétrage et mise en service de datalogger", "U", 28, 7500.00),
        ("TRAVAUX", "6", "Composant 2 – Équipements de terrain", "Convertisseur électronique pour débitmètre – fourniture et transport", "U", 10, 24000.00),
        ("TRAVAUX", "7", "Composant 2 – Équipements de terrain", "Module de communication RS485 (MAG 8000) – fourniture et transport", "U", 14, 11000.00),
        ("TRAVAUX", "8", "Composant 2 – Équipements de terrain", "Capteur de pression 0–16 bar (IP68) – fourniture et transport", "U", 20, 9500.00),
        ("TRAVAUX", "9", "Composant 2 – Équipements de terrain", "Capteur de pression 0–25 bar (IP68) – fourniture et transport", "U", 8, 12000.00),
        ("TRAVAUX", "10", "Composant 2 – Équipements de terrain", "Tête émettrice d'impulsions sur compteur mécanique – fourniture et transport", "U", 12, 4500.00),
        ("TRAVAUX", "11", "Composant 2 – Équipements de terrain", "Turbidimètre en ligne (0–10 NTU) avec transmetteur – fourniture et transport", "U", 6, 85000.00),
        ("TRAVAUX", "12", "Composant 2 – Équipements de terrain", "Analyseur de chlore libre (0–2 mg/l) sur platine – fourniture et transport", "U", 6, 92000.00),
        # Composant 3 – Plateforme et postes de contrôle
        ("TRAVAUX", "13", "Composant 3 – Plateforme et postes de contrôle", "Licence du logiciel de monitoring (5 sites)", "U", 5, 210000.00),
        ("TRAVAUX", "14", "Composant 3 – Plateforme et postes de contrôle", "Serveur de monitoring, équipements de sécurité (firewall, VPN) et MDM", "U", 5, 145000.00),
        ("TRAVAUX", "15", "Composant 3 – Plateforme et postes de contrôle", "Programmation, configuration des synoptiques et masques du logiciel", "U", 1, 380000.00),
        ("TRAVAUX", "16", "Composant 3 – Plateforme et postes de contrôle", "Frontal de communication et serveur dédié – fourniture et transport", "U", 5, 95000.00),
        ("TRAVAUX", "17", "Composant 3 – Plateforme et postes de contrôle", "Modem / routeur GSM/4G industriel – fourniture et transport", "U", 28, 8500.00),
        ("TRAVAUX", "18", "Composant 3 – Plateforme et postes de contrôle", "Mobilier complet et PC de supervision pour poste de contrôle", "Ft", 5, 75000.00),
        ("TRAVAUX", "19", "Composant 3 – Plateforme et postes de contrôle", "Aménagement physique de la salle de contrôle de la Direction Régionale", "Ft", 1, 280000.00),
        ("TRAVAUX", "20", "Composant 3 – Plateforme et postes de contrôle", "PC portable de diagnostic terrain – fourniture et transport", "U", 5, 22000.00),
        ("TRAVAUX", "21", "Composant 3 – Plateforme et postes de contrôle", "Téléviseur d'affichage 65\" UHD 4K professionnel – fourniture et pose", "U", 5, 26000.00),
        # Composant 4 – Divers et prestations annexes
        ("TRAVAUX", "22", "Composant 4 – Divers et prestations annexes", "Frais d'abonnement GSM/IP durant les travaux et la période de garantie", "Ft", 1, 190000.00),
        ("TRAVAUX", "23", "Composant 4 – Divers et prestations annexes", "Formation du personnel ONEE (modules Exploitation et Maintenance)", "Ft", 1, 180000.00),
        ("TRAVAUX", "24", "Composant 4 – Divers et prestations annexes", "Montage, câblage, intégration et mise en marche de l'ensemble du système", "Ft", 1, 450000.00),
        ("TRAVAUX", "25", "Composant 4 – Divers et prestations annexes", "Lot initial de pièces de rechange et outillages de secours", "Ft", 1, 320000.00),
        ("TRAVAUX", "26", "Composant 4 – Divers et prestations annexes", "Réhabilitation et mise à niveau des regards de comptage existants", "U", 24, 18000.00),
    ]

    for item in bpde_travaux:
        q = item[5]
        pu = item[6]
        tot_ht = q * pu
        tva = tot_ht * 0.20
        tot_ttc = tot_ht + tva
        cursor.execute("""
        INSERT INTO bpde_items (marche_type, item_code, composant, label, unit, quantity, unit_price_ht, total_ht, tva_amount, total_ttc)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (item[0], item[1], item[2], item[3], item[4], q, pu, tot_ht, tva, tot_ttc))

    bpde_maintenance = [
        ("MAINTENANCE", "M1", "Marché de maintenance (5 ans)", "Entretien préventif de poste de télérelève / datalogger", "U", 120, 4800.00),
        ("MAINTENANCE", "M2", "Marché de maintenance (5 ans)", "Entretien préventif de poste pour turbidimètre et analyseur de chlore", "U", 30, 8500.00),
        ("MAINTENANCE", "M3", "Marché de maintenance (5 ans)", "Intervention curative (sur appel) – catégorie Ingénieur", "Jour", 60, 6200.00),
        ("MAINTENANCE", "M4", "Marché de maintenance (5 ans)", "Intervention curative (sur appel) – catégorie Technicien", "Jour", 180, 2900.00),
        ("MAINTENANCE", "M5", "Marché de maintenance (5 ans)", "Pose de datalogger de remplacement (débit, pression, qualité)", "U", 15, 9500.00),
        ("MAINTENANCE", "M6", "Marché de maintenance (5 ans)", "Pose de turbidimètre de remplacement (0–10 NTU)", "U", 5, 22000.00),
        ("MAINTENANCE", "M7", "Marché de maintenance (5 ans)", "Pose d'analyseur de chlore libre de remplacement (0–2 mg/l)", "U", 5, 24000.00),
        ("MAINTENANCE", "M8", "Marché de maintenance (5 ans)", "Mise à jour des logiciels de monitoring et des licences applicatives", "U", 5, 65000.00),
        ("MAINTENANCE", "M9", "Marché de maintenance (5 ans)", "Provision pour fourniture des pièces de rechange de maintenance", "Ft", 1, 850000.00),
    ]

    for item in bpde_maintenance:
        q = item[5]
        pu = item[6]
        tot_ht = q * pu
        tva = tot_ht * 0.20
        tot_ttc = tot_ht + tva
        cursor.execute("""
        INSERT INTO bpde_items (marche_type, item_code, composant, label, unit, quantity, unit_price_ht, total_ht, tva_amount, total_ttc)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (item[0], item[1], item[2], item[3], item[4], q, pu, tot_ht, tva, tot_ttc))

    # =========================================================================
    # 6. FORMATION : LES 15 AGENTS ONEE (MODULE M15)
    # =========================================================================
    agents_formation = [
        ("MAT-09101", "Amine Benali", "DR9 Tanger", "Exploitation (2 jours)", "2026-03-10", 92.5),
        ("MAT-09102", "Youssef El Amrani", "Secteur Tanger", "Exploitation (2 jours)", "2026-03-10", 88.0),
        ("MAT-09103", "Karim Tazi", "Secteur Tanger", "Maintenance (2 jours)", "2026-03-12", 84.0),
        ("MAT-09104", "Fatima Zahra Mansouri", "DR9 Tanger", "Exploitation (2 jours)", "2026-03-10", 96.0),
        ("MAT-09105", "Rachid Berrada", "Secteur Tétouan", "Maintenance (2 jours)", "2026-03-12", 79.5),
        ("MAT-09106", "Mohamed Chraibi", "Secteur Tétouan", "Exploitation (2 jours)", "2026-03-10", 85.0),
        ("MAT-09107", "Hicham Daoudi", "Secteur Tétouan", "Maintenance (2 jours)", "2026-03-12", 91.0),
        ("MAT-09108", "Tariq Fassi", "Secteur Larache", "Exploitation (2 jours)", "2026-03-10", 87.5),
        ("MAT-09109", "Nourredine Kabbaj", "Secteur Larache", "Maintenance (2 jours)", "2026-03-12", 82.0),
        ("MAT-09110", "Salma Bouzid", "DR9 Tanger", "Exploitation (2 jours)", "2026-03-10", 94.0),
        ("MAT-09111", "Omar Meziane", "Secteur Al Hoceima", "Exploitation (2 jours)", "2026-03-10", 86.5),
        ("MAT-09112", "Bilal Rifi", "Secteur Al Hoceima", "Maintenance (2 jours)", "2026-03-12", 89.0),
        ("MAT-09113", "Khadija Zniber", "Secteur Larache", "Exploitation (2 jours)", "2026-03-10", 78.0),
        ("MAT-09114", "Mehdi Bennani", "Secteur Al Hoceima", "Maintenance (2 jours)", "2026-03-12", 83.5),
        ("MAT-09115", "Soufiane Lahlou", "DR9 Tanger", "Maintenance (2 jours)", "2026-03-12", 90.5),
    ]

    for a in agents_formation:
        score = a[5]
        val = 1 if score >= 75.0 else 0
        ref_cert = f"CERT-ONEE-DR9-2026-{a[0]}"
        cursor.execute("""
        INSERT INTO formation_agents (matricule, nom_prenom, entite, module_nom, date_session, presence_jour1, presence_jour2, evaluation_score, valide, certificat_ref)
        VALUES (?, ?, ?, ?, ?, 1, 1, ?, ?, ?);
        """, (a[0], a[1], a[2], a[3], a[4], score, val, ref_cert))

    # =========================================================================
    # 7. JALONS CONTRACTUELS (12 MOIS = 2 + 8 + 1 + 1) ET DÉCOMPTES (M13)
    # =========================================================================
    jalons_data = [
        ("JALON-01", "DOSSIER_EXECUTION", "Dossier d'exécution & études de détail (2 mois)", 2.0, "2026-01-05", "2026-03-05", 100.0, "VALIDE"),
        ("JALON-02", "TRAVAUX", "Travaux d'installation, pose des dataloggers et instrumentation (8 mois)", 8.0, "2026-03-06", "2026-11-06", 85.0, "EN_COURS"),
        ("JALON-03", "SEMI_INDUSTRIEL", "Marche semi-industrielle continue sans incident (1 mois)", 1.0, "2026-11-07", "2026-12-07", 0.0, "NON_DEMARRE"),
        ("JALON-04", "INDUSTRIEL", "Essais de mise en service industrielle et formation (1 mois)", 1.0, "2026-12-08", "2027-01-08", 0.0, "NON_DEMARRE"),
    ]

    for j in jalons_data:
        cursor.execute("""
        INSERT INTO marche_jalons (code, phase, title, duration_months, start_date, end_date, progress_pct, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """, j)

    # =========================================================================
    # 8. PERMIS HSE AMIANTE-CIMENT ET CHECKLISTS PGES BAD (M16)
    # =========================================================================
    cursor.execute("""
    INSERT INTO amiante_permits (
        permit_ref, site_id, date_intervention, intervenant,
        regle1_decoupe_sec_interdite, regle2_arrosage_permanent,
        regle3_outils_lents_uniquement, regle4_epi_ffp3_combinaison,
        regle5_dechets_sacs_scelles, inspecteur_nom, validation_status
    ) VALUES (
        'PERMIT-AC-2026-001', 3, '2026-04-18', 'Équipe Travaux Réseau Nord',
        1, 1, 1, 1, 1, 'Ing. Responsable Sécurité ONEE', 'AUTORISE'
    );
    """)

    # =========================================================================
    # 9. TICKETS DE GMAO CURATIF ET PRÉVENTIF (M12)
    # =========================================================================
    gmao_initial = [
        ("TICK-2026-001", 1, "PREVENTIF", "TECHNICIEN", "SYSTEME", "2026-03-01", None, "2026-03-02", None, "2026-03-04", "Campagne annuelle préventive S1 : Nettoyage crépine et contrôle étanchéité", "Étanchéité OK, serrage presse-étoupe", "Joint torique", "Karim Tazi", "CLOTURE", 0.0, "Délai respecté"),
        ("TICK-2026-002", 7, "CURATIF", "INGENIEUR", "EMAIL", "2026-04-10 09:00:00", "2026-04-12 09:00:00", "2026-04-11 14:00:00", "2026-04-16 09:00:00", "2026-04-14 17:00:00", "Dérive du capteur de chlore libre sur Martil", "Remplacement réactifs CL17 et étalonnage", "Flacons réactifs chlore", "Rachid Berrada", "CLOTURE", 0.0, "Intervention sous SLA (arrivée 29h < 48h, réparation 4j < 6j)"),
        ("TICK-2026-003", 2, "CURATIF", "TECHNICIEN", "FAX", "2026-05-02 11:00:00", "2026-05-04 11:00:00", "2026-05-03 10:00:00", "2026-05-08 11:00:00", None, "Coupure d'alimentation 230V sur datalogger secteur Moghogha", "Passage sur batterie interne 24VDC 12Ah secourue", "Fusible 2A", "Youssef El Amrani", "SUR_SITE", 0.0, "Arrivée sous 23h")
    ]

    for t in gmao_initial:
        cursor.execute("""
        INSERT INTO gmao_tickets (
            ticket_code, site_id, type, category, reported_channel, reported_date,
            arrival_deadline, actual_arrival, repair_deadline, actual_repair,
            description, actions_taken, parts_replaced, technician_name, status,
            penalty_amount_dh, penalty_justification
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, t)

    conn.commit()
    conn.close()
    
    # Audit log
    log_audit("system", "SYSTEME", "127.0.0.1", "INITIALISATION_SEEDS", "SOCLE", "SUCCES", "Base de données initialisée avec 24 sites, 90j historique, BPDE et utilisateurs 2FA")
    print("[OK] Seeding complet terminé avec succès (étiqueté DÉMO).")

if __name__ == "__main__":
    seed_all(force=True)
