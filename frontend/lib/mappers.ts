import { SearchResult } from "@/lib/api"
import { Product } from "@/components/demo/product-card"

const isWebUrl = (url?: string | null): url is string => /^https?:\/\//i.test(url ?? "")

function availability({ stock, in_stock }: SearchResult): string {
  if (stock > 0) return `Stock: ${stock}`
  return in_stock ? "Available" : "Out of stock"
}

export function mapSearchResultToProduct(result: SearchResult): Product {
  return {
    id: result.variant_id.toString(),
    name: result.name,
    price: result.price,
    currency: result.currency,
    description: `Category: ${result.category || 'General'} | ${availability(result)} | SKU: ${result.sku}`,
    image: result.image_url || "", // Idealmente pon aquí una URL a una imagen "placeholder" por defecto
    url: isWebUrl(result.url) ? result.url : undefined,
    tags: result.category ? [result.category] : [],
  }
}