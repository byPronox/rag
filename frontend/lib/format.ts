const LOCALE = "en-US"

export function formatNumber(value: number): string {
  return value.toLocaleString(LOCALE)
}

export function formatCompact(value: number): string {
  return value < 10_000 ? formatNumber(value) : value.toLocaleString(LOCALE, { notation: "compact", maximumFractionDigits: 1 })
}

export function formatDuration(milliseconds: number | null): string {
  if (milliseconds === null) return "—"
  return milliseconds < 1000 ? `${milliseconds} ms` : `${(milliseconds / 1000).toFixed(2)} s`
}

export function formatPercent(value: number | null): string {
  return value === null ? "—" : `${value.toLocaleString(LOCALE, { maximumFractionDigits: 1 })}%`
}

export function formatBucket(start: string, bucket: "hour" | "day" | "week", long = false): string {
  const date = new Date(start)
  if (bucket === "hour") {
    return date.toLocaleString(LOCALE, { hour: "numeric", ...(long && { month: "short", day: "numeric" }) })
  }
  const day = date.toLocaleDateString(LOCALE, { month: "short", day: "numeric", ...(long && { weekday: "short" }) })
  return long && bucket === "week" ? `Week of ${day}` : day
}

export function formatDateTime(value: string): string {
  return new Date(value).toLocaleString(LOCALE, { dateStyle: "medium", timeStyle: "short" })
}

export function formatRelativeTime(value: string): string {
  const seconds = Math.round((new Date(value).getTime() - Date.now()) / 1000)
  const formatter = new Intl.RelativeTimeFormat(LOCALE, { numeric: "auto" })
  const units: [Intl.RelativeTimeFormatUnit, number][] = [["day", 86400], ["hour", 3600], ["minute", 60]]
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) return formatter.format(Math.trunc(seconds / size), unit)
  }
  return "just now"
}

export function formatPrice(value: number | null, currency: string | null): string {
  if (value === null) return "—"
  try {
    return value.toLocaleString(LOCALE, { style: "currency", currency: currency || "USD" })
  } catch {
    return `${value.toFixed(2)} ${currency}`
  }
}
