import { Calendar } from "lucide-react"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import type { TimeRange } from "@/lib/api"
import { RANGE_LABELS } from "@/lib/metrics-report"

export function PeriodSelect({ value, onChange, className = "w-44" }: {
  value: TimeRange
  onChange: (range: TimeRange) => void
  className?: string
}) {
  return (
    <Select value={value} onValueChange={(range) => onChange(range as TimeRange)}>
      <SelectTrigger className={className} aria-label="Period">
        <Calendar className="h-4 w-4 mr-2" />
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {Object.entries(RANGE_LABELS).map(([range, label]) => (
          <SelectItem key={range} value={range}>{label}</SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}
