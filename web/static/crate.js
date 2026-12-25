/* The crate: one record at the front, flipped by key, button or swipe.
 *
 * Every record is already on the page, so nothing here waits for the server.
 * Shortcuts are ignored while typing: a 1 in a search must never load a deck.
 */
(function () {
  var BEHIND = 9; // sleeves kept drawn behind the front one; five show
  var REACH = 8; // % either way; MAX_PITCH in api/routes/decks.py
  var root = document.getElementById("crate");
  var strip = document.getElementById("strip");
  var sleeves, abouts, tracklists, stack;
  var at = 0;
  var row = null; // the selected track's row
  var keep = null; // the place to return to after the next refresh

  function all(selector, within) {
    return [].slice.call((within || root).querySelectorAll(selector));
  }

  /* --- Records --- */

  function start(release) {
    sleeves = all(".sleeve");
    abouts = all(".about");
    tracklists = all(".tracklist");
    stack = root.querySelector(".stack");
    row = null;
    at = Math.max(0, abouts.findIndex(function (a) { return a.dataset.release === release; }));
    show();
  }

  function show() {
    if (sleeves.length) {
      sleeves.forEach(place);
      abouts.forEach(function (about, i) { about.hidden = i !== at; });
      tracklists.forEach(function (list, i) { list.hidden = i !== at; });
      // Not `disabled`, which would swallow keys pressed while it has focus.
      root.querySelector('[data-flip="-1"]').setAttribute("aria-disabled", at === 0);
      root.querySelector('[data-flip="1"]').setAttribute("aria-disabled", at === sleeves.length - 1);
      var list = tracklists[at];
      select(list.querySelector('[data-track="' + list.dataset.selected + '"]') || list.querySelector(".crate-row"));
    }
    document.dispatchEvent(new CustomEvent("crate:front", {
      detail: { release: sleeves.length ? abouts[at].dataset.release : null },
    }));
  }

  function place(sleeve, i) {
    var depth = i - at;
    sleeve.hidden = depth < -1 || depth >= BEHIND;
    if (sleeve.hidden) return;
    sleeve.style.zIndex = BEHIND - depth;
    sleeve.style.opacity = depth < 0 || depth > 5 ? 0 : 1;
    sleeve.style.filter = depth > 0 ? "brightness(" + Math.max(0.4, 0.95 - depth * 0.1) + ")" : "";
    sleeve.style.transform = depth < 0
      ? "translateY(46%) rotateX(-62deg)"
      : "translateY(" + -depth * 17.5 + "px) scale(" + (1 - depth * 0.021) + ")";
    sleeve.style.pointerEvents = depth < 0 ? "none" : "";
  }

  function flip(by, held) {
    var to = Math.min(sleeves.length - 1, Math.max(0, at + by));
    if (!sleeves.length || to === at) return;
    stack.classList.toggle("stack-held", Boolean(held));
    at = to;
    show();
  }

  /* --- Tracks --- */

  function select(next) {
    if (row) {
      row.classList.remove("crate-selected");
      row.removeAttribute("aria-current");
    }
    row = next;
    if (!row) return;
    row.classList.add("crate-selected");
    row.setAttribute("aria-current", "true");

    var tabs = all("[data-turn]", tracklists[at]);
    if (tabs.length) {
      all(".side", tracklists[at]).forEach(function (side, i) {
        side.hidden = !side.contains(row);
        tabs[i].setAttribute("aria-pressed", !side.hidden);
      });
    }
    row.scrollIntoView({ block: "nearest" });
  }

  // Runs on past the end of a side, which turns the record over.
  function step(by) {
    if (!row) return;
    var rows = all(".crate-row", tracklists[at]);
    select(rows[Math.min(rows.length - 1, Math.max(0, rows.indexOf(row) + by))]);
  }

  function load(deck) {
    if (row) row.querySelector('[hx-post="/decks/' + deck + '/load"]').click();
  }

  // How far each track's fader has to move to match the live deck. The same sum
  // as pitch_percent() in api/routes/decks.py; change them together. Done here
  // so a deck change never has to replace the crate and lose your place.
  function drawPitches() {
    var deck = strip.querySelector("[data-live-bpm]");
    var live = deck ? Number(deck.dataset.liveBpm) : 0;
    all(".crate-row").forEach(function (track) {
      var bpm = Number(track.querySelector(".bpm-key").dataset.bpm);
      var pitch = live && bpm ? (live / bpm - 1) * 100 : null;
      var shown = Math.round(pitch * 10) / 10;
      track.querySelector(".crate-pitch").textContent =
        pitch === null ? "" : (shown < 0 ? "-" : "+") + Math.abs(shown).toFixed(1) + "%";
      track.classList.toggle("crate-far", pitch !== null && Math.abs(pitch) > REACH);
    });
  }

  function switchLive() {
    var button = strip.querySelector("[data-make-live]");
    if (button) button.click();
  }

  root.addEventListener("click", function (event) {
    var flipper = event.target.closest("[data-flip]");
    var turner = event.target.closest("[data-turn]");
    var clicked = event.target.closest(".crate-row");
    if (flipper) flip(Number(flipper.dataset.flip));
    else if (turner) select(all(".side", tracklists[at])[turner.dataset.turn].querySelector(".crate-row"));
    else if (clicked) select(clicked);
    else if (event.target.closest(".stack")) flip(1);
  });

  /* --- Keys --- */

  document.addEventListener("keydown", function (event) {
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (document.querySelector("dialog[open]")) return;
    var field = event.target.closest && event.target.closest("input, select, textarea");
    if (field) {
      // Leaving a filter keeps what's in it. Edit fields have their own Escape.
      if (field.closest("#controls") && (event.key === "Escape" || event.key === "Enter")) {
        event.preventDefault();
        field.blur();
      }
      return;
    }
    var action = {
      ArrowRight: function () { flip(1, event.repeat); },
      ArrowLeft: function () { flip(-1, event.repeat); },
      ArrowDown: function () { step(1); },
      ArrowUp: function () { step(-1); },
      1: function () { if (!event.repeat) load(1); },
      2: function () { if (!event.repeat) load(2); },
      d: function () { if (!event.repeat) switchLive(); },
      "?": function () { document.getElementById("keys").showModal(); },
      "/": function () { document.querySelector('#controls [name="q"]').select(); },
    }[event.key === "D" ? "d" : event.key];
    if (!action) return;
    event.preventDefault();
    action();
  });

  // Otherwise the arrows would go on changing the order, not the record.
  document.querySelector('#controls [name="sort"]').addEventListener("change", function () { this.blur(); });

  /* --- Trackpad: one record per swipe ---
     A swipe goes on sending events as it coasts to a stop. After a flip,
     nothing counts until they pause, or speed up again for a new swipe. */

  var travel = 0;
  var last = { time: 0, speed: 0 };
  var flippedAt = -Infinity;
  var coasting = false;

  root.addEventListener("wheel", function (event) {
    var speed = Math.abs(event.deltaX);
    if (speed <= Math.abs(event.deltaY)) return;
    event.preventDefault();
    if (event.timeStamp - last.time > 120) {
      travel = 0;
      coasting = false;
    } else if (coasting && event.timeStamp - flippedAt > 250 && speed > last.speed + 8) {
      coasting = false;
    }
    last = { time: event.timeStamp, speed: speed };
    if (coasting) return;
    travel += event.deltaX;
    if (Math.abs(travel) < 60) return;
    flip(Math.sign(travel));
    travel = 0;
    coasting = true;
    flippedAt = event.timeStamp;
  }, { passive: false });

  /* --- Messages --- */

  var toast = document.getElementById("toast");
  var toastTimer;

  function say(text) {
    toast.textContent = text;
    toast.classList.add("toast-on");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove("toast-on"); }, 1800);
  }

  document.body.addEventListener("htmx:afterRequest", function (event) {
    var button = event.detail.elt;
    // Not `failed`, which htmx leaves unset when the server can't be reached.
    var worked = event.detail.successful;
    if (button.id === "controls" && !worked) {
      return say("Couldn't update the crate. Check the DJ server is running.");
    }
    if (button !== strip && strip.contains(button) && !worked) {
      return say("Couldn't change the decks. Check the DJ server is running.");
    }
    if (worked && button.closest("[data-make-live]")) say("Deck " + button.dataset.makeLive + " is live");
    // Anything else that worked may have changed a deck: a load, a swap, or a
    // BPM saved for a track that's on one.
    if (worked && button !== strip && button.id !== "controls") htmx.trigger(document.body, "decks:changed");
    // Records or BPMs may be new. An open edit is worth more than showing them.
    if (worked && button.matches('[hx-post="/sync"], [hx-post="/enrich"]') &&
        !root.querySelector(".edit-form:not([hidden])")) {
      if (row) keep = { release: abouts[at].dataset.release, track: row.dataset.track };
      htmx.trigger("#controls", "crate:refresh");
    }
    if (!button.hasAttribute("data-deck-load")) return;
    var title = button.closest(".crate-row").querySelector(".crate-name strong").textContent;
    say(worked
      ? title + " is on deck " + button.textContent.trim()
      : "Couldn't load " + title + ". Check the DJ server is running.");
  });

  document.body.addEventListener("htmx:afterSwap", function (event) {
    if (event.detail.target === root) {
      start(keep && keep.release);
      if (keep) select(tracklists[at].querySelector('[data-track="' + keep.track + '"]') || row);
      keep = null;
    }
    drawPitches();
  });

  // Most polls bring no news. Leaving the strip alone keeps the focus on its
  // buttons, and its covers from flickering.
  var lastStrip = null;
  document.body.addEventListener("htmx:beforeSwap", function (event) {
    if (event.detail.target !== strip) return;
    var fresh = event.detail.xhr.responseText;
    if (fresh === lastStrip) event.detail.shouldSwap = false;
    lastStrip = fresh;
  });

  start(new URLSearchParams(location.search).get("record"));
  drawPitches();
})();
