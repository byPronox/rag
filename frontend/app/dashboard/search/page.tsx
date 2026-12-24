"use client"

import { Sparkles } from "lucide-react"
import { BrandColorPicker } from "@/components/user/brand-color-picker"
import { WidgetConfigPage } from "@/components/user/widget-config-page"
import { WidgetPreview } from "@/components/user/widget-preview"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { useAuth } from "@/lib/auth-context"
import { useActiveCompany } from "@/lib/company-context"
import { searchSnippet } from "@/lib/embed-code"
import { useCompanyConfig } from "@/lib/use-company-config"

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
      preview={(config) => (
        <WidgetPreview
          kind="search"
          config={config}
          hint="This is the exact widget you will paste in your store, with products of your catalog. Results are samples: try real searches in the demo."
        />
      )}
    />
  )
}
