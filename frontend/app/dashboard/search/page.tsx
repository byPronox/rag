"use client"

import { Search, ShoppingBag, Sparkles } from "lucide-react"
import { BrandColorPicker } from "@/components/user/brand-color-picker"
import { WidgetConfigPage } from "@/components/user/widget-config-page"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { useAuth } from "@/lib/auth-context"
import { useActiveCompany } from "@/lib/company-context"
import { searchSnippet } from "@/lib/embed-code"
import { useCompanyConfig } from "@/lib/use-company-config"

const SAMPLE_RESULTS = [
  { name: "Sport Earphones", price: "$39.90", category: "Audio" },
  { name: "Wireless Headband Headphones", price: "$54.50", category: "Audio" },
  { name: "Running Belt for Phone", price: "$12.00", category: "Sports" },
]

function SearchPreview({ color }: { color: string }) {
  return (
    <div aria-hidden className="w-full max-w-[480px] h-[420px] bg-card border border-border rounded-xl shadow-xl overflow-hidden">
      <div className="h-16 border-b border-border flex items-center px-6 font-bold text-xl tracking-tight">STORE</div>
      <div className="p-6">
        <div
          className="flex items-center h-11 px-4 gap-2 rounded-full border"
          style={{ borderColor: color, boxShadow: `0 0 0 3px ${color}20` }}
        >
          <Search className="w-4 h-4 text-muted-foreground" />
          <span className="text-sm text-foreground truncate">music while running</span>
        </div>
        <div className="mt-2 border border-border rounded-xl shadow-lg overflow-hidden">
          <div className="px-4 py-2 bg-muted/50 border-b border-border flex items-center gap-2 text-xs font-semibold text-muted-foreground uppercase tracking-wider">
            <Sparkles className="w-3.5 h-3.5" style={{ color }} />
            Sample results
          </div>
          <div className="p-2 space-y-1">
            {SAMPLE_RESULTS.map((product, index) => (
              <div key={product.name} className={`flex items-center gap-3 p-2 rounded-lg ${index === 0 ? "bg-muted/50" : ""}`}>
                <div className="w-12 h-12 bg-muted rounded-md flex items-center justify-center shrink-0 border border-border">
                  <ShoppingBag className="w-5 h-5 text-muted-foreground opacity-50" />
                </div>
                <div className="min-w-0">
                  <p className="text-sm font-medium truncate" style={index === 0 ? { color } : undefined}>{product.name}</p>
                  <p className="text-xs text-muted-foreground">{product.price} · {product.category}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

export default function SemanticSearchConfigPage() {
  const company = useActiveCompany()
  const { user } = useAuth()
  const state = useCompanyConfig()

  return (
    <WidgetConfigPage
      title="Semantic Search Widget"
      description={`Smart search bar of ${company.name} and its embed code.`}
      state={state}
      getEmbed={(config) => ({
        label: "Embed Search Bar",
        instructions: `Paste this code where you want the search bar to appear in ${company.name}'s website, for example in the header.`,
        code: searchSnippet({
          apiKey: user?.api_key ?? "",
          companyId: company.company_id,
          color: config.theme_color,
        }),
      })}
      form={(config) => (
        <Card>
          <CardHeader>
            <CardTitle>Appearance</CardTitle>
            <CardDescription>Match the search bar with your brand. The color is shared with your chatbot.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <BrandColorPicker value={config.theme_color} onChange={(theme_color) => state.change({ theme_color })} />
            <div className="flex items-start gap-3 p-4 bg-muted/50 rounded-lg border border-border">
              <Sparkles className="w-5 h-5 text-amber-500 mt-0.5 shrink-0" />
              <div>
                <h2 className="text-sm font-semibold">How it works</h2>
                <p className="text-xs text-muted-foreground mt-1">
                  The search understands context and synonyms. If a shopper types &quot;music while running&quot;, it
                  finds sport earphones even if those words are not in the product name.
                </p>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
      preview={(config) => <SearchPreview color={config.theme_color} />}
    />
  )
}
