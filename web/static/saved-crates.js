/* Saved crates: the chooser for adding a track from any page, and what htmx
 * leaves out while editing. Everything it acts on is marked data-crate-edit.
 */
(function () {
  var chooser = document.getElementById("choose-crate");

  document.body.addEventListener("htmx:afterRequest", function (event) {
    var button = event.detail.elt;
    if (!button.hasAttribute("data-crate-edit")) return;
    // Not `failed`, which htmx leaves unset when the server can't be reached.
    if (!event.detail.successful) {
      if (chooser.open) chooser.close(); // it would cover the message
      window.say("That didn't work. Check the DJ server is running.");
    } else if (button.hasAttribute("data-choose-crate")) {
      chooser.showModal();
    } else if (button.hasAttribute("data-crate-chosen")) {
      chooser.close();
    }
  });

  // htmx puts focus back on a moved track's button by its id. A removed
  // track's button is gone, so go to the one that took its place.
  var removed = -1;
  document.body.addEventListener("htmx:beforeSwap", function (event) {
    var button = event.detail.requestConfig.elt;
    removed = button.hasAttribute("data-crate-remove")
      ? [].indexOf.call(document.querySelectorAll("[data-crate-remove]"), button)
      : -1;
  });
  document.body.addEventListener("htmx:afterSwap", function () {
    if (removed < 0) return;
    var left = document.querySelectorAll("[data-crate-remove]");
    var next = left[Math.min(removed, left.length - 1)] || document.querySelector(".crate-add input");
    removed = -1;
    if (next) next.focus();
  });
})();
