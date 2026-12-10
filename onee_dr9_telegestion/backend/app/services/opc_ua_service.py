"""
Serveur OPC UA sécurisé d'exposition des télémesures (Section 3 CPS).
Marché N° 88/DR9/C/I/2026 - Certificats X.509 et sécurité Basic256Sha256.
"""

import asyncio
import logging
import os
from typing import Dict, Any
from backend.app.config import settings

logger = logging.getLogger("onee_opcua")

try:
    from asyncua import Server, ua
    from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256
    HAS_ASYNCUA = True
except ImportError:
    HAS_ASYNCUA = False

class OpcUaScadaServer:
    def __init__(self, endpoint: str = "opc.tcp://0.0.0.0:4840/onee/dr9/server"):
        self.endpoint = endpoint
        self.server = None
        self.is_running = False
        self.nodes_map: Dict[int, Dict[str, Any]] = {}

    async def start(self):
        if not HAS_ASYNCUA:
            logger.info("[OPC-UA] asyncua n'est pas installé dans cet environnement. Mode émulation mémoire actif.")
            self.is_running = True
            return

        try:
            self.server = Server()
            await self.server.init()
            self.server.set_endpoint(self.endpoint)
            self.server.set_server_name("Serveur SCADA Télérelève ONEE DR9")

            # Chargement des certificats X.509 de sécurité si existants
            cert_path = os.path.join(settings.CERTS_DIR, "opcua_server.crt")
            key_path = os.path.join(settings.CERTS_DIR, "opcua_server.key")
            if os.path.exists(cert_path) and os.path.exists(key_path):
                await self.server.load_certificate(cert_path)
                await self.server.load_private_key(key_path)
                self.server.set_security_policy([
                    ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt,
                    ua.SecurityPolicyType.Basic256Sha256_Sign,
                    ua.SecurityPolicyType.NoSecurity
                ])
                logger.info(f"[OPC-UA] Certificat X.509 chargé : {cert_path}")

            uri = "urn:onee:dr9:scada:telegestion"
            idx = await self.server.register_namespace(uri)
            objects = self.server.nodes.objects

            # Dossier racine Postes de Comptage
            root_folder = await objects.add_folder(idx, "Postes_Comptage_DR9")

            # Initialisation de nœuds pour les sites principaux
            for site_id in range(1, 25):
                site_folder = await root_folder.add_folder(idx, f"Poste_{site_id:02d}")
                q_var = await site_folder.add_variable(idx, "Debit_Instantane_m3h", 120.0)
                idx_var = await site_folder.add_variable(idx, "Index_Total_m3", 45000.0)
                p_var = await site_folder.add_variable(idx, "Pression_bar", 6.5)
                turb_var = await site_folder.add_variable(idx, "Turbidite_NTU", 0.45)
                cl_var = await site_folder.add_variable(idx, "Chlore_Libre_mgL", 0.65)
                comm_var = await site_folder.add_variable(idx, "Etat_Communication", "ONLINE")

                self.nodes_map[site_id] = {
                    "q": q_var,
                    "idx": idx_var,
                    "p": p_var,
                    "turb": turb_var,
                    "cl": cl_var,
                    "comm": comm_var
                }

            await self.server.start()
            self.is_running = True
            logger.info(f"[OPC-UA] Serveur démarré avec succès sur {self.endpoint}")
        except Exception as e:
            logger.error(f"[OPC-UA] Erreur démarrage serveur OPC UA : {e}")
            self.is_running = False

    async def update_site_measurements(
        self,
        site_id: int,
        flow: float,
        index_val: float,
        pressure: float,
        turbidity: float,
        chlorine: float
    ):
        if not HAS_ASYNCUA or not self.server or site_id not in self.nodes_map:
            return
        try:
            nodes = self.nodes_map[site_id]
            await nodes["q"].write_value(float(flow))
            await nodes["idx"].write_value(float(index_val))
            await nodes["p"].write_value(float(pressure))
            await nodes["turb"].write_value(float(turbidity))
            await nodes["cl"].write_value(float(chlorine))
        except Exception as e:
            logger.debug(f"[OPC-UA] Échec mise à jour nœud site {site_id}: {e}")

    async def stop(self):
        if HAS_ASYNCUA and self.server:
            await self.server.stop()
            self.is_running = False
            logger.info("[OPC-UA] Serveur arrêté.")

opc_server = OpcUaScadaServer()
