"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import { Key, RefreshCw, Store } from "lucide-react"
import { Notice } from "@/components/panel/notice"
import { Button } from "@/components/ui/button"
import { Skeleton } from "@/components/ui/skeleton"
import { useCompany } from "@/lib/company-context"

const SETTINGS_PATH = "/dashboard/settings"

// Sin compañías sincronizadas no hay nada que configurar: solo queda disponible Settings (API key y contraseña)
export function CompanyGate({ children }: { children: React.ReactNode }) {
  const pathname = usePathname()
  const { activeCompany, isLoadingCompanies, companiesError, reloadCompanies } = useCompany()

  if (pathname === SETTINGS_PATH) return children

  if (activeCompany) return <div key={activeCompany.company_id}>{children}</div>

  if (isLoadingCompanies) {
    return (
      <div className="max-w-7xl mx-auto space-y-6">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-96 w-full" />
      </div>
    )
  }

  if (companiesError) {
    return (
      <div className="max-w-7xl mx-auto">
        <Notice onRetry={reloadCompanies}>{companiesError}</Notice>
      </div>
    )
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-[60vh] text-center gap-4">
      <div className="w-16 h-16 bg-muted rounded-full flex items-center justify-center">
        <Store className="w-8 h-8 text-muted-foreground" />
      </div>
      <h1 className="text-xl font-semibold text-foreground">Connect your store first</h1>
      <p className="text-muted-foreground max-w-md">
        There are no synced companies in your account yet. Copy your API key, paste it in the settings of the
        connector of your store and run the first sync. Your companies will appear here.
      </p>
      <div className="flex flex-wrap justify-center gap-3">
        <Button asChild className="gap-2">
          <Link href={`${SETTINGS_PATH}#api-key`}>
            <Key className="w-4 h-4" />
            Get API Key
          </Link>
        </Button>
        <Button variant="outline" className="gap-2" onClick={reloadCompanies}>
          <RefreshCw className="w-4 h-4" />
          Check again
        </Button>
      </div>
    </div>
  )
}
