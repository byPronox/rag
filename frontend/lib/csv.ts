export type Cell = string | number | null

export function toLocalDateTime(value: string | Date): string {
  const date = new Date(value)
  const pad = (part: number) => String(part).padStart(2, "0")
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

// Los textos los escribe cualquier comprador: el apóstrofo evita que Excel las ejecute como fórmula
function toCsvCell(value: Cell): string {
  if (value === null) return ""
  if (typeof value === "number") return String(value)
  const safe = /^\s*[=+\-@]/.test(value) ? `'${value}` : value
  return `"${safe.replace(/"/g, '""')}"`
}

export function downloadCsv(name: string, rows: Cell[][]) {
  // Excel separa columnas con ";" en los equipos que usan coma decimal (español)
  const separator = (1.1).toLocaleString().includes(",") ? ";" : ","
  const csv = "\uFEFF" + rows.map((row) => row.map(toCsvCell).join(separator)).join("\r\n")
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }))
  const link = document.createElement("a")
  link.href = url
  link.download = `${name}-${toLocalDateTime(new Date()).slice(0, 10)}.csv`
  link.click()
  URL.revokeObjectURL(url)
}
