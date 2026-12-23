import { toast } from "sonner"

export async function copyToClipboard(text: string, name: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success(`${name} copied to the clipboard.`)
  } catch {
    toast.error("Your browser blocked the clipboard. Select the text and copy it manually.")
  }
}
