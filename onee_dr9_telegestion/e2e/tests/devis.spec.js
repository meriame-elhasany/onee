// Parcours complet : un visiteur remplit le formulaire de devis et l'e-mail part bien.
const { test, expect } = require('playwright/test');
const { DevisPage } = require('../pages/DevisPage');

const SINK = process.env.E2E_SINK_API;
const SERVICE_EMAIL = 'devis@onee.local';
const SENDER_EMAIL = 'devis-noreply@onee.local';

let counter = 0;
function visitorData(overrides = {}) {
  counter += 1;
  const id = `${Date.now()}${counter}`;
  return {
    nom: 'Amina Benali',
    societe: 'Société Hydro Nord',
    email: `amina.${id}@example.com`,
    telephone: '+212 6 12 34 56 78',
    objet: `Installation de dataloggers ${id}`,
    secteur: 'Secteur Tétouan',
    description: 'Nous souhaitons équiper 4 postes SRM de dataloggers GSM avant juin.',
    ...overrides,
  };
}

// --- Boîte SMTP de test ------------------------------------------------------
async function sinkMessages(request) {
  const res = await request.get(`${SINK}/messages`);
  expect(res.ok()).toBeTruthy();
  return res.json();
}

async function waitForMail(request, predicate, message) {
  let found;
  await expect
    .poll(async () => {
      found = (await sinkMessages(request)).find(predicate);
      return Boolean(found);
    }, { message: message || 'e-mail attendu non reçu par le serveur SMTP' })
    .toBe(true);
  return found;
}

/**
 * Prouve qu'aucun e-mail n'est parti pour une action : on envoie ensuite une
 * demande « témoin » par l'API, on attend ses e-mails, puis on vérifie que la
 * boîte ne contient que les e-mails du témoin.
 */
async function expectNoOtherMailThanSentinel(request) {
  const sentinel = visitorData({ nom: 'Témoin E2E' });
  const res = await request.post('/api/devis', { data: { ...sentinel, consentement: true } });
  expect(res.status()).toBe(201);
  const { reference } = await res.json();
  await waitForMail(request, (m) => m.subject.includes(reference) && m.to === SERVICE_EMAIL);
  await waitForMail(request, (m) => m.to === sentinel.email);
  const all = await sinkMessages(request);
  const unexpected = all.filter((m) => !m.subject.includes(reference));
  expect(unexpected, 'aucun autre e-mail ne doit avoir été émis').toEqual([]);
}

// --- Back-office --------------------------------------------------------------
async function adminToken(request) {
  const login = await request.post('/api/auth/login', { data: { username: 'admin', password: 'Onee@2026!' } });
  expect(login.ok()).toBeTruthy();
  const { user_id } = await login.json();
  const verify = await request.post('/api/auth/verify-2fa', { data: { user_id, token: '123456' } });
  expect(verify.ok()).toBeTruthy();
  return (await verify.json()).access_token;
}

async function backOfficeDevis(request, token, reference) {
  const res = await request.get('/api/devis?limit=200', { headers: { Authorization: `Bearer ${token}` } });
  expect(res.ok()).toBeTruthy();
  return (await res.json()).demandes.find((d) => d.reference === reference);
}

async function expectEmailStatus(request, token, reference, status) {
  await expect
    .poll(async () => (await backOfficeDevis(request, token, reference))?.email_status,
      { message: `statut e-mail attendu : ${status}` })
    .toBe(status);
}

test.beforeEach(async ({ request }) => {
  const res = await request.post(`${SINK}/reset`);
  expect(res.ok()).toBeTruthy();
});

test.describe('Formulaire de demande de devis', () => {
  test('un visiteur envoie une demande : confirmation affichée et e-mails reçus', async ({ page, request }) => {
    const devis = new DevisPage(page);
    const visitor = visitorData();

    await devis.goto();
    await devis.fill(visitor);
    const response = await devis.submitAndWait();

    // 1. Le visiteur voit la confirmation avec sa référence, le formulaire est vidé
    expect(response.status()).toBe(201);
    const { reference } = await response.json();
    expect(reference).toMatch(/^DEV-\d{8}-\d{4}$/);
    await expect(devis.alert).toBeVisible();
    await expect(devis.alert).toHaveClass(/\bok\b/);
    await expect(devis.alert).toContainText(reference);
    await expect(devis.nom).toHaveValue('');
    await expect(devis.consentement).not.toBeChecked();

    // 2. Le service ONEE reçoit l'e-mail de notification complet
    const notif = await waitForMail(request, (m) => m.to === SERVICE_EMAIL && m.subject.includes(reference));
    expect(notif.from).toBe(SENDER_EMAIL);
    expect(notif.envelope_to).toEqual([SERVICE_EMAIL]);
    expect(notif.reply_to).toBe(visitor.email);
    expect(notif.bcc).toBe('');
    expect(notif.subject).toContain(visitor.objet);
    for (const value of [visitor.nom, visitor.societe, visitor.email, visitor.telephone,
      visitor.secteur, visitor.description]) {
      expect(notif.text).toContain(value);
    }
    expect(notif.html).toContain(visitor.description);

    // 3. Le visiteur reçoit l'accusé de réception
    const ack = await waitForMail(request, (m) => m.to === visitor.email);
    expect(ack.envelope_to).toEqual([visitor.email]);
    expect(ack.subject).toContain(reference);
    expect(ack.subject).toContain('bien été reçue');

    // 4. Exactement deux e-mails pour cette demande
    expect(await sinkMessages(request)).toHaveLength(2);

    // 5. Le back-office voit la demande, e-mail marqué ENVOYE
    const token = await adminToken(request);
    await expectEmailStatus(request, token, reference, 'ENVOYE');
    const row = await backOfficeDevis(request, token, reference);
    expect(row).toMatchObject({ nom: visitor.nom, email: visitor.email, statut: 'NOUVEAU', email_error: null });
  });

  test('le bouton est désactivé pendant l\'envoi (pas de double soumission)', async ({ page, request }) => {
    const devis = new DevisPage(page);
    await page.route('**/api/devis', async (route) => {
      await new Promise((resolve) => setTimeout(resolve, 600));
      await route.continue();
    });

    await devis.goto();
    await devis.fill(visitorData());
    const responsePromise = page.waitForResponse((r) => r.url().endsWith('/api/devis'));
    await devis.submitButton.click();

    await expect(devis.submitButton).toBeDisabled();
    await expect(devis.submitButton).toHaveText('Envoi en cours…');
    await responsePromise;
    await expect(devis.submitButton).toBeEnabled();
    await expect(devis.submitButton).toHaveText('Envoyer la demande');

    await expect.poll(async () => (await sinkMessages(request)).length).toBe(2);
  });

  test('formulaire vide : erreurs affichées, aucune requête ni e-mail', async ({ page, request }) => {
    const devis = new DevisPage(page);
    const apiCalls = [];
    page.on('request', (r) => { if (r.url().endsWith('/api/devis')) apiCalls.push(r); });

    await devis.goto();
    await devis.submitButton.click();

    for (const field of ['nom', 'email', 'objet', 'description', 'consentement']) {
      await expect(devis.fieldError(field), `erreur attendue sous « ${field} »`).not.toBeEmpty();
    }
    await expect(devis.nom).toHaveAttribute('aria-invalid', 'true');
    await expect(devis.alert).toBeHidden();
    expect(apiCalls).toHaveLength(0);
    await expectNoOtherMailThanSentinel(request);
  });

  test('erreur de validation serveur (422) affichée sous le champ, aucun e-mail', async ({ page, request }) => {
    const devis = new DevisPage(page);
    // Deux espaces : valide pour le navigateur, mais vide une fois nettoyé par le serveur.
    await devis.goto();
    await devis.fill(visitorData({ nom: '  ' }));
    const response = await devis.submitAndWait();

    expect(response.status()).toBe(422);
    await expect(devis.fieldError('nom')).not.toBeEmpty();
    await expect(devis.alert).toHaveClass(/\bko\b/);
    await expect(devis.alert).toContainText('Certains champs sont invalides');
    await expectNoOtherMailThanSentinel(request);
  });

  test('contenu HTML saisi : jamais interprété dans l\'e-mail', async ({ page, request }) => {
    const devis = new DevisPage(page);
    const payload = '<img src=x onerror="alert(1)"> Besoin urgent de compteurs';

    await devis.goto();
    await devis.fill(visitorData({ description: payload }));
    const response = await devis.submitAndWait();
    expect(response.status()).toBe(201);
    const { reference } = await response.json();

    const notif = await waitForMail(request, (m) => m.to === SERVICE_EMAIL && m.subject.includes(reference));
    expect(notif.text).toContain(payload);
    expect(notif.html).not.toContain('<img');
    expect(notif.html).toContain('&lt;img');
  });

  test('panne SMTP : la demande est conservée puis l\'e-mail peut être renvoyé', async ({ page, request }) => {
    const devis = new DevisPage(page);
    await request.post(`${SINK}/down`);

    await devis.goto();
    await devis.fill(visitorData());
    const response = await devis.submitAndWait();

    // Le visiteur n'est pas pénalisé par la panne
    expect(response.status()).toBe(201);
    const { reference } = await response.json();
    await expect(devis.alert).toContainText(reference);

    // La demande est conservée, marquée ECHEC avec la cause
    const token = await adminToken(request);
    await expectEmailStatus(request, token, reference, 'ECHEC');
    const failed = await backOfficeDevis(request, token, reference);
    expect(failed.email_error).toMatch(/SMTP/);
    expect(await sinkMessages(request)).toHaveLength(0);

    // Service rétabli : un agent renvoie l'e-mail depuis le back-office
    await request.post(`${SINK}/up`);
    const resend = await request.post(`/api/devis/${failed.id}/renvoyer-email`,
      { headers: { Authorization: `Bearer ${token}` } });
    expect(resend.ok()).toBeTruthy();
    expect(await resend.json()).toMatchObject({ email_status: 'ENVOYE', email_error: null });
    await waitForMail(request, (m) => m.to === SERVICE_EMAIL && m.subject.includes(reference));
    await expectEmailStatus(request, token, reference, 'ENVOYE');
  });

  test('robot (champ piège rempli) : faux succès, aucun enregistrement ni e-mail', async ({ page, request }) => {
    const devis = new DevisPage(page);
    await devis.goto();
    await devis.fill(visitorData());
    await devis.honeypot.evaluate((el) => { el.value = 'http://spam.example'; });
    const response = await devis.submitAndWait();

    expect(response.status()).toBe(201);
    expect((await response.json()).reference).toBeNull();
    await expect(devis.alert).toHaveClass(/\bok\b/);
    await expectNoOtherMailThanSentinel(request);
  });

  test('mise en page mobile : une colonne, sans défilement horizontal', { tag: '@mobile' }, async ({ page }) => {
    const devis = new DevisPage(page);
    await devis.goto();

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    const nomBox = await devis.nom.boundingBox();
    const societeBox = await devis.societe.boundingBox();
    expect(societeBox.y).toBeGreaterThan(nomBox.y + nomBox.height);
  });
});
