"use client"

import { Menu } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Avatar, AvatarFallback } from "@/components/ui/avatar"
import { useAuth } from "@/lib/auth-context"

interface AdminHeaderProps {
  title?: string
  onMenuClick?: () => void
}

export function AdminHeader({ title = "RAG Intelligence Admin", onMenuClick }: AdminHeaderProps) {
  const { user } = useAuth()

  const getInitials = (email: string) => {
    return email.substring(0, 2).toUpperCase()
  }

  return (
    <header className="sticky top-0 z-40 flex h-16 items-center justify-between border-b border-border bg-card px-6">
      <div className="flex items-center gap-6">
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
        
        <h2 className="text-lg font-semibold text-foreground hidden md:block">{title}</h2>
        
      </div>

      <div className="flex items-center gap-2">
        {/* Avatar */}
        <Avatar className="h-8 w-8 border border-border">
          <AvatarFallback className="bg-primary text-primary-foreground text-xs font-medium">
            {user?.email ? getInitials(user.email) : "AD"}
          </AvatarFallback>
        </Avatar>
      </div>
    </header>
  )
}
