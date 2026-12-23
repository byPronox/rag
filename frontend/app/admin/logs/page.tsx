"use client"

import { useEffect, useState } from "react"
import { Calendar, Clock, Download, MessageSquare, Search } from "lucide-react"
import { ChatSessionDialog } from "@/components/admin/chat-session-dialog"
import { LOG_PAGE_SIZE, LogTable } from "@/components/admin/log-table"
import { StatCard } from "@/components/admin/stat-card"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  getAllMessageLogs,
  getAllSearchLogs,
  getChatLogs,
  getSearchLogs,
  getUsers,
  type AdminUser,
  type ChatSessionLog,
  type LogFilters,
  type LogPage,
  type SearchLog,
  type TimeRange,
} from "@/lib/api"
import { formatDateTime, formatDuration, formatNumber, formatRelativeTime } from "@/lib/format"
import { downloadChatLogs, downloadSearchLogs } from "@/lib/logs-report"
import { RANGE_LABELS } from "@/lib/metrics-report"

const SEARCH_DELAY_MS = 400
const ALL = "all"

const CHAT_COLUMNS = ["User", "Last question", "Messages", "Tokens", "Last activity", "Action"]
const SEARCH_COLUMNS = ["User", "Query", "Results", "Similarity", "Response", "Date"]

function useLogs<T>(
  fetchLogs: (filters: LogFilters, page: number, pageSize: number) => Promise<LogPage<T>>,
  filters: LogFilters,
) {
  const filterKey = JSON.stringify(filters)
  const [position, setPosition] = useState({ filterKey, page: 1 })
  const [data, setData] = useState<LogPage<T> | null>(null)
  const [error, setError] = useState("")
  const [isLoading, setIsLoading] = useState(true)
  const page = position.filterKey === filterKey ? position.page : 1

  useEffect(() => {
    let isCurrent = true
    setIsLoading(true)
    fetchLogs(JSON.parse(filterKey), page, LOG_PAGE_SIZE)
      .then((result) => {
        if (!isCurrent) return
        setData(result)
        setError("")
      })
      .catch((err: Error) => isCurrent && setError(err.message))
      .finally(() => isCurrent && setIsLoading(false))
    return () => {
      isCurrent = false
    }
  }, [fetchLogs, filterKey, page])

  return { data, error, isLoading, page, setPage: (next: number) => setPosition({ filterKey, page: next }) }
}

function UserCell({ email, company }: { email: string; company: string | null }) {
  return (
    <td>
      <div className="text-foreground">{email}</div>
      {company && <div className="text-xs text-muted-foreground">{company}</div>}
    </td>
  )
}

function ResultsBadge({ results }: { results: number | null }) {
  if (results === null) return <span className="text-muted-foreground">—</span>
  if (results > 0) return <>{formatNumber(results)}</>
  return (
    <span className="inline-flex px-2.5 py-0.5 rounded-full text-xs font-medium whitespace-nowrap bg-red-100 text-red-700">
      No results
    </span>
  )
}

function latestActivity(...dates: (string | null | undefined)[]): string | null {
  return dates.reduce<string | null>(
    (latest, date) => (date && (!latest || new Date(date) > new Date(latest)) ? date : latest),
    null,
  )
}

export default function LogsPage() {
  const [tab, setTab] = useState("chat")
  const [users, setUsers] = useState<AdminUser[]>([])
  const [userId, setUserId] = useState(ALL)
  const [range, setRange] = useState<TimeRange>("7d")
  const [outcome, setOutcome] = useState(ALL)
  const [searchText, setSearchText] = useState("")
  const [search, setSearch] = useState("")
  const [isExporting, setIsExporting] = useState(false)
  const [exportError, setExportError] = useState("")

  useEffect(() => {
    getUsers().then(setUsers).catch(() => setUsers([]))
  }, [])

  useEffect(() => {
    const timer = setTimeout(() => setSearch(searchText.trim()), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [searchText])

  const filters: LogFilters = { range, search, user_id: userId === ALL ? undefined : Number(userId) }
  const searchFilters: LogFilters = { ...filters, has_results: outcome === ALL ? undefined : outcome === "found" }
  const chats = useLogs<ChatSessionLog>(getChatLogs, filters)
  const searches = useLogs<SearchLog>(getSearchLogs, searchFilters)
  const latestAt = latestActivity(chats.data?.latest_at, searches.data?.latest_at)
  const error = exportError || chats.error || searches.error
  const active = tab === "chat" ? chats : searches

  const handleExport = async () => {
    setIsExporting(true)
    setExportError("")
    try {
      if (tab === "chat") {
        downloadChatLogs(await getAllMessageLogs(filters))
      } else {
        downloadSearchLogs(await getAllSearchLogs(searchFilters))
      }
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Failed to export the logs.")
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Audit Logs</h1>
          <p className="text-muted-foreground mt-1">Conversations and searches from every tenant.</p>
        </div>
        <Button
          variant="outline"
          className="gap-2"
          disabled={isExporting || active.isLoading || !active.data?.total}
          onClick={handleExport}
        >
          <Download className="h-4 w-4" />
          {isExporting ? "Exporting..." : tab === "chat" ? "Export Chats" : "Export Searches"}
        </Button>
      </div>

      {error && (
        <div className="p-4 rounded-md text-sm font-medium bg-red-100 text-red-700 border border-red-200">{error}</div>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          title="Chat Sessions"
          value={chats.data ? formatNumber(chats.data.total) : "—"}
          icon={MessageSquare}
          hint={RANGE_LABELS[range]}
        />
        <StatCard
          title="Search Queries"
          value={searches.data ? formatNumber(searches.data.total) : "—"}
          icon={Search}
          hint={RANGE_LABELS[range]}
        />
        <StatCard
          title="Last Activity"
          value={latestAt ? formatRelativeTime(latestAt) : "—"}
          icon={Clock}
          hint={latestAt ? formatDateTime(latestAt) : "No activity with these filters"}
        />
      </div>

      <Card className="py-4">
        <CardContent className="px-4 flex flex-col md:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Search in messages and queries..."
              aria-label="Search in logs"
              className="pl-9"
              maxLength={200}
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
          </div>
          <Select value={userId} onValueChange={(value) => value && setUserId(value)}>
            <SelectTrigger className="w-full md:w-56" aria-label="User">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All Users</SelectItem>
              {users.map((user) => (
                <SelectItem key={user.id} value={String(user.id)}>{user.email}</SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select value={range} onValueChange={(value) => setRange(value as TimeRange)}>
            <SelectTrigger className="w-full md:w-44" aria-label="Period">
              <Calendar className="h-4 w-4 mr-2" />
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {Object.entries(RANGE_LABELS).map(([value, label]) => (
                <SelectItem key={value} value={value}>{label}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        </CardContent>
      </Card>

      <Tabs value={tab} onValueChange={setTab} className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <TabsList>
            <TabsTrigger value="chat" className="gap-2">
              <MessageSquare className="h-4 w-4" />
              Chat History
            </TabsTrigger>
            <TabsTrigger value="search" className="gap-2">
              <Search className="h-4 w-4" />
              Search History
            </TabsTrigger>
          </TabsList>
          {tab === "search" && (
            <Select value={outcome} onValueChange={setOutcome}>
              <SelectTrigger className="w-44" aria-label="Search results">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL}>All searches</SelectItem>
                <SelectItem value="found">With results</SelectItem>
                <SelectItem value="missing">Without results</SelectItem>
              </SelectContent>
            </Select>
          )}
        </div>

        {!active.data && active.isLoading && <Skeleton className="h-96 w-full" />}

        <TabsContent value="chat">
          {chats.data && (
            <Card className={`pt-0 overflow-hidden transition-opacity ${chats.isLoading ? "opacity-50" : ""}`}>
              <CardContent className="p-0">
                <LogTable
                  columns={CHAT_COLUMNS}
                  total={chats.data.total}
                  page={chats.page}
                  emptyText="No conversations match these filters."
                  onPageChange={chats.setPage}
                >
                  {chats.data.items.map((session) => (
                    <tr key={`${session.user_id}-${session.session_id}`} className="hover:bg-muted/50 transition-colors">
                      <UserCell email={session.email} company={session.company} />
                      <td className="max-w-xs truncate" title={session.last_question ?? undefined}>
                        {session.last_question ?? "—"}
                      </td>
                      <td className="tabular-nums">{formatNumber(session.messages)}</td>
                      <td className="tabular-nums">{formatNumber(session.tokens)}</td>
                      <td className="text-muted-foreground whitespace-nowrap">{formatDateTime(session.last_at)}</td>
                      <td>
                        <ChatSessionDialog session={session} />
                      </td>
                    </tr>
                  ))}
                </LogTable>
              </CardContent>
            </Card>
          )}
        </TabsContent>

        <TabsContent value="search">
          {searches.data && (
            <Card className={`pt-0 overflow-hidden transition-opacity ${searches.isLoading ? "opacity-50" : ""}`}>
              <CardContent className="p-0">
                <LogTable
                  columns={SEARCH_COLUMNS}
                  total={searches.data.total}
                  page={searches.page}
                  emptyText="No searches match these filters."
                  onPageChange={searches.setPage}
                >
                  {searches.data.items.map((log) => (
                    <tr key={log.id} className="hover:bg-muted/50 transition-colors">
                      <UserCell email={log.email} company={log.company} />
                      <td className="max-w-xs truncate font-medium" title={log.query ?? undefined}>{log.query || "—"}</td>
                      <td className="tabular-nums"><ResultsBadge results={log.results} /></td>
                      <td className="tabular-nums">{log.similarity === null ? "—" : `${log.similarity}%`}</td>
                      <td className="tabular-nums whitespace-nowrap">{formatDuration(log.latency_ms)}</td>
                      <td className="text-muted-foreground whitespace-nowrap">{formatDateTime(log.created_at)}</td>
                    </tr>
                  ))}
                </LogTable>
              </CardContent>
            </Card>
          )}
        </TabsContent>
      </Tabs>
    </div>
  )
}
