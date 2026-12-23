"use client"

import { useEffect, useState } from "react"
import { Eye } from "lucide-react"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Skeleton } from "@/components/ui/skeleton"
import { getAllMessageLogs, type ChatMessageLog, type ChatSessionLog } from "@/lib/api"
import { formatDateTime, formatDuration, formatNumber } from "@/lib/format"

function Conversation({ session }: { session: ChatSessionLog }) {
  const [messages, setMessages] = useState<ChatMessageLog[] | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    let isCurrent = true
    getAllMessageLogs({ range: "all", user_id: session.user_id, session_id: session.session_id })
      .then((data) => isCurrent && setMessages(data))
      .catch((err: Error) => isCurrent && setError(err.message))
    return () => {
      isCurrent = false
    }
  }, [session.user_id, session.session_id])

  if (error) return <p className="text-sm text-red-700">{error}</p>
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

export function ChatSessionDialog({ session }: { session: ChatSessionLog }) {
  return (
    <Dialog>
      <DialogTrigger asChild>
        <Button variant="ghost" size="sm" className="gap-1">
          <Eye className="h-4 w-4" />
          View
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Conversation</DialogTitle>
          <DialogDescription className="break-all">
            {session.email}
            {session.company && ` · ${session.company}`} · {session.session_id}
          </DialogDescription>
        </DialogHeader>
        <Conversation session={session} />
      </DialogContent>
    </Dialog>
  )
}
