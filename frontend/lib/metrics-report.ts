import { downloadCsv, toLocalDateTime, type Cell } from "./csv"
import type { QueryStats, SystemMetrics, TimeRange } from "./api"

export const RANGE_LABELS: Record<TimeRange, string> = {
  "24h": "Last 24 hours",
  "7d": "Last 7 days",
  "30d": "Last 30 days",
  "90d": "Last 90 days",
  all: "All time",
}

function queryRows(title: string, queries: QueryStats[]): Cell[][] {
  return [[title], ["Query", "Searches", "Avg similarity (%)"], ...queries.map((q) => [q.query, q.hits, q.similarity]), []]
}

export function downloadMetricsReport(metrics: SystemMetrics) {
  const { totals } = metrics
  const rows: Cell[][] = [
    ["RAG Intelligence - System report"],
    ["Period", RANGE_LABELS[metrics.range]],
    ["Generated", toLocalDateTime(new Date())],
    [],
    ["Summary"],
    ["Chat questions", totals.chats],
    ["Conversations", totals.conversations],
    ["Tokens", totals.tokens],
    ["Avg chat response (ms)", totals.avg_chat_latency_ms],
    ["Searches", totals.searches],
    ["Searches without results", totals.searches_without_results],
    ["Search success rate (%)", totals.search_success_rate === null ? null : Math.round(totals.search_success_rate)],
    ["Avg search response (ms)", totals.avg_search_latency_ms],
    [],
    ["Tenant activity"],
    ["Tenant", "Chat questions", "Searches", "Tokens"],
    ...metrics.tenant_activity.map((t) => [t.email, t.chats, t.searches, t.tokens]),
    [],
    ...queryRows("Top search queries", metrics.top_queries),
    ...queryRows("Searches without results", metrics.queries_without_results),
    ["Activity"],
    [`From (by ${metrics.bucket})`, "Chat questions", "Searches", "Searches without results"],
    ...metrics.timeline.map((p) => [toLocalDateTime(p.start), p.chats, p.searches, p.searches_without_results]),
  ]

  downloadCsv(`rag-report-${metrics.range}`, rows)
}
