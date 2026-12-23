import { ChevronLeft, ChevronRight } from "lucide-react"
import { Button } from "@/components/ui/button"
import { formatNumber } from "@/lib/format"

export const LOG_PAGE_SIZE = 20

interface LogTableProps {
  columns: string[]
  total: number
  page: number
  emptyText: string
  onPageChange: (page: number) => void
  children: React.ReactNode
}

export function Pager({ total, page, onPageChange, className = "" }: {
  total: number
  page: number
  onPageChange: (page: number) => void
  className?: string
}) {
  const first = (page - 1) * LOG_PAGE_SIZE + 1
  const last = Math.min(page * LOG_PAGE_SIZE, total)

  return (
    <div className={`flex flex-wrap items-center justify-between gap-3 ${className}`}>
      <p className="text-sm text-muted-foreground">
        {formatNumber(first)}–{formatNumber(last)} of {formatNumber(total)}
      </p>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" disabled={page === 1} onClick={() => onPageChange(page - 1)}>
          <ChevronLeft className="h-4 w-4" />
          Previous
        </Button>
        <Button variant="outline" size="sm" disabled={last >= total} onClick={() => onPageChange(page + 1)}>
          Next
          <ChevronRight className="h-4 w-4" />
        </Button>
      </div>
    </div>
  )
}

export function LogTable({ columns, total, page, emptyText, onPageChange, children }: LogTableProps) {
  if (total === 0) {
    return <p className="px-6 py-10 border-t border-border text-center text-sm text-muted-foreground">{emptyText}</p>
  }

  return (
    <>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-muted/50 border-y border-border text-xs uppercase tracking-wider text-muted-foreground">
            <tr>
              {columns.map((column) => (
                <th key={column} className="px-4 py-3 first:pl-6 last:pr-6 text-left font-medium whitespace-nowrap">
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border [&_td]:px-4 [&_td]:py-3 [&_td:first-child]:pl-6 [&_td:last-child]:pr-6">
            {children}
          </tbody>
        </table>
      </div>
      <Pager total={total} page={page} onPageChange={onPageChange} className="px-6 pt-4 border-t border-border" />
    </>
  )
}
