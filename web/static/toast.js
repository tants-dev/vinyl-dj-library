/* A short message at the bottom of any page: say("..."), or a "say" event
 * named in a response's HX-Trigger header.
 */
(function () {
  var toast = document.getElementById("toast");
  var timer;

  window.say = function (text) {
    toast.textContent = text;
    toast.classList.add("toast-on");
    clearTimeout(timer);
    timer = setTimeout(function () { toast.classList.remove("toast-on"); }, 1800);
  };

  document.body.addEventListener("say", function (event) { window.say(event.detail.value); });
})();
