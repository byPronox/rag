"use client"

import { useCallback, useState } from "react"
import { AlertTriangle, CheckCircle2, Clock, ExternalLink, Image as ImageIcon, Package, PackageX, Search, Tag } from "lucide-react"
import { Pager } from "@/components/panel/log-table"
import { Notice } from "@/components/panel/notice"
import { StatCard } from "@/components/panel/stat-card"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { getCompanyProducts, type CatalogFilters, type CatalogProduct } from "@/lib/api"
import { useActiveCompany } from "@/lib/company-context"
import { formatDateTime, formatNumber, formatPrice, formatRelativeTime } from "@/lib/format"
import { useDebounced, useLogs } from "@/lib/use-logs"

const ALL = "all"
const isWebUrl = (url: string | null): url is string => /^https?:\/\//i.test(url ?? "")

function ProductImage({ product }: { product: CatalogProduct }) {
  const [hasFailed, setHasFailed] = useState(false)

  return (
    <div className="h-40 bg-muted/30 flex items-center justify-center border-b border-border">
      {isWebUrl(product.image_128_url) && !hasFailed ? (
        <img
          src={product.image_128_url}
          alt={product.name ?? ""}
          loading="lazy"
          className="object-contain w-full h-full p-4"
          onError={() => setHasFailed(true)}
        />
      ) : (
        <ImageIcon className="w-10 h-10 text-muted-foreground/30" />
      )}
    </div>
  )
}

function ProductCard({ product }: { product: CatalogProduct }) {
  const stock = product.stock ?? 0
  const isSoldOut = stock <= 0 && !product.allow_out_of_stock_order

  return (
    <Card className="p-0 gap-0 overflow-hidden">
      <ProductImage product={product} />
      <div className="p-4 flex-1 flex flex-col gap-3">
        <div className="flex-1 space-y-1.5">
          <h2 className="font-semibold text-sm text-foreground line-clamp-2" title={product.name ?? undefined}>
            {product.name ?? "Unnamed product"}
          </h2>
          <p className="text-xs text-muted-foreground font-mono truncate">{product.sku ?? "No SKU"}</p>
          {product.category && (
            <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Tag className="w-3.5 h-3.5 shrink-0" />
              <span className="truncate" title={product.category}>{product.category}</span>
            </p>
          )}
        </div>

        <div className="flex items-center justify-between text-sm">
          <span className="font-semibold text-foreground">{formatPrice(product.price, product.currency)}</span>
          <span className={isSoldOut ? "text-red-700 font-medium" : "text-muted-foreground"}>
            {isSoldOut ? "Out of stock" : stock > 0 ? `${formatNumber(stock)} in stock` : "Sold without stock"}
          </span>
        </div>

        <div className="pt-3 border-t border-border flex items-center justify-between gap-2 text-xs">
          <span
            className={`flex items-center gap-1.5 ${product.is_indexed ? "text-green-700" : "text-amber-700"}`}
            title={product.synced_at ? `Synced ${formatDateTime(product.synced_at)}` : undefined}
          >
            {product.is_indexed ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
            {product.is_indexed ? "Indexed" : "Pending"}
            {product.synced_at && ` · ${formatRelativeTime(product.synced_at)}`}
          </span>
          {isWebUrl(product.website_url) && (
            <a
              href={product.website_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 font-medium text-primary hover:underline"
            >
              View
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>
        {product.is_shared && <p className="text-xs text-muted-foreground">Shared with all your companies</p>}
      </div>
    </Card>
  )
}

export default function ProductsPage() {
  const company = useActiveCompany()
  const companyId = company.company_id
  const [searchText, setSearchText] = useState("")
  const [stock, setStock] = useState(ALL)
  const search = useDebounced(searchText.trim())

  const filters: CatalogFilters = { search, in_stock: stock === ALL ? undefined : stock === "available" }
  const catalog = useLogs(
    useCallback((f: CatalogFilters, page: number, size: number) => getCompanyProducts(companyId, f, page, size), [companyId]),
    filters,
  )
  const summary = catalog.data?.summary
  const pending = summary ? summary.products - summary.indexed : 0

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-foreground">Exported Products</h1>
        <p className="text-muted-foreground mt-1">Catalog of {company.name} synced from your store.</p>
      </div>

      {catalog.error && <Notice>{catalog.error}</Notice>}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          title="Products"
          value={summary ? formatNumber(summary.products) : "—"}
          icon={Package}
          hint={pending > 0 ? `${formatNumber(pending)} pending to be indexed` : "All available in the semantic search"}
        />
        <StatCard
          title="Out of Stock"
          value={summary ? formatNumber(summary.out_of_stock) : "—"}
          icon={PackageX}
          hint="Ranked lower in the search results"
        />
        <StatCard
          title="Last Sync"
          value={summary?.last_sync_at ? formatRelativeTime(summary.last_sync_at) : "—"}
          icon={Clock}
          hint={summary?.last_sync_at ? formatDateTime(summary.last_sync_at) : "No sync recorded"}
        />
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
          <Input
            placeholder="Search by name, SKU or category..."
            aria-label="Search products"
            className="pl-9 bg-card"
            maxLength={200}
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
          />
        </div>
        <Select value={stock} onValueChange={setStock}>
          <SelectTrigger className="w-full sm:w-44 bg-card" aria-label="Stock">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value={ALL}>All products</SelectItem>
            <SelectItem value="available">Available</SelectItem>
            <SelectItem value="missing">Out of stock</SelectItem>
          </SelectContent>
        </Select>
      </div>

      {!catalog.data ? (
        catalog.isLoading && <Skeleton className="h-96 w-full" />
      ) : catalog.data.total === 0 ? (
        <Card>
          <CardContent className="py-10 text-center text-sm text-muted-foreground">
            {summary?.products === 0
              ? "This company has no synced products yet. Run a full resync from your store."
              : "No products match these filters."}
          </CardContent>
        </Card>
      ) : (
        <div className={`space-y-6 transition-opacity ${catalog.isLoading ? "opacity-50" : ""}`}>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {catalog.data.items.map((product) => <ProductCard key={product.variant_id} product={product} />)}
          </div>
          <Pager total={catalog.data.total} page={catalog.page} onPageChange={catalog.setPage} />
        </div>
      )}
    </div>
  )
}
