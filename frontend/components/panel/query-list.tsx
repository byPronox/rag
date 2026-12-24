import type { ReactNode } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import type { ProductStats, QueryStats } from "@/lib/api"
import { formatNumber } from "@/lib/format"

interface RankedItem {
  key: string
  label: string
  detail: string
  extra?: ReactNode
}

function RankedList({ title, description, emptyText, items }: {
  title: string
  description: string
  emptyText: string
  items: RankedItem[]
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {items.length === 0 ? (
          <div className="text-sm text-center py-6 text-muted-foreground border border-dashed rounded-md">{emptyText}</div>
        ) : (
          items.map((item, index) => (
            <div key={item.key} className="flex items-center gap-3">
              <div className="w-8 h-8 shrink-0 rounded bg-muted flex items-center justify-center text-xs font-bold text-muted-foreground">
                {String(index + 1).padStart(2, "0")}
              </div>
              <div className="min-w-0 flex-1">
                <p className="font-medium text-foreground truncate" title={item.label}>{item.label}</p>
                <p className="text-xs text-muted-foreground">{item.detail}</p>
              </div>
              {item.extra}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}

export function QueryList({ queries, ...texts }: {
  title: string
  description: string
  emptyText: string
  queries: QueryStats[]
}) {
  const items = queries.map((item) => ({
    key: item.query,
    label: item.query,
    detail: `${formatNumber(item.hits)} ${item.hits === 1 ? "search" : "searches"}`,
    extra: item.similarity !== null && (
      <div className="text-right">
        <p className="text-sm font-medium text-foreground">{item.similarity}%</p>
        <p className="text-xs text-muted-foreground">avg similarity</p>
      </div>
    ),
  }))
  return <RankedList {...texts} items={items} />
}

export function TopProductList({ products }: { products: ProductStats[] }) {
  const items = products.map((product, index) => ({
    key: `${product.variant_id}-${index}`,
    label: product.name ?? "Unnamed product",
    detail: `${formatNumber(product.clicks)} ${product.clicks === 1 ? "click" : "clicks"}`,
  }))
  return (
    <RankedList
      title="Most Clicked Products"
      description="Products that shoppers opened in the store"
      emptyText="No product clicks in this period."
      items={items}
    />
  )
}
