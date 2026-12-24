// Barra de búsqueda semántica: se inserta en la tienda dentro de <div id="rag-search-bar-container">
(async function () {
    if (window.__RAG_SEARCH_WIDGET_LOADED__) return;
    window.__RAG_SEARCH_WIDGET_LOADED__ = true;

    const config = window.RAG_SEARCH_CONFIG || {};
    const container = document.getElementById('rag-search-bar-container');
    if (!config.apiKey || !config.companyId || !config.apiUrl) {
        console.error('RAG Search: apiKey, companyId and apiUrl are required.');
        return;
    }
    if (!container) {
        console.error('RAG Search: <div id="rag-search-bar-container"> was not found.');
        return;
    }

    const apiUrl = config.apiUrl.startsWith('http') ? config.apiUrl : 'https://' + config.apiUrl;
    const headers = { 'Content-Type': 'application/json', 'x-api-key': config.apiKey };
    const sessionId = 'web_search_' + Date.now();
    const SEARCH_DELAY_MS = 400;

    const lang = (document.documentElement.lang || navigator.language || 'en').toLowerCase();
    const labels = lang.startsWith('es')
        ? {
            placeholder: 'Busca con tus palabras, por ejemplo "audífonos para correr"', results: 'Resultados',
            loading: 'Buscando...', empty: 'No encontramos productos. Prueba con otras palabras.',
            error: 'No pudimos buscar en este momento. Intenta de nuevo.', outOfStock: 'Agotado'
        }
        : {
            placeholder: 'Search in your own words, e.g. "headphones for running"', results: 'Results',
            loading: 'Searching...', empty: 'No products found. Try other words.',
            error: 'The search is not available right now. Please try again.', outOfStock: 'Out of stock'
        };

    // El color guardado en el panel manda: así un cambio de marca no obliga a pegar otra vez el código
    let color = config.color;
    try {
        const response = await fetch(`${apiUrl}/api/v1/chat/config?company_id=${encodeURIComponent(config.companyId)}`, { headers });
        if (response.ok) color = (await response.json()).theme_color || color;
    } catch (error) {
        console.warn('RAG Search: using the color of the embed code.', error);
    }
    if (!/^#[0-9a-fA-F]{6}$/.test(color || '')) color = '#8b5cf6';

    const icon = (paths) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
    const SEARCH_ICON = icon('<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>');
    const IMAGE_ICON = icon('<rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>');

    const style = document.createElement('style');
    style.textContent = `
        .rag-search { position: relative; width: 100%; max-width: 600px; font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif; }
        .rag-search, .rag-search * { box-sizing: border-box; }
        .rag-search svg { width: 18px; height: 18px; flex-shrink: 0; }
        .rag-search-box { display: flex; align-items: center; gap: 10px; height: 44px; padding: 0 16px; background: #f3f4f6; color: #6b7280; border: 1px solid transparent; border-radius: 9999px; transition: all 0.2s; }
        .rag-search-box:focus-within { background: #fff; border-color: ${color}; box-shadow: 0 0 0 3px ${color}20; }
        .rag-search-input { flex: 1; min-width: 0; border: none; outline: none; background: transparent; color: #111827; font: inherit; font-size: 15px; }
        .rag-search-input::placeholder { color: #6b7280; }
        .rag-search-panel { position: absolute; top: calc(100% + 8px); left: 0; right: 0; z-index: 999999; overflow: hidden; background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 10px 25px rgba(0, 0, 0, 0.1); }
        .rag-search-panel[hidden] { display: none; }
        .rag-search-title { padding: 8px 16px; background: #f9fafb; border-bottom: 1px solid #e5e7eb; color: #6b7280; font-size: 11px; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; }
        .rag-search-list { max-height: 360px; overflow-y: auto; padding: 8px; }
        .rag-search-item { display: flex; align-items: center; gap: 12px; padding: 8px; border-radius: 8px; color: inherit; text-decoration: none; }
        a.rag-search-item:hover, a.rag-search-item:focus-visible { background: #f3f4f6; outline: none; }
        a.rag-search-item:hover .rag-search-name, a.rag-search-item:focus-visible .rag-search-name { color: ${color}; }
        .rag-search-image { width: 48px; height: 48px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; overflow: hidden; background: #f3f4f6; color: #9ca3af; border: 1px solid #e5e7eb; border-radius: 6px; }
        .rag-search-image img { width: 100%; height: 100%; object-fit: contain; background: #fff; }
        .rag-search-details { min-width: 0; }
        .rag-search-name { overflow: hidden; color: #111827; font-size: 14px; font-weight: 500; text-overflow: ellipsis; white-space: nowrap; }
        .rag-search-meta { margin-top: 2px; color: #4b5563; font-size: 13px; }
        .rag-search-message { padding: 28px 16px; color: #6b7280; font-size: 14px; text-align: center; }
    `;
    document.head.appendChild(style);

    // Los datos del catálogo siempre entran como texto (textContent), nunca como HTML
    const element = (tag, className, text) => {
        const node = document.createElement(tag);
        node.className = className;
        if (text) node.textContent = text;
        return node;
    };
    const isWebUrl = (url) => /^https?:\/\//i.test(url || '');

    const root = element('div', 'rag-search');
    const box = element('label', 'rag-search-box');
    box.innerHTML = SEARCH_ICON;
    const input = element('input', 'rag-search-input');
    input.type = 'search';
    input.maxLength = 300;
    input.autocomplete = 'off';
    input.placeholder = labels.placeholder;
    input.setAttribute('aria-label', labels.placeholder);
    box.appendChild(input);
    const panel = element('div', 'rag-search-panel');
    panel.hidden = true;
    const list = element('div', 'rag-search-list');
    list.setAttribute('aria-live', 'polite');
    panel.append(element('div', 'rag-search-title', labels.results), list);
    root.append(box, panel);
    container.replaceChildren(root);

    const showMessage = (text) => list.replaceChildren(element('div', 'rag-search-message', text));

    function formatPrice(product) {
        const price = Number(product.price) || 0;
        try {
            return price.toLocaleString(lang, { style: 'currency', currency: product.currency || 'USD' });
        } catch (error) {
            return price.toFixed(2);
        }
    }

    // Cuenta la visita a la tienda; `keepalive` termina el envío aunque la página cambie
    function trackClick(product) {
        fetch(`${apiUrl}/api/v1/clicks/`, {
            method: 'POST',
            keepalive: true,
            headers,
            body: JSON.stringify({
                company_id: config.companyId, variant_id: product.variant_id, source: 'search', session_id: sessionId
            })
        }).catch(() => {});
    }

    function createItem(product) {
        const item = element(isWebUrl(product.url) ? 'a' : 'div', 'rag-search-item');
        if (isWebUrl(product.url)) {
            item.href = product.url;
            item.addEventListener('click', () => trackClick(product));
            item.addEventListener('auxclick', (event) => { if (event.button === 1) trackClick(product); });
        }

        const picture = element('div', 'rag-search-image');
        picture.innerHTML = IMAGE_ICON;
        const imageUrl = product.image_128_url || product.image_url;
        if (isWebUrl(imageUrl)) {
            const image = document.createElement('img');
            image.alt = '';
            image.onload = () => picture.replaceChildren(image);
            image.src = imageUrl;
        }

        const details = element('div', 'rag-search-details');
        const meta = [formatPrice(product), product.category, product.in_stock === false && labels.outOfStock];
        details.append(
            element('div', 'rag-search-name', product.name),
            element('div', 'rag-search-meta', meta.filter(Boolean).join(' · '))
        );
        item.append(picture, details);
        return item;
    }

    let timer;
    let request;

    async function search(query) {
        const current = new AbortController();
        request = current;
        try {
            const response = await fetch(`${apiUrl}/api/v1/search/`, {
                method: 'POST',
                headers,
                body: JSON.stringify({ query, company_id: config.companyId, session_id: sessionId }),
                signal: current.signal
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const { results = [] } = await response.json();
            if (results.length === 0) showMessage(labels.empty);
            else list.replaceChildren(...results.map(createItem));
        } catch (error) {
            if (error.name === 'AbortError') return;
            console.error('RAG Search:', error);
            showMessage(labels.error);
        }
    }

    input.addEventListener('input', () => {
        const query = input.value.trim();
        clearTimeout(timer);
        if (request) request.abort();
        panel.hidden = !query;
        if (!query) return;
        showMessage(labels.loading);
        timer = setTimeout(() => search(query), SEARCH_DELAY_MS);
    });
    input.addEventListener('focus', () => { panel.hidden = !input.value.trim(); });
    root.addEventListener('keydown', (event) => { if (event.key === 'Escape') panel.hidden = true; });
    document.addEventListener('click', (event) => { if (!root.contains(event.target)) panel.hidden = true; });
})();
