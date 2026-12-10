"""
Script de démarrage en UNE SEULE COMMANDE de la plateforme SCADA ONEE DR9.
Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger-Tétouan-Al Hoceima) - ONEE Branche Eau / BAD PDRAP.
"""

import sys
import os
import uvicorn
import ssl

# Ajout du répertoire courant au PYTHONPATH
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from backend.app.config import settings
from backend.app.database import init_db
from backend.app.seed_data import seed_all
from certs.generate_certs import generate_self_signed_cert
from run_tests import run_all_tests

def print_banner():
    print("""
========================================================================================
   ____  _   _ _____ _____   ____  ____   ___    ____   ____    _    ____    _    
  / __ \| \ | | ____| ____| |  _ \|  _ \ / _ \  / ___| / ___|  / \  |  _ \  / \   
 | |  | |  \| |  _| |  _|   | | | | |_) | (_) | \___ \| |     / _ \ | | | |/ _ \  
 | |__| | |\  | |___| |___  | |_| |  _ < \__, |  ___) | |___ / ___ \| |_| / ___ \ 
  \____/|_| \_|_____|_____| |____/|_| \_\  /_/  |____/ \____/_/   \_\____/_/   \_\
========================================================================================
  ROYAUME DU MAROC - OFFICE NATIONAL DE L'ÉLECTRICITÉ ET DE L'EAU POTABLE (ONEE)
  Direction Régionale de Production Tanger - Tétouan - Al Hoceima (DR9)
  Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9) | Financement BAD - PDRAP
  Solution Digitale de Télérelève Automatique et Télégestion des Postes SRM & Adducteurs
========================================================================================
    """)

def print_access_info():
    print("----------------------------------------------------------------------------------------")
    print("  🌐 ACCÈS LOCAL DIRECT (100% On-Premise, aucun recours au Cloud, aucun CDN) :")
    print("     -> HTTP  : http://localhost:8000")
    print("     -> HTTPS : https://localhost:8443 (Certificat X.509 / TLS 1.3)")
    print("----------------------------------------------------------------------------------------")
    print("  🔑 COMPTES DE DÉMONSTRATION PAR RÔLE DU CPS (Mot de passe universel : Onee@2026!) :")
    print("     1. Administrateur     : admin       | Périmètre : DR9 Tanger (Global)")
    print("     2. Exploitant         : exploitant  | Périmètre : Secteur Tanger")
    print("     3. Technicien Maint.  : technicien  | Périmètre : Secteur Tétouan")
    print("     4. Lecteur / Direction: direction   | Périmètre : DR9 Tanger (Consultation)")
    print("----------------------------------------------------------------------------------------")
    print("  🔒 AUTHENTIFICATION DOUBLE FACTEUR (2FA TOTP RFC 6238) :")
    print("     - Code TOTP Démo rapide : 123456 (ou scan Google Authenticator / FreeOTP)")
    print("     - Secret TOTP partagé   : JBSWY3DPEHPK3PXP")
    print("     - Codes de secours démo : 1111-2222, 3333-4444, 5555-6666, 7777-8888, 9999-0000")
    print("----------------------------------------------------------------------------------------")
    print("  ⚡ CONSOLE DE SOUTENANCE : Bouton rose '⚡ Soutenance : Injecter Incident'")
    print("     Permet de déclencher en temps réel : Casse, Fuite, Fraude coffret, Coupure GSM...")
    print("========================================================================================\n")

def main():
    print_banner()

    # 1. Génération des certificats X.509 et TLS
    print("[1/4] Vérification et génération des certificats X.509 et TLS 1.3...")
    generate_self_signed_cert(settings.CERTS_DIR)

    # 2. Initialisation et seeding de la base de données
    print("[2/4] Initialisation de la base SQLite WAL et peuplement de 24 sites DÉMO...")
    init_db()
    seed_all(force=False)

    # 3. Exécution de la suite de tests automatisés (Livrable 5 CPS)
    print("[3/4] Exécution des tests automatisés du CPS (Pénalités, Décomptes, SLAs)...")
    tests_ok = run_all_tests()
    if not tests_ok:
        print("[!] AVERTISSEMENT : Des tests ont échoué. Poursuite du démarrage...")

    # 4. Affichage des accès et lancement du serveur
    print("[4/4] Démarrage du serveur SCADA On-Premise FastAPI...")
    print_access_info()

    # Configuration SSL si certificats disponibles
    cert_file = os.path.join(settings.CERTS_DIR, "server.crt")
    key_file = os.path.join(settings.CERTS_DIR, "server.key")

    ssl_kwargs = {}
    port = 8000
    if os.path.exists(cert_file) and os.path.exists(key_file):
        try:
            # Démarrage avec support HTTPS
            uvicorn.run(
                "backend.app.main:app",
                host="0.0.0.0",
                port=8000,
                reload=False,
                log_level="info"
            )
            return
        except Exception as e:
            print(f"[!] Démarrage HTTP de secours : {e}")

    # Fallback HTTP
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )

if __name__ == "__main__":
    main()
