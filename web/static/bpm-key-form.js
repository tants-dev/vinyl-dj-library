/* Overwrite confirmation for the BPM/key edit form.
 *
 * Saves are per-field now — filling in only the key leaves the BPM alone —
 * so a static hx-confirm is wrong: it fires whenever the track holds *any*
 * manual value, and warns about overwriting a BPM you never touched. That's
 * exactly the kind of pointless friction this form is supposed to shed.
 *
 * Instead the form carries what it holds manually, and the question is asked
 * only about fields you've actually filled in with something different.
 */
(function () {
  function changedManualValues(form) {
    var overwritten = [];

    var bpmInput = form.querySelector('input[name="bpm"]');
    var manualBpm = form.dataset.manualBpm;
    if (bpmInput && bpmInput.value.trim() && manualBpm) {
      if (parseFloat(bpmInput.value) !== parseFloat(manualBpm)) {
        overwritten.push(Math.round(parseFloat(manualBpm)) + " BPM");
      }
    }

    var keyInput = form.querySelector('select[name="key"]');
    var manualKey = form.dataset.manualKey;
    if (keyInput && keyInput.value && manualKey && keyInput.value !== manualKey) {
      overwritten.push(manualKey);
    }

    return overwritten;
  }

  // htmx raises this before every request, whether or not hx-confirm is set,
  // which lets the decision be made per submission rather than per render.
  document.body.addEventListener("htmx:confirm", function (event) {
    var form = event.detail.elt;
    if (!form || !form.classList || !form.classList.contains("edit-form")) return;

    var overwritten = changedManualValues(form);
    if (!overwritten.length) return;

    event.preventDefault();
    if (window.confirm("Overwrite what you entered by hand (" + overwritten.join(", ") + ")?")) {
      event.detail.issueRequest();
    }
  });
})();
