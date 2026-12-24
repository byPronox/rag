"use client"

import { useCallback, useEffect, useState } from "react"
import Link from "next/link"
import {
  Code,
  Cpu,
  Download,
  History,
  MessageSquare,
  MousePointerClick,
  Package,
  PackageX,
  Search,
  SearchCheck,
  SearchCode,
} from "lucide-react"
import { Notice } from "@/components/panel/notice"
import { PeriodSelect } from "@/components/panel/period-select"
import { QueryList, TopProductList } from "@/components/panel/query-list"
import { RecentActivity } from "@/components/panel/recent-activity"
import { StatCard } from "@/components/panel/stat-card"
import { ChatActivityChart, SearchVolumeChart } from "@/components/panel/usage-charts"
import { EMBED_HASH } from "@/components/user/embed-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { getCompanyMetrics, type CatalogSummary, type CompanyMetrics, type TimeRange } from "@/lib/api"
import { useActiveCompany } from "@/lib/company-context"
import { formatCompact, formatDuration, formatNumber, formatPercent, formatRelativeTime } from "@/lib/format"
import { downloadCompanyReport } from "@/lib/metrics-report"

const QUICK_LINKS = [
  { label: "Get Chatbot Script", href: `/dashboard/chatbot${EMBED_HASH}`, icon: Code },
  { label: "Get Search Script", href: `/dashboard/search${EMBED_HASH}`, icon: SearchCode },
  { label: "View Products", href: "/dashboard/products", icon: Package },
  { label: "View History", href: "/dashboard/history", icon: History },
]

function syncStatus({ products, indexed, last_sync_at: lastSync }: CatalogSummary): string {
  if (products === 0) return "Nothing synced yet"
  const status = indexed === products ? "All indexed" : `${formatNumber(indexed)} indexed`
  return lastSync ? `${status} · synced ${formatRelativeTime(lastSync)}` : status
}

export default function DashboardPage() {
  const company = useActiveCompany()
  const [range, setRange] = useState<TimeRange>("30d")
  const [metrics, setMetrics] = useState<CompanyMetrics | null>(null)
  const [error, setError] = useState("")
  const [isLoading, setIsLoading] = useState(true)

  const load = useCallback((isCurrent: () => boolean = () => true) => {
    setIsLoading(true)
    getCompanyMetrics(company.company_id, range)
      .then((data) => {
        if (!isCurrent()) return
        setMetrics(data)
        setError("")
      })
      .catch((err: Error) => isCurrent() && setError(err.message))
      .finally(() => isCurrent() && setIsLoading(false))
  }, [company.company_id, range])

  useEffect(() => {
    let isMounted = true
    load(() => isMounted)
    return () => {
      isMounted = false
    }
  }, [load])

  const previous = metrics?.previous_totals

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">{company.name}</h1>
          <p className="text-muted-foreground mt-1">Usage of your assistant and your semantic search.</p>
        </div>
        <div className="flex items-center gap-3">
          <PeriodSelect value={range} onChange={setRange} />
          <Button
            className="gap-2"
            disabled={!metrics || isLoading}
            onClick={() => metrics && downloadCompanyReport(company.name, metrics)}
          >
            <Download className="h-4 w-4" />
            Export Report
          </Button>
        </div>
      </div>

      {error && <Notice onRetry={() => load()}>{error}</Notice>}

      {!metrics ? (
        isLoading && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-32 w-full" />)}
            </div>
            <Skeleton className="h-80 w-full" />
          </>
        )
      ) : (
        <div className={`space-y-6 transition-opacity ${isLoading ? "opacity-50" : ""}`}>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Synced Products"
              value={formatNumber(metrics.catalog.products)}
              icon={Package}
              hint={syncStatus(metrics.catalog)}
            />
            <StatCard
              title="Out of Stock"
              value={formatNumber(metrics.catalog.out_of_stock)}
              icon={PackageX}
              hint="Ranked lower in the search results"
            />
            <StatCard
              title="Token Usage"
              value={formatCompact(metrics.totals.tokens)}
              icon={Cpu}
              trend={previous ? { current: metrics.totals.tokens, previous: previous.tokens, better: "neutral" } : undefined}
            />
            <StatCard
              title="Searches"
              value={formatNumber(metrics.totals.searches)}
              icon={Search}
              trend={previous ? { current: metrics.totals.searches, previous: previous.searches } : undefined}
            />
            <StatCard
              title="Search Success Rate"
              value={formatPercent(metrics.totals.search_success_rate)}
              icon={SearchCheck}
              hint={`${formatNumber(metrics.totals.searches_without_results)} searches without results`}
              trend={previous ? {
                current: metrics.totals.search_success_rate,
                previous: previous.search_success_rate,
                inPoints: true,
              } : undefined}
            />
            <StatCard
              title="Chat Questions"
              value={formatNumber(metrics.totals.chats)}
              icon={MessageSquare}
              hint={`${formatDuration(metrics.totals.avg_chat_latency_ms)} average response`}
              trend={previous ? { current: metrics.totals.chats, previous: previous.chats } : undefined}
            />
            <StatCard
              title="Clicks from Search"
              value={formatNumber(metrics.totals.clicks_from_search)}
              icon={MousePointerClick}
              hint="Products opened in the store"
              trend={previous ? { current: metrics.totals.clicks_from_search, previous: previous.clicks_from_search } : undefined}
            />
            <StatCard
              title="Clicks from Chat"
              value={formatNumber(metrics.totals.clicks_from_chat)}
              icon={MousePointerClick}
              hint="Products opened in the store"
              trend={previous ? { current: metrics.totals.clicks_from_chat, previous: previous.clicks_from_chat } : undefined}
            />
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <SearchVolumeChart timeline={metrics.timeline} bucket={metrics.bucket} />
            <ChatActivityChart timeline={metrics.timeline} bucket={metrics.bucket} />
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

          <div className="grid gap-6 lg:grid-cols-2">
            <RecentActivity entries={metrics.recent_activity} />
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Quick Actions</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {QUICK_LINKS.map(({ label, href, icon: Icon }) => (
                  <Button key={href} variant="outline" className="w-full justify-start gap-2" asChild>
                    <Link href={href}>
                      <Icon className="h-4 w-4" />
                      {label}
                    </Link>
                  </Button>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  )
}
