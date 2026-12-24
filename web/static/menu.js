/* Closes the menu once it has been used: on choosing something, clicking
 * elsewhere, or Escape. Sync and enrich report outside it (#activity), so
 * nothing is lost when it goes.
 */
(function () {
  var menu = document.querySelector(".menu");
  if (!menu) return;

  document.addEventListener("click", function (event) {
    if (!menu.contains(event.target) || event.target.closest(".menu-panel button")) {
      menu.open = false;
    }
  });

  menu.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || !menu.open) return;
    menu.open = false;
    menu.querySelector("summary").focus();
  });
})();
