// Choice of language. Loaded in the <head> without defer: it sets the language before the first
// paint, so the visitor never sees the wrong language. Also used by the 404 page, which holds the
// four editions, and by the home page, which takes each visitor to the page in their language.
(function () {
  "use strict";

  // Each language's code (folders /pt/, /en/... and ?lang=) and the edition's lang tag.
  var TAGS = { pt: "pt-BR", en: "en", es: "es", it: "it" };
  var root = document.documentElement;

  // "pt-BR" -> "pt"; returns null if it is not one of the four languages.
  function pick(value) {
    var code = String(value || "")
      .toLowerCase()
      .split(/[-_]/)[0];
    return Object.prototype.hasOwnProperty.call(TAGS, code) ? code : null;
  }

  function fromUrl() {
    var match = /[?&]lang=([^&#]*)/.exec(location.search);
    return match ? pick(match[1]) : null;
  }

  function fromBrowser() {
    var list =
      navigator.languages && navigator.languages.length
        ? navigator.languages
        : [navigator.language];
    for (var i = 0; i < list.length; i++) {
      var code = pick(list[i]);
      if (code) return code;
    }
    return null;
  }

  // The country, deduced from the device's time zone, with no external lookup.
  // Only time zones of countries with a clear language are listed; elsewhere the browser's language applies.
  var ZONES = {
    pt: /^(America\/(Sao_Paulo|Araguaina|Bahia|Belem|Boa_Vista|Campo_Grande|Cuiaba|Eirunepe|Fortaleza|Maceio|Manaus|Noronha|Porto_Velho|Recife|Rio_Branco|Santarem)|Brazil\/.+|Europe\/Lisbon|Portugal|Atlantic\/(Azores|Madeira|Cape_Verde)|Africa\/(Luanda|Maputo|Bissau|Sao_Tome))$/,
    it: /^(Europe\/(Rome|Vatican|San_Marino)|Italy)$/,
    es: /^(Europe\/Madrid|Africa\/(Ceuta|Malabo)|Atlantic\/Canary|America\/(Argentina\/.+|Buenos_Aires|Catamarca|Cordoba|Jujuy|Mendoza|Mexico_City|Cancun|Merida|Monterrey|Matamoros|Chihuahua|Ciudad_Juarez|Ojinaga|Mazatlan|Bahia_Banderas|Hermosillo|Tijuana|Bogota|Lima|Santiago|Punta_Arenas|Caracas|Montevideo|Asuncion|La_Paz|Guayaquil|Guatemala|El_Salvador|Tegucigalpa|Managua|Costa_Rica|Panama|Havana|Santo_Domingo)|Pacific\/(Easter|Galapagos)|Chile\/.+|Mexico\/.+|Cuba)$/,
  };

  function fromZone() {
    try {
      var zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
      for (var code in ZONES) {
        if (
          Object.prototype.hasOwnProperty.call(ZONES, code) &&
          ZONES[code].test(zone)
        )
          return code;
      }
    } catch {
      /* a browser without Intl: go on to the browser's language */
    }
    return null;
  }

  // The pages of each language carry the fixed language in data-lang. On the home page and the 404 page,
  // the order is: the URL parameter, the country (by time zone), the browser's language, English.
  var current =
    pick(root.getAttribute("data-lang")) ||
    fromUrl() ||
    fromZone() ||
    fromBrowser() ||
    "en";

  // The home page (data-home) is the English edition. A visitor with another language goes to their page,
  // before the body is read. replace() leaves the home page out of the history: the Back button does not
  // fall into a loop. Without JavaScript, the home page stays in English. The address comes from a closed
  // table, never from the text of the URL, and what the URL adds is its anchor, after the path.
  var HOMES = { pt: "/pt/", es: "/es/", it: "/it/" };
  if (root.hasAttribute("data-home") && current !== "en") {
    location.replace(HOMES[current] + location.hash);
    return;
  }
  root.lang = TAGS[current]; // set before the body is read: the wrong language never gets to show

  document.addEventListener("DOMContentLoaded", function () {
    var edition = document.querySelector(
      'main > [lang="' + TAGS[current] + '"]',
    );
    var description = document.querySelector('meta[name="description"]');
    if (edition) {
      document.title = edition.getAttribute("data-title");
      if (description)
        description.setAttribute("content", edition.getAttribute("data-desc"));
    }
    // language switcher: a name for screen readers, and the active language marked
    var nav = document.querySelector(".langs");
    if (nav) {
      // the 404 page and each article's page have no language switcher
      nav.setAttribute("aria-label", nav.getAttribute("data-" + current));
      var links = nav.querySelectorAll("a");
      for (var i = 0; i < links.length; i++) {
        if (links[i].getAttribute("data-lang") === current)
          links[i].setAttribute("aria-current", "true");
        else links[i].removeAttribute("aria-current");
      }
    }
  });
})();
