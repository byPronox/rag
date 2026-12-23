import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import type { QueryStats } from "@/lib/api"
import { formatNumber } from "@/lib/format"

export function QueryList({ title, description, emptyText, queries }: {
  title: string
  description: string
  emptyText: string
  queries: QueryStats[]
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {queries.length === 0 ? (
          <div className="text-sm text-center py-6 text-muted-foreground border border-dashed rounded-md">{emptyText}</div>
        ) : (
          queries.map((item, index) => (
            <div key={item.query} className="flex items-center gap-3">
              <div className="w-8 h-8 shrink-0 rounded bg-muted flex items-center justify-center text-xs font-bold text-muted-foreground">
                {String(index + 1).padStart(2, "0")}
              </div>
              <div className="min-w-0 flex-1">
                <p className="font-medium text-foreground truncate" title={item.query}>{item.query}</p>
                <p className="text-xs text-muted-foreground">
                  {formatNumber(item.hits)} {item.hits === 1 ? "search" : "searches"}
                </p>
              </div>
              {item.similarity !== null && (
                <div className="text-right">
                  <p className="text-sm font-medium text-foreground">{item.similarity}%</p>
                  <p className="text-xs text-muted-foreground">avg similarity</p>
                </div>
              )}
            </div>
          ))
        )}
      </CardContent>
    </Card>
  )
}
