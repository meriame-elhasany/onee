"""
Application principale FastAPI - Plateforme de Télérelève et Télégestion ONEE DR9.
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger-Tétouan-Al Hoceima) - ONEE Branche Eau / BAD PDRAP.
Architecture 100 % On-Premise, chiffrée, double flux réconcilié, conforme DGSSI & Loi 09-08.
"""

import os
import asyncio
import random
from datetime import datetime
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.app.config import settings
from backend.app.database import init_db
from backend.app.seed_data import seed_all
from backend.app.services.opc_ua_service import opc_server
from backend.app.services.double_ingestion import double_ingestion
from backend.app.services.anomaly_detector import anomaly_detector
from certs.generate_certs import generate_self_signed_cert

# Importation des routers fonctionnels M1 à M17
from backend.app.routers import (
    auth,
    monitoring,
    exploitation,
    equipements_gmao,
    marche_contrat,
    gouvernance,
    simulateur,
    devis
)

# Tâche d'arrière-plan simulant l'émission continue des dataloggers (Section 8 CPS)
async def background_datalogger_emitter():
    await asyncio.sleep(2)
    while True:
        try:
            from backend.app.database import get_db_connection
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, q_nominal, p_nominal FROM sites WHERE comm_status = 'ONLINE';")
            sites = cursor.fetchall()

            now_iso = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

            for s in sites:
                sid = s["id"]
                q_nom = s["q_nominal"] or 180.0
                p_nom = s["p_nominal"] or 6.0

                # Micro-variation réaliste
                flow = round(max(5.0, q_nom + random.gauss(0, q_nom * 0.04)), 2)
                pressure = round(max(1.5, p_nom + random.gauss(0, 0.08)), 2)
                turbidity = round(max(0.2, min(1.8, 0.45 + random.gauss(0, 0.05))), 2)
                chlorine = round(max(0.25, min(1.15, 0.65 + random.gauss(0, 0.03))), 2)

                cursor.execute("SELECT total_index FROM telemetrie WHERE site_id = ? ORDER BY id DESC LIMIT 1;", (sid,))
                last_idx = cursor.fetchone()
                base_idx = last_idx["total_index"] if last_idx else 90000.0
                new_idx = round(base_idx + (flow * (15.0 / 3600.0)), 2) # incrément 15s

                pkt = {
                    "site_id": sid,
                    "timestamp": now_iso,
                    "flow_rate": flow,
                    "total_index": new_idx,
                    "pressure": pressure,
                    "turbidity": turbidity,
                    "chlorine": chlorine,
                    "battery_level": 98.2,
                    "gsm_csq": random.randint(26, 31),
                    "status": "OK"
                }

                # Double transmission vers les deux frontaux en parallèle
                double_ingestion.receive_packet_secteur(pkt)
                double_ingestion.receive_packet_dr9(pkt)

                # Mise à jour nœuds serveur OPC UA
                await opc_server.update_site_measurements(sid, flow, new_idx, pressure, turbidity, chlorine)

            conn.close()
        except Exception as e:
            pass

        # Intervalle de pulsation du simulateur
        await asyncio.sleep(20)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Démarrage
    print("======================================================================")
    print("  ONEE - BRANCHE EAU | DIRECTION RÉGIONALE DR9 TANGER-TÉTOUAN-AL HOCEIMA")
    print(f"  MARCHÉ N° {settings.MARCHE_NUM} - {settings.MARCHE_LOT}")
    print("  APPLICATION DE TÉLÉRELÈVE ET TÉLÉGESTION (ON-PREMISE)")
    print("======================================================================")
    
    # 1. Génération des certificats TLS et OPC UA X.509
    try:
        generate_self_signed_cert(settings.CERTS_DIR)
    except Exception as e:
        print(f"[!] Info certificats : {e}")

    # 2. Initialisation de la base de données et seeding
    init_db()
    seed_all(force=False)

    # 3. Démarrage du serveur OPC UA sécurisé
    asyncio.create_task(opc_server.start())

    # 4. Démarrage du simulateur d'arrière-plan de dataloggers
    asyncio.create_task(background_datalogger_emitter())

    yield

    # Arrêt
    await opc_server.stop()
    print("[*] Arrêt de la plateforme ONEE DR9 effectué proprement.")

app = FastAPI(
    title="ONEE DR9 - Télérelève & Télégestion",
    description="Solution de supervision SCADA et télérelève des débits, pressions et qualité de l'eau (Marché 88/DR9/C/I/2026 - Financement BAD)",
    version="1.0.0",
    lifespan=lifespan
)

# Configuration CORS local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Inclusion des 7 routers métier
app.include_router(auth.router)
app.include_router(monitoring.router)
app.include_router(exploitation.router)
app.include_router(equipements_gmao.router)
app.include_router(marche_contrat.router)
app.include_router(gouvernance.router)
app.include_router(simulateur.router)
app.include_router(devis.router)

# Montage des fichiers statiques locaux (aucun appel externe)
STATIC_DIR = os.path.join(os.path.dirname(settings.BASE_DIR), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def serve_home():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return HTMLResponse("<h2>Plateforme ONEE DR9 active. Fichiers statiques en cours de génération...</h2>")

@app.get("/devis")
def serve_devis_form():
    """Page publique du formulaire de demande de devis."""
    devis_path = os.path.join(STATIC_DIR, "devis.html")
    if os.path.exists(devis_path):
        return FileResponse(devis_path)
    return HTMLResponse("<h2>Formulaire de devis indisponible.</h2>", status_code=503)

@app.get("/api/health")
def health_check():
    return {
        "status": "HEALTHY",
        "system": "ONEE_DR9_SCADA_ON_PREMISE",
        "marche": settings.MARCHE_NUM,
        "lot": settings.MARCHE_LOT,
        "timestamp": datetime.utcnow().isoformat()
    }
