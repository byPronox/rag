"use client"

import { useState } from "react"
import { CheckCircle2, Copy, Key, LockKeyhole, MoreVertical, UserCheck, UserX } from "lucide-react"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  deactivateUser,
  reactivateUser,
  regenerateUserApiKey,
  resetUserPassword,
  type AdminUser,
} from "@/lib/api"

type Action = "key" | "password" | "status"

interface ActionDialogProps {
  user: AdminUser
  onClose: () => void
}

function ErrorMessage({ text }: { text: string }) {
  return text ? <div className="text-sm text-red-500 bg-red-100 p-2 rounded">{text}</div> : null
}

function useAction() {
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState("")

  const run = async (action: () => Promise<void>) => {
    setIsRunning(true)
    setError("")
    try {
      await action()
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Please try again.")
    } finally {
      setIsRunning(false)
    }
  }

  return { isRunning, error, setError, run }
}

function RegenerateKeyDialog({ user, onClose }: ActionDialogProps) {
  const [newKey, setNewKey] = useState("")
  const [copied, setCopied] = useState(false)
  const { isRunning, error, run } = useAction()

  const handleCopy = () => {
    navigator.clipboard.writeText(newKey)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{newKey ? "New API Key Generated" : "Regenerate Key"}</DialogTitle>
          <DialogDescription>
            {newKey
              ? `Copy this key and update it in the ${user.platform} connector and in the store widget.`
              : `The current key of ${user.email} will stop working immediately. The store will not sync until the new key is configured.`}
          </DialogDescription>
        </DialogHeader>
        <ErrorMessage text={error} />
        {newKey && (
          <div className="flex items-center gap-2">
            <Input aria-label="API Key" value={newKey} readOnly className="font-mono text-sm bg-muted" />
            <Button type="button" size="icon" aria-label="Copy" onClick={handleCopy}>
              {copied ? <CheckCircle2 className="h-4 w-4" /> : <Copy className="h-4 w-4" />}
            </Button>
          </div>
        )}
        <DialogFooter>
          <Button variant="outline" onClick={onClose} disabled={isRunning}>
            {newKey ? "Close" : "Cancel"}
          </Button>
          {!newKey && (
            <Button
              disabled={isRunning}
              onClick={() => run(async () => setNewKey((await regenerateUserApiKey(user.id)).api_key))}
            >
              {isRunning ? "Generating..." : "Regenerate Key"}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

function ChangePasswordDialog({ user, onClose }: ActionDialogProps) {
  const [password, setPassword] = useState("")
  const [confirmation, setConfirmation] = useState("")
  const [isDone, setIsDone] = useState(false)
  const { isRunning, error, setError, run } = useAction()

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (password !== confirmation) {
      setError("Passwords do not match.")
      return
    }
    run(async () => {
      await resetUserPassword(user.id, password)
      setIsDone(true)
    })
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>{isDone ? "Password Updated" : "Change Password"}</DialogTitle>
          <DialogDescription>
            {isDone
              ? `Share the new password with ${user.email}. Any other open session was closed.`
              : `Set a new password for ${user.email}.`}
          </DialogDescription>
        </DialogHeader>
        {isDone ? (
          <DialogFooter>
            <Button onClick={onClose}>Close</Button>
          </DialogFooter>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <ErrorMessage text={error} />
            <div className="space-y-2">
              <Label htmlFor="new-password">New Password</Label>
              <Input
                id="new-password"
                type="password"
                placeholder="At least 8 characters"
                autoComplete="new-password"
                minLength={8}
                maxLength={72}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="confirm-password">Confirm New Password</Label>
              <Input
                id="confirm-password"
                type="password"
                autoComplete="new-password"
                minLength={8}
                maxLength={72}
                value={confirmation}
                onChange={(e) => setConfirmation(e.target.value)}
                required
              />
            </div>
            <DialogFooter>
              <Button type="button" variant="outline" onClick={onClose} disabled={isRunning}>
                Cancel
              </Button>
              <Button type="submit" disabled={isRunning}>
                {isRunning ? "Saving..." : "Change Password"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

function ChangeStatusDialog({ user, onClose, onChanged }: ActionDialogProps & { onChanged: () => void }) {
  const { isRunning, error, run } = useAction()
  const title = user.is_active ? "Deactivate User" : "Reactivate User"

  const handleConfirm = () =>
    run(async () => {
      await (user.is_active ? deactivateUser(user.id) : reactivateUser(user.id))
      onClose()
      onChanged()
    })

  return (
    <AlertDialog open onOpenChange={(open) => !open && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>
            {user.is_active
              ? `${user.email} will be signed out and will lose access. The store assistant and sync will stop. No data is deleted, and you can reactivate the account later.`
              : `${user.email} will be able to sign in again, and the store assistant and sync will resume. Run a full resync from the store to recover changes made while the account was inactive.`}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <ErrorMessage text={error} />
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isRunning}>Cancel</AlertDialogCancel>
          <Button variant={user.is_active ? "destructive" : "default"} onClick={handleConfirm} disabled={isRunning}>
            {isRunning ? "Saving..." : title}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export function UserActionsMenu({ user, isSelf, onChanged }: {
  user: AdminUser
  isSelf: boolean
  onChanged: () => void
}) {
  const [action, setAction] = useState<Action | null>(null)
  const close = () => setAction(null)

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" aria-label={`Actions for ${user.email}`}>
            <MoreVertical className="h-4 w-4" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          {user.role === "user" && (
            <DropdownMenuItem className="gap-2 cursor-pointer" onSelect={() => setAction("key")}>
              <Key className="h-4 w-4 text-blue-600" />
              Regenerate Key
            </DropdownMenuItem>
          )}
          <DropdownMenuItem className="gap-2 cursor-pointer" onSelect={() => setAction("password")}>
            <LockKeyhole className="h-4 w-4 text-blue-600" />
            Change Password
          </DropdownMenuItem>
          {!isSelf && (
            <>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                variant={user.is_active ? "destructive" : "default"}
                className="gap-2 cursor-pointer"
                onSelect={() => setAction("status")}
              >
                {user.is_active ? <UserX className="h-4 w-4" /> : <UserCheck className="h-4 w-4" />}
                {user.is_active ? "Deactivate User" : "Reactivate User"}
              </DropdownMenuItem>
            </>
          )}
        </DropdownMenuContent>
      </DropdownMenu>

      {action === "key" && <RegenerateKeyDialog user={user} onClose={close} />}
      {action === "password" && <ChangePasswordDialog user={user} onClose={close} />}
      {action === "status" && <ChangeStatusDialog user={user} onClose={close} onChanged={onChanged} />}
    </>
  )
}
