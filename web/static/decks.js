/* Feedback for the deck-load buttons.
 *
 * Loading a track swaps nothing on the page it was clicked from — the decks
 * view polls for the change, and may well be in another window — so the
 * button itself has to confirm the click landed.
 */
document.body.addEventListener("htmx:afterRequest", function (event) {
  var button = event.detail.elt;
  if (!button || !button.hasAttribute("data-deck-load")) return;
  // Not `failed`, which htmx leaves unset when the server can't be reached.
  if (!event.detail.successful) return;

  button.classList.add("deck-load-btn-flash");
  setTimeout(function () {
    button.classList.remove("deck-load-btn-flash");
  }, 700);
});
