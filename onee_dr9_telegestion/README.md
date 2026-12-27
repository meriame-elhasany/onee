# PLATEFORME DE TÉLÉRELÈVE ET TÉLÉGESTION - ONEE BRANCHE EAU (DR9)
## Marché N° 88/DR9/C/I/2026 - Lot 3 (DR9 Tanger - Tétouan - Al Hoceima)
### Maître d'Ouvrage : ONEE - Branche Eau | Financement : Banque Africaine de Développement (BAD) - PDRAP

---

## 1. PRÉSENTATION DU PROJET
La présente application constitue la solution logicielle complète de **télérelève automatique et télégestion** des débits, pressions et de la qualité de l'eau (turbidité et chlore libre résiduel) pour les **postes frontaliers SRM** et les **adducteurs régionaux** de la Direction Régionale de Production Tanger-Tétouan-Al Hoceima (DR9).

Elle répond à **100 % des exigences techniques, contractuelles et financières** stipulées dans le CPS du Marché N° 88/DR9/C/I/2026 Lot 3.

---

## 2. DÉMARRAGE EN UNE SEULE COMMANDE

### Option A : Lancement direct sous Windows (Recommandé)
Double-cliquez sur le fichier :
```cmd
start.bat
```
ou exécutez dans un terminal :
```cmd
python run_local.py
```

### Option B : Lancement sous Linux / macOS
```bash
pip install -r backend/requirements.txt
python3 run_local.py
```

### Option C : Docker Compose (non disponible en l'état)
`docker-compose.yml` est fourni, mais le `Dockerfile` (ainsi que `start.sh`) était corrompu dans l'archive d'origine et n'est pas présent dans le dépôt : `docker compose up --build` échouera tant qu'il n'aura pas été reconstitué.

---

## 3. ADRESSES D'ACCÈS ET IDENTIFIANTS DE DÉMONSTRATION

### 🌐 Liens d'accès local (100 % On-Premise, zéro Cloud, zéro CDN)
- **Interface Web HTTP** : [http://localhost:8000](http://localhost:8000)
- **Interface Sécurisée HTTPS** : [https://localhost:8443](https://localhost:8443) (Certificats TLS 1.3 auto-générés)
- **Serveur SCADA OPC UA** : `opc.tcp://localhost:4840/onee/dr9/server` (Certificats X.509)

---

### 🔑 Comptes de démonstration pré-configurés (Section 4 CPS)
> **Mot de passe universel** : `Onee@2026!`

| Profil | Identifiant | Mot de passe | Périmètre Territorial | Droits & Rôles |
|---|---|---|---|---|
| **Administrateur** | `admin` | `Onee@2026!` | **DR9 Tanger (Global)** | Droits complets : seuils, sauvegardes, audit log, utilisateurs |
| **Exploitant** | `exploitant` | `Onee@2026!` | **Secteur Tanger** | Supervision, bilans SRM, acquittement alarmes |
| **Technicien** | `technicien` | `Onee@2026!` | **Secteur Tétouan** | GMAO, fiches équipements, étalonnages, tickets |
| **Direction / Lecteur** | `direction` | `Onee@2026!` | **DR9 Tanger (Global)** | Consultation seule, tableaux de bord et rapports |

---

### 🔒 Procédure d'activation du 2FA TOTP (Section 3 CPS / DGSSI)
1. Lors de la connexion, après validation du mot de passe, un écran exige le **code TOTP à 6 chiffres**.
2. **Code de démonstration rapide** : saisissez `123456`.
3. **Application Authenticator (Google Authenticator / FreeOTP)** :
   - Clé secrète partagée de démo : `JBSWY3DPEHPK3PXP`
4. **Codes de secours d'urgence** :
   - `1111-2222`, `3333-4444`, `5555-6666`, `7777-8888`, `9999-0000`

---

## 4. CHIFFRES CONTRACTUELS STRICTS DE LA SECTION 6

L'ensemble des règles financières et pénalités de la Section 6 du CPS a été implémenté sans aucune approximation :

1. **Montants Estimatifs** :
   - Marché de Travaux : **12 000 000,00 DH TTC** (fermes et non révisables).
   - Marché de Maintenance (5 ans) : **4 749 996,00 DH TTC**.
2. **Délais Contractuels (12 mois fermes)** :
   - Dossier d'exécution : **2 mois** (plafonné à 1,5 % du marché).
   - Travaux et installations : **8 mois**.
   - Marche semi-industrielle : **1 mois continu sans incident majeur**.
   - Essais industriels : **1 mois** (incluant la formation du personnel).
   - *Clause stricte* : **Aucune prolongation pour cause d'intempéries**.
3. **Pénalités Marché Principal** :
   - Retard de mise en service : **1/1000 du montant initial par jour calendaire**.
   - Plafond des pénalités : **8 % du montant initial TTC** (au-delà : résiliation aux torts du titulaire).
   - Retard de remise du dossier de récolement (DOE) : **1/4000 par jour calendaire**.
4. **Conditions Financières** :
   - **Avance forfaitaire : 10 % TTC** cautionnée à 100 %.
   - **Remboursement de l'avance** : précompte de **12,5 %** sur chaque acompte mensuel.
   - **Retenue de garantie : 10 %** sur chaque acompte, **plafonnée à 7 % du montant initial TTC**.
   - Délai de paiement : **90 jours calendaires**.
5. **Marché de Maintenance (SLAs & Pénalités)** :
   - Campagne annuelle préventive : **10 semaines (8 terrain + 2 audit et rapports)**.
   - Curatif SLA arrivée sur site : **&le; 48 heures** (fax / e-mail).
   - Curatif SLA réparation : **&le; 6 jours calendaires** (144 heures).
   - Pénalité retard préventif : **3 % du montant de l'intervention par jour calendaire**.
   - Pénalité retard réponse curative (&gt; 48h) : **2 % par heure de dépassement**.
   - Pénalité retard réparation (&gt; 6j) : **2 % par heure de dépassement**.
   - **Plafond général des pénalités de maintenance : 10 %**.
6. **Clause d'ordre public** :
   - **Sous-traitance strictement non autorisée** (blocage système actif).
7. **HSE & Amiante-Ciment** :
   - Vitesse maximale de chantier : **20 km/h**, bâchage obligatoire des camions.
   - Découpe à sec des conduites amiante-ciment formellement **INTERDITE** (5 règles obligatoires).

---

## 5. COUVERTURE DES 17 MODULES DU CPS

- **M1 - Tableau de bord global (DR9)** : KPIs régionaux, carte géographique vectorielle DR9 interactive avec les 24 sites colorés selon le statut normalisé SCADA.
- **M2 - Télérelève des volumes** : Pas de 15 minutes horodaté, 90 jours d'historique pré-généré (courbes diurnales réalistes avec pics matin/soir et creux de nuit MNF), bilans SRM.
- **M3 - Surveillance des pressions** : Échelles 0–16 bar et 0–25 bar, seuils haut/bas, min/max/moyenne.
- **M4 - Qualité de l'eau** : Turbidité (0–10 NTU, 2%) et chlore libre (0–2 mg/L), conformité NM 03.7.001.
- **M5 - Détection d'anomalies** : Fuites (MNF), casses brutes (&Delta;P + surdébit), index qui recule, saut, sabot coffret.
- **M6 - Alarmes & SMS** : Machine à états (*Apparue &rarr; Notifiée &rarr; Acquittée &rarr; Clôturée*), journal des SMS simulés avec pilote modem GSM / commandes AT.
- **M7 - Parc d'équipements** : Fiches techniques des dataloggers IP68 (pile lithium 5 ans) et IP65 (secteur secouru 24VDC 12Ah), alertes étalonnage à 30 jours, GSM CSQ, firmware.
- **M8 - Réseau & Double Flux** : Synoptique animé, double émission vers frontal Secteur et frontal DR9, réconciliation active des trames et détection des pertes.
- **M9 - Postes de contrôle (5 sites)** : Mode TV 65" 4K 16/7 plein écran (kiosk carrousel automatique), checklist matérielle (PC i7, TV 4K, Onduleur 4h, Clim 12k BTU, PC portable, MDM).
- **M10 - Synoptiques interactifs & Masques** : SVG dynamiques des canalisations, vannes et débitmètres animés, éditeur de masques (Prix 15).
- **M11 - Rapports & Exports** : Bilans d'exploitation, export CSV direct, préparation PDF et Excel.
- **M12 - GMAO** : Campagne préventive 10 semaines, tickets curatifs avec chronomètres SLA 48h/6j et calcul de pénalités.
- **M13 - Suivi du Marché** : Gantt 12 mois (2+8+1+1), simulateur de pénalités de retard (1/1000 avec plafond 8%), simulateur de décompte financier, checklist réception provisoire.
- **M14 - BPDE Complet** : Tableaux éditables des 26 prix travaux et 9 prix maintenance avec recalcul instantané HT/TVA/TTC et comparatif budgétaire.
- **M15 - Formation** : 15 agents ONEE, modules Exploitation & Maintenance, suivi des présences, QCM avec seuil de validation &ge; 75/100, attestations.
- **M16 - HSE & PGES BAD** : Formulaire bloquant pour intervention amiante-ciment (5 points dont arrosage et découpe à sec interdite), registre incidents.
- **M17 - Administration & Sécurité** : Journal d'audit inviolable chaîné en SHA-256 (contrôle d'intégrité en 1 clic), sauvegarde locale de la base, métriques CPU/RAM/Disque, page conformité DGSSI / Loi 09-08.

---

## 6. SOUTENANCE : CONSOLE D'INJECTION D'INCIDENTS EN DIRECT
Pour la démonstration orale devant la commission du Maître d'Ouvrage et les évaluateurs, un bouton rose **« ⚡ Soutenance : Injecter Incident »** est disponible dans la barre latérale.

Il permet d'injecter immédiatement sur n'importe lequel des 24 sites :
1. **Casse brute** : chute instantanée de la pression à 1,2 bar et surdébit massif &rarr; alarme critique + SMS immédiat.
2. **Fuite Débit Nocturne (MNF)** : surconsommation nocturne anormale &rarr; alarme fuite majeure.
3. **Index qui recule** : décroissance brutale de l'index volumétrique &rarr; alarme critique métrologie.
4. **Effraction coffret** : déclenchement du contact de porte / sabot &rarr; alarme fraude intrusion.
5. **Perte de signal GSM** : passage du datalogger hors ligne avec niveau CSQ = 0.
6. **Pile faible** : chute de la tension de la pile sous 3,2 V (jauge &lt; 10%).
7. **Dérive qualité eau** : turbidité à 5,8 NTU et chlore à 0,08 mg/L &rarr; alarme potabilité.
8. **Panne d'un frontal** : interruption de la transmission sur un frontal &rarr; divergence visible dans l'écran de réconciliation M8.
9. **Rétablir l'état nominal** : remet tous les indicateurs au vert nominal d'un simple clic.

---

## 7. MATRICE DE LIMITES : CE QUI EST RÉALISÉ VS SIMULÉ

| Composant | Statut Implémenté | Équipement Réel Correspondant au Déploiement Physique |
|---|---|---|
| **Dataloggers (24 postes)** | **Simulé logiciellement** (cycles diurnaux réels, double émission MQTT/TLS) | Dataloggers Sofrel LS42 (IP68 pile) et Sofrel S550 / Lacroix (IP65 secteur) avec modems 4G industriels. |
| **Passerelle SMS** | **Simulée avec pilote AT** (journal complet des SMS émis) | Modem GSM/4G physique (ex. Maestro / Teltonika TRB140) connecté sur port série/USB avec commandes standard `AT+CMGS`. |
| **Mesures physiques** | **Générées par modèle hydraulique** (90 jours à 15 min) | Débitmètres électromagnétiques Siemens MAG 8000, transmetteurs de pression Keller 33X (4-20mA), turbidimètres Hach TU5300, chlore CL17sc. |
| **Double Ingestion** | **100 % Réalisé** (2 endpoints distincts et moteur de réconciliation) | Deux serveurs frontaux dédiés physiques hébergés dans les DMZ respectives de la DR9 Tanger et des Secteurs. |
| **Sécurité 2FA & Audit** | **100 % Réalisé** (TOTP RFC 6238, SHA-256 inviolable) | Déployé et opérationnel conformément aux directives DGSSI et Loi 09-08. |
| **Calculs Contractuels** | **100 % Réalisé** (formules arithmétiques exactes Section 6) | Appliqué aux situations de travaux et décomptes définitifs ONEE. |

---

## 8. EXÉCUTION DE LA SUITE DE TESTS AUTOMATISÉS
Pour valider l'ensemble des formules contractuelles et l'intégrité de la plateforme :
```cmd
python run_tests.py
```
Résultat attendu : **13/13 tests avec succès (100 % PASS)**, dont la suite pytest du formulaire de devis.

Suite complète sous pytest :
```bash
python -m pytest backend/app/tests -q
```

---

## 9. FORMULAIRE DE DEMANDE DE DEVIS EN LIGNE

- **Page publique** : [http://localhost:8000/devis](http://localhost:8000/devis) (aucune connexion requise).
- **Chaque demande** est enregistrée (table `devis_requests`, référence `DEV-AAAAMMJJ-NNNN`), tracée dans le journal d'audit, puis notifiée par **e-mail** au service destinataire. Chaque envoi est journalisé dans `email_logs`.
- **Si le relais SMTP est indisponible**, la demande est conservée avec `email_status = ECHEC` ; l'e-mail peut être renvoyé depuis l'API.
- **Protections** : validation serveur, champ piège anti-robots, limitation à 5 demandes / 10 min par adresse IP, neutralisation des injections d'en-têtes e-mail, consentement Loi 09-08 obligatoire.

### Configuration (variables d'environnement)
| Variable | Défaut | Rôle |
|---|---|---|
| `SMTP_HOST` | *(vide)* | Relais SMTP interne. **Vide = mode console** : aucun envoi réel, message journalisé seulement. |
| `SMTP_PORT` | `587` | Port du relais |
| `SMTP_USER` / `SMTP_PASSWORD` | *(vides)* | Identifiants (authentification omise si vide) |
| `SMTP_STARTTLS` | `true` | Chiffrement STARTTLS |
| `SMTP_TIMEOUT_SECONDS` | `10` | Délai maximal de connexion SMTP |
| `DEVIS_FROM` | `devis-noreply@onee.local` | Expéditeur |
| `DEVIS_TO` | `devis@onee.local` | Destinataire des demandes |
| `DEVIS_ACCUSE_RECEPTION` | `false` | Envoyer un accusé de réception au demandeur |
| `DEVIS_RATE_LIMIT` / `DEVIS_RATE_WINDOW_SECONDS` | `5` / `600` | Limitation de débit par IP |
| `DEVIS_TRUSTED_PROXIES` | *(vide)* | IP des reverse proxys de confiance (ex. `10.0.0.5,10.0.0.6`). **À renseigner si l'application est derrière un proxy** : l'IP réelle du visiteur est alors lue dans `X-Forwarded-For`. Vide : cet en-tête est ignoré (il est falsifiable). |

### API back-office (jeton Bearer, profils `ADMINISTRATEUR` ou `EXPLOITANT`)
- `GET /api/devis?statut=NOUVEAU|TRAITE&limit=50` : liste des demandes
- `POST /api/devis/{id}/renvoyer-email` : renvoi de la notification
- `POST /api/devis/{id}/traiter` : marquer la demande comme traitée

### Tests de bout en bout (navigateur + e-mail réel)
La suite Playwright `e2e/` démarre un serveur SMTP de test (`e2e/smtp_sink.py`, bibliothèque standard Python) et l'application sur une base SQLite jetable (`ONEE_DB_FILE`). Elle vérifie notamment :
- un visiteur remplit le formulaire, voit sa référence, et le service reçoit l'e-mail complet (avec l'accusé de réception au visiteur) ;
- une panne SMTP ne fait perdre aucune demande, et l'e-mail peut être renvoyé ;
- les erreurs de saisie, le champ piège anti-robots, l'échappement HTML et l'affichage mobile.
```bash
cd e2e
npm install
npx playwright install chromium
npx playwright test
```
Variables optionnelles : `PYTHON` (interpréteur, `python3` par défaut), `E2E_APP_PORT` (8010), `E2E_SMTP_PORT` (2525), `E2E_SINK_API_PORT` (2526).

Preuves de développement piloté par les tests : [docs/tdd/formulaire-devis.tdd.md](docs/tdd/formulaire-devis.tdd.md).
