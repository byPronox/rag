"use client"

import { useCallback, useState } from "react"
import { ArrowLeft, Download, MessageSquare, Search } from "lucide-react"
import { toast } from "sonner"
import { Conversation } from "@/components/panel/conversation"
import { LogTable, Pager } from "@/components/panel/log-table"
import { Notice } from "@/components/panel/notice"
import { PeriodSelect } from "@/components/panel/period-select"
import { ResultsBadge } from "@/components/panel/results-badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import {
  getAllCompanyMessages,
  getAllCompanySearches,
  getCompanyChats,
  getCompanySearches,
  type ChatSessionLog,
  type LogFilters,
  type TimeRange,
} from "@/lib/api"
import { useActiveCompany } from "@/lib/company-context"
import { formatDateTime, formatDuration, formatNumber, formatRelativeTime } from "@/lib/format"
import { downloadChatLogs, downloadSearchLogs } from "@/lib/logs-report"
import { useDebounced, useLogs } from "@/lib/use-logs"

const ALL = "all"
const SEARCH_COLUMNS = ["Query", "Results", "Similarity", "Response", "Date"]

function SessionButton({ session, isSelected, onSelect }: {
  session: ChatSessionLog
  isSelected: boolean
  onSelect: () => void
}) {
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={isSelected}
      className={`w-full text-left px-4 py-3 border-l-2 transition-colors ${isSelected ? "border-primary bg-primary/10" : "border-transparent hover:bg-muted/50"}`}
    >
      <p className="text-sm font-medium text-foreground truncate">{session.last_question || "No questions"}</p>
      <p className="mt-1 flex justify-between gap-2 text-xs text-muted-foreground">
        <span>{formatNumber(session.messages)} messages</span>
        <span title={formatDateTime(session.last_at)}>{formatRelativeTime(session.last_at)}</span>
      </p>
    </button>
  )
}

function SessionConversation({ companyId, session, onBack }: {
  companyId: string
  session: ChatSessionLog
  onBack: () => void
}) {
  const fetchMessages = useCallback(
    () => getAllCompanyMessages(companyId, { range: "all", session_id: session.session_id }),
    [companyId, session.session_id],
  )

  return (
    <>
      <div className="flex items-center gap-3 px-4 sm:px-6 py-3 border-b border-border">
        <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Back to conversations" onClick={onBack}>
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-foreground">Conversation · {formatDateTime(session.last_at)}</h2>
          <p className="text-xs text-muted-foreground truncate" title={session.session_id}>
            {formatNumber(session.tokens)} tokens · {session.session_id}
          </p>
        </div>
      </div>
      <div className="flex-1 min-h-0 overflow-y-auto p-4 sm:p-6" tabIndex={0} aria-label="Messages">
        <Conversation fetchMessages={fetchMessages} />
      </div>
    </>
  )
}

export default function HistoryPage() {
  const company = useActiveCompany()
  const companyId = company.company_id
  const [tab, setTab] = useState("chat")
  const [range, setRange] = useState<TimeRange>("30d")
  const [outcome, setOutcome] = useState(ALL)
  const [searchText, setSearchText] = useState("")
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [isExporting, setIsExporting] = useState(false)
  const search = useDebounced(searchText.trim())

  const filters: LogFilters = { range, search }
  const searchFilters: LogFilters = { ...filters, has_results: outcome === ALL ? undefined : outcome === "found" }
  const chats = useLogs(
    useCallback((f: LogFilters, page: number, size: number) => getCompanyChats(companyId, f, page, size), [companyId]),
    filters,
  )
  const searches = useLogs(
    useCallback((f: LogFilters, page: number, size: number) => getCompanySearches(companyId, f, page, size), [companyId]),
    searchFilters,
  )
  const active = tab === "chat" ? chats : searches
  const chosen = chats.data?.items.find((session) => session.session_id === selectedId)
  const session = chosen ?? chats.data?.items[0]

  const handleExport = async () => {
    setIsExporting(true)
    try {
      if (tab === "chat") {
        downloadChatLogs(await getAllCompanyMessages(companyId, filters))
      } else {
        downloadSearchLogs(await getAllCompanySearches(companyId, searchFilters))
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to export the history.")
    } finally {
      setIsExporting(false)
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Usage History</h1>
          <p className="text-muted-foreground mt-1">What shoppers ask and search in {company.name}.</p>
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

      {active.error && <Notice>{active.error}</Notice>}

      <Tabs value={tab} onValueChange={setTab} className="space-y-4">
        <div className="flex flex-col lg:flex-row gap-3">
          <TabsList>
            <TabsTrigger value="chat" className="gap-2">
              <MessageSquare className="h-4 w-4" />
              Conversations{chats.data && ` (${formatNumber(chats.data.total)})`}
            </TabsTrigger>
            <TabsTrigger value="search" className="gap-2">
              <Search className="h-4 w-4" />
              Searches{searches.data && ` (${formatNumber(searches.data.total)})`}
            </TabsTrigger>
          </TabsList>
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder={tab === "chat" ? "Search in questions and answers..." : "Search in queries..."}
              aria-label="Search in history"
              className="pl-9"
              maxLength={200}
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
            />
          </div>
          {tab === "search" && (
            <Select value={outcome} onValueChange={setOutcome}>
              <SelectTrigger className="w-full lg:w-44" aria-label="Search results">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={ALL}>All searches</SelectItem>
                <SelectItem value="found">With results</SelectItem>
                <SelectItem value="missing">Without results</SelectItem>
              </SelectContent>
            </Select>
          )}
          <PeriodSelect value={range} onChange={setRange} className="w-full lg:w-44" />
        </div>

        {!active.data && active.isLoading && <Skeleton className="h-96 w-full" />}

        <TabsContent value="chat">
          {chats.data && (!session ? (
            <Card>
              <CardContent className="py-10 text-center text-sm text-muted-foreground">
                No conversations match these filters.
              </CardContent>
            </Card>
          ) : (
            <Card
              className={`p-0 gap-0 overflow-hidden lg:flex-row h-[calc(100dvh-19rem)] min-h-[28rem] transition-opacity ${chats.isLoading ? "opacity-50" : ""}`}
            >
              <div className={`${chosen ? "hidden lg:flex" : "flex"} min-h-0 flex-1 lg:flex-none lg:w-96 flex-col lg:border-r border-border`}>
                <div className="flex-1 min-h-0 overflow-y-auto divide-y divide-border" aria-label="Conversations">
                  {chats.data.items.map((item) => (
                    <SessionButton
                      key={item.session_id}
                      session={item}
                      isSelected={item.session_id === session.session_id}
                      onSelect={() => setSelectedId(item.session_id)}
                    />
                  ))}
                </div>
                <Pager
                  total={chats.data.total}
                  page={chats.page}
                  onPageChange={(page) => {
                    setSelectedId(null)
                    chats.setPage(page)
                  }}
                  className="p-3 border-t border-border"
                />
              </div>
              <div className={`${chosen ? "flex" : "hidden lg:flex"} min-h-0 min-w-0 flex-1 flex-col`}>
                <SessionConversation
                  key={session.session_id}
                  companyId={companyId}
                  session={session}
                  onBack={() => setSelectedId(null)}
                />
              </div>
            </Card>
          ))}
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
                      <td className="max-w-md truncate font-medium" title={log.query ?? undefined}>{log.query || "—"}</td>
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
