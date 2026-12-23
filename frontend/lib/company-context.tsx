"use client"

import { createContext, useCallback, useContext, useEffect, useState } from "react"
import { getUserCompanies, type Company } from "@/lib/api"
import { useAuth } from "@/lib/auth-context"

interface CompanyContextType {
  companies: Company[]
  activeCompany: Company | null
  isLoadingCompanies: boolean
  companiesError: string
  setActiveCompanyId: (id: string) => void
  reloadCompanies: () => Promise<void>
}

const CompanyContext = createContext<CompanyContextType | undefined>(undefined)

const storageKey = (userId: number) => `rag_active_company_${userId}`

export function CompanyProvider({ children }: { children: React.ReactNode }) {
  const userId = useAuth().user?.id
  const [companies, setCompanies] = useState<Company[]>([])
  const [activeCompanyId, setActiveId] = useState<string | null>(null)
  const [isLoadingCompanies, setIsLoadingCompanies] = useState(true)
  const [companiesError, setCompaniesError] = useState("")

  const reloadCompanies = useCallback(async () => {
    if (userId === undefined) {
      setCompanies([])
      return
    }
    setIsLoadingCompanies(true)
    try {
      setCompanies(await getUserCompanies())
      setCompaniesError("")
    } catch (error) {
      setCompaniesError(error instanceof Error ? error.message : "Failed to load your companies.")
    } finally {
      setIsLoadingCompanies(false)
    }
  }, [userId])

  useEffect(() => {
    setActiveId(userId === undefined ? null : localStorage.getItem(storageKey(userId)))
    reloadCompanies()
  }, [userId, reloadCompanies])

  const setActiveCompanyId = (id: string) => {
    if (!id || userId === undefined) return
    setActiveId(id)
    localStorage.setItem(storageKey(userId), id)
  }

  const activeCompany = companies.find((company) => company.company_id === activeCompanyId) ?? companies[0] ?? null

  return (
    <CompanyContext.Provider
      value={{ companies, activeCompany, isLoadingCompanies, companiesError, setActiveCompanyId, reloadCompanies }}
    >
      {children}
    </CompanyContext.Provider>
  )
}

export function useCompany() {
  const context = useContext(CompanyContext)
  if (context === undefined) {
    throw new Error("useCompany must be used within a CompanyProvider")
  }
  return context
}

// Para las páginas que CompanyGate solo muestra cuando ya hay una compañía sincronizada
export function useActiveCompany(): Company {
  const { activeCompany } = useCompany()
  if (!activeCompany) throw new Error("useActiveCompany must be used inside CompanyGate")
  return activeCompany
}
