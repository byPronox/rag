"use client"

import { useCallback } from "react"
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
import { Conversation } from "@/components/panel/conversation"
import { getAllMessageLogs, type ChatSessionLog } from "@/lib/api"

export function ChatSessionDialog({ session }: { session: ChatSessionLog }) {
  const fetchMessages = useCallback(
    () => getAllMessageLogs({ range: "all", user_id: session.user_id, session_id: session.session_id }),
    [session.user_id, session.session_id],
  )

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
        <Conversation fetchMessages={fetchMessages} />
      </DialogContent>
    </Dialog>
  )
}
