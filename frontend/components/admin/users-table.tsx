"use client"

import { UserActionsMenu } from "@/components/admin/user-actions-menu"
import type { AdminUser } from "@/lib/api"
import { useAuth } from "@/lib/auth-context"

interface UsersTableProps {
  users: AdminUser[]
  onChanged: () => void
  compact?: boolean
}

export function UsersTable({ users, onChanged, compact = false }: UsersTableProps) {
  const { user: currentUser } = useAuth()

  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead className="bg-muted/50 border-y border-border">
          <tr>
            <th className="px-6 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
              User
            </th>
            <th className="px-4 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
              Role
            </th>
            {!compact && (
              <>
                <th className="px-4 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider whitespace-nowrap">
                  LLM Model
                </th>
                <th className="px-4 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
                  Platform
                </th>
              </>
            )}
            <th className="px-4 py-3 text-left text-xs font-medium text-muted-foreground uppercase tracking-wider">
              Status
            </th>
            <th className="px-4 py-3 text-right text-xs font-medium text-muted-foreground uppercase tracking-wider">
              Actions
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {users.map((user) => (
            <tr key={user.id} className="hover:bg-muted/50 transition-colors">
              <td className="px-6 py-4">
                <div className="font-medium text-foreground">{user.email}</div>
              </td>
              <td className="px-4 py-4">
                <span
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                    user.role === "admin"
                      ? "bg-primary/10 text-primary"
                      : "bg-muted text-muted-foreground"
                  }`}
                >
                  {user.role === "admin" ? "Admin" : "User"}
                </span>
              </td>
              {!compact && (
                <>
                  <td className="px-4 py-4 text-sm text-foreground whitespace-nowrap">
                    {user.llm_models.length > 0
                      ? user.llm_models.map((model) => <div key={model}>{model}</div>)
                      : "—"}
                  </td>
                  <td className="px-4 py-4 whitespace-nowrap">
                    <div className="text-sm text-foreground">{user.platform ?? "—"}</div>
                    {user.platform && (
                      <div className="text-xs text-muted-foreground">
                        {user.connected_companies} {user.connected_companies === 1 ? "company" : "companies"}
                      </div>
                    )}
                  </td>
                </>
              )}
              <td className="px-4 py-4">
                <span
                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                    user.is_active ? "bg-green-100 text-green-700" : "bg-red-100 text-red-700"
                  }`}
                >
                  {user.is_active ? "Active" : "Inactive"}
                </span>
              </td>
              <td className="px-4 py-4 text-right">
                <UserActionsMenu user={user} isSelf={user.id === currentUser?.id} onChanged={onChanged} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
