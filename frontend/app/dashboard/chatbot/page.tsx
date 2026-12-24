"use client"

import { useEffect, useState } from "react"
import { Bot, MessageSquare, Sparkles, Store } from "lucide-react"
import { BrandColorPicker } from "@/components/user/brand-color-picker"
import { WidgetConfigPage } from "@/components/user/widget-config-page"
import { WidgetPreview } from "@/components/user/widget-preview"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { getModels, type AIModel } from "@/lib/api"
import { useAuth } from "@/lib/auth-context"
import { useActiveCompany } from "@/lib/company-context"
import { chatbotSnippet } from "@/lib/embed-code"
import { CHAT_ICONS, useCompanyConfig } from "@/lib/use-company-config"

const ICONS = { Bot, MessageSquare, Sparkles, Store }
const MAX_WELCOME = 500
const MAX_PROMPT = 8000

function ModelSelect({ value, onChange }: { value: string; onChange: (model: string) => void }) {
  const [models, setModels] = useState<AIModel[] | null>(null)
  const [error, setError] = useState("")

  useEffect(() => {
    getModels().then(setModels).catch((err: Error) => setError(err.message))
  }, [])

  const isUnavailable = models !== null && value !== "" && !models.some((model) => model.id === value)

  return (
    <div className="space-y-2">
      <Label htmlFor="model">Language Model (LLM)</Label>
      <Select value={value} onValueChange={(model) => model && onChange(model)}>
        <SelectTrigger id="model" className="w-full">
          <SelectValue placeholder={models ? "Select a model" : "Loading..."} />
        </SelectTrigger>
        <SelectContent>
          {isUnavailable && <SelectItem value={value} disabled>{value} (no longer available)</SelectItem>}
          {models?.map((model) => <SelectItem key={model.id} value={model.id}>{model.name}</SelectItem>)}
        </SelectContent>
      </Select>
      {error && <p className="text-xs text-red-700">{error}</p>}
      {isUnavailable && (
        <p className="text-xs text-amber-700">Your current model is no longer available. Please choose another one.</p>
      )}
    </div>
  )
}

export default function ChatbotConfigPage() {
  const company = useActiveCompany()
  const { user } = useAuth()
  const state = useCompanyConfig()
  const { change } = state

  return (
    <WidgetConfigPage
      title="Chatbot Configuration"
      description={`Behavior, appearance and embed code of the assistant of ${company.name}.`}
      state={state}
      canSave={Boolean(state.config?.welcome_message.trim())}
      getEmbed={(config) => ({
        label: "Embed Chatbot",
        instructions: (
          <>Paste this code right before the closing <code>&lt;/body&gt;</code> tag of {company.name}&apos;s website.</>
        ),
        code: chatbotSnippet({
          apiKey: user?.api_key ?? "",
          companyId: company.company_id,
          color: config.theme_color,
          icon: config.chat_icon,
        }),
      })}
      form={(config) => (
        <>
          <Card>
            <CardHeader>
              <CardTitle>AI Behavior</CardTitle>
              <CardDescription>How your assistant thinks and speaks.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <ModelSelect
                value={config.selected_llm_model}
                onChange={(selected_llm_model) => change({ selected_llm_model })}
              />
              <div className="space-y-2">
                <Label htmlFor="welcome">Welcome Message</Label>
                <Textarea
                  id="welcome"
                  rows={2}
                  maxLength={MAX_WELCOME}
                  value={config.welcome_message}
                  onChange={(e) => change({ welcome_message: e.target.value })}
                  placeholder="Welcome to our store!"
                />
                {config.welcome_message.trim() ? (
                  <p className="text-xs text-muted-foreground">The first message shoppers see when they open the chat.</p>
                ) : (
                  <p className="text-xs text-red-700">Write a welcome message to save the changes.</p>
                )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="prompt">System Prompt</Label>
                <Textarea
                  id="prompt"
                  rows={6}
                  maxLength={MAX_PROMPT}
                  value={config.system_prompt}
                  onChange={(e) => change({ system_prompt: e.target.value })}
                  placeholder="You are a polite sales assistant..."
                />
                <p className="text-xs text-muted-foreground">Personality and business rules of your brand.</p>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Appearance</CardTitle>
              <CardDescription>Match the widget with your brand. The color is shared with the search bar.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <BrandColorPicker value={config.theme_color} onChange={(theme_color) => change({ theme_color })} />
              <div className="space-y-3">
                <Label>Widget Icon</Label>
                <div className="flex gap-3">
                  {CHAT_ICONS.map((name) => {
                    const Icon = ICONS[name]
                    const isSelected = config.chat_icon === name
                    return (
                      <button
                        key={name}
                        type="button"
                        aria-label={`${name} icon`}
                        aria-pressed={isSelected}
                        onClick={() => change({ chat_icon: name })}
                        className={`w-12 h-12 rounded-xl flex items-center justify-center transition-all ${isSelected ? "text-white shadow-md" : "bg-muted text-muted-foreground hover:bg-muted/80"}`}
                        style={isSelected ? { backgroundColor: config.theme_color } : undefined}
                      >
                        <Icon className="w-6 h-6" />
                      </button>
                    )
                  })}
                </div>
              </div>
            </CardContent>
          </Card>
        </>
      )}
      preview={(config) => (
        <WidgetPreview
          kind="chat"
          config={config}
          hint="This is the exact widget you will paste in your store. Send a message to see how your products look: the answer is a sample and does not use tokens."
        />
      )}
    />
  )
}
