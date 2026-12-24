"use client"

import { useEffect, useState } from "react"
import { Clock, Cpu, Download, MessageSquare, MessagesSquare, MousePointerClick, Search, SearchCheck } from "lucide-react"
import { PeriodSelect } from "@/components/panel/period-select"
import { QueryList, TopProductList } from "@/components/panel/query-list"
import { StatCard } from "@/components/panel/stat-card"
import { ChatActivityChart, SearchVolumeChart } from "@/components/panel/usage-charts"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { getSystemMetrics, type SystemMetrics, type TimeRange } from "@/lib/api"
import { formatCompact, formatDuration, formatNumber, formatPercent } from "@/lib/format"
import { downloadMetricsReport } from "@/lib/metrics-report"

export default function MetricsPage() {
  const [timeRange, setTimeRange] = useState<TimeRange>("7d")
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState("")

  useEffect(() => {
    let isCurrent = true
    setIsLoading(true)
    getSystemMetrics(timeRange)
      .then((data) => {
        if (!isCurrent) return
        setMetrics(data)
        setError("")
      })
      .catch((err: Error) => isCurrent && setError(err.message))
      .finally(() => isCurrent && setIsLoading(false))
    return () => {
      isCurrent = false
    }
  }, [timeRange])

  const totals = metrics?.totals
  const previous = metrics?.previous_totals

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">System Metrics</h1>
          <p className="text-muted-foreground mt-1">Usage of the assistant and the semantic search across all tenants.</p>
        </div>
        <div className="flex items-center gap-3">
          <PeriodSelect value={timeRange} onChange={setTimeRange} />
          <Button
            variant="outline"
            className="gap-2"
            disabled={!metrics || isLoading}
            onClick={() => metrics && downloadMetricsReport(metrics)}
          >
            <Download className="h-4 w-4" />
            Export
          </Button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-md text-sm font-medium bg-red-100 text-red-700 border border-red-200">{error}</div>
      )}

      {!metrics || !totals ? (
        isLoading && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-32 w-full" />)}
            </div>
            <div className="grid gap-6 lg:grid-cols-2">
              <Skeleton className="h-80 w-full" />
              <Skeleton className="h-80 w-full" />
            </div>
          </div>
        )
      ) : (
        <div className={`space-y-6 transition-opacity ${isLoading ? "opacity-50" : ""}`}>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Chat Questions"
              value={formatNumber(totals.chats)}
              icon={MessageSquare}
              trend={previous ? { current: totals.chats, previous: previous.chats } : undefined}
            />
            <StatCard
              title="Conversations"
              value={formatNumber(totals.conversations)}
              icon={MessagesSquare}
              trend={previous ? { current: totals.conversations, previous: previous.conversations } : undefined}
            />
            <StatCard
              title="Avg Chat Response"
              value={formatDuration(totals.avg_chat_latency_ms)}
              icon={Clock}
              trend={previous ? {
                current: totals.avg_chat_latency_ms,
                previous: previous.avg_chat_latency_ms,
                better: "lower",
              } : undefined}
            />
            <StatCard
              title="Searches"
              value={formatNumber(totals.searches)}
              icon={Search}
              hint={`${formatDuration(totals.avg_search_latency_ms)} average response`}
              trend={previous ? { current: totals.searches, previous: previous.searches } : undefined}
            />
            <StatCard
              title="Search Success Rate"
              value={formatPercent(totals.search_success_rate)}
              icon={SearchCheck}
              hint={`${formatNumber(totals.searches_without_results)} searches without results`}
              trend={previous ? {
                current: totals.search_success_rate,
                previous: previous.search_success_rate,
                inPoints: true,
              } : undefined}
            />
            <StatCard
              title="Token Usage"
              value={formatCompact(totals.tokens)}
              icon={Cpu}
              hint={totals.chats > 0 ? `${formatNumber(Math.round(totals.tokens / totals.chats))} per question` : "No questions"}
              trend={previous ? { current: totals.tokens, previous: previous.tokens, better: "neutral" } : undefined}
            />
            <StatCard
              title="Clicks from Search"
              value={formatNumber(totals.clicks_from_search)}
              icon={MousePointerClick}
              hint="Products opened in the store"
              trend={previous ? { current: totals.clicks_from_search, previous: previous.clicks_from_search } : undefined}
            />
            <StatCard
              title="Clicks from Chat"
              value={formatNumber(totals.clicks_from_chat)}
              icon={MousePointerClick}
              hint="Products opened in the store"
              trend={previous ? { current: totals.clicks_from_chat, previous: previous.clicks_from_chat } : undefined}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <ChatActivityChart timeline={metrics.timeline} bucket={metrics.bucket} />
            <SearchVolumeChart timeline={metrics.timeline} bucket={metrics.bucket} />
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <QueryList
              title="Top Search Queries"
              description="Most frequent searches in this period"
              emptyText="No searches in this period."
              queries={metrics.top_queries}
            />
            <QueryList
              title="Searches Without Results"
              description="What shoppers looked for and did not find"
              emptyText="Every search returned products."
              queries={metrics.queries_without_results}
            />
            <TopProductList products={metrics.top_products} />
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Tenant Activity</CardTitle>
              <CardDescription>Usage by tenant in this period</CardDescription>
            </CardHeader>
            <CardContent className="p-0">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-muted/50 border-y border-border text-xs uppercase tracking-wider text-muted-foreground">
                    <tr>
                      <th className="px-6 py-3 text-left font-medium">Tenant</th>
                      <th className="px-6 py-3 text-right font-medium">Chat Questions</th>
                      <th className="px-6 py-3 text-right font-medium">Searches</th>
                      <th className="px-6 py-3 text-right font-medium">Clicks</th>
                      <th className="px-6 py-3 text-right font-medium">Tokens</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border tabular-nums">
                    {metrics.tenant_activity.map((tenant) => (
                      <tr key={tenant.email}>
                        <td className="px-6 py-4 font-medium">{tenant.email}</td>
                        <td className="px-6 py-4 text-right">{formatNumber(tenant.chats)}</td>
                        <td className="px-6 py-4 text-right">{formatNumber(tenant.searches)}</td>
                        <td className="px-6 py-4 text-right">{formatNumber(tenant.clicks)}</td>
                        <td className="px-6 py-4 text-right">{formatNumber(tenant.tokens)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  )
}
