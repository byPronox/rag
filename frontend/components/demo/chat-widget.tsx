"use client"

import { useState, useEffect, useRef } from "react"
import {
  Bot, MessageSquare, Sparkles, Store, User as UserIcon, Send, X, Lock,
  ArrowLeft, ChevronRight, ExternalLink, ShoppingBag, CheckCircle2, XCircle, SquarePen, Reply, ArrowDown,
} from "lucide-react"
import { useAuth } from "@/lib/auth-context"
import { useCompany } from "@/lib/company-context"
import { getCompanyConfig, sendRagMessage, trackProductClick, RagProduct } from "@/lib/api"
import { RichText } from "@/lib/rich-text"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import Link from "next/link"

const ICONS = { Bot, MessageSquare, Sparkles, Store }

interface Message {
  id: string
  text: string
  isUser: boolean
  products?: RagProduct[] // tarjetas que van después de `text`
  after?: string          // texto que sigue a las tarjetas
  quote?: RagProduct      // producto al que responde el cliente
}

// Textos nuevos según el idioma del navegador (el resto del widget conserva sus textos)
const LABELS = {
  es: { viewProduct: "Ver producto", back: "Volver", inStock: "Disponible", outOfStock: "Agotado", newChat: "Nuevo chat",
        reply: "Responder", ask: "Preguntar", cancel: "Cancelar", askAbout: "Pregunta por este producto...",
        scrollDown: "Ir al final",
        connectionError: "No pude conectarme con el asistente. Intenta de nuevo en un momento." },
  en: { viewProduct: "View product", back: "Back", inStock: "Available", outOfStock: "Out of stock", newChat: "New chat",
        reply: "Reply", ask: "Ask", cancel: "Cancel", askAbout: "Ask about this product...",
        scrollDown: "Scroll to bottom",
        connectionError: "I couldn't reach the assistant. Please try again in a moment." },
}

function getLabels() {
  if (typeof navigator !== "undefined" && navigator.language?.toLowerCase().startsWith("es")) return LABELS.es
  return LABELS.en
}

function formatPrice(price: number, currency?: string | null) {
  try {
    if (currency) {
      return new Intl.NumberFormat(undefined, {
        style: "currency", currency, maximumFractionDigits: currency === "COP" ? 0 : 2,
      }).format(price)
    }
  } catch {
    // moneda desconocida: se muestra el número tal cual
  }
  return `${price.toFixed(2)} ${currency || ""}`.trim()
}

// La conversación sobrevive a la navegación dentro de la misma pestaña
const storageKey = (companyId: string, kind: "session" | "messages") => `rag_demo_${kind}_${companyId}`

function readStorage<T>(key: string): T | null {
  try {
    const raw = sessionStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : null
  } catch {
    return null
  }
}

// Distancia al final (px) desde la que aparece el botón para bajar
const NEAR_BOTTOM = 80

const createSessionId = () => `web_demo_${Date.now()}`

function writeStorage(key: string, value: unknown) {
  try {
    sessionStorage.setItem(key, typeof value === "string" ? value : JSON.stringify(value))
  } catch {
    // almacenamiento lleno o bloqueado: el chat sigue funcionando sin persistencia
  }
}

function ProductThumb({ product, size }: { product: RagProduct; size: "sm" | "lg" }) {
  const [failed, setFailed] = useState(false)
  const src = size === "sm" ? product.image_128_url || product.image_url : product.image_url || product.image_128_url
  if (!src || failed) {
    return <ShoppingBag className={size === "sm" ? "w-5 h-5 text-muted-foreground/50" : "w-12 h-12 text-muted-foreground/40"} />
  }
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={product.name} onError={() => setFailed(true)}
              className={size === "sm" ? "w-full h-full object-cover" : "w-full h-full object-contain"} />
}

function ProductList({ products, color, onSelect, onReply, labels }: {
  products: RagProduct[]; color: string; onSelect: (p: RagProduct) => void; onReply: (p: RagProduct) => void
  labels: typeof LABELS.es
}) {
  return (
    <div className="my-2 flex flex-col gap-1.5">
      {products.map(product => (
        <div key={product.variant_id} className="flex items-center gap-1 -ml-2">
          <button
            onClick={() => onReply(product)}
            title={labels.reply}
            aria-label={`${labels.reply}: ${product.name}`}
            className="p-1.5 rounded-full text-muted-foreground hover:text-foreground hover:bg-muted transition-colors flex-shrink-0"
          >
            <Reply className="w-4 h-4" />
          </button>
          <button
            onClick={() => onSelect(product)}
            className="group flex items-center gap-2.5 flex-1 min-w-0 text-left p-1.5 rounded-xl border border-border bg-muted/30 hover:bg-muted/60 transition-colors"
          >
            <div className="w-10 h-10 rounded-lg bg-muted border border-border flex items-center justify-center overflow-hidden flex-shrink-0">
              <ProductThumb product={product} size="sm" />
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-medium truncate text-foreground">{product.name}</p>
              <div className="flex items-center gap-1.5">
                <span className="text-xs font-semibold" style={{ color }}>{formatPrice(product.price, product.currency)}</span>
                {!product.in_stock && (
                  <span className="text-[10px] px-1.5 rounded bg-muted text-muted-foreground whitespace-nowrap">{labels.outOfStock}</span>
                )}
              </div>
            </div>
            <ChevronRight className="w-4 h-4 text-muted-foreground group-hover:translate-x-0.5 transition-transform flex-shrink-0" />
          </button>
        </div>
      ))}
    </div>
  )
}

function ProductDetail({ product, color, onClose, onReply, onOpen, labels }: {
  product: RagProduct; color: string; onClose: () => void; onReply: (p: RagProduct) => void
  onOpen: (p: RagProduct) => void; labels: typeof LABELS.es
}) {
  return (
    <div className="absolute inset-0 z-20 bg-background flex flex-col animate-in fade-in zoom-in-95 duration-200">
      <div className="p-4 flex justify-between items-center text-white shadow-sm" style={{ backgroundColor: color }}>
        <button onClick={onClose} className="flex items-center gap-1.5 text-sm font-medium hover:bg-white/20 px-2 py-1 -ml-2 rounded-md transition-colors">
          <ArrowLeft className="w-4 h-4" /> {labels.back}
        </button>
        <button onClick={onClose} className="hover:bg-white/20 p-1 rounded-md transition-colors"><X className="w-5 h-5" /></button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        <div className="w-full aspect-square max-h-56 rounded-xl bg-muted/40 border border-border flex items-center justify-center overflow-hidden">
          <ProductThumb product={product} size="lg" />
        </div>
        <div className="flex items-start justify-between gap-2">
          <h3 className="font-semibold text-base text-foreground leading-snug">{product.name}</h3>
          {product.category && (
            <span className="text-[10px] uppercase tracking-wide px-2 py-0.5 rounded bg-muted text-muted-foreground flex-shrink-0">
              {product.category}
            </span>
          )}
        </div>
        <div className="flex items-center justify-between">
          <span className="text-lg font-bold" style={{ color }}>{formatPrice(product.price, product.currency)}</span>
          <span className={`flex items-center gap-1 text-xs font-medium ${product.in_stock ? "text-emerald-600" : "text-muted-foreground"}`}>
            {product.in_stock ? <CheckCircle2 className="w-3.5 h-3.5" /> : <XCircle className="w-3.5 h-3.5" />}
            {product.in_stock ? labels.inStock : labels.outOfStock}
          </span>
        </div>
        {product.description && (
          <p className="text-sm text-muted-foreground leading-relaxed whitespace-pre-line">{product.description}</p>
        )}
      </div>

      <div className="p-3 border-t border-border bg-background flex gap-2">
        <Button variant="outline" onClick={() => onReply(product)} className="flex-1 rounded-full h-10 gap-2">
          <Reply className="w-4 h-4" /> {labels.ask}
        </Button>
        {product.url ? (
          <a
            href={product.url}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-1"
            onClick={() => onOpen(product)}
            onAuxClick={(event) => event.button === 1 && onOpen(product)}
          >
            <Button className="w-full rounded-full h-10 text-white shadow-md gap-2" style={{ backgroundColor: color }}>
              {labels.viewProduct} <ExternalLink className="w-4 h-4" />
            </Button>
          </a>
        ) : (
          <Button disabled className="flex-1 rounded-full h-10" style={{ backgroundColor: color }}>{labels.viewProduct}</Button>
        )}
      </div>
    </div>
  )
}

export function ChatWidget() {
  // AHORA EXTRAEMOS EL USUARIO COMPLETO (que contiene user.api_key gracias a tu endpoint /me)
  const { isAuthenticated, user } = useAuth()
  const { activeCompany } = useCompany()

  const [isOpen, setIsOpen] = useState(false)
  const [input, setInput] = useState("")
  const [messages, setMessages] = useState<Message[]>([])
  const [isTyping, setIsTyping] = useState(false)
  const [selectedProduct, setSelectedProduct] = useState<RagProduct | null>(null)
  const [quotedProduct, setQuotedProduct] = useState<RagProduct | null>(null)
  const [loadedCompanyId, setLoadedCompanyId] = useState<string | null>(null)
  const sessionIdRef = useRef(createSessionId())
  const inputRef = useRef<HTMLInputElement>(null)
  const [labels, setLabels] = useState(LABELS.en)
  const messagesRef = useRef<HTMLDivElement>(null)
  const scrollTimer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const [showScrollDown, setShowScrollDown] = useState(false)

  const [config, setConfig] = useState({
    color: "#8b5cf6",
    welcome: "Hello! How can I help you find the perfect product today?",
    icon: "Bot"
  })

  useEffect(() => setLabels(getLabels()), [])

  const scrollToBottom = (behavior: ScrollBehavior) => {
    messagesRef.current?.scrollTo({ top: messagesRef.current.scrollHeight, behavior })
  }

  // Se espera a que termine el desplazamiento para que el botón no parpadee al llegar un mensaje
  const handleScroll = () => {
    const isFar = () => {
      const area = messagesRef.current
      return !!area && area.scrollHeight - area.scrollTop - area.clientHeight > NEAR_BOTTOM
    }
    clearTimeout(scrollTimer.current)
    if (isFar()) scrollTimer.current = setTimeout(() => setShowScrollDown(isFar()), 150)
    else setShowScrollDown(false)
  }

  useEffect(() => {
    let isCurrent = true
    setSelectedProduct(null)
    setQuotedProduct(null)
    setIsTyping(false)
    if (isAuthenticated && activeCompany) {
      const companyId = activeCompany.company_id
      // Misma sesión y mensajes al volver a esta compañía en la pestaña
      const savedSession = readStorage<string>(storageKey(companyId, "session"))
      const session = savedSession || createSessionId()
      writeStorage(storageKey(companyId, "session"), JSON.stringify(session))
      sessionIdRef.current = session
      const savedMessages = readStorage<Message[]>(storageKey(companyId, "messages"))
      setMessages(savedMessages ?? [])
      setLoadedCompanyId(companyId)

      getCompanyConfig(companyId).then(data => {
        if (data && isCurrent) {
          setConfig(prev => ({
            ...prev,
            color: data.theme_color || prev.color,
            welcome: data.welcome_message || prev.welcome,
            icon: data.chat_icon || prev.icon
          }))
          if (!savedMessages?.length) {
            setMessages(prev => prev.length
              ? prev
              : [{ id: 'welcome', text: data.welcome_message || config.welcome, isUser: false }])
          }
        }
      }).catch(console.error)
    } else {
      setLoadedCompanyId(null)
      setMessages([{
        id: 'welcome',
        text: "Hello! To access full AI chat features and search real catalogs, please contact us for access or log in to your account.",
        isUser: false
      }])
      setConfig(prev => ({ ...prev, color: "#8b5cf6", icon: "Bot" }))
    }
    return () => { isCurrent = false }
  }, [activeCompany, isAuthenticated])

  useEffect(() => {
    if (isAuthenticated && activeCompany && loadedCompanyId === activeCompany.company_id && messages.length) {
      writeStorage(storageKey(loadedCompanyId, "messages"), messages)
    }
  }, [messages, loadedCompanyId, activeCompany, isAuthenticated])

  useEffect(() => {
    scrollToBottom("smooth")
  }, [messages, isTyping])

  // Al abrir el chat se ve lo último de la conversación
  useEffect(() => {
    if (isOpen) scrollToBottom("auto")
    return () => clearTimeout(scrollTimer.current)
  }, [isOpen])

  const SelectedIcon = ICONS[config.icon as keyof typeof ICONS] || Bot

  const canStartNewChat = isAuthenticated && !!activeCompany && messages.some(msg => msg.isUser)

  const startNewChat = () => {
    if (!activeCompany) return
    const session = createSessionId()
    sessionIdRef.current = session
    writeStorage(storageKey(activeCompany.company_id, "session"), JSON.stringify(session))
    setMessages([{ id: 'welcome', text: config.welcome, isUser: false }])
    setSelectedProduct(null)
    setQuotedProduct(null)
    setIsTyping(false)
    setInput("")
    inputRef.current?.focus()
  }

  const replyToProduct = (product: RagProduct) => {
    setSelectedProduct(null)
    setQuotedProduct(product)
    inputRef.current?.focus()
  }

  const openInStore = (product: RagProduct) => {
    if (!activeCompany) return
    trackProductClick({
      company_id: activeCompany.company_id,
      variant_id: product.variant_id,
      source: "chat",
      session_id: sessionIdRef.current,
    }, (user as any)?.api_key)
  }

  const handleSend = async () => {
    if (!input.trim() || !isAuthenticated || !activeCompany || isTyping) return
    const text = input.trim()
    const session = sessionIdRef.current
    const quote = quotedProduct ?? undefined
    setInput("")
    setQuotedProduct(null)

    setMessages(prev => [...prev, { id: Date.now().toString(), text, isUser: true, quote }])
    setIsTyping(true)

    // VALIDACIÓN CRÍTICA: Aseguramos que tenemos la llave antes de llamar al Microservicio 3
    // Como TypeScript a veces no detecta campos nuevos rápido, usamos un cast defensivo.
    const userApiKey = (user as any)?.api_key;

    if (!userApiKey) {
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        text: "Your API key was not found. Please sign out and sign in again.",
        isUser: false
      }])
      setIsTyping(false)
      return;
    }

    try {
      // Llamada real usando la llave del usuario actual (Admin o Tenant)
      const data = await sendRagMessage(
        {
          message: text,
          session_id: session,
          company_id: activeCompany.company_id,
          reply_to_variant_id: quote?.variant_id
        },
        userApiKey // <--- LA MAGIA OCURRE AQUÍ
      )

      if (sessionIdRef.current !== session) return
      const products = data.products_referenced || []
      // Con tarjetas se usa el texto separado; sin tarjetas, el texto completo de siempre
      const before = products.length ? (data.reply_before ?? data.reply) : (data.reply || data.answer)
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        text: before || "Sorry, error.",
        isUser: false,
        products,
        after: products.length ? data.reply_after : undefined,
      }])
    } catch (e) {
      if (sessionIdRef.current !== session) return
      setMessages(prev => [...prev, { id: Date.now().toString(), text: labels.connectionError, isUser: false }])
    } finally {
      if (sessionIdRef.current === session) setIsTyping(false)
    }
  }

  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col items-end">
      {isOpen && (
        <div className="relative w-[350px] h-[550px] bg-background border border-border rounded-2xl shadow-2xl flex flex-col overflow-hidden mb-4 animate-in slide-in-from-bottom-5">
          <div className="p-4 flex justify-between items-center text-white shadow-sm" style={{ backgroundColor: config.color }}>
            <div className="flex items-center gap-2 min-w-0">
              <SelectedIcon className="w-5 h-5 flex-shrink-0" />
              <span className="font-semibold text-sm truncate">
                {isAuthenticated && activeCompany ? `${activeCompany.name} AI` : "Demo Assistant"}
              </span>
            </div>
            <div className="flex items-center gap-1 flex-shrink-0">
              {canStartNewChat && (
                <button onClick={startNewChat} title={labels.newChat} aria-label={labels.newChat} className="hover:bg-white/20 p-1 rounded-md transition-colors">
                  <SquarePen className="w-5 h-5" />
                </button>
              )}
              <button onClick={() => setIsOpen(false)} className="hover:bg-white/20 p-1 rounded-md transition-colors"><X className="w-5 h-5" /></button>
            </div>
          </div>

          <div className="relative flex-1 min-h-0">
            <div ref={messagesRef} onScroll={handleScroll} className="h-full overflow-y-auto p-4 space-y-4 bg-muted/10">
              {messages.map(msg => {
                const hasProducts = !msg.isUser && !!msg.products?.length
                return (
                  <div key={msg.id} className={`flex gap-3 ${msg.isUser ? 'flex-row-reverse' : ''}`}>
                    <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 text-white" style={{ backgroundColor: config.color }}>
                      {msg.isUser ? <UserIcon className="w-4 h-4" /> : <SelectedIcon className="w-4 h-4" />}
                    </div>
                    <div className={`px-4 py-2 text-sm shadow-sm whitespace-pre-line ${hasProducts ? 'flex-1 min-w-0' : 'max-w-[75%]'} ${msg.isUser ? 'text-white rounded-2xl rounded-tr-sm' : 'bg-background border border-border text-foreground rounded-2xl rounded-tl-sm'}`} style={msg.isUser ? { backgroundColor: config.color } : {}}>
                      {msg.quote && (
                        <div className="flex items-center gap-2 mb-1.5 -mx-1.5 p-1.5 rounded-lg bg-white/20 border-l-2 border-white/80 text-xs">
                          <Reply className="w-3.5 h-3.5 flex-shrink-0" />
                          <span className="line-clamp-2">{msg.quote.name}</span>
                        </div>
                      )}
                      {msg.isUser ? msg.text : <RichText text={msg.text} color={config.color} />}
                      {hasProducts && (
                        <ProductList products={msg.products!} color={config.color} onSelect={setSelectedProduct} onReply={replyToProduct} labels={labels} />
                      )}
                      {hasProducts && msg.after && <RichText text={msg.after} color={config.color} />}
                    </div>
                  </div>
                )
              })}
              {isTyping && (
                <div className="flex gap-3">
                  <div className="w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 text-white" style={{ backgroundColor: config.color }}><SelectedIcon className="w-4 h-4" /></div>
                  <div className="bg-background border border-border px-4 py-3 rounded-2xl rounded-tl-sm flex gap-1">
                    <div className="w-1.5 h-1.5 bg-muted-foreground/50 rounded-full animate-bounce" />
                    <div className="w-1.5 h-1.5 bg-muted-foreground/50 rounded-full animate-bounce" style={{ animationDelay: '0.2s' }} />
                    <div className="w-1.5 h-1.5 bg-muted-foreground/50 rounded-full animate-bounce" style={{ animationDelay: '0.4s' }} />
                  </div>
                </div>
              )}
            </div>
            {showScrollDown && (
              <button
                onClick={() => scrollToBottom("smooth")}
                title={labels.scrollDown}
                aria-label={labels.scrollDown}
                className="absolute bottom-3 right-4 w-9 h-9 rounded-full bg-background border border-border shadow-md flex items-center justify-center hover:bg-muted transition-colors animate-in fade-in zoom-in-95"
                style={{ color: config.color }}
              >
                <ArrowDown className="w-4 h-4" />
              </button>
            )}
          </div>

          <div className="p-3 border-t border-border bg-background">
            {quotedProduct && (
              <div className="flex items-center gap-2 mb-2 p-1.5 rounded-lg bg-muted/50 border-l-4" style={{ borderColor: config.color }}>
                <div className="w-9 h-9 rounded-md bg-muted flex items-center justify-center overflow-hidden flex-shrink-0">
                  <ProductThumb key={quotedProduct.variant_id} product={quotedProduct} size="sm" />
                </div>
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium truncate text-foreground">{quotedProduct.name}</p>
                  <p className="text-xs" style={{ color: config.color }}>{formatPrice(quotedProduct.price, quotedProduct.currency)}</p>
                </div>
                <button onClick={() => setQuotedProduct(null)} title={labels.cancel} aria-label={labels.cancel} className="p-1 rounded-md text-muted-foreground hover:bg-muted flex-shrink-0">
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}
            {isAuthenticated ? (
              <div className="flex gap-2">
                <Input
                  ref={inputRef}
                  value={input}
                  onChange={e => setInput(e.target.value)}
                  onKeyDown={e => {
                    if (e.key === 'Enter') handleSend()
                    if (e.key === 'Escape') setQuotedProduct(null)
                  }}
                  placeholder={quotedProduct ? labels.askAbout : "Ask anything..."}
                  className="flex-1 rounded-full text-sm h-10"
                  disabled={!activeCompany}
                />
                <Button onClick={handleSend} disabled={!input.trim() || !activeCompany || isTyping} size="icon" className="h-10 w-10 rounded-full text-white shadow-md hover:scale-105 transition-transform" style={{ backgroundColor: config.color }}>
                  <Send className="w-4 h-4" />
                </Button>
              </div>
            ) : (
              <div className="flex w-full">
                <Link href="/login" className="w-full">
                  <Button className="w-full rounded-full h-10 shadow-sm" style={{ backgroundColor: config.color }}>
                    <Lock className="w-4 h-4 mr-2" /> Log In to Chat
                  </Button>
                </Link>
              </div>
            )}
          </div>

          {selectedProduct && (
            <ProductDetail product={selectedProduct} color={config.color} labels={labels} onReply={replyToProduct} onOpen={openInStore} onClose={() => setSelectedProduct(null)} />
          )}
        </div>
      )}

      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="w-14 h-14 rounded-full shadow-xl flex items-center justify-center text-white hover:scale-110 transition-transform"
          style={{ backgroundColor: config.color }}
        >
          <SelectedIcon className="w-6 h-6" />
        </button>
      )}
    </div>
  )
}
