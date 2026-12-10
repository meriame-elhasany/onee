# MATRICE DE TRAÇABILITÉ EXHAUSTIVE CPS
## Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger - Tétouan - Al Hoceima)
### Maître d'ouvrage : ONEE - Branche Eau | Financement : BAD - PDRAP
### Objet : Solution digitale de télérelève et télégestion des débits, pressions et qualité de l'eau

---

| Identifiant CPS | Exigence du Cahier des Prescriptions Spéciales | Module Applicatif | Composant & Écran UI | Mécanisme de Test & Validation | Statut |
|---|---|---|---|---|---|
| **CPS-GEN-01** | Respect strict du cadre contractuel : Marché 88/DR9/C/I/2026 Lot 3, ONEE DR9, Financement BAD - PDRAP | Tous | En-tête, Rapports, Mentions contractuelles | Vérification des métadonnées et bordereaux | **Réalisé** |
| **CPS-TEC-01** | Architecture 100% On-Premise, aucun CDN, aucune police externe, fonctionnement hors-ligne total | Socle Système | UI autonome, Polices système, SVG locaux | Test d'exécution déconnecté du réseau Internet | **Réalisé** |
| **CPS-TEC-02** | Double transmission simultanée dataloggers vers Frontal Secteur + Frontal DR Tanger | Ingestion & M8 | Écran Réseau & Module Réconciliation | Test d'ingestion miroir et calcul des écarts/pertes | **Réalisé** |
| **CPS-TEC-03** | Chiffrement bout en bout (HTTPS/TLS 1.3, MQTT sur TLS, OPC UA X.509) | Sécurité & Core | Scripts de certificats + Serveur OPC UA | Test de handshake TLS et validation certificat X.509 | **Réalisé** |
| **CPS-TEC-04** | 2FA TOTP obligatoire pour Administrateur et Exploitant avec codes de secours | M17 (Sécurité) | Modal Login 2FA, Générateur TOTP, Codes | Test de saisie jeton TOTP et code de secours | **Réalisé** |
| **CPS-TEC-05** | Conformité loi 09-08 et référentiel DGSSI (Audit inviolable, hachage, verrouillage 5 échecs) | M17 (Sécurité) | Journal d'audit cryptographique, Sécurité | Test unitaire de hachage et détection d'altération log | **Réalisé** |
| **CPS-ROL-01** | 4 Rôles utilisateurs : Administrateur, Exploitant, Technicien maintenance, Lecteur / Direction | Auth & RBAC | Sélecteur de profil, Menus contextuels | Test d'habilitation sur actions sensibles | **Réalisé** |
| **CPS-ROL-02** | Cloisonnement par poste de contrôle : DR9 (global), Tanger, Tétouan, Larache, Al Hoceima | Multi-secteur | Sélecteur de périmètre & filtres de requêtes | Test de restriction géographique des données | **Réalisé** |
| **CPS-MOD-M1** | Dashboard global DR9 : Volumes jour/mois, débits cumulés, statuts 24 postes, carte régionale | M1 (Supervision) | Tableau de bord DR9 & Carte vectorielle | Test de sommation des flux et état des 24 sites | **Réalisé** |
| **CPS-MOD-M2** | Télérelève volumes pas 15 min, courbes débits, bilans SRM, entrées TOR/Modbus/MAG8000 | M2 (Volumes) | Graphiques 15 min, Bilans SRM / Adducteurs | Test d'intégration séries temporelles et balance | **Réalisé** |
| **CPS-MOD-M3** | Surveillance pressions capteurs 0-16 et 0-25 bar (4-20mA, 0.5%), min/max/moyenne, seuils H/B | M3 (Pressions) | Graphes de tendance & Manomètres SVG | Test de franchissement de seuil bas/haut | **Réalisé** |
| **CPS-MOD-M4** | Qualité de l'eau : Turbidité 0-10 NTU (2%), Chlore libre 0-2 mg/L, taux de conformité | M4 (Qualité) | Jauges physico-chimiques, Rapports qualité | Test de calcul de conformité NM 03.7.001 | **Réalisé** |
| **CPS-MOD-M5** | Détection automatique fuites/casses (MNF + delta P), index inverse/saut/gel, anti-fraude | M5 (Anomalies) | Panneau de diagnostic hydraulique & alertes | Test avec injection programmée d'anomalie | **Réalisé** |
| **CPS-MOD-M6** | Cycle de vie alarme (Apparue/Notifiée/Acquittée/Clôturée) + Passerelle SMS simulée | M6 (Alarmes) | Console alarmes & Registre SMS envoyés | Test d'acquittement et vérification log SMS | **Réalisé** |
| **CPS-MOD-M7** | Inventaire parc : Datalogger IP68 pile 5 ans, IP65 secteur 2x12V 12Ah, certificats, GSM CSQ | M7 (Parc Matériel)| Fiches techniques détaillées & Échéances | Test d'alerte étalonnage à 30 jours | **Réalisé** |
| **CPS-MOD-M8** | Schéma interactif réseau télécom, taux de complétude, latence, bascule automatique failover | M8 (Réseau) | Synoptique réseau dynamique & Bascule | Test de bascule sur coupure simulateur frontal | **Réalisé** |
| **CPS-MOD-M9** | 5 Postes de contrôle, mode affichage TV 65" 4K 16/7 plein écran, checklist équipement & MDM | M9 (Postes Contrôle)| Mode Kiosk TV 4K & Checklist physique | Test du carrousel de défilement automatique | **Réalisé** |
| **CPS-MOD-M10** | Synoptiques SVG interactifs (adducteurs, vannes, compteurs) + Éditeur masques (Prix 15) | M10 (Synoptiques) | Synoptique animé temps réel & Éditeur | Test de changement d'état vanne et masquage | **Réalisé** |
| **CPS-MOD-M11** | Rapports périodiques J/M/A, exports PDF, Excel (.xlsx), CSV, planification d'envoi | M11 (Rapports) | Module de génération et d'export | Test de génération PDF et fichier tableur | **Réalisé** |
| **CPS-MOD-M12** | GMAO Préventive (10 sem : 8 terrain + 2 audit/rapports), Curatif (48h / 6j), Pénalités 10% | M12 (GMAO) | Calendrier préventif, Tickets curatifs | Test unitaire pénalité 3%/j et 2%/h max 10% | **Réalisé** |
| **CPS-MOD-M13** | Suivi marché : 12m (2+8+1+1), pénalités 1/1000 max 8%, 1/4000 récolement, 40/20/20/20, avance 10% (12.5%), retenue 10% max 7%, sous-traitance interdite | M13 (Suivi Marché) | Gantt interactif, Décomptes, Blocages | Test unitaire du moteur de calcul contractuel | **Réalisé** |
| **CPS-MOD-M14** | BPDE 26 prix marché travaux + 9 prix marché maintenance avec calculs HT/TTC dynamiques | M14 (BPDE) | Tableaux de prix éditables & Graphiques | Test de conformité arithmétique 12M et 4.75M DH | **Réalisé** |
| **CPS-MOD-M15** | Formation 15 agents ONEE, 2 modules x 2 jours, évaluation >= 75/100, attestations | M15 (Formation) | Fiches stagiaires, QCM interactif, Diplôme | Test de validation score et génération certificat | **Réalisé** |
| **CPS-MOD-M16** | HSE BAD/PGES : vitesse 20 km/h, bâchage camions, procédure 5 points amiante-ciment bloquante | M16 (HSE) | Formulaire d'autorisation chantier amiante | Test de blocage sans validation des 5 critères | **Réalisé** |
| **CPS-MOD-M17** | Administration système : comptes, 2FA, sauvegarde/restauration DB, conformité DGSSI/09-08 | M17 (Admin) | Tableau de bord admin & Page conformité | Test de dump/restore de base de données | **Réalisé** |
| **CPS-SIM-01** | Simulateur 24 dataloggers, 90j historique, cycles jour/nuit (MNF), injection incidents soutenance | M18 (Simulateur) | Panneau de télécommande d'incidents | Test d'injection fuite, casse, fraude, panne | **Réalisé** |
