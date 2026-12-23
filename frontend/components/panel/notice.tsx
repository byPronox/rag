import { Button } from "@/components/ui/button"

const TONES = {
  error: "bg-red-100 text-red-700 border-red-200",
  warning: "bg-amber-50 text-amber-800 border-amber-200",
}

export function Notice({ children, tone = "error", onRetry }: {
  children: React.ReactNode
  tone?: keyof typeof TONES
  onRetry?: () => void
}) {
  return (
    <div role="alert" className={`flex items-center justify-between gap-4 p-4 rounded-md border text-sm font-medium ${TONES[tone]}`}>
      <div className="min-w-0 break-words">{children}</div>
      {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>Retry</Button>}
    </div>
  )
}
