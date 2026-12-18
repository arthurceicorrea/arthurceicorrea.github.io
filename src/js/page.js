// The page's behaviour: back to top, copying the e-mail, the current section in the table of contents, and printing.
// Loaded as a module (type="module"): it runs after the HTML is read, before the DOMContentLoaded
// event, and already in strict mode. The language was already set by language.js.

var edition = document.querySelector(
  'main > [lang="' + document.documentElement.lang + '"]',
);
// back-to-top button: it shows when the introduction leaves the screen
var button = document.querySelector(".totop");
var intro = edition && edition.querySelector(".intro");
if (button && intro && "IntersectionObserver" in window) {
  new IntersectionObserver(function (entries) {
    button.classList.toggle("on", !entries[0].isIntersecting);
  }).observe(intro);
  // it tucks away while the visitor scrolls down reading; it returns when they stop or scroll up
  var lastY = window.scrollY,
    rest;
  window.addEventListener(
    "scroll",
    function () {
      var y = window.scrollY;
      if (y > lastY + 4) {
        button.classList.add("down");
        clearTimeout(rest);
        rest = setTimeout(function () {
          button.classList.remove("down");
        }, 700);
      } else if (y < lastY - 4) {
        clearTimeout(rest);
        button.classList.remove("down");
      }
      lastY = y;
    },
    { passive: true },
  );
}
// copy e-mail buttons: they show only where the browser allows copying
if (navigator.clipboard && window.isSecureContext) {
  var copies = document.querySelectorAll(".copy");
  for (var c = 0; c < copies.length; c++) {
    copies[c].hidden = false;
    copies[c].addEventListener("click", function () {
      var copy = this,
        status = this.nextElementSibling;
      navigator.clipboard
        .writeText(copy.getAttribute("data-copy"))
        .then(function () {
          copy.classList.add("done");
          status.textContent = copy.getAttribute("data-said");
          setTimeout(function () {
            copy.classList.remove("done");
            status.textContent = "";
          }, 2000);
        });
    });
  }
}
// table of contents: marks the section being read (a band in the top third of the screen)
var jumps = edition ? edition.querySelectorAll('.jump a[href^="#"]') : [];
if (jumps.length && "IntersectionObserver" in window) {
  var strip = edition.querySelector(".jump ul");
  var mark = function (id) {
    for (var j = 0; j < jumps.length; j++) {
      var on = jumps[j].getAttribute("href") === "#" + id;
      if (on) {
        jumps[j].setAttribute("aria-current", "location");
        // on a phone, brings the marked link into the strip
        var left = jumps[j].offsetLeft - strip.offsetLeft;
        if (
          left < strip.scrollLeft ||
          left + jumps[j].offsetWidth > strip.scrollLeft + strip.clientWidth
        )
          strip.scrollLeft = left - 16;
      } else jumps[j].removeAttribute("aria-current");
    }
  };
  var spy = new IntersectionObserver(
    function (entries) {
      for (var k = 0; k < entries.length; k++)
        if (entries[k].isIntersecting) mark(entries[k].target.id);
    },
    { rootMargin: "-30% 0px -65% 0px" },
  );
  for (var n = 0; n < jumps.length; n++) {
    var target = document.getElementById(
      jumps[n].getAttribute("href").slice(1),
    );
    if (target) spy.observe(target);
  }
  if (intro)
    new IntersectionObserver(
      function (entries) {
        if (entries[0].isIntersecting) mark("");
      },
      { rootMargin: "-30% 0px -65% 0px" },
    ).observe(intro);
}

// printing or PDF: opens the project details, and the control of the projects after the third, and closes them again afterwards
var opened = [];
window.addEventListener("beforeprint", function () {
  opened = [].slice.call(document.querySelectorAll("details:not([open])"));
  for (var i = 0; i < opened.length; i++) opened[i].open = true;
});
window.addEventListener("afterprint", function () {
  for (var i = 0; i < opened.length; i++) opened[i].open = false;
  opened = [];
});
