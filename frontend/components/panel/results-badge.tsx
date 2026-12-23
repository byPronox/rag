import { formatNumber } from "@/lib/format"

export function ResultsBadge({ results }: { results: number | null }) {
  if (results === null) return <span className="text-muted-foreground">—</span>
  if (results > 0) return <>{formatNumber(results)}</>
  return (
    <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap bg-red-100 text-red-700">
      No results
    </span>
  )
}
