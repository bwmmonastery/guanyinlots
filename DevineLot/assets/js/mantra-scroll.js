/* index1.html: karaoke (KTV) highlight for the mantra scroll beside the statue.
   Splits each .mantra-col into one span per character (or per word, with data-split="words", used for
   English), drops them in top to bottom, then lights them one at a time in reading order, holds, fades
   back, repeats.
   Styling and timing of each wipe live in assets/css/mantra-scroll.css. */
(function () {
  var UNROLL_MS = 2300;   // wait for the scroll to finish unrolling
  var DROP_MS = 90;       // gap between characters dropping in
  var STEP_MS = 380;      // karaoke: time per Chinese character
  var WORD_STEP_MS = 650; // karaoke: time per English word
  var HOLD_MS = 2200;     // fully lit, before fading back
  var RESET_MS = 900;     // fade back to faded ink, before the next round

  function split(col) {
    var text = col.textContent.trim();
    var parts = col.dataset.split === 'words' ? text.split(/\s+/) : Array.from(text.replace(/\s+/g, ''));
    col.textContent = '';
    var chars = [];
    for (var i = 0; i < parts.length; i++) {
      var ch = parts[i];
      if (i > 0 && col.dataset.split === 'words') col.appendChild(document.createTextNode(' '));
      var s = document.createElement('span');
      s.className = 'mantra-ch';
      s.textContent = ch;
      col.appendChild(s);
      chars.push(s);
    }
    return chars;
  }

  function run(group) {
    var chars = [];
    group.querySelectorAll('.mantra-col').forEach(function (col) { chars = chars.concat(split(col)); });
    var words = !!group.querySelector('[data-split="words"]');
    var step = words ? WORD_STEP_MS : STEP_MS;
    group.style.setProperty('--mantra-step', step + 'ms');

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    chars.forEach(function (c, i) {
      setTimeout(function () { c.classList.add('is-in'); }, UNROLL_MS + i * DROP_MS);
    });

    function round() {
      group.classList.remove('is-resetting');
      chars.forEach(function (c, i) {
        setTimeout(function () { c.classList.add('is-lit'); }, i * step);
      });
      setTimeout(function () {
        group.classList.add('is-resetting');
        chars.forEach(function (c) { c.classList.remove('is-lit'); });
        setTimeout(round, RESET_MS);
      }, chars.length * step + HOLD_MS);
    }
    setTimeout(round, UNROLL_MS + chars.length * DROP_MS + 500);
  }

  function init() { document.querySelectorAll('.mantra-text [data-lang]').forEach(run); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
