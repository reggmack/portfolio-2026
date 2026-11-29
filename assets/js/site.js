// Dialogs (certificates, diplomas, badge), the mobile menu and table scroll hints.
(function () {
  'use strict';

  // ---- Certificate / diploma dialogs
  var opener = null;
  var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), ' +
    'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  // everything outside the dialogs (the page, skip link included)
  function pageParts() {
    return Array.prototype.filter.call(document.body.children, function (el) {
      return el.tagName !== 'DIALOG' && el.tagName !== 'SCRIPT';
    });
  }
  function setPageInert(on) {
    pageParts().forEach(function (el) {
      if (on) { el.setAttribute('inert', ''); el.setAttribute('aria-hidden', 'true'); }
      else { el.removeAttribute('inert'); el.removeAttribute('aria-hidden'); }
    });
  }

  document.addEventListener('click', function (e) {
    var trigger = e.target.closest('[data-dialog]');
    if (trigger) {
      var dlg = document.getElementById(trigger.getAttribute('data-dialog'));
      if (dlg && typeof dlg.showModal === 'function') {
        opener = trigger;
        dlg.showModal();
        setPageInert(true);
        var close = dlg.querySelector('[data-close]');
        if (close) close.focus();
      }
      return;
    }
    if (e.target.closest('[data-close]')) {
      var open = e.target.closest('dialog');
      if (open) open.close();
    }
  });

  document.querySelectorAll('dialog.site-dialog').forEach(function (dlg) {
    // click on the dimmed backdrop closes
    dlg.addEventListener('click', function (e) {
      if (e.target !== dlg) return;
      var r = dlg.getBoundingClientRect();
      var inside = e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom;
      if (!inside) dlg.close();
    });
    // keep Tab and Shift+Tab inside the open dialog
    dlg.addEventListener('keydown', function (e) {
      if (e.key !== 'Tab') return;
      var items = Array.prototype.filter.call(dlg.querySelectorAll(FOCUSABLE), function (el) {
        return el.offsetWidth || el.offsetHeight || el.getClientRects().length;
      });
      if (!items.length) { e.preventDefault(); return; }
      var first = items[0], last = items[items.length - 1];
      if (e.shiftKey && (document.activeElement === first || document.activeElement === dlg)) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    });
    dlg.addEventListener('close', function () {
      setPageInert(false);
      if (opener) { opener.focus(); opener = null; }
    });
  });

  // ---- Mobile menu
  var button = document.querySelector('.menu-button');
  var menu = document.getElementById('site-menu');
  var scrim = document.querySelector('.menu-scrim');

  function openMenu() {
    menu.hidden = false;
    if (scrim) scrim.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    var first = menu.querySelector('.menu-list a');
    if (first) first.focus();
  }
  function closeMenu(returnFocus) {
    menu.hidden = true;
    if (scrim) scrim.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    if (returnFocus) button.focus();
  }

  if (button && menu) {
    button.addEventListener('click', function () {
      if (menu.hidden) openMenu(); else closeMenu(true);
    });
    var closeBtn = menu.querySelector('.menu-close');
    if (closeBtn) closeBtn.addEventListener('click', function () { closeMenu(true); });
    if (scrim) scrim.addEventListener('click', function () { closeMenu(true); });
    menu.addEventListener('click', function (e) {
      if (e.target.closest('a')) closeMenu(false);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !menu.hidden) closeMenu(true);
    });
    window.matchMedia('(min-width: 768px)').addEventListener('change', function (mq) {
      if (mq.matches && !menu.hidden) closeMenu(false);
    });
  }

  // ---- "Scroll sideways" hint only when the table overflows
  function updateHints() {
    document.querySelectorAll('.table-scroll').forEach(function (region) {
      var hint = region.previousElementSibling;
      if (!hint || !hint.classList.contains('scroll-hint')) return;
      hint.classList.toggle('is-hidden', region.scrollWidth <= region.clientWidth + 1);
    });
  }
  window.addEventListener('resize', updateHints);
  window.addEventListener('load', updateHints);
  updateHints();
})();
