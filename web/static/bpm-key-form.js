/* Opening, cancelling, overwrite confirmation and save errors for the BPM/key
 * edit form.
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

  // A failed save swaps nothing, so what was typed stays put. Without a
  // message, though, it looks exactly like a save that worked.
  function clearError(form) {
    var old = form.parentNode && form.parentNode.querySelector(".save-error");
    if (old) old.remove();
  }

  function showError(form, message) {
    clearError(form);
    var el = document.createElement("p");
    el.className = "save-error";
    el.setAttribute("role", "alert");
    el.textContent = "Not saved. " + message;
    form.after(el);
  }

  function onEditForm(name, handler) {
    document.body.addEventListener(name, function (event) {
      var form = event.detail.elt;
      if (form && form.classList && form.classList.contains("edit-form")) {
        handler(form, event);
      }
    });
  }

  onEditForm("htmx:beforeRequest", clearError);

  // Delegated, because saving replaces the whole cell.
  function setOpen(form, open) {
    form.hidden = !open;
    var button = form.closest(".bpm-key").querySelector(".edit-open");
    button.hidden = open;
    if (open) form.querySelector('input[name="bpm"]').select();
    else button.focus();
  }

  function cancel(form) {
    form.reset();
    clearError(form);
    setOpen(form, false);
  }

  document.body.addEventListener("click", function (event) {
    var button = event.target.closest(".edit-open, .edit-cancel");
    if (!button) return;
    if (button.classList.contains("edit-cancel")) cancel(button.closest(".edit-form"));
    else setOpen(button.closest(".bpm-key").querySelector(".edit-form"), true);
  });

  document.body.addEventListener("keydown", function (event) {
    var form = event.target.closest && event.target.closest(".edit-form");
    if (form && event.key === "Escape") cancel(form);
  });

  onEditForm("htmx:responseError", function (form, event) {
    var detail;
    try {
      detail = JSON.parse(event.detail.xhr.responseText).detail;
    } catch (e) {
      /* not JSON: a crash page, say */
    }
    showError(form, typeof detail === "string" ? detail : "Check the BPM and key, then try again.");
  });

  onEditForm("htmx:sendError", function (form) {
    showError(form, "The DJ server isn't responding. Check it's running, then try again.");
  });
})();
