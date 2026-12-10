# Rapport TDD : formulaire de devis en ligne + notification e-mail

**Source** : plan `/plan` validé en session (pas de fichier `*.plan.md`).
**Interprétations retenues** (questions laissées ouvertes dans le plan) :
- page publique ;
- destinataire configurable via `DEVIS_TO` ;
- mode console tant que `SMTP_HOST` est vide ;
- accusé de réception désactivé par défaut.

## Parcours utilisateurs
1. Visiteur : je soumets une demande de devis et j'obtiens une référence ; la demande est enregistrée.
2. Agent ONEE : je reçois un e-mail à chaque demande.
3. Agent : aucune demande n'est perdue si le SMTP tombe (statut `ECHEC`, renvoi possible).
4. Administrateur / exploitant connecté : je liste les demandes, relance l'e-mail, marque une demande traitée.
5. Plateforme : rejet des saisies invalides, des robots (honeypot), des rafales (limite IP) et de l'injection d'en-têtes.

## Historique RED → GREEN → REFACTOR
| Étape | Commit | Commande | Résultat |
|---|---|---|---|
| Base de départ | `e8caf04` | `python run_tests.py` | 12 succès / 0 échec |
| RED | `35539c8` | `pytest backend/app/tests/test_email_service.py backend/app/tests/test_devis.py` | Échec de collecte : `No module named 'backend.app.services.email_service'`, `cannot import name 'devis'` (implémentation absente) |
| GREEN | `c58d613` | `pytest backend/app/tests -q` | `56 passed` ; `run_tests.py` : 12/12 |
| REFACTOR | commit suivant | `pytest backend/app/tests -q` ; `python run_tests.py` | `56 passed` ; 13/13 |

Note : un premier lancement RED a échoué pour une raison sans rapport (dépendance `psutil` non déclarée, importée par `gouvernance.py`). Ce lancement n'a pas été compté comme RED. La dépendance a été corrigée à part (`33b4b05`).

## Spécification des tests
| # | Garantie | Test | Type |
|---|---|---|---|
| 1 | L'e-mail est adressé au service, avec `Reply-To` = demandeur, et l'objet contient la référence | `test_email_service.py::test_message_adresse_au_service_avec_reply_to_du_demandeur` | unitaire |
| 2 | Le corps texte contient tous les champs saisis | `::test_corps_texte_contient_tous_les_champs` | unitaire |
| 3 | Un CR/LF dans le nom ou l'objet ne crée aucun en-tête `Bcc` | `::test_injection_en_tete_neutralisee` | unitaire |
| 4 | La partie HTML échappe le contenu saisi par l'utilisateur | `::test_partie_html_echappe_le_contenu_utilisateur` | unitaire |
| 5 | Un envoi réussi est journalisé `ENVOYE` dans `email_logs` | `::test_envoi_reussi_journalise_envoye` | unitaire + BDD |
| 6 | Un échec SMTP ne lève pas d'exception et est journalisé `ECHEC` avec la cause | `::test_echec_smtp_ne_leve_pas_et_journalise_echec` | unitaire + BDD |
| 7 | L'accusé de réception n'est envoyé que si l'option est activée, et son échec n'affecte pas le statut | `::test_accuse_reception_*`, `::test_pas_d_accuse_reception_par_defaut`, `::test_echec_accuse_reception_*` | unitaire |
| 8 | Le pilote SMTP applique STARTTLS puis login puis envoi, ou l'envoi seul sans identifiants | `::test_smtp_driver_*` | unitaire |
| 9 | La fabrique choisit le pilote console sans `SMTP_HOST`, le pilote SMTP sinon | `::test_fabrique_*` | unitaire |
| 10 | Une demande valide renvoie 201, est enregistrée et déclenche un e-mail | `test_devis.py::test_demande_valide_enregistree_et_email_envoye` | intégration |
| 11 | Les champs optionnels peuvent être nuls | `::test_champs_optionnels_absents_acceptes` | intégration |
| 12 | Une saisie invalide (e-mail, longueurs, téléphone, consentement, CR/LF) renvoie 422 sans rien enregistrer ni envoyer | `::test_saisie_invalide_rejetee_422` (9 cas) | intégration |
| 13 | Un champ obligatoire manquant renvoie 422 | `::test_champ_obligatoire_manquant_422` (4 cas) | intégration |
| 14 | Si le honeypot est rempli : réponse 201, mais rien n'est enregistré ni envoyé | `::test_honeypot_rempli_ignore_silencieusement` | intégration |
| 15 | En cas de panne SMTP, la demande est conservée avec `email_status=ECHEC` | `::test_echec_smtp_conserve_la_demande_en_echec` | intégration |
| 16 | La N+1ᵉ demande d'une même IP dans la fenêtre renvoie 429 | `::test_limite_de_debit_par_ip` | intégration |
| 17 | La demande est tracée dans le journal d'audit | `::test_demande_tracee_dans_journal_audit` | intégration |
| 18 | Back-office : 401 sans jeton ou avec un jeton invalide, 403 pour TECHNICIEN ou DIRECTION, 200 pour ADMINISTRATEUR ou EXPLOITANT | `::test_liste_*`, `::test_renvoyer_email_role_non_autorise_403` | intégration |
| 19 | Le renvoi d'e-mail fait passer `ECHEC` à `ENVOYE` | `::test_renvoyer_email_apres_echec` | intégration |
| 20 | Le statut passe à `TRAITE` ; 404 si la demande est inconnue | `::test_marquer_traite`, `::test_demande_inconnue_404` | intégration |
| 21 | `GET /devis` sert le formulaire avec son honeypot | `::test_page_formulaire_servie` | intégration |
| 22 | Parcours navigateur réel : erreur client si le formulaire est vide ; formulaire complet → référence affichée ; e-mails reçus par un serveur SMTP local | Script Playwright + `aiosmtpd`, lancés manuellement (non versionnés) | E2E manuel |

## Couverture
`pytest backend/app/tests --cov=backend.app.routers.devis --cov=backend.app.services.email_service`
→ `devis.py` 98 %, `email_service.py` 100 %, **total 99 %**.
Lignes non couvertes :
- `devis.py:48` : élagage de la fenêtre glissante, qui dépend du temps réel ;
- `devis.py:116` : validateur de téléphone avec une valeur `None` déjà filtrée ;
- `devis.py:202` : liste filtrée par `statut`.

## Limites connues
- La limite de débit est en mémoire et par processus. Elle repart à zéro au redémarrage et n'est pas partagée entre plusieurs workers.
- L'adresse IP prise en compte est celle du socket : `X-Forwarded-For` n'est pas lu, à adapter derrière un reverse proxy.
- Le test E2E navigateur n'est pas versionné : le projet n'a pas de suite Playwright.
