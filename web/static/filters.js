/* The library's filters: refreshes the crate as they change, and keeps them,
 * with the record at the front, alive across navigation.
 *
 * Two small mechanisms, because they cover different ways back into the
 * library:
 *   - history.replaceState keeps the address bar in step, so a browser Back
 *     from a release page lands on the same record and filters.
 *   - sessionStorage carries the same query string onto the "back to library"
 *     and "Library" links, which are plain hrefs and know nothing about it.
 */
(function () {
  var STORAGE_KEY = "vinyl-filters";
  var form = document.getElementById("controls");

  function pointLinks(query) {
    document.querySelectorAll('a[href="/vinyl"], a[href^="/vinyl?"]').forEach(function (link) {
      link.setAttribute("href", "/vinyl" + query);
    });
  }

  if (!form) {
    // Anywhere else in the app: point the ways back at the view you left.
    try {
      pointLinks(sessionStorage.getItem(STORAGE_KEY) || "");
    } catch (e) {
      /* storage disabled: the links still open the whole library */
    }
    return;
  }

  var front = new URLSearchParams(location.search).get("record");
  var refreshTimer;
  var rememberTimer;

  function currentQuery() {
    var active = new URLSearchParams();
    new FormData(form).forEach(function (value, name) {
      value = value.trim();
      // Skip anything sitting at its default. The sort order always has a
      // value, and pinning it every time would bury the filters that matter.
      var field = form.querySelector('[name="' + name + '"][data-default]');
      if (value === "" || (field && value === field.dataset.default)) return;
      // append, because genre, artist and year can each repeat
      active.append(name, value);
    });
    if (front) active.set("record", front);
    var query = active.toString();
    return query ? "?" + query : "";
  }

  function remember() {
    clearTimeout(rememberTimer);
    var query = currentQuery();
    try {
      sessionStorage.setItem(STORAGE_KEY, query);
    } catch (e) {
      /* storage disabled: the URL still works */
    }
    history.replaceState(null, "", "/vinyl" + query);
    pointLinks(query);
  }

  function refresh(delay) {
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(function () {
      htmx.trigger(form, "crate:refresh");
    }, delay);
  }

  form.addEventListener("input", function (event) {
    var name = event.target.name;
    if (!name) return; // the find box inside a pick list
    refresh(name === "q" ? 200 : name.indexOf("bpm_") === 0 ? 400 : 0);
  });

  // crate.js reports which record is at the front. Browsers limit how often
  // the address may change, so holding an arrow key waits until it stops.
  document.addEventListener("crate:front", function (event) {
    front = event.detail.release;
    clearTimeout(rememberTimer);
    rememberTimer = setTimeout(remember, 150);
  });
  // Unless you leave first.
  document.addEventListener("click", remember, true);

  window.clearFilters = function () {
    form.querySelectorAll("input").forEach(function (input) {
      if (input.type === "checkbox") input.checked = false;
      else input.value = "";
    });
    form.querySelectorAll("select").forEach(function (select) {
      select.value = select.dataset.default || "";
    });
    refresh(0);
  };
})();
