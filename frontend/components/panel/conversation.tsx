"use client"

import { useEffect, useState } from "react"
import { Notice } from "@/components/panel/notice"
import { Skeleton } from "@/components/ui/skeleton"
import type { ChatMessageLog } from "@/lib/api"
import { formatDateTime, formatDuration, formatNumber } from "@/lib/format"

export function Conversation({ fetchMessages }: { fetchMessages: () => Promise<ChatMessageLog[]> }) {
  const [messages, setMessages] = useState<ChatMessageLog[] | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    let isCurrent = true
    setMessages(null)
    setError("")
    fetchMessages()
      .then((data) => isCurrent && setMessages(data))
      .catch((err: Error) => isCurrent && setError(err.message))
    return () => {
      isCurrent = false
    }
  }, [fetchMessages])

  if (error) return <Notice>{error}</Notice>
  if (!messages) return <Skeleton className="h-40 w-full" />

  return (
    <div className="space-y-3">
      {messages.map((message) => {
        const isUser = message.role === "user"
        return (
          <div key={message.id} className={`p-3 rounded-lg ${isUser ? "bg-primary/10 ml-8" : "bg-muted mr-8"}`}>
            <div className="flex flex-wrap items-center justify-between gap-x-4 mb-1 text-xs text-muted-foreground">
              <span className="font-medium">{isUser ? "Shopper" : "Assistant"}</span>
              <span>
                {formatDateTime(message.created_at)}
                {!isUser && ` · ${formatNumber(message.tokens ?? 0)} tokens · ${formatDuration(message.latency_ms)}`}
              </span>
            </div>
            <p className="text-sm text-foreground whitespace-pre-wrap break-words">{message.message}</p>
          </div>
        )
      })}
    </div>
  )
}
