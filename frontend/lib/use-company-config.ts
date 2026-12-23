import { useCallback, useEffect, useState } from "react"
import { toast } from "sonner"
import { getCompanyConfig, updateCompanyConfig, type ChatIcon, type CompanyConfig } from "@/lib/api"
import { useActiveCompany } from "@/lib/company-context"

export const CHAT_ICONS: ChatIcon[] = ["Bot", "MessageSquare", "Sparkles", "Store"]
const DEFAULT_COLOR = "#8b5cf6"

export interface WidgetConfig {
  selected_llm_model: string
  welcome_message: string
  system_prompt: string
  theme_color: string
  chat_icon: ChatIcon
}

function toWidgetConfig(config: CompanyConfig): WidgetConfig {
  return {
    selected_llm_model: config.selected_llm_model ?? "",
    welcome_message: config.welcome_message ?? "",
    system_prompt: config.system_prompt ?? "",
    theme_color: /^#[0-9a-f]{6}$/i.test(config.theme_color ?? "") ? config.theme_color! : DEFAULT_COLOR,
    chat_icon: CHAT_ICONS.find((icon) => icon === config.chat_icon) ?? "Bot",
  }
}

export function useCompanyConfig() {
  const { company_id: companyId, name } = useActiveCompany()
  const [saved, setSaved] = useState<WidgetConfig | null>(null)
  const [config, setConfig] = useState<WidgetConfig | null>(null)
  const [error, setError] = useState("")
  const [isSaving, setIsSaving] = useState(false)

  const show = (stored: CompanyConfig) => {
    setSaved(toWidgetConfig(stored))
    setConfig(toWidgetConfig(stored))
  }

  const load = useCallback(async () => {
    setError("")
    try {
      show(await getCompanyConfig(companyId))
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load the configuration.")
    }
  }, [companyId])

  useEffect(() => {
    load()
  }, [load])

  const changes = Object.fromEntries(
    Object.entries(config ?? {}).filter(([field, value]) => value !== saved?.[field as keyof WidgetConfig]),
  ) as Partial<WidgetConfig>
  const isDirty = Object.keys(changes).length > 0

  useEffect(() => {
    if (!isDirty) return
    const warnBeforeLeaving = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener("beforeunload", warnBeforeLeaving)
    return () => window.removeEventListener("beforeunload", warnBeforeLeaving)
  }, [isDirty])

  const save = async () => {
    setIsSaving(true)
    try {
      show(await updateCompanyConfig(companyId, changes))
      toast.success(`Changes saved for ${name}.`)
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save the changes.")
    } finally {
      setIsSaving(false)
    }
  }

  return {
    config,
    error,
    isDirty,
    isSaving,
    reload: load,
    save,
    change: (values: Partial<WidgetConfig>) => setConfig((current) => current && { ...current, ...values }),
  }
}

export type CompanyConfigState = ReturnType<typeof useCompanyConfig>
