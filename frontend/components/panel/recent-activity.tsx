import { MessageSquare, RefreshCw, Search } from "lucide-react"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { ActivityEntry } from "@/lib/api"
import { formatRelativeTime } from "@/lib/format"

const ACTIVITY_TYPES = {
  chat: { icon: MessageSquare, describe: (detail: string | null) => `Asked: “${detail ?? ""}”` },
  search: { icon: Search, describe: (detail: string | null) => `Searched: “${detail ?? ""}”` },
  sync: { icon: RefreshCw, describe: () => "Catalog synced" },
}

export function RecentActivity({ entries, showUser = false }: { entries: ActivityEntry[]; showUser?: boolean }) {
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
                  {showUser && `${entry.email} · `}{formatRelativeTime(entry.at)}
                </p>
              </div>
            </div>
          )
        })}
      </CardContent>
    </Card>
  )
}
