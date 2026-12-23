"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Settings, Key, Save, RefreshCw, ShieldAlert, Store } from "lucide-react"
import { PlatformsCard } from "@/components/admin/platforms-card"
import { getAdminSettings, updateAdminSettings, getModels, type AIModel, type GlobalSettings } from "@/lib/api"

export default function SettingsPage() {
  const [isSaving, setIsSaving] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [message, setMessage] = useState({ type: "", text: "" })

  const [activeLlmModels, setActiveLlmModels] = useState<AIModel[]>([])
  const [saved, setSaved] = useState<GlobalSettings | null>(null)

  const [config, setConfig] = useState({
    default_llm_model: "",
    default_welcome_message: "",
    default_system_prompt: "",
    supreme_system_prompt: "",
    groq_api_key: "",
    maintenance_mode: false,
  })

  const showSettings = (settings: GlobalSettings) => {
    setSaved(settings)
    setConfig({
      default_llm_model: settings.default_llm_model ?? "",
      default_welcome_message: settings.default_welcome_message ?? "",
      default_system_prompt: settings.default_system_prompt ?? "",
      supreme_system_prompt: settings.supreme_system_prompt ?? "",
      groq_api_key: "",
      maintenance_mode: settings.maintenance_mode,
    })
  }

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [settingsData, modelsData] = await Promise.all([
          getAdminSettings(),
          getModels(true),
        ])

        setActiveLlmModels(modelsData.filter((m) => m.is_active && m.type === "llm"))
        showSettings(settingsData)
      } catch (error) {
        setMessage({ type: "error", text: "Failed to load the settings. Check your connection." })
      } finally {
        setIsLoading(false)
      }
    }
    fetchData()
  }, [])

  const handleSave = async () => {
    setIsSaving(true)
    setMessage({ type: "", text: "" })
    try {
      showSettings(await updateAdminSettings(config))
      setMessage({ type: "success", text: "Global settings saved successfully!" })
      setTimeout(() => setMessage({ type: "", text: "" }), 3000)
    } catch (error) {
      setMessage({ type: "error", text: error instanceof Error ? error.message : "Failed to save the settings." })
    } finally {
      setIsSaving(false)
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6 animate-in fade-in duration-500 max-w-3xl mx-auto">
        <div className="space-y-2">
           <Skeleton className="h-8 w-48" />
           <Skeleton className="h-4 w-72" />
        </div>
        <Skeleton className="h-10 w-full mb-6" />
        <Skeleton className="h-[300px] w-full" />
        <Skeleton className="h-[200px] w-full mt-6" />
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-foreground">Global Settings</h1>
          <p className="text-muted-foreground mt-1">
            Configure default settings and global security rules.
          </p>
        </div>
        <Button onClick={handleSave} disabled={isSaving || !saved} className="gap-2">
          {isSaving ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Save Changes
        </Button>
      </div>

      {message.text && (
        <div className={`p-4 rounded-md text-sm font-medium ${message.type === 'success' ? 'bg-green-100 text-green-700 border border-green-200' : 'bg-red-100 text-red-700 border border-red-200'}`}>
          {message.text}
        </div>
      )}

      <Tabs defaultValue="general" className="space-y-6">
        <TabsList className="grid w-full grid-cols-3 max-w-2xl">
          <TabsTrigger value="general" className="gap-2"><Settings className="h-4 w-4" /><span>AI Defaults</span></TabsTrigger>
          <TabsTrigger value="api" className="gap-2"><Key className="h-4 w-4" /><span>Master API Keys</span></TabsTrigger>
          <TabsTrigger value="platforms" className="gap-2"><Store className="h-4 w-4" /><span>Platforms</span></TabsTrigger>
        </TabsList>

        <TabsContent value="general" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Default AI Models</CardTitle>
              <CardDescription>New companies start with this language model when their store syncs for the first time.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="grid sm:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <Label>Default LLM Model</Label>
                  <Select value={config.default_llm_model} onValueChange={(val) => val && setConfig({...config, default_llm_model: val})}>
                    <SelectTrigger><SelectValue placeholder="Select Model" /></SelectTrigger>
                    <SelectContent>
                      {activeLlmModels.map((m) => <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>)}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-2">
                  <Label htmlFor="embedding-model">Embedding Model</Label>
                  <Input id="embedding-model" value={saved?.default_embedding_model ?? "—"} readOnly disabled />
                  <p className="text-xs text-muted-foreground">
                    Read only: changing it requires indexing every catalog again.
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="border-red-200 shadow-sm">
            <CardHeader className="bg-red-50/50 rounded-t-xl border-b border-red-100">
              <CardTitle className="text-red-700 flex items-center gap-2">
                <ShieldAlert className="w-5 h-5" /> Supreme System Prompt (Global Rules)
              </CardTitle>
              <CardDescription className="text-red-600/80">
                This prompt is secretly injected into ALL tenant chatbots to prevent hallucinations and enforce strict catalog rules. Tenants cannot see or edit this.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-6 space-y-4">
              <Textarea
                rows={8}
                value={config.supreme_system_prompt}
                onChange={(e) => setConfig({...config, supreme_system_prompt: e.target.value})}
                className="font-mono text-sm border-red-200 focus-visible:ring-red-500"
                placeholder="CRITICAL RULES: 1. You MUST ONLY recommend..."
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Tenant Default Prompts</CardTitle>
              <CardDescription>Greeting and personality of new companies. Tenants can edit them later.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="space-y-2">
                <Label>Default Welcome Message</Label>
                <Textarea rows={2} maxLength={500} value={config.default_welcome_message} onChange={(e) => setConfig({...config, default_welcome_message: e.target.value})} />
              </div>
              <div className="space-y-2">
                <Label>Default System Prompt (Personality)</Label>
                <Textarea rows={4} value={config.default_system_prompt} onChange={(e) => setConfig({...config, default_system_prompt: e.target.value})} />
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="flex items-center justify-between gap-6">
              <div>
                <Label htmlFor="maintenance" className="text-base">Maintenance Mode</Label>
                <p className="text-sm text-muted-foreground mt-1">
                  Pauses the chatbot and the search of every store. The panel and the catalog sync keep working.
                </p>
              </div>
              <Switch
                id="maintenance"
                checked={config.maintenance_mode}
                onCheckedChange={(maintenance_mode) => setConfig({ ...config, maintenance_mode })}
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="api" className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Master API Configuration</CardTitle>
              <CardDescription>
                Configure the core provider keys used by the Inference Microservice.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              <div className="space-y-2">
                <Label htmlFor="groq-key">Groq API Key (Master)</Label>
                <Input 
                  id="groq-key" 
                  type="password" 
                  autoComplete="off"
                  placeholder={saved?.groq_api_key_hint ? `Saved key ending in ${saved.groq_api_key_hint}` : "gsk_..."}
                  value={config.groq_api_key}
                  onChange={(e) => setConfig({...config, groq_api_key: e.target.value})}
                />
                <p className="text-xs text-muted-foreground mt-1">
                  Used by the assistant of every tenant. Leave it empty to keep the saved key.
                </p>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="platforms" className="space-y-6">
          <PlatformsCard />
        </TabsContent>
      </Tabs>
    </div>
  )
}