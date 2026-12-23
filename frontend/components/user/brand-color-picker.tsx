import { Label } from "@/components/ui/label"

const PRESET_COLORS = [
  { name: "Purple (default)", value: "#8b5cf6" },
  { name: "Blue", value: "#3b82f6" },
  { name: "Emerald", value: "#10b981" },
  { name: "Rose", value: "#f43f5e" },
  { name: "Orange", value: "#f97316" },
  { name: "Slate", value: "#64748b" },
]

export function BrandColorPicker({ value, onChange }: { value: string; onChange: (color: string) => void }) {
  return (
    <div className="space-y-3">
      <Label htmlFor="custom-color">Brand Color</Label>
      <div className="flex flex-wrap items-center gap-3">
        {PRESET_COLORS.map((color) => {
          const isSelected = value.toLowerCase() === color.value
          return (
            <button
              key={color.value}
              type="button"
              onClick={() => onChange(color.value)}
              aria-label={color.name}
              aria-pressed={isSelected}
              title={color.name}
              className={`w-8 h-8 rounded-full border-2 transition-transform ${isSelected ? "scale-110 border-foreground shadow-md" : "border-transparent hover:scale-105"}`}
              style={{ backgroundColor: color.value }}
            />
          )
        })}
        <div className="flex items-center gap-2 border-l border-border pl-4">
          <input
            id="custom-color"
            type="color"
            value={value}
            onChange={(e) => onChange(e.target.value)}
            className="w-8 h-8 p-0 border-0 rounded cursor-pointer bg-transparent"
          />
          <span className="text-xs text-muted-foreground font-mono uppercase">{value}</span>
        </div>
      </div>
    </div>
  )
}
