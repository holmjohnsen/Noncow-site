// Sends a GA4 "affiliate_click" event when a visitor clicks an Amazon
// search/product link. Loaded on every page from _includes/consent.html.
// Only sends after cookie consent: window.gtag exists only once
// loadGoogleAnalytics() has run, which happens after "Accept".
(function () {
    var AFFILIATE_TAG = 'e12nni-20';

    function hasConsent() {
        return typeof window.gtag === 'function' &&
            /(?:^|;\s*)cookieConsent=accepted(?:;|$)/.test(document.cookie);
    }

    // Amazon search/product links and amzn.to short links.
    // Other Amazon pages (e.g. amazon.com/privacy) are not counted.
    function isAffiliateLink(url) {
        var host = url.hostname.toLowerCase();
        if (host === 'amzn.to') return true;
        if (!/(^|\.)amazon\.[a-z.]+$/.test(host)) return false;
        var path = url.pathname;
        return path === '/s' || path.indexOf('/s/') === 0 ||
            path.indexOf('/dp/') !== -1 || path.indexOf('/gp/product/') !== -1;
    }

    function track(event) {
        // Left click or middle click (opens in new tab)
        if (event.type === 'auxclick' && event.button !== 1) return;
        var link = event.target.closest && event.target.closest('a[href]');
        if (!link) return;

        var url;
        try {
            url = new URL(link.href, window.location.href);
        } catch (e) {
            return;
        }
        if (!isAffiliateLink(url) || !hasConsent()) return;

        var text = (link.textContent || '').replace(/\s+/g, ' ').trim();
        window.gtag('event', 'affiliate_click', {
            link_url: url.href,
            page_path: window.location.pathname,
            link_text: text.slice(0, 100),
            has_tag: url.searchParams.get('tag') === AFFILIATE_TAG,
            transport_type: 'beacon'
        });
    }

    // Delegated on document, so links added later (quiz results) are tracked too
    document.addEventListener('click', track, true);
    document.addEventListener('auxclick', track, true);
})();
