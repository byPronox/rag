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
    const DEFAULT_COLOR = '#8b5cf6';

    const lang = (document.documentElement.lang || navigator.language || 'en').toLowerCase();
    const labels = lang.startsWith('es')
        ? {
            placeholder: 'Busca con tus palabras, por ejemplo "audífonos para correr"',
            loading: 'Buscando...', empty: 'No encontramos productos. Prueba con otras palabras.',
            emptyFiltered: 'Ningún producto coincide con estos filtros.',
            error: 'No pudimos buscar en este momento. Intenta de nuevo.', outOfStock: 'Agotado',
            buy: 'Comprar', view: 'Ver producto', category: 'Categoría', allCategories: 'Todas las categorías',
            minPrice: 'Precio mín.', maxPrice: 'Precio máx.', clear: 'Quitar filtros',
            invalidRange: 'El precio mínimo no puede ser mayor que el máximo.'
        }
        : {
            placeholder: 'Search in your own words, e.g. "headphones for running"',
            loading: 'Searching...', empty: 'No products found. Try other words.',
            emptyFiltered: 'No products match these filters.',
            error: 'The search is not available right now. Please try again.', outOfStock: 'Out of stock',
            buy: 'Buy', view: 'View product', category: 'Category', allCategories: 'All categories',
            minPrice: 'Min price', maxPrice: 'Max price', clear: 'Clear filters',
            invalidRange: 'The minimum price cannot be higher than the maximum.'
        };

    // El color guardado en el panel manda: así un cambio de marca no obliga a pegar otra vez el código
    let color = config.color;
    try {
        const response = await fetch(`${apiUrl}/api/v1/chat/config?company_id=${encodeURIComponent(config.companyId)}`, { headers });
        if (response.ok) color = (await response.json()).theme_color || color;
    } catch (error) {
        console.warn('RAG Search: using the color of the embed code.', error);
    }

    const icon = (paths) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;
    const SEARCH_ICON = icon('<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>');
    const IMAGE_ICON = icon('<rect width="18" height="18" x="3" y="3" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>');

    const style = document.createElement('style');
    style.textContent = `
        .rag-search { position: relative; width: 100%; max-width: 600px; text-align: left; font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, sans-serif; }
        .rag-search, .rag-search * { box-sizing: border-box; }
        .rag-search [hidden] { display: none !important; }
        .rag-search svg { width: 18px; height: 18px; flex-shrink: 0; }
        .rag-search-box { display: flex; align-items: center; gap: 10px; height: 44px; margin: 0; padding: 0 16px; background: #f3f4f6; color: #6b7280; border: 1px solid transparent; border-radius: 9999px; transition: all 0.2s; }
        .rag-search-box:focus-within { background: #fff; border-color: var(--rag-color); box-shadow: 0 0 0 3px color-mix(in srgb, var(--rag-color) 13%, transparent); }
        .rag-search-input { flex: 1; min-width: 0; border: none; outline: none; background: transparent; color: #111827; font: inherit; font-size: 16px; }
        .rag-search-input::placeholder { color: #6b7280; }
        .rag-search-panel { position: absolute; top: calc(100% + 8px); left: 0; right: 0; z-index: 999999; overflow: hidden; background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; box-shadow: 0 10px 25px rgba(0, 0, 0, 0.1); }
        .rag-search-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 12px; background: #f9fafb; border-bottom: 1px solid #e5e7eb; }
        .rag-search-field { height: 34px; margin: 0; padding: 0 10px; background: #fff; color: #111827; border: 1px solid #d1d5db; border-radius: 8px; outline: none; font: inherit; font-size: 13px; }
        .rag-search-field:focus { border-color: var(--rag-color); }
        select.rag-search-field { flex: 1 1 150px; min-width: 0; max-width: 100%; }
        input.rag-search-field { flex: 1 1 84px; width: 84px; min-width: 0; }
        .rag-search-clear { padding: 4px; background: none; border: none; color: #374151; cursor: pointer; font: inherit; font-size: 13px; text-decoration: underline; }
        .rag-search-list { max-height: min(460px, 60vh); overflow-y: auto; }
        .rag-search-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; padding: 12px; }
        .rag-search-card { display: flex; flex-direction: column; overflow: hidden; background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; color: inherit; text-decoration: none; transition: border-color 0.15s, box-shadow 0.15s; }
        a.rag-search-card:hover, a.rag-search-card:focus-visible { border-color: var(--rag-color); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08); outline: none; }
        .rag-search-image { height: 110px; display: flex; align-items: center; justify-content: center; background: #f3f4f6; color: #9ca3af; }
        .rag-search-image img { width: 100%; height: 100%; object-fit: contain; background: #fff; }
        .rag-search-details { display: flex; flex: 1; flex-direction: column; gap: 4px; padding: 10px; }
        .rag-search-name { display: -webkit-box; overflow: hidden; color: #111827; font-size: 13px; font-weight: 500; line-height: 1.35; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
        .rag-search-price { margin-top: auto; color: #111827; font-size: 15px; font-weight: 700; }
        .rag-search-stock { color: #6b7280; font-size: 12px; }
        .rag-search-buy { margin-top: 4px; padding: 7px 8px; background: var(--rag-color); color: #fff; border: 1px solid var(--rag-color); border-radius: 8px; font-size: 13px; font-weight: 600; text-align: center; }
        .rag-search-buy.secondary { background: #fff; color: #374151; border-color: #d1d5db; }
        .rag-search-message { padding: 28px 16px; color: #6b7280; font-size: 14px; text-align: center; }
        @media (max-width: 480px) { select.rag-search-field { flex-basis: 100%; } }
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
    const setColor = (value) => root.style.setProperty('--rag-color', /^#[0-9a-f]{6}$/i.test(value || '') ? value : DEFAULT_COLOR);
    setColor(color);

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
    const filterBar = element('div', 'rag-search-filters');
    filterBar.hidden = true;
    const list = element('div', 'rag-search-list');
    list.setAttribute('aria-live', 'polite');
    panel.append(filterBar, list);
    root.append(box, panel);
    container.replaceChildren(root);

    // Filtros: categoría y rango de precios del catálogo real de la compañía
    const createField = (tag, label) => {
        const field = element(tag, 'rag-search-field');
        field.setAttribute('aria-label', label);
        return field;
    };
    const createPriceField = (label) => {
        const field = createField('input', label);
        field.type = 'number';
        field.min = '0';
        field.step = 'any';
        field.placeholder = label;
        return field;
    };
    const categoryField = createField('select', labels.category);
    const minField = createPriceField(labels.minPrice);
    const maxField = createPriceField(labels.maxPrice);
    const clearButton = element('button', 'rag-search-clear', labels.clear);
    clearButton.type = 'button';
    clearButton.hidden = true;

    const toPrice = (field) => (field.value !== '' && Number(field.value) >= 0 ? Number(field.value) : undefined);
    const currentFilters = () => ({
        category: categoryField.value || undefined, min_price: toPrice(minField), max_price: toPrice(maxField)
    });
    const hasFilters = () => Object.values(currentFilters()).some((value) => value !== undefined);

    let filtersRequested = false;
    async function loadFilters() {
        if (filtersRequested) return;
        filtersRequested = true;
        try {
            const response = await fetch(`${apiUrl}/api/v1/search/filters?company_id=${encodeURIComponent(config.companyId)}`, { headers });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const { categories = [], min_price: min, max_price: max } = await response.json();
            if (categories.length > 1) {
                const options = [['', labels.allCategories], ...categories.map((name) => [name, name])];
                categoryField.replaceChildren(...options.map(([value, text]) => new Option(text, value)));
                filterBar.append(categoryField);
            }
            if (max > min) filterBar.append(minField, maxField);
            filterBar.append(clearButton);
            filterBar.hidden = filterBar.children.length === 1;
        } catch (error) {
            // Sin filtros la búsqueda sigue funcionando; se vuelve a intentar la próxima vez que se use la barra
            filtersRequested = false;
            console.warn('RAG Search: the filters are not available.', error);
        }
    }

    function clearFilters() {
        [categoryField, minField, maxField].forEach((field) => { field.value = ''; });
        schedule(0);
        input.focus();
    }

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

    // Toda la tarjeta lleva a la página del producto, donde la tienda completa la compra
    function createCard(product) {
        const hasPage = isWebUrl(product.url);
        const isAvailable = product.in_stock !== false;
        const card = element(hasPage ? 'a' : 'div', 'rag-search-card');
        if (hasPage) {
            card.href = product.url;
            card.addEventListener('click', () => trackClick(product));
            card.addEventListener('auxclick', (event) => { if (event.button === 1) trackClick(product); });
        }

        const picture = element('div', 'rag-search-image');
        picture.innerHTML = IMAGE_ICON;
        const imageUrl = product.image_url || product.image_128_url;
        if (isWebUrl(imageUrl)) {
            const image = document.createElement('img');
            image.alt = '';
            image.onload = () => picture.replaceChildren(image);
            image.src = imageUrl;
        }

        const details = element('div', 'rag-search-details');
        const name = element('div', 'rag-search-name', product.name);
        name.title = product.name || '';
        details.append(name, element('div', 'rag-search-price', formatPrice(product)));
        if (!isAvailable) details.append(element('div', 'rag-search-stock', labels.outOfStock));
        if (hasPage) {
            details.append(element(
                'span', `rag-search-buy${isAvailable ? '' : ' secondary'}`, isAvailable ? labels.buy : labels.view));
        }
        card.append(picture, details);
        return card;
    }

    let timer;
    let request;

    async function search(query, filters) {
        const current = new AbortController();
        request = current;
        try {
            const response = await fetch(`${apiUrl}/api/v1/search/`, {
                method: 'POST',
                headers,
                body: JSON.stringify({ query, company_id: config.companyId, session_id: sessionId, ...filters }),
                signal: current.signal
            });
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            const { results = [] } = await response.json();
            if (results.length === 0) {
                showMessage(hasFilters() ? labels.emptyFiltered : labels.empty);
                return;
            }
            const grid = element('div', 'rag-search-grid');
            grid.append(...results.map(createCard));
            list.replaceChildren(grid);
            list.scrollTop = 0;
        } catch (error) {
            if (error.name === 'AbortError') return;
            console.error('RAG Search:', error);
            showMessage(labels.error);
        }
    }

    function schedule(delay) {
        const query = input.value.trim();
        const filters = currentFilters();
        clearTimeout(timer);
        if (request) request.abort();
        clearButton.hidden = !hasFilters();
        panel.hidden = !query;
        if (!query) return;
        loadFilters();
        if (filters.min_price > filters.max_price) {
            showMessage(labels.invalidRange);
            return;
        }
        showMessage(labels.loading);
        timer = setTimeout(() => search(query, filters), delay);
    }

    [input, minField, maxField].forEach((field) => field.addEventListener('input', () => schedule(SEARCH_DELAY_MS)));
    categoryField.addEventListener('change', () => schedule(0));
    clearButton.addEventListener('click', clearFilters);
    input.addEventListener('focus', () => {
        loadFilters();
        panel.hidden = !input.value.trim();
    });
    root.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') panel.hidden = true;
        // Dentro de un formulario de la tienda, Enter recargaría la página
        if (event.key === 'Enter' && event.target.tagName === 'INPUT') {
            event.preventDefault();
            schedule(0);
        }
    });
    document.addEventListener('click', (event) => { if (!event.composedPath().includes(root)) panel.hidden = true; });

    // La vista previa del panel usa este mismo archivo y cambia el color sin recargar
    window.RagSearchWidget = { update: (settings) => setColor(settings.color) };
    window.dispatchEvent(new Event('rag-search-ready'));
})();
