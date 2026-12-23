import { Save } from "lucide-react"
import { Notice } from "@/components/panel/notice"
import { EmbedDialog, type EmbedInfo } from "@/components/user/embed-dialog"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { Spinner } from "@/components/ui/spinner"
import type { CompanyConfigState, WidgetConfig } from "@/lib/use-company-config"

interface WidgetConfigPageProps {
  title: string
  description: string
  state: CompanyConfigState
  canSave?: boolean
  getEmbed: (config: WidgetConfig) => EmbedInfo
  form: (config: WidgetConfig) => React.ReactNode
  preview: (config: WidgetConfig) => React.ReactNode
}

export function WidgetConfigPage({
  title, description, state, canSave = true, getEmbed, form, preview,
}: WidgetConfigPageProps) {
  const { config, error, isDirty, isSaving, reload, save } = state

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">{title}</h1>
          <p className="text-muted-foreground mt-1">{description}</p>
        </div>
        {config && (
          <div className="flex flex-wrap items-center gap-3">
            {isDirty && <span className="text-sm text-amber-700">Unsaved changes</span>}
            <EmbedDialog {...getEmbed(config)} hasUnsavedChanges={isDirty} />
            <Button onClick={save} disabled={isSaving || !isDirty || !canSave} className="gap-2">
              {isSaving ? <Spinner className="w-4 h-4" /> : <Save className="w-4 h-4" />}
              Save Changes
            </Button>
          </div>
        )}
      </div>

      {error && <Notice onRetry={reload}>{error}</Notice>}

      {!config ? (
        !error && (
          <div className="grid gap-8 lg:grid-cols-2">
            <Skeleton className="h-[500px] w-full" />
            <Skeleton className="h-[500px] w-full" />
          </div>
        )
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="space-y-6 min-w-0">{form(config)}</div>
          <div className="flex flex-col items-center min-w-0">
            <p className="mb-4 text-sm font-medium text-muted-foreground uppercase tracking-widest">Live Preview</p>
            {preview(config)}
          </div>
        </div>
      )}
    </div>
  )
}
