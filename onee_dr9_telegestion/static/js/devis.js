/*
  Formulaire public de demande de devis - ONEE DR9.
  Validation côté client (confort) ; la validation de référence reste côté serveur.
*/
(function () {
  const form = document.getElementById('devis-form');
  const alertBox = document.getElementById('devis-alert');
  const submitBtn = document.getElementById('devis-submit');
  const FIELDS = ['nom', 'societe', 'email', 'telephone', 'objet', 'secteur', 'description', 'ref_dossier'];
  const OPTIONAL = ['societe', 'telephone', 'secteur', 'ref_dossier'];

  function showAlert(kind, text) {
    alertBox.hidden = false;
    alertBox.className = 'devis-alert ' + kind;
    alertBox.textContent = text;  // textContent : aucun HTML interprété
    alertBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function setFieldError(name, message) {
    const slot = form.querySelector('[data-error-for="' + name + '"]');
    const input = form.elements[name];
    if (slot) slot.textContent = message || '';
    if (input && input.setAttribute) input.setAttribute('aria-invalid', message ? 'true' : 'false');
  }

  function clearErrors() {
    form.querySelectorAll('.field-error').forEach(function (el) { el.textContent = ''; });
    form.querySelectorAll('[aria-invalid]').forEach(function (el) { el.removeAttribute('aria-invalid'); });
  }

  function clientValidate() {
    let ok = true;
    ['nom', 'email', 'telephone', 'objet', 'description'].forEach(function (name) {
      const input = form.elements[name];
      if (!input.checkValidity()) {
        setFieldError(name, input.validationMessage);
        ok = false;
      }
    });
    if (!form.elements.consentement.checked) {
      setFieldError('consentement', 'Votre accord est nécessaire pour traiter la demande.');
      ok = false;
    }
    return ok;
  }

  function buildPayload() {
    const data = {};
    FIELDS.forEach(function (name) {
      const value = form.elements[name].value.trim();
      data[name] = OPTIONAL.includes(name) && value === '' ? null : value;
    });
    data.consentement = form.elements.consentement.checked;
    return data;
  }

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    clearErrors();
    alertBox.hidden = true;
    if (!clientValidate()) return;

    submitBtn.disabled = true;
    submitBtn.textContent = 'Envoi en cours…';
    try {
      const res = await fetch('/api/devis', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildPayload())
      });
      const body = await res.json().catch(function () { return {}; });

      if (res.status === 201) {
        form.reset();
        showAlert('ok', body.reference
          ? 'Merci ! Votre demande a bien été enregistrée sous la référence ' + body.reference + '.'
          : 'Merci ! Votre demande a bien été enregistrée.');
      } else if (res.status === 422 && Array.isArray(body.detail)) {
        body.detail.forEach(function (err) {
          const field = err.loc && err.loc[err.loc.length - 1];
          setFieldError(field, String(err.msg || 'Valeur invalide').replace(/^Value error, /, ''));
        });
        showAlert('ko', 'Certains champs sont invalides. Merci de les corriger.');
      } else if (res.status === 429) {
        showAlert('ko', 'Trop de demandes envoyées. Merci de réessayer dans quelques minutes.');
      } else {
        showAlert('ko', 'Une erreur est survenue. Merci de réessayer plus tard.');
      }
    } catch (e) {
      showAlert('ko', 'Impossible de joindre le serveur. Vérifiez votre connexion et réessayez.');
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Envoyer la demande';
    }
  });
})();
