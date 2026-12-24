import type { CatalogProduct } from "@/lib/api"

const MAX_RESULTS = 5
const CHAT_PRODUCTS = 3

// Datos con los que se prueba el widget en el panel: con la forma de las respuestas de la API pública
export interface PreviewProduct {
  variant_id: number
  name: string
  description: string
  price: number
  currency: string
  category: string
  image_url: string | null
  url: string
  in_stock: boolean
}

export interface PreviewData {
  storeName: string
  color: string
  icon: string
  welcomeMessage: string
  products: PreviewProduct[]
}

export type WidgetKind = "search" | "chat"

const PRODUCT_PAGE = "https://example.com/product"

const SAMPLES: PreviewProduct[] = [
  ["Sport Earphones", 39.9, "Audio"],
  ["Wireless Headband Headphones", 54.5, "Audio"],
  ["Running Belt for Phone", 12, "Sports"],
  ["Insulated Water Bottle", 18.75, "Sports"],
  ["Adjustable Desk Lamp", 27, "Home"],
].map(([name, price, category], index) => ({
  variant_id: index + 1,
  name: name as string,
  description: "",
  price: price as number,
  currency: "USD",
  category: category as string,
  image_url: null,
  url: PRODUCT_PAGE,
  in_stock: true,
}))

// El catálogo llega por orden alfabético: se alternan las categorías para que la muestra sea variada
function mixCategories(products: PreviewProduct[]): PreviewProduct[] {
  const seen = new Map<string, number>()
  return products
    .map((product) => {
      const turn = seen.get(product.category) ?? 0
      seen.set(product.category, turn + 1)
      return { product, turn }
    })
    .sort((a, b) => a.turn - b.turn)
    .map(({ product }) => product)
}

export function toPreviewProducts(catalog: CatalogProduct[]): PreviewProduct[] {
  const products = catalog
    .filter(({ name, price }) => name && price)
    .map((product) => ({
      variant_id: product.variant_id,
      name: product.name!.trim(),
      description: "",
      price: product.price!,
      currency: product.currency || "USD",
      category: product.category ?? "",
      image_url: product.image_128_url,
      url: PRODUCT_PAGE,
      in_stock: product.allow_out_of_stock_order || (product.stock ?? 0) > 0,
    }))
  return products.length > 0 ? mixCategories(products) : SAMPLES
}

// Corre dentro del iframe, antes del widget: responde en lugar de la API para no gastar tokens ni sumar métricas.
// Se escribe como texto porque el iframe no comparte los módulos de la página.
const FAKE_API = `
const answer = (data, delay = 0) => new Promise((resolve) => setTimeout(() => resolve(new Response(JSON.stringify(data))), delay));
const matches = (product, query) => query.toLowerCase().split(/\\s+/).some((word) => word.length > 2 && product.name.toLowerCase().includes(word));

function searchProducts({ query, category, min_price: min = 0, max_price: max = Infinity }) {
  const found = data.products.filter((p) => (!category || p.category === category) && p.price >= min && p.price <= max);
  return found.sort((a, b) => matches(b, query) - matches(a, query)).slice(0, ${MAX_RESULTS});
}

window.fetch = (url, options = {}) => {
  const path = new URL(url).pathname;
  const body = options.body ? JSON.parse(options.body) : {};
  const prices = data.products.map((p) => p.price);
  if (path.endsWith('/chat/config')) {
    return answer({ theme_color: data.color, chat_icon: data.icon, welcome_message: data.welcomeMessage });
  }
  if (path.endsWith('/search/filters')) {
    const categories = [...new Set(data.products.map((p) => p.category).filter(Boolean))];
    return answer({ categories, min_price: Math.min(...prices), max_price: Math.max(...prices) });
  }
  if (path.endsWith('/search/')) return answer({ results: searchProducts(body) }, 300);
  if (path.endsWith('/chat/')) {
    return answer({
      reply_before: 'This is a **sample answer**. Your products will look like this:',
      products_referenced: data.products.slice(0, ${CHAT_PRODUCTS}),
      reply_after: 'Links can be opened too: https://example.com',
    }, 900);
  }
  return Promise.resolve(new Response(null, { status: 204 }));
};

document.addEventListener('click', (event) => {
  if (event.target.closest('a')) event.preventDefault();
}, true);
`

const STARTERS: Record<WidgetKind, string> = {
  search: `
    const input = document.querySelector('.rag-search-input');
    input.value = 'music while running';
    input.dispatchEvent(new Event('focus'));
    input.dispatchEvent(new Event('input', { bubbles: true }));`,
  chat: `
    const { focus } = HTMLElement.prototype;
    HTMLElement.prototype.focus = () => {};
    document.getElementById('rag-widget-btn').click();
    HTMLElement.prototype.focus = focus;`,
}

const WIDGETS: Record<WidgetKind, { script: string; config: string }> = {
  search: { script: "/search-widget.js", config: "RAG_SEARCH_CONFIG" },
  chat: { script: "/widget.js", config: "RAG_CONFIG" },
}

// Página de una tienda de ejemplo con el mismo archivo del widget que se exporta
export function buildPreviewPage(kind: WidgetKind, data: PreviewData): string {
  const json = JSON.stringify(data).replace(/</g, "\\u003c")
  const { script, config } = WIDGETS[kind]
  return `<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  body { margin: 0; min-height: 100vh; background: #fff; color: #111827; font-family: ui-sans-serif, system-ui, sans-serif; }
  header { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 24px; padding: 16px 20px; border-bottom: 1px solid #e5e7eb; }
  header strong { font-size: 18px; }
  #rag-search-bar-container { flex: 1 1 280px; }
  main { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 16px; padding: 20px; }
  main div { height: 150px; border-radius: 12px; background: #f3f4f6; }
</style>
</head>
<body>
<header><strong></strong>${kind === "search" ? '<div id="rag-search-bar-container"></div>' : ""}</header>
<main aria-hidden="true">${"<div></div>".repeat(6)}</main>
<script>
(() => {
  const data = ${json};
  document.querySelector('header strong').textContent = data.storeName;
  ${FAKE_API}
  try { ['session', 'messages'].forEach((key) => sessionStorage.removeItem('rag_chat_' + key + '_preview')); } catch (error) {}
  window.${config} = { apiKey: 'preview', companyId: 'preview', apiUrl: 'https://preview.invalid' };
  window.addEventListener('rag-${kind}-ready', () => {
    ${STARTERS[kind]}
    window.frameElement.dispatchEvent(new Event('widget-ready'));
  });
})();
</script>
<script src="${script}"></script>
</body>
</html>`
}
