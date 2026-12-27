// Page Object du formulaire public de demande de devis (/devis).
class DevisPage {
  constructor(page) {
    this.page = page;
    this.form = page.locator('#devis-form');
    this.nom = page.getByLabel('Nom et prénom');
    this.societe = page.getByLabel('Société / organisme');
    this.email = page.getByLabel('E-mail');
    this.telephone = page.getByLabel('Téléphone');
    this.objet = page.getByLabel('Objet de la demande');
    this.secteur = page.getByLabel('Secteur / site concerné');
    this.description = page.getByLabel('Description du besoin');
    this.consentement = page.getByRole('checkbox');
    this.honeypot = page.locator('#ref_dossier');
    this.submitButton = page.getByRole('button', { name: /Envoyer la demande|Envoi en cours/ });
    this.alert = page.locator('#devis-alert');
  }

  async goto() {
    await this.page.goto('/devis');
    await this.form.waitFor({ state: 'visible' });
  }

  async fill(data) {
    await this.nom.fill(data.nom);
    if (data.societe) await this.societe.fill(data.societe);
    await this.email.fill(data.email);
    if (data.telephone) await this.telephone.fill(data.telephone);
    await this.objet.fill(data.objet);
    if (data.secteur) await this.secteur.selectOption(data.secteur);
    await this.description.fill(data.description);
    if (data.consentement !== false) await this.consentement.check();
  }

  /** Envoie le formulaire et attend la réponse de l'API. */
  async submitAndWait() {
    const [response] = await Promise.all([
      this.page.waitForResponse((r) => r.url().endsWith('/api/devis') && r.request().method() === 'POST'),
      this.submitButton.click(),
    ]);
    return response;
  }

  fieldError(name) {
    return this.page.locator(`[data-error-for="${name}"]`);
  }
}

module.exports = { DevisPage };
