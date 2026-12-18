/*
 * Drivee — Google tag (GA4 + Google Ads) in one place.
 *
 * Fill in the IDs below and every page that includes this file starts
 * reporting. While an ID is empty, that part stays off (no network calls).
 *
 *   GA4_ID              GA4 → Admin → Data streams → web stream → Measurement ID (G-XXXXXXXXXX)
 *   ADS_ID              Google Ads → Goals → Conversions → tag setup → Conversion ID (AW-XXXXXXXXXX)
 *   ADS_PURCHASE_LABEL  the same screen, the part after the slash in send_to 'AW-XXXX/<label>'
 *   META_PIXEL_ID       Meta Events Manager → dataset "drivee.ca website" → Dataset ID
 *                       (set to '' to switch every Meta call off)
 *
 * Exposes:
 *   dvGa(event, meta)        forward an internal dvTrack event to GA4 / Ads
 *   dvAds.purchase({...})    fire the purchase conversion once per Stripe session
 *   dvAds.clickIds()         {gclid, gbraid, wbraid} saved from the ad click (90 days)
 *   dvAds.metaIds()          {fbc, fbp, sourceUrl} for the server-side Meta purchase event
 */
(function () {
  var GA4_ID = 'G-JSWWRDD7SN';
  var ADS_ID = 'AW-18597006360';
  var ADS_PURCHASE_LABEL = '-4bBCKaCgcAdEJiY36NF';
  var META_PIXEL_ID = '2936583686712341';

  // Never load ad pixels on the private admin page.
  if (/\/vin-admin(\.html)?$/.test(location.pathname)) { GA4_ID = ''; ADS_ID = ''; META_PIXEL_ID = ''; }

  var CLICK_KEYS = ['gclid', 'gbraid', 'wbraid', 'fbclid'];
  var CLICK_TTL_MS = 90 * 24 * 60 * 60 * 1000;

  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  // Remember the ad click id so the purchase (often a later visit) can be tied to the click.
  try {
    var q = new URLSearchParams(location.search);
    CLICK_KEYS.forEach(function (k) {
      var v = q.get(k);
      if (v && /^[A-Za-z0-9_\-]{10,500}$/.test(v)) store('dv_' + k, JSON.stringify({ v: v, t: Date.now() }));
    });
  } catch (e) {}

  function clickIds() {
    var out = {};
    ['gclid', 'gbraid', 'wbraid'].forEach(function (k) {
      try {
        var o = JSON.parse(load('dv_' + k) || 'null');
        if (o && o.v && Date.now() - o.t < CLICK_TTL_MS) out[k] = o.v;
      } catch (e) {}
    });
    return out;
  }

  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  var enabled = !!(GA4_ID || ADS_ID);

  if (enabled) {
    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA4_ID || ADS_ID);
    document.head.appendChild(s);
    gtag('js', new Date());
    if (GA4_ID) gtag('config', GA4_ID);
    if (ADS_ID) gtag('config', ADS_ID);
  }

  // ── Meta (Facebook / Instagram) pixel ──
  var metaOn = !!META_PIXEL_ID;
  if (metaOn && !window.fbq) {
    /* Meta pixel base code (fbevents.js), loaded once */
    (function (f, b, e, v, n, t, s2) {
      n = f.fbq = function () { n.callMethod ? n.callMethod.apply(n, arguments) : n.queue.push(arguments); };
      if (!f._fbq) f._fbq = n;
      n.push = n; n.loaded = true; n.version = '2.0'; n.queue = [];
      t = b.createElement(e); t.async = true; t.src = v;
      s2 = b.getElementsByTagName(e)[0]; s2.parentNode.insertBefore(t, s2);
    })(window, document, 'script', 'https://connect.facebook.net/en_US/fbevents.js');
    fbq('init', META_PIXEL_ID);
    fbq('track', 'PageView');
    if (/\/report(\.html)?$/.test(location.pathname)) {
      fbq('track', 'ViewContent', { content_name: 'Drivee VIN Report', content_type: 'product' });
    }
  }
  function meta(name, params, opts) {
    if (!metaOn || typeof window.fbq !== 'function') return;
    try { opts ? fbq('track', name, params || {}, opts) : fbq('track', name, params || {}); } catch (e) {}
  }

  var TIER_CAD = { single: 17, pack3: 39, pack10: 99 };

  function cookie(name) {
    var m = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
    return m ? decodeURIComponent(m[1]) : '';
  }
  function metaIds() {
    var out = { sourceUrl: location.href.slice(0, 450) };
    var fbp = cookie('_fbp'), fbc = cookie('_fbc');
    if (!fbc) {
      try {
        var o = JSON.parse(load('dv_fbclid') || 'null');
        if (o && o.v && Date.now() - o.t < CLICK_TTL_MS) fbc = 'fb.1.' + o.t + '.' + o.v;
      } catch (e) {}
    }
    if (/^fb\.\d\.\d+\.[A-Za-z0-9_\-.]+$/.test(fbp)) out.fbp = fbp.slice(0, 250);
    if (/^fb\.\d\.\d+\.[A-Za-z0-9_\-.]+$/.test(fbc)) out.fbc = fbc.slice(0, 500);
    return out;
  }

  // Internal event names → GA4 names. Anything not listed is sent as-is.
  var GA_NAMES = { report_buy_click: 'begin_checkout' };
  var SKIP = { page_view: 1, app_open: 1 }; // GA4 counts page views itself

  window.dvGa = function (event, detail) {
    if (!event || SKIP[event]) return;
    if (event === 'vin_check') meta('Search', { content_category: 'vin_lookup' });
    if (event === 'report_buy_click') {
      var tier = String(detail || '').split(' ')[0];
      var p = { currency: 'CAD', content_type: 'product' };
      if (TIER_CAD[tier]) { p.value = TIER_CAD[tier]; p.content_ids = [tier]; }
      meta('InitiateCheckout', p);
    }
    if (!enabled) return;
    try {
      var params = {};
      if (detail) params.detail = String(detail).slice(0, 100);
      gtag('event', GA_NAMES[event] || event, params);
    } catch (e) {}
  };

  window.dvAds = {
    clickIds: clickIds,
    metaIds: metaIds,
    // o: { sessionId, value, currency, tierId }
    purchase: function (o) {
      if (!(enabled || metaOn) || !o || !o.sessionId) return;
      var key = 'dv_conv_' + o.sessionId;
      if (load(key)) return; // already reported from this browser
      store(key, '1');
      var value = Number(o.value) || 0;
      var currency = (o.currency || 'CAD').toUpperCase();
      try {
        if (GA4_ID) {
          gtag('event', 'purchase', {
            send_to: GA4_ID,
            transaction_id: o.sessionId,
            value: value,
            currency: currency,
            items: [{ item_id: o.tierId || 'single', item_name: 'Drivee VIN report', price: value, quantity: 1 }]
          });
        }
        if (ADS_ID && ADS_PURCHASE_LABEL) {
          gtag('event', 'conversion', {
            send_to: ADS_ID + '/' + ADS_PURCHASE_LABEL,
            transaction_id: o.sessionId,
            value: value,
            currency: currency
          });
        }
      } catch (e) {}
      // Same event_id as the server-side Purchase in api/stripe-webhook.js → Meta counts it once.
      meta('Purchase', {
        value: value,
        currency: currency,
        content_ids: [o.tierId || 'single'],
        content_type: 'product'
      }, { eventID: o.sessionId });
    }
  };

  // App Store / Google Play clicks, on every page that loads this file.
  // GA4 gets "app_store_click"; the site's own counter (/api/track ->
  // analytics.html) gets an allowed event name, tab_click, tagged
  // "app-store:<store>:<source>" so api/stats.js can count it separately.
  function internalTrack(event, m) {
    try {
      var sid = load('dv_sid');
      if (!sid) { sid = Math.random().toString(36).slice(2) + Date.now().toString(36); store('dv_sid', sid); }
      var payload = JSON.stringify({ event: event, meta: String(m || '').slice(0, 190), sid: sid, uid: '', auth: false });
      if (navigator.sendBeacon) navigator.sendBeacon('/api/track', new Blob([payload], { type: 'application/json' }));
      else fetch('/api/track', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: payload, keepalive: true }).catch(function () {});
    } catch (e) {}
  }
  window.dvInternalTrack = internalTrack;

  // Page views for the site's own counter on every page. Pages with their
  // own inline tracker (index, report, contact, mechanic) define dvTrack and
  // already send page_view, so skip those.
  function pageView() {
    if (typeof window.dvTrack === 'function') return;
    if (/\/vin-admin(\.html)?$/.test(location.pathname)) return;
    internalTrack('page_view', location.pathname);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', pageView);
  else setTimeout(pageView, 0);

  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a) return;
    var href = a.href || '';
    var storeName = /apps\.apple\.com\/.*drivee/i.test(href) ? 'ios' : (/play\.google\.com\/store\/apps\/details\?id=ca\.drivee/i.test(href) ? 'android' : '');
    if (!storeName) return;
    var src = a.getAttribute('data-app-cta') || location.pathname;
    window.dvGa('app_store_click', storeName + ' ' + src);
    internalTrack('tab_click', 'app-store:' + storeName + ':' + src);
  }, true);
})();
