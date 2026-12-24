"use client"

import { X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import type { SearchFilterOptions } from "@/lib/api"

export interface FilterValues {
  category: string
  minPrice: string
  maxPrice: string
}

export const NO_FILTERS: FilterValues = { category: "", minPrice: "", maxPrice: "" }
const ALL_CATEGORIES = "__all__"

interface SearchFiltersProps {
  options: SearchFilterOptions
  values: FilterValues
  isInvalidRange: boolean
  onChange: (values: FilterValues) => void
}

export function SearchFilters({ options, values, isInvalidRange, onChange }: SearchFiltersProps) {
  const isActive = Object.values(values).some(Boolean)
  const currency = options.currency ? ` (${options.currency})` : ""

  return (
    <section aria-label="Search filters" className="flex flex-col items-center gap-2 -mt-6">
      <div className="flex flex-wrap items-center justify-center gap-3">
        {options.categories.length > 1 && (
          <Select
            value={values.category || ALL_CATEGORIES}
            onValueChange={(category) => onChange({ ...values, category: category === ALL_CATEGORIES ? "" : category })}
          >
            <SelectTrigger aria-label="Category" className="w-56">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL_CATEGORIES}>All categories</SelectItem>
              {options.categories.map((category) => (
                <SelectItem key={category} value={category}>{category}</SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
        {(["minPrice", "maxPrice"] as const).map((field) => {
          const label = `${field === "minPrice" ? "Min" : "Max"} price${currency}`
          return (
            <Input
              key={field}
              type="number"
              min={0}
              step="any"
              aria-label={label}
              aria-invalid={isInvalidRange}
              placeholder={label}
              value={values[field]}
              onChange={(event) => onChange({ ...values, [field]: event.target.value })}
              className="w-40"
            />
          )
        })}
        {isActive && (
          <Button variant="ghost" size="sm" className="gap-1.5" onClick={() => onChange(NO_FILTERS)}>
            <X className="w-4 h-4" />
            Clear filters
          </Button>
        )}
      </div>
      {isInvalidRange && (
        <p role="alert" className="text-sm text-red-700">The minimum price cannot be higher than the maximum.</p>
      )}
    </section>
  )
}
