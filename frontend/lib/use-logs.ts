import { useEffect, useState } from "react"
import { LOG_PAGE_SIZE } from "@/components/panel/log-table"

const SEARCH_DELAY_MS = 400

export function useDebounced(value: string): string {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), SEARCH_DELAY_MS)
    return () => clearTimeout(timer)
  }, [value])

  return debounced
}

// fetchPage debe ser estable (función de módulo o useCallback); al cambiar los filtros vuelve a la página 1
export function useLogs<Page, Filters = object>(
  fetchPage: (filters: Filters, page: number, pageSize: number) => Promise<Page>,
  filters: Filters,
) {
  const filterKey = JSON.stringify(filters)
  const [position, setPosition] = useState({ filterKey, page: 1 })
  const [data, setData] = useState<Page | null>(null)
  const [error, setError] = useState("")
  const [isLoading, setIsLoading] = useState(true)
  const page = position.filterKey === filterKey ? position.page : 1

  useEffect(() => {
    let isCurrent = true
    setIsLoading(true)
    fetchPage(JSON.parse(filterKey), page, LOG_PAGE_SIZE)
      .then((result) => {
        if (!isCurrent) return
        setData(result)
        setError("")
      })
      .catch((err: Error) => isCurrent && setError(err.message))
      .finally(() => isCurrent && setIsLoading(false))
    return () => {
      isCurrent = false
    }
  }, [fetchPage, filterKey, page])

  return { data, error, isLoading, page, setPage: (next: number) => setPosition({ filterKey, page: next }) }
}
