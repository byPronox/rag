import type { ChatMessageLog, SearchLog } from "./api"
import { downloadCsv, toLocalDateTime } from "./csv"

export function downloadChatLogs(messages: ChatMessageLog[]) {
  const conversations = new Map<string, ChatMessageLog[]>()
  for (const message of messages) {
    const key = `${message.email}|${message.session_id}`
    const conversation = conversations.get(key)
    if (conversation) conversation.push(message)
    else conversations.set(key, [message])
  }

  downloadCsv("rag-chat-logs", [
    ["Session", "User", "Company", "Date", "Role", "Message", "Tokens", "Response (ms)"],
    ...[...conversations.values()].flat().map((message) => [
      message.session_id,
      message.email,
      message.company,
      toLocalDateTime(message.created_at),
      message.role,
      message.message,
      message.role === "assistant" ? message.tokens : null,
      message.role === "assistant" ? message.latency_ms : null,
    ]),
  ])
}

export function downloadSearchLogs(searches: SearchLog[]) {
  downloadCsv("rag-search-logs", [
    ["Date", "User", "Company", "Query", "Results", "Similarity (%)", "Response (ms)"],
    ...searches.map((search) => [
      toLocalDateTime(search.created_at),
      search.email,
      search.company,
      search.query,
      search.results,
      search.similarity,
      search.latency_ms,
    ]),
  ])
}
