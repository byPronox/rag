"use client"

import { useEffect, useState } from "react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { getPlatforms, setDefaultPlatform, setPlatformActive, type Platform } from "@/lib/api"

export function PlatformsCard() {
  const [platforms, setPlatforms] = useState<Platform[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState("")

  const loadPlatforms = async () => setPlatforms(await getPlatforms())

  const run = async (action: () => Promise<unknown>) => {
    setIsSaving(true)
    setError("")
    try {
      await action()
      await loadPlatforms()
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update the platform.")
    } finally {
      setIsSaving(false)
    }
  }

  useEffect(() => {
    loadPlatforms()
      .catch((err: Error) => setError(err.message))
      .finally(() => setIsLoading(false))
  }, [])

  return (
    <Card>
      <CardHeader>
        <CardTitle>E-commerce Platforms</CardTitle>
        <CardDescription>
          Choose which platforms can be assigned to new users. Changes are saved immediately and do not affect
          existing accounts.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <div className="text-sm text-red-500 bg-red-100 p-2 rounded">{error}</div>}
        {isLoading ? (
          <Skeleton className="h-16 w-full" />
        ) : (
          <div className="divide-y divide-border rounded-lg border border-border">
            {platforms.map((platform) => (
              <div key={platform.id} className="flex items-center justify-between gap-4 p-4">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-foreground">{platform.name}</span>
                  {platform.is_default && <Badge variant="secondary">Default</Badge>}
                </div>
                <div className="flex items-center gap-4">
                  {platform.is_active && !platform.is_default && (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={isSaving}
                      onClick={() => run(() => setDefaultPlatform(platform.id))}
                    >
                      Set as default
                    </Button>
                  )}
                  <Switch
                    aria-label={`Enable ${platform.name}`}
                    checked={platform.is_active}
                    disabled={isSaving || platform.is_default}
                    onCheckedChange={(checked) => run(() => setPlatformActive(platform.id, checked))}
                  />
                </div>
              </div>
            ))}
          </div>
        )}
        <p className="text-xs text-muted-foreground">
          The default platform cannot be disabled. New platforms appear here once their connector is available.
        </p>
      </CardContent>
    </Card>
  )
}
