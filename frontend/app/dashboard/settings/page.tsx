"use client"

import { useEffect, useState } from "react"
import { toast } from "sonner"
import { useAuth } from "@/lib/auth-context"
import { updateUserPassword, logoutAllDevices, regenerateMyApiKey } from "@/lib/api"
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { ConfirmButton } from "@/components/user/confirm-button"
import { copyToClipboard } from "@/lib/clipboard"
import { Spinner } from "@/components/ui/spinner"
import { Key, ShieldAlert, LogOut, RefreshCw, Eye, EyeOff, Copy } from "lucide-react"

export default function UserSettingsPage() {
  const { user, login } = useAuth()
  
  // Tabs state
  const [activeTab, setActiveTab] = useState("security")

  useEffect(() => {
    if (window.location.hash === "#api-key") setActiveTab("apikeys")
  }, [])
  
  // Password State
  const [currentPassword, setCurrentPassword] = useState("")
  const [newPassword, setNewPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [isUpdatingPassword, setIsUpdatingPassword] = useState(false)
  const [passwordMessage, setPasswordMessage] = useState({ type: "", text: "" })

  // Logout All State
  const [isLoggingOutAll, setIsLoggingOutAll] = useState(false)

  // API Key State
  const [showApiKey, setShowApiKey] = useState(false)
  const [isRegeneratingKey, setIsRegeneratingKey] = useState(false)

  // -----------------------------------------------------
  // Security Handlers
  // -----------------------------------------------------
  const handleUpdatePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setPasswordMessage({ type: "", text: "" })

    if (newPassword !== confirmPassword) {
      setPasswordMessage({ type: "error", text: "New passwords do not match." })
      return
    }
    if (newPassword.length < 8) {
      setPasswordMessage({ type: "error", text: "Password must be at least 8 characters." })
      return
    }

    setIsUpdatingPassword(true)
    try {
      await updateUserPassword({
        current_password: currentPassword,
        new_password: newPassword
      })
      setPasswordMessage({ type: "success", text: "Password updated successfully!" })
      setCurrentPassword("")
      setNewPassword("")
      setConfirmPassword("")
    } catch (error: any) {
      setPasswordMessage({ type: "error", text: error.message || "Failed to update password." })
    } finally {
      setIsUpdatingPassword(false)
    }
  }

  const handleLogoutAll = async () => {
    setIsLoggingOutAll(true)
    try {
      await logoutAllDevices()
      // Force a page reload which will trigger auth-context to see the session is dead
      window.location.href = "/login" 
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to log out of all devices.")
      setIsLoggingOutAll(false)
    }
  }

  // -----------------------------------------------------
  // API Key Handlers
  // -----------------------------------------------------
  const handleRegenerateApiKey = async () => {
    setIsRegeneratingKey(true)
    try {
      const res = await regenerateMyApiKey()
      // Update local context user with new key to avoid needing a refresh
      if (user) {
        login({ ...user, api_key: res.api_key })
      }
      toast.success("API key regenerated. Update it in your store and in the embed codes.")
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to regenerate the API key.")
    } finally {
      setIsRegeneratingKey(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6 animate-in fade-in duration-500">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-foreground">Account Settings</h1>
        <p className="text-muted-foreground mt-1">
          Manage your security preferences and API access.
        </p>
      </div>

      <Tabs defaultValue="security" value={activeTab} onValueChange={setActiveTab}>
        <TabsList className="grid w-full grid-cols-2 max-w-[400px]">
          <TabsTrigger value="security" className="gap-2">
            <ShieldAlert className="w-4 h-4" /> Security
          </TabsTrigger>
          <TabsTrigger value="apikeys" className="gap-2">
            <Key className="w-4 h-4" /> API Key
          </TabsTrigger>
        </TabsList>

        {/* SECURITY TAB */}
        <TabsContent value="security" className="space-y-6 mt-6">
          <Card>
            <CardHeader>
              <CardTitle>Update Password</CardTitle>
              <CardDescription>
                Ensure your account is using a long, random password to stay secure.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleUpdatePassword} className="space-y-4 max-w-md">
                <div className="space-y-2">
                  <Label htmlFor="current">Current Password</Label>
                  <Input 
                    id="current" 
                    type="password" 
                    required 
                    value={currentPassword}
                    onChange={(e) => setCurrentPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="new">New Password</Label>
                  <Input 
                    id="new" 
                    type="password" 
                    required 
                    minLength={8}
                    maxLength={72}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="confirm">Confirm New Password</Label>
                  <Input 
                    id="confirm" 
                    type="password" 
                    required 
                    minLength={8}
                    maxLength={72}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />
                </div>
                
                {passwordMessage.text && (
                  <div className={`text-sm font-medium p-2 rounded border ${passwordMessage.type === 'error' ? 'text-red-700 bg-red-100 border-red-200' : 'text-green-700 bg-green-100 border-green-200'}`}>
                    {passwordMessage.text}
                  </div>
                )}

                <Button type="submit" disabled={isUpdatingPassword} className="w-full sm:w-auto">
                  {isUpdatingPassword ? <Spinner className="w-4 h-4 mr-2" /> : null}
                  Update Password
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card className="border-destructive/20 bg-destructive/5">
            <CardHeader>
              <CardTitle className="text-destructive flex items-center gap-2">
                <LogOut className="w-5 h-5" /> Active Sessions
              </CardTitle>
              <CardDescription>
                If you notice suspicious activity, you can force a logout on all devices. This will invalidate all your current sessions immediately.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <ConfirmButton
                variant="destructive"
                disabled={isLoggingOutAll}
                title="Log out of all devices?"
                description="Every open session will be closed, including this one. You will need to sign in again."
                confirmLabel="Log out"
                onConfirm={handleLogoutAll}
              >
                {isLoggingOutAll ? <Spinner className="w-4 h-4" /> : <LogOut className="w-4 h-4" />}
                Log out of all devices
              </ConfirmButton>
            </CardContent>
          </Card>
        </TabsContent>

        {/* API KEYS TAB */}
        <TabsContent value="apikeys" className="space-y-6 mt-6">
          <Card>
            <CardHeader>
              <CardTitle>System API Key</CardTitle>
              <CardDescription>
                Your unique API key is used to authenticate external systems (like your E-commerce store or website) with the RAG backend.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-6">
              
              <div className="space-y-2">
                <Label>Your API Key</Label>
                <div className="flex gap-2">
                  <div className="relative flex-1 max-w-md">
                    <Input 
                      aria-label="API key"
                      type={showApiKey ? "text" : "password"} 
                      value={user?.api_key || "No key generated"} 
                      readOnly
                      className="pr-10 font-mono text-sm"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      className="absolute right-0 top-0 h-full px-3 text-muted-foreground hover:text-foreground"
                      aria-label={showApiKey ? "Hide API key" : "Show API key"}
                      onClick={() => setShowApiKey(!showApiKey)}
                    >
                      {showApiKey ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </Button>
                  </div>
                  <Button
                    variant="outline"
                    className="shrink-0 gap-2"
                    disabled={!user?.api_key}
                    onClick={() => user?.api_key && copyToClipboard(user.api_key, "API key")}
                  >
                    <Copy className="w-4 h-4" />
                    Copy
                  </Button>
                </div>
                <p className="text-xs text-muted-foreground mt-2">
                  Used by the connector of your store and by the chatbot and search widgets.
                </p>
              </div>

              <div className="pt-4 border-t border-border">
                <h3 className="font-medium mb-2">Regenerate API Key</h3>
                <p className="text-sm text-muted-foreground mb-4">
                  If you suspect your API key has been compromised, you can generate a new one. 
                  <span className="font-semibold text-destructive ml-1">
                    Warning: Old integrations will stop working immediately.
                  </span>
                </p>
                <ConfirmButton
                  variant="outline"
                  disabled={isRegeneratingKey}
                  title="Regenerate the API key?"
                  description="The current key stops working immediately. The sync of your store and the widgets will fail until you update the key in both."
                  confirmLabel="Regenerate"
                  onConfirm={handleRegenerateApiKey}
                >
                  {isRegeneratingKey ? <Spinner className="w-4 h-4" /> : <RefreshCw className="w-4 h-4" />}
                  Regenerate Key
                </ConfirmButton>
              </div>

            </CardContent>
          </Card>
        </TabsContent>

      </Tabs>
    </div>
  )
}
