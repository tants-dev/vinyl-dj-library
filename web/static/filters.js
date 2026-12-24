/* Keeps the library's filters alive across navigation.
 *
 * Filtering down to one artist and then opening a record used to throw the
 * filters away, so going back and forth between records by the same artist
 * meant re-picking them every time.
 *
 * Two small mechanisms, because they cover different ways back into the
 * library:
 *   - history.replaceState keeps the address bar in sync with the filters,
 *     so a browser Back from a release page lands on the filtered list.
 *   - sessionStorage carries the same query string onto the "back to search"
 *     and "Vinyl" links, which are plain hrefs and know nothing about it.
 */
(function () {
  var STORAGE_KEY = "vinyl-filters";
  var form = document.getElementById("controls");

  function defaultFor(name) {
    var field = form.querySelector('[name="' + name + '"][data-default]');
    return field ? field.getAttribute("data-default") : "";
  }

  function currentQuery() {
    var active = new URLSearchParams();
    new URLSearchParams(new FormData(form)).forEach(function (value, name) {
      value = value.trim();
      // Skip anything sitting at its default — a control like the sort order
      // always submits a value, and pinning it in the URL every time would
      // bury the filters that actually matter.
      if (value === "" || value === defaultFor(name)) return;
      active.set(name, value);
    });
    var query = active.toString();
    return query ? "?" + query : "";
  }

  function remember() {
    var query = currentQuery();
    try {
      sessionStorage.setItem(STORAGE_KEY, query);
    } catch (e) {
      /* private browsing / storage disabled — the URL still works */
    }
    history.replaceState(null, "", "/vinyl" + query);
  }

  if (form) {
    form.addEventListener("input", remember);
    form.addEventListener("change", remember);
    // Capture whatever the page was loaded with, filters included.
    remember();

    window.clearFilters = function () {
      form.querySelectorAll("input").forEach(function (input) {
        input.value = "";
      });
      form.querySelectorAll("select").forEach(function (select) {
        // A control with a default resets to it, not to blank.
        select.value = select.getAttribute("data-default") || "";
      });
      remember();
      htmx.ajax("GET", "/search", { target: "#results", swap: "innerHTML" });
    };
  }

  // Anywhere else in the app, point the ways back into the library at the
  // filtered view rather than the whole collection.
  var stored = null;
  try {
    stored = sessionStorage.getItem(STORAGE_KEY);
  } catch (e) {
    stored = null;
  }
  if (stored) {
    document.querySelectorAll('a[href="/vinyl"]').forEach(function (link) {
      link.setAttribute("href", "/vinyl" + stored);
    });
  }
})();
