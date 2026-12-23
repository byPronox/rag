import type { LucideIcon } from "lucide-react"
import { Minus, TrendingDown, TrendingUp } from "lucide-react"
import { Card, CardContent } from "@/components/ui/card"

interface StatCardProps {
  title: string
  value: string
  icon: LucideIcon
  hint?: string
  trend?: {
    current: number | null
    previous: number | null
    better?: "higher" | "lower" | "neutral"
    inPoints?: boolean
  }
}

function Trend({ current, previous, better = "higher", inPoints = false }: NonNullable<StatCardProps["trend"]>) {
  if (current === null || !previous) {
    return <p className="text-xs text-muted-foreground">No previous data to compare</p>
  }
  const change = inPoints
    ? Math.round((current - previous) * 10) / 10
    : Math.round((100 * (current - previous)) / previous)
  const isGood = change > 0 === (better === "higher")
  const tone = change === 0 || better === "neutral" ? "" : isGood ? "text-green-700" : "text-red-700"
  const Icon = change === 0 ? Minus : change > 0 ? TrendingUp : TrendingDown

  return (
    <p className="flex items-center gap-1 text-xs text-muted-foreground">
      <span className={`flex items-center gap-1 font-medium ${tone}`}>
        <Icon className="h-3.5 w-3.5" />
        {change > 0 ? "+" : ""}
        {change.toLocaleString("en-US")}
        {inPoints ? " pts" : "%"}
      </span>
      vs previous period
    </p>
  )
}

export function StatCard({ title, value, icon: Icon, hint, trend }: StatCardProps) {
  return (
    <Card className="py-5">
      <CardContent className="px-5 space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-sm text-muted-foreground">{title}</span>
          <Icon className="h-5 w-5 shrink-0 text-primary" />
        </div>
        <div className="text-3xl font-semibold text-foreground">{value}</div>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
        {trend && <Trend {...trend} />}
      </CardContent>
    </Card>
  )
}
