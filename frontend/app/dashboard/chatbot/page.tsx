"use client"

import { useEffect, useState } from "react"
import { Bot, MessageSquare, Send, Sparkles, Store, User } from "lucide-react"
import { BrandColorPicker } from "@/components/user/brand-color-picker"
import { WidgetConfigPage } from "@/components/user/widget-config-page"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { getModels, type AIModel } from "@/lib/api"
import { useAuth } from "@/lib/auth-context"
import { useActiveCompany } from "@/lib/company-context"
import { chatbotSnippet } from "@/lib/embed-code"
import { CHAT_ICONS, useCompanyConfig, type WidgetConfig } from "@/lib/use-company-config"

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

function ChatPreview({ config }: { config: WidgetConfig }) {
  const Icon = ICONS[config.chat_icon]
  const color = { backgroundColor: config.theme_color }

  return (
    <div aria-hidden className="w-full max-w-[400px] h-[600px] bg-card border border-border rounded-3xl shadow-xl relative overflow-hidden">
      <div className="h-12 bg-muted/50 border-b border-border flex items-center gap-1.5 px-4">
        <div className="w-3 h-3 rounded-full bg-red-400" />
        <div className="w-3 h-3 rounded-full bg-amber-400" />
        <div className="w-3 h-3 rounded-full bg-green-400" />
      </div>
      <div className="p-6 space-y-4 opacity-40">
        <div className="h-8 w-3/4 bg-muted rounded-md" />
        <div className="h-32 w-full bg-muted rounded-xl" />
      </div>

      <div className="absolute bottom-5 inset-x-4 flex flex-col items-end gap-4">
        <div className="w-full bg-card border border-border rounded-xl shadow-lg flex flex-col overflow-hidden">
          <div className="px-4 py-3 flex items-center gap-2 text-white" style={color}>
            <Icon className="w-5 h-5" />
            <span className="text-sm font-medium">Assistant</span>
          </div>
          <div className="p-4 space-y-4 h-72 overflow-y-auto">
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 text-white" style={color}>
                <Icon className="w-4 h-4" />
              </div>
              <div className="max-w-[75%] px-3 py-2 rounded-xl rounded-tl-none text-sm bg-muted text-foreground whitespace-pre-wrap break-words">
                {config.welcome_message || "…"}
              </div>
            </div>
            <div className="flex gap-3 flex-row-reverse">
              <div className="w-8 h-8 rounded-full flex items-center justify-center shrink-0 text-white" style={color}>
                <User className="w-4 h-4" />
              </div>
              <div className="max-w-[75%] px-3 py-2 rounded-xl rounded-tr-none text-sm text-white" style={color}>
                I&apos;m looking for a product.
              </div>
            </div>
          </div>
          <div className="p-3 border-t border-border flex items-center gap-2">
            <div className="flex-1 h-9 rounded-full border border-border px-4 flex items-center text-xs text-muted-foreground">
              Ask about products...
            </div>
            <div className="h-9 w-9 rounded-full flex items-center justify-center text-white" style={color}>
              <Send className="w-4 h-4" />
            </div>
          </div>
        </div>
        <div className="w-14 h-14 rounded-full shadow-lg flex items-center justify-center text-white" style={color}>
          <Icon className="w-6 h-6" />
        </div>
      </div>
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
      preview={(config) => <ChatPreview config={config} />}
    />
  )
}
