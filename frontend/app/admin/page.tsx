"use client"

import { useCallback, useEffect, useState } from "react"
import Link from "next/link"
import {
  ArrowUpRight,
  BarChart3,
  Brain,
  Building2,
  Cpu,
  Download,
  Key,
  MessageSquare,
  Package,
  RefreshCw,
  Search,
  SearchCheck,
  Settings,
  UserPlus,
  Users,
} from "lucide-react"
import { AddUserDialog } from "@/components/admin/add-user-dialog"
import { StatCard } from "@/components/admin/stat-card"
import { SearchVolumeChart } from "@/components/admin/usage-charts"
import { UsersTable } from "@/components/admin/users-table"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import {
  getSystemMetrics,
  getSystemOverview,
  getUsers,
  type ActivityEntry,
  type AdminUser,
  type SystemMetrics,
  type SystemOverview,
} from "@/lib/api"
import { formatCompact, formatNumber, formatPercent, formatRelativeTime } from "@/lib/format"
import { downloadMetricsReport } from "@/lib/metrics-report"

const VISIBLE_USERS = 5

const ACTIVITY_TYPES = {
  chat: { icon: MessageSquare, describe: (detail: string | null) => `Asked: “${detail ?? ""}”` },
  search: { icon: Search, describe: (detail: string | null) => `Searched: “${detail ?? ""}”` },
  sync: { icon: RefreshCw, describe: () => "Catalog synced" },
}

const QUICK_LINKS = [
  { label: "Configure AI Models", href: "/admin/models", icon: Brain },
  { label: "View System Metrics", href: "/admin/metrics", icon: BarChart3 },
  { label: "Global Settings", href: "/admin/settings", icon: Settings },
]

interface DashboardData {
  metrics: SystemMetrics
  overview: SystemOverview
  users: AdminUser[]
}

function RecentActivity({ entries }: { entries: ActivityEntry[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Recent Activity</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {entries.length === 0 && <p className="text-sm text-muted-foreground">No activity recorded yet.</p>}
        {entries.map((entry, index) => {
          const { icon: Icon, describe } = ACTIVITY_TYPES[entry.type]
          return (
            <div key={index} className="flex items-start gap-3">
              <Icon className="h-4 w-4 mt-0.5 shrink-0 text-primary" />
              <div className="min-w-0">
                <p className="text-sm text-foreground truncate" title={entry.detail ?? undefined}>{describe(entry.detail)}</p>
                <p className="text-xs text-muted-foreground truncate">
                  {entry.email} · {formatRelativeTime(entry.at)}
                </p>
              </div>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}

export default function AdminDashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState("")

  const loadDashboard = useCallback(async () => {
    try {
      const [metrics, overview, users] = await Promise.all([getSystemMetrics("30d"), getSystemOverview(), getUsers()])
      setData({ metrics, overview, users })
      setError("")
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load the dashboard.")
    }
  }, [])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard])

  if (!data) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <h1 className="text-2xl font-semibold text-foreground">System Overview</h1>
        {error ? (
          <div className="flex items-center justify-between gap-4 p-4 rounded-md text-sm font-medium bg-red-100 text-red-700 border border-red-200">
            {error}
            <Button variant="outline" size="sm" onClick={loadDashboard}>Retry</Button>
          </div>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-32 w-full" />)}
            </div>
            <Skeleton className="h-96 w-full" />
          </>
        )}
      </div>
    )
  }

  const { metrics, overview, users } = data
  const { totals, previous_totals: previous } = metrics

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">System Overview</h1>
          <p className="text-muted-foreground mt-1">Usage from the last 30 days and current state of the platform.</p>
        </div>
        <Button className="gap-2" onClick={() => downloadMetricsReport(metrics)}>
          <Download className="h-4 w-4" />
          Export Report
        </Button>
      </div>

      {error && (
        <div className="p-4 rounded-md text-sm font-medium bg-red-100 text-red-700 border border-red-200">{error}</div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Searches"
          value={formatNumber(totals.searches)}
          icon={Search}
          trend={{ current: totals.searches, previous: previous?.searches ?? null }}
        />
        <StatCard
          title="Search Success Rate"
          value={formatPercent(totals.search_success_rate)}
          icon={SearchCheck}
          trend={{ current: totals.search_success_rate, previous: previous?.search_success_rate ?? null, inPoints: true }}
        />
        <StatCard
          title="Chat Questions"
          value={formatNumber(totals.chats)}
          icon={MessageSquare}
          trend={{ current: totals.chats, previous: previous?.chats ?? null }}
        />
        <StatCard
          title="Token Usage"
          value={formatCompact(totals.tokens)}
          icon={Cpu}
          trend={{ current: totals.tokens, previous: previous?.tokens ?? null, better: "neutral" }}
        />
        <StatCard
          title="Active Users"
          value={formatNumber(overview.active_users)}
          icon={Users}
          hint={`${formatNumber(overview.total_users)} registered`}
        />
        <StatCard
          title="Connected Companies"
          value={formatNumber(overview.connected_companies)}
          icon={Building2}
          hint="Active stores"
        />
        <StatCard
          title="Indexed Products"
          value={formatNumber(overview.indexed_products)}
          icon={Package}
          hint="Available for semantic search"
        />
        <StatCard
          title="Active API Keys"
          value={formatNumber(overview.active_api_keys)}
          icon={Key}
          hint="Valid for sync and widgets"
        />
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 space-y-6 min-w-0">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">User Management</CardTitle>
              <Button variant="link" className="gap-1 text-primary" asChild>
                <Link href="/admin/users">
                  View All <ArrowUpRight className="h-4 w-4" />
                </Link>
              </Button>
            </CardHeader>
            <CardContent className="p-0">
              <UsersTable users={users.slice(0, VISIBLE_USERS)} onChanged={loadDashboard} compact />
              <p className="px-6 pt-4 border-t border-border text-sm text-muted-foreground">
                Showing {Math.min(VISIBLE_USERS, users.length)} of {users.length} users
              </p>
            </CardContent>
          </Card>

          <SearchVolumeChart timeline={metrics.timeline} bucket={metrics.bucket} />
        </div>

        <div className="space-y-6 min-w-0">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Quick Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <AddUserDialog onUserAdded={loadDashboard}>
                <Button variant="outline" className="w-full justify-start gap-2">
                  <UserPlus className="h-4 w-4" />
                  Add New User
                </Button>
              </AddUserDialog>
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

          <RecentActivity entries={overview.recent_activity} />
        </div>
      </div>
    </div>
  )
}
