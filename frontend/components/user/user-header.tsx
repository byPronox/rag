"use client"

import { Menu, Store } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectTrigger, SelectValue } from "@/components/ui/select"
import { useAuth } from "@/lib/auth-context"
import { useCompany } from "@/lib/company-context"

interface UserHeaderProps {
  onMenuClick?: () => void
}

export function UserHeader({ onMenuClick }: UserHeaderProps) {
  const { user } = useAuth()
  const { companies, activeCompany, setActiveCompanyId, isLoadingCompanies } = useCompany()

  const getInitials = (email: string) => {
    return email.substring(0, 2).toUpperCase()
  }

  // Agrupamos las compañías por plataforma (ej. { odoo: [comp1, comp2], shopify: [comp3] })
  const groupedCompanies = companies.reduce((groups, company) => {
    const plat = company.platform.toUpperCase()
    if (!groups[plat]) groups[plat] = []
    groups[plat].push(company)
    return groups
  }, {} as Record<string, typeof companies>)

  return (
    <header className="sticky top-0 z-40 flex h-16 items-center justify-between border-b border-border bg-card px-4 sm:px-6">
      <div className="flex items-center gap-4 md:gap-6">
        {/* Mobile menu button */}
        <Button
          variant="ghost"
          size="icon"
          className="md:hidden"
          aria-label="Open menu"
          onClick={onMenuClick}
        >
          <Menu className="h-5 w-5" />
        </Button>
        
        {/* EL SELECTOR GLOBAL DE COMPAÑÍAS */}
        <div className="flex items-center gap-2">
          <Store className="h-4 w-4 text-muted-foreground hidden sm:block" />
          <Select 
            disabled={isLoadingCompanies || companies.length === 0} 
            value={activeCompany?.company_id || ""} 
            onValueChange={setActiveCompanyId}
          >
            <SelectTrigger aria-label="Active company" className="w-[180px] sm:w-[280px] h-9 bg-muted/30 border-border">
              <SelectValue placeholder={isLoadingCompanies ? "Loading..." : "No companies yet"} />
            </SelectTrigger>
            <SelectContent>
              {Object.entries(groupedCompanies).map(([platform, platCompanies]) => (
                  <SelectGroup key={platform}>
                    <SelectLabel className="text-xs font-bold text-muted-foreground tracking-wider uppercase">
                      Platform: {platform}
                    </SelectLabel>
                    {platCompanies.map((c) => (
                      <SelectItem key={c.company_id} value={c.company_id} className="cursor-pointer">
                        {c.name}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {/* Avatar */}
        <Avatar className="h-8 w-8 border border-border ml-2">
          <AvatarFallback className="bg-primary text-primary-foreground text-xs font-medium">
            {user?.email ? getInitials(user.email) : "US"}
          </AvatarFallback>
        </Avatar>
      </div>
    </header>
  )
}