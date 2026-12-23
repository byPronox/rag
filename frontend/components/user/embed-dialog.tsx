"use client"

import { useEffect, useState } from "react"
import { Code, Copy } from "lucide-react"
import { Notice } from "@/components/panel/notice"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { copyToClipboard } from "@/lib/clipboard"

export const EMBED_HASH = "#embed"

export interface EmbedInfo {
  label: string
  instructions: React.ReactNode
  code: string
}

export function EmbedDialog({ label, instructions, code, hasUnsavedChanges }: EmbedInfo & { hasUnsavedChanges: boolean }) {
  const [isOpen, setIsOpen] = useState(false)

  useEffect(() => {
    if (window.location.hash === EMBED_HASH) setIsOpen(true)
  }, [])

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" className="gap-2">
          <Code className="w-4 h-4" />
          {label}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>{label}</DialogTitle>
          <DialogDescription>{instructions}</DialogDescription>
        </DialogHeader>
        {hasUnsavedChanges && (
          <Notice tone="warning">You have unsaved changes. Save them so your shoppers see them in the store.</Notice>
        )}
        <pre
          tabIndex={0}
          aria-label="Embed code"
          className="min-w-0 max-h-[45vh] overflow-y-auto rounded-lg border border-border bg-muted p-4 font-mono text-xs leading-relaxed text-foreground whitespace-pre-wrap break-all"
        >
          {code}
        </pre>
        <DialogFooter className="sm:items-center sm:justify-between">
          <p className="text-xs text-muted-foreground">
            If you regenerate your API key, copy this code again.
          </p>
          <Button className="gap-2" onClick={() => copyToClipboard(code, "Embed code")}>
            <Copy className="w-4 h-4" />
            Copy code
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
