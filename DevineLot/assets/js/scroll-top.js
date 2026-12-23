/**
* Back-to-top button: two chevrons that keep nudging upwards.
* The same motion is available to any svg with class "chevrons-up".
* Appears once the page is scrolled; click to return to the top.
* Motion follows the "chevrons up" icon by avijit07x on 21st.dev, redone in plain CSS and looped.
*/
(function() {
  "use strict";

  var SHOW_AFTER = 120; // px scrolled

  var css =
    '.scroll-top { position: fixed; right: 16px; bottom: 16px; z-index: 996; display: flex; align-items: center; justify-content: center; width: 44px; height: 44px; padding: 0;' +
    ' border: 1px solid rgba(167, 129, 26, 0.45); border-radius: 50%; background: rgba(249, 248, 244, 0.9); color: #7A5E13; box-shadow: 0 4px 16px rgba(0, 0, 0, 0.18); cursor: pointer;' +
    ' opacity: 0; visibility: hidden; transition: opacity 0.3s, visibility 0.3s, background-color 0.3s, color 0.3s; }' +
    '.scroll-top.is-visible { opacity: 1; visibility: visible; }' +
    '.scroll-top:hover { background: #7A5E13; color: #fff; }' +
    '.scroll-top path, .chevrons-up path { animation: scroll-top-nudge 1.8s ease-in-out infinite; }' +
    '.scroll-top path + path, .chevrons-up path + path { animation-delay: 0.15s; }' +
    '@keyframes scroll-top-nudge { 0%, 33%, 100% { transform: translateY(0); } 13% { transform: translateY(-3px); } 25% { transform: translateY(0.5px); } }' +
    '@media (prefers-reduced-motion: reduce) { .scroll-top path, .chevrons-up path { animation: none; } }' +
    '@media print { .scroll-top { display: none; } }';

  document.addEventListener('DOMContentLoaded', function() {
    var style = document.createElement('style');
    style.textContent = css;
    document.head.appendChild(style);

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'scroll-top';
    button.setAttribute('aria-label', 'Back to top / 返回顶部');
    button.innerHTML =
      '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="m17 11-5-5-5 5"/><path d="m17 18-5-5-5 5"/></svg>';
    document.body.appendChild(button);

    button.addEventListener('click', function() {
      var still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      window.scrollTo({ top: 0, behavior: still ? 'auto' : 'smooth' });
    });

    function update() {
      button.classList.toggle('is-visible', window.scrollY > SHOW_AFTER);
    }
    window.addEventListener('scroll', update, { passive: true });
    update();
  });
})();
