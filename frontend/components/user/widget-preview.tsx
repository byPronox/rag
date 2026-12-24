"use client"

import { useEffect, useRef, useState } from "react"
import { Monitor, Smartphone } from "lucide-react"
import { Skeleton } from "@/components/ui/skeleton"
import { getCompanyProducts } from "@/lib/api"
import { useActiveCompany } from "@/lib/company-context"
import type { WidgetConfig } from "@/lib/use-company-config"
import { buildPreviewPage, toPreviewProducts, type WidgetKind } from "@/lib/widget-preview"

const PREVIEW_PRODUCTS = 30
const HEIGHT = 640
const DEVICES = {
  desktop: { label: "Desktop", width: 680, Icon: Monitor },
  mobile: { label: "Mobile", width: 375, Icon: Smartphone },
}

interface WidgetHandle {
  update: (settings: { color: string; icon: string; welcomeMessage: string }) => void
}

interface PreviewWindow extends Window {
  RagSearchWidget?: WidgetHandle
  RagChatWidget?: WidgetHandle
}

const toSettings = (config: WidgetConfig) => ({
  color: config.theme_color,
  icon: config.chat_icon,
  welcomeMessage: config.welcome_message,
})

// Muestra el mismo archivo que se pega en la tienda, con productos del catálogo y los cambios aún sin guardar
export function WidgetPreview({ kind, config, hint }: { kind: WidgetKind; config: WidgetConfig; hint: string }) {
  const { company_id: companyId, name: storeName } = useActiveCompany()
  const [page, setPage] = useState("")
  const [device, setDevice] = useState<keyof typeof DEVICES>("desktop")
  const [scale, setScale] = useState(1)
  const boxRef = useRef<HTMLDivElement>(null)
  const frameRef = useRef<HTMLIFrameElement>(null)
  const configRef = useRef(config)
  const { width } = DEVICES[device]

  const applyConfig = () => {
    const preview = frameRef.current?.contentWindow as PreviewWindow | null | undefined
    const widget = kind === "chat" ? preview?.RagChatWidget : preview?.RagSearchWidget
    widget?.update(toSettings(configRef.current))
  }

  useEffect(() => {
    let isCurrent = true
    getCompanyProducts(companyId, { in_stock: true }, 1, PREVIEW_PRODUCTS)
      .then(({ items }) => items)
      .catch(() => [])
      .then((items) => {
        if (!isCurrent) return
        setPage(buildPreviewPage(kind, {
          storeName, ...toSettings(configRef.current), products: toPreviewProducts(items),
        }))
      })
    return () => { isCurrent = false }
  }, [companyId, storeName, kind])

  useEffect(() => {
    configRef.current = config
    applyConfig()
  })

  useEffect(() => {
    const frame = frameRef.current
    frame?.addEventListener("widget-ready", applyConfig)
    return () => frame?.removeEventListener("widget-ready", applyConfig)
  }, [page])

  useEffect(() => {
    const box = boxRef.current
    if (!box) return
    const observer = new ResizeObserver(() => setScale(Math.min(1, box.clientWidth / width)))
    observer.observe(box)
    return () => observer.disconnect()
  }, [width])

  return (
    <div className="w-full space-y-3">
      <div role="group" aria-label="Preview size" className="flex justify-center gap-2">
        {Object.entries(DEVICES).map(([id, { label, Icon }]) => (
          <button
            key={id}
            type="button"
            aria-pressed={device === id}
            onClick={() => setDevice(id as keyof typeof DEVICES)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md border text-xs font-medium transition-colors ${device === id ? "border-foreground bg-foreground text-background" : "border-border text-muted-foreground hover:bg-muted"}`}
          >
            <Icon className="w-3.5 h-3.5" />
            {label}
          </button>
        ))}
      </div>
      <div ref={boxRef} className="w-full" style={{ height: HEIGHT * scale }}>
        {page ? (
          <div
            className="mx-auto overflow-hidden rounded-xl border border-border shadow-xl"
            style={{ width: width * scale, height: HEIGHT * scale }}
          >
            <iframe
              ref={frameRef}
              title="Widget preview"
              srcDoc={page}
              style={{ width, height: HEIGHT, border: 0, transform: `scale(${scale})`, transformOrigin: "top left" }}
            />
          </div>
        ) : (
          <Skeleton className="w-full h-full" />
        )}
      </div>
      <p className="text-xs text-muted-foreground text-center">{hint}</p>
    </div>
  )
}
