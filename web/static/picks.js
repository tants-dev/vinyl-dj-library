/* The genre, artist and year pick lists.
 *
 * The server works out what each list offers (api/routes/crate.py) and sends
 * it with the crate. This draws it, without closing an open list, moving
 * focus or reordering what's under the pointer.
 *
 * Ticks are ordinary checkboxes in the filter form, so they submit themselves.
 * Ones hidden by the find box stay in the form and still count.
 */
(function () {
  var picks = [].map.call(document.querySelectorAll(".pick"), function (el) {
    return {
      el: el,
      name: el.dataset.pick,
      label: el.dataset.label,
      opener: el.querySelector(".pick-open"),
      panel: el.querySelector(".pick-panel"),
      find: el.querySelector(".pick-find"),
      list: el.querySelector(".pick-options"),
      none: el.querySelector(".pick-none"),
      options: [],
      pinned: [], // ticked when the list was opened, so shown first
    };
  });

  function boxes(pick) {
    return [].slice.call(pick.list.querySelectorAll("input"));
  }

  function ticked(pick) {
    return boxes(pick).filter(function (b) { return b.checked; }).map(function (b) { return b.value; });
  }

  function makeOption(pick, option) {
    var row = document.createElement("label");
    var box = document.createElement("input");
    var text = document.createElement("span");
    box.type = "checkbox";
    box.name = pick.name;
    box.value = option.value;
    box.checked = option.ticked;
    text.textContent = row.title = option.value;
    row.append(box, text, document.createElement("small"));
    return row;
  }

  function draw(pick) {
    var rows = new Map(boxes(pick).map(function (b) { return [b.value, b.parentNode]; }));
    var pinnedFirst = pick.options.filter(function (o) { return pick.pinned.includes(o.value); })
      .concat(pick.options.filter(function (o) { return !pick.pinned.includes(o.value); }));

    pinnedFirst.forEach(function (option, i) {
      var row = rows.get(option.value) || makeOption(pick, option);
      rows.delete(option.value);
      row.lastChild.textContent = option.count;
      // Moving a focused element drops its focus, so only move what's out of place.
      if (pick.list.children[i] !== row) pick.list.insertBefore(row, pick.list.children[i] || null);
    });
    rows.forEach(function (row) {
      if (row.contains(document.activeElement)) pick.find.focus();
      row.remove();
    });
    drawFound(pick);
    drawLabel(pick);
  }

  function drawFound(pick) {
    var text = pick.find.value.trim().toLowerCase();
    var any = false;
    boxes(pick).forEach(function (box) {
      var shown = box.value.toLowerCase().includes(text);
      box.parentNode.hidden = !shown;
      any = any || shown;
    });
    pick.none.hidden = any;
  }

  function drawLabel(pick) {
    var chosen = ticked(pick);
    var text = chosen.length > 1 ? pick.label + ": " + chosen.length : chosen[0] || pick.label;
    pick.opener.querySelector("span").textContent = text;
    pick.opener.setAttribute("aria-label", chosen.length === 1 ? pick.label + ": " + text : text);
    pick.opener.classList.toggle("pick-on", chosen.length > 0);
  }

  function open(target) {
    picks.forEach(function (pick) {
      var on = pick === target;
      if (pick.panel.hidden === !on) return;
      pick.panel.hidden = !on;
      pick.opener.setAttribute("aria-expanded", on);
      if (!on) return;
      pick.find.value = "";
      pick.pinned = ticked(pick);
      draw(pick);
      pick.list.scrollTop = 0;
      pick.find.focus();
    });
  }

  function close() {
    open(null);
    document.activeElement.blur(); // back to the crate's keys
  }

  picks.forEach(function (pick) {
    pick.opener.addEventListener("click", function () {
      open(pick.panel.hidden ? pick : null);
    });
    pick.find.addEventListener("input", function () { drawFound(pick); });
    pick.list.addEventListener("input", function () { drawLabel(pick); });
    pick.panel.querySelector("[data-done]").addEventListener("click", close);
    pick.panel.querySelector("[data-untick]").addEventListener("click", function () {
      boxes(pick).forEach(function (box) { box.checked = false; });
      drawLabel(pick);
      htmx.trigger("#controls", "crate:refresh");
      pick.find.focus();
    });

    pick.el.addEventListener("focusout", function (event) {
      if (event.relatedTarget && !pick.el.contains(event.relatedTarget) && !pick.panel.hidden) open(null);
    });

    // An open list keeps its keys to itself: none of them flip or load.
    pick.el.addEventListener("keydown", function (event) {
      if (pick.panel.hidden || event.metaKey || event.ctrlKey || event.altKey) return;
      event.stopPropagation();
      var shown = boxes(pick).filter(function (b) { return !b.parentNode.hidden; });
      var at = shown.indexOf(document.activeElement);
      if (event.key === "Escape") close();
      else if (event.key === "ArrowDown") (shown[Math.min(shown.length - 1, at + 1)] || pick.find).focus();
      else if (event.key === "ArrowUp") (at > 0 ? shown[at - 1] : pick.find).focus();
      else if (event.key === "Enter" && at >= 0) shown[at].click();
      else if (event.key === "Enter" && event.target === pick.find) shown.length && shown[0].click();
      else return;
      event.preventDefault();
    });
  });

  document.addEventListener("click", function (event) {
    if (event.target.isConnected && !event.target.closest(".pick")) open(null);
  });

  function load() {
    var data = document.getElementById("crate-options");
    if (!data) return;
    var options = JSON.parse(data.textContent);
    picks.forEach(function (pick) {
      pick.options = options[pick.name];
      draw(pick);
    });
  }

  document.body.addEventListener("htmx:afterSwap", function (event) {
    if (event.detail.target.id === "crate") load();
  });
  load();
})();
