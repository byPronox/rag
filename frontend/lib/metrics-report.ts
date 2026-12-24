import { downloadCsv, toLocalDateTime, type Cell } from "./csv"
import type { CompanyMetrics, ProductStats, QueryStats, SystemMetrics, TimeRange, UsageReport } from "./api"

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

function productRows(products: ProductStats[]): Cell[][] {
  return [["Most clicked products"], ["Product", "Clicks"], ...products.map((p) => [p.name, p.clicks]), []]
}

function downloadReport(name: string, title: string, metrics: UsageReport, details: Cell[][]) {
  const { totals } = metrics
  const rows: Cell[][] = [
    [title],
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
    ["Product clicks", totals.clicks],
    ["Product clicks from search", totals.clicks_from_search],
    ["Product clicks from chat", totals.clicks_from_chat],
    [],
    ...details,
    [],
    ...queryRows("Top search queries", metrics.top_queries),
    ...queryRows("Searches without results", metrics.queries_without_results),
    ...productRows(metrics.top_products),
    ["Activity"],
    [`From (by ${metrics.bucket})`, "Chat questions", "Searches", "Searches without results", "Product clicks"],
    ...metrics.timeline.map((p) => [toLocalDateTime(p.start), p.chats, p.searches, p.searches_without_results, p.clicks]),
  ]

  downloadCsv(`${name}-${metrics.range}`, rows)
}

export function downloadMetricsReport(metrics: SystemMetrics) {
  downloadReport("rag-report", "RAG Intelligence - System report", metrics, [
    ["Tenant activity"],
    ["Tenant", "Chat questions", "Searches", "Product clicks", "Tokens"],
    ...metrics.tenant_activity.map((t) => [t.email, t.chats, t.searches, t.clicks, t.tokens]),
  ])
}

export function downloadCompanyReport(company: string, metrics: CompanyMetrics) {
  const { catalog } = metrics
  downloadReport("rag-company-report", `RAG Intelligence - ${company}`, metrics, [
    ["Catalog"],
    ["Products", catalog.products],
    ["Indexed for semantic search", catalog.indexed],
    ["Out of stock", catalog.out_of_stock],
    ["Last sync", catalog.last_sync_at && toLocalDateTime(catalog.last_sync_at)],
  ])
}
