// API Configuration for Core & RAG Microservices
import type { User } from "./auth-context"

// URL base del API Gateway (Configurada en Vercel)
const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL;

// 1. Apunta al Microservicio 2 (Core)
// Si el Gateway existe, enruta por /core. Si no, usa la conexión directa (Fallback).
export const CORE_API_URL = GATEWAY_URL
  ? `${GATEWAY_URL}/core`
  : (process.env.NEXT_PUBLIC_CORE_API_URL || "http://localhost:8000");

// 2. Apunta al Microservicio 3 (RAG / Chatbot)
// Si el Gateway existe, enruta por /rag. Si no, usa la conexión directa (Fallback).
export const RAG_API_URL = GATEWAY_URL
  ? `${GATEWAY_URL}/rag`
  : (process.env.NEXT_PUBLIC_RAG_API_URL || "http://localhost:8001");

// Auth endpoints -> Usan el Core API (Microservicio 2)
export const AUTH_ENDPOINTS = {
  login: `${CORE_API_URL}/api/v1/auth/login`,
  me: `${CORE_API_URL}/api/v1/auth/me`,
}

// Admin endpoints -> Usan el Core API (Microservicio 2)
export const ADMIN_ENDPOINTS = {
  users: `${CORE_API_URL}/api/v1/admin/users`,
  models: `${CORE_API_URL}/api/v1/admin/models`,
  metrics: `${CORE_API_URL}/api/v1/admin/metrics`,
  overview: `${CORE_API_URL}/api/v1/admin/overview`,
  logs: `${CORE_API_URL}/api/v1/admin/logs`,
  settings: `${CORE_API_URL}/api/v1/admin/settings`,
  platforms: `${CORE_API_URL}/api/v1/admin/platforms`,
}

// User endpoints -> Usan el Core API (Microservicio 2)
export const USER_ENDPOINTS = {
  companies: `${CORE_API_URL}/api/v1/user/companies`,
  config: `${CORE_API_URL}/api/v1/user/config`,
  models: `${CORE_API_URL}/api/v1/user/models`,
  products: `${CORE_API_URL}/api/v1/user/products`,
  dashboardMetrics: `${CORE_API_URL}/api/v1/user/dashboard-metrics`,
  chatHistory: `${CORE_API_URL}/api/v1/user/history/chat`,
  messageHistory: `${CORE_API_URL}/api/v1/user/history/messages`,
  searchHistory: `${CORE_API_URL}/api/v1/user/history/search`,
  settings: {
    password: `${CORE_API_URL}/api/v1/user/settings/password`,
    logoutAll: `${CORE_API_URL}/api/v1/user/settings/logout-all`,
    regenerateApiKey: `${CORE_API_URL}/api/v1/user/settings/api-key/regenerate`
  }
}

// RAG endpoints -> Usan el RAG API (Microservicio 3)
export const RAG_ENDPOINTS = {
  search: `${RAG_API_URL}/api/v1/search/`,
  chat: `${RAG_API_URL}/api/v1/chat/`,
  clicks: `${RAG_API_URL}/api/v1/clicks/`,
}

// ==========================================
// API HELPER FUNCTIONS (Con Cookies Habilitadas)
// ==========================================

export const SESSION_EXPIRED_EVENT = "session-expired"

function getErrorMessage(status: number, detail: unknown): string {
  if (status === 429) return "Too many attempts. Please wait a minute and try again."
  if (typeof detail === "string" && detail) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map(({ loc, msg }: { loc?: unknown[]; msg?: string }) => {
        const field = String(loc?.at(-1) ?? "").replace(/_/g, " ")
        return field ? `${field.charAt(0).toUpperCase()}${field.slice(1)}: ${msg}` : msg
      })
      .join(" ")
  }
  return "Something went wrong. Please try again."
}

async function request<T>(url: string, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, { ...init, credentials: "include" })
  } catch {
    throw new Error("Could not reach the server. If you tried several times, wait a minute and try again.")
  }

  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    const body = await response.json().catch(() => null)
    throw new Error(getErrorMessage(response.status, body?.detail))
  }
  return response.json()
}

function requestJson<T>(method: string, url: string, data?: Record<string, unknown>): Promise<T> {
  return request<T>(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: data ? JSON.stringify(data) : undefined,
  })
}

export async function apiPost<T>(url: string, data: Record<string, unknown>): Promise<T> {
  return requestJson<T>("POST", url, data)
}

export async function apiGet<T>(url: string): Promise<T> {
  return requestJson<T>("GET", url)
}

export async function apiPut<T>(url: string, data: Record<string, unknown>): Promise<T> {
  return requestJson<T>("PUT", url, data)
}

export async function apiDelete<T>(url: string): Promise<T> {
  return requestJson<T>("DELETE", url)
}

export async function apiPostFormData<T>(url: string, formData: FormData): Promise<T> {
  return request<T>(url, { method: "POST", body: formData })
}

// ==========================================
// AUTH FUNCTIONS
// ==========================================

export interface LoginResponse {
  message: string
  user: User
}

export async function login(email: string, password: string): Promise<LoginResponse> {
  const formData = new FormData()
  formData.append("username", email)
  formData.append("password", password)

  return apiPostFormData<LoginResponse>(AUTH_ENDPOINTS.login, formData)
}

// ==========================================
// ADMIN API FUNCTIONS
// ==========================================

export interface AdminUser {
  id: number
  email: string
  role: "admin" | "user"
  is_active: boolean
  platform: string | null
  llm_models: string[]
  connected_companies: number
}

export interface NewUser {
  email: string
  password: string
  role: string
  platform?: string
}

export async function getUsers(): Promise<AdminUser[]> {
  return apiGet<AdminUser[]>(ADMIN_ENDPOINTS.users)
}

export async function createUser(userData: NewUser): Promise<{ message: string }> {
  return apiPost<{ message: string }>(ADMIN_ENDPOINTS.users, { ...userData })
}

export async function resetUserPassword(userId: number, newPassword: string): Promise<{ message: string }> {
  return apiPut<{ message: string }>(`${ADMIN_ENDPOINTS.users}/${userId}/password`, { new_password: newPassword })
}

export async function reactivateUser(userId: number): Promise<{ message: string }> {
  return apiPost<{ message: string }>(`${ADMIN_ENDPOINTS.users}/${userId}/reactivate`, {})
}

export async function deactivateUser(userId: number): Promise<{ message: string }> {
  return apiDelete<{ message: string }>(`${ADMIN_ENDPOINTS.users}/${userId}`)
}

// Platforms
export interface Platform {
  id: string
  name: string
  is_active: boolean
  is_default: boolean
}

export async function getPlatforms(): Promise<Platform[]> {
  return apiGet<Platform[]>(ADMIN_ENDPOINTS.platforms)
}

export async function setPlatformActive(platformId: string, isActive: boolean): Promise<{ message: string }> {
  return apiPut<{ message: string }>(`${ADMIN_ENDPOINTS.platforms}/${platformId}`, { is_active: isActive })
}

export async function setDefaultPlatform(platformId: string): Promise<{ message: string }> {
  return apiPut<{ message: string }>(`${ADMIN_ENDPOINTS.platforms}/${platformId}/default`, {})
}

// Models
export interface AIModel {
  id: string
  name: string
  type: "llm" | "embedding"
  provider: string
  is_active: boolean
}

export async function getModels(isAdmin: boolean = false): Promise<AIModel[]> {
  const url = isAdmin ? ADMIN_ENDPOINTS.models : USER_ENDPOINTS.models;
  return apiGet<AIModel[]>(url);
}

export async function updateModel(modelId: string, data: Partial<AIModel>): Promise<AIModel> {
  return apiPut<AIModel>(`${ADMIN_ENDPOINTS.models}/${modelId}`, data as Record<string, unknown>)
}

export async function syncModels(): Promise<{ message: string }> {
  // Usamos apiPost que ya maneja las cookies, y concatenamos /sync a tu endpoint de modelos
  return apiPost<{ message: string }>(`${ADMIN_ENDPOINTS.models}/sync`, {})
}

// ==========================================
// ADMIN METRICS (Datos Reales)
// ==========================================

export type TimeRange = "24h" | "7d" | "30d" | "90d" | "all"

export interface UsageTotals {
  chats: number
  conversations: number
  tokens: number
  avg_chat_latency_ms: number | null
  searches: number
  searches_without_results: number
  search_success_rate: number | null
  avg_search_latency_ms: number | null
  clicks: number
  clicks_from_search: number
  clicks_from_chat: number
}

export interface TimelinePoint {
  start: string
  chats: number
  searches: number
  searches_without_results: number
  clicks: number
}

export interface QueryStats {
  query: string
  hits: number
  similarity: number | null
}

export interface ProductStats {
  variant_id: number
  name: string | null
  clicks: number
}

export interface TenantActivity {
  email: string
  chats: number
  searches: number
  clicks: number
  tokens: number
}

export interface UsageReport {
  range: TimeRange
  bucket: "hour" | "day" | "week"
  totals: UsageTotals
  previous_totals: UsageTotals | null
  timeline: TimelinePoint[]
  top_queries: QueryStats[]
  queries_without_results: QueryStats[]
  top_products: ProductStats[]
}

export interface SystemMetrics extends UsageReport {
  tenant_activity: TenantActivity[]
}

function getUtcOffset(): number {
  return -new Date().getTimezoneOffset()
}

export async function getSystemMetrics(range: TimeRange): Promise<SystemMetrics> {
  return apiGet<SystemMetrics>(`${ADMIN_ENDPOINTS.metrics}?range=${range}&utc_offset=${getUtcOffset()}`)
}

export interface ActivityEntry {
  type: "chat" | "search" | "sync"
  email: string
  detail: string | null
  at: string
}

export interface SystemOverview {
  active_users: number
  total_users: number
  connected_companies: number
  indexed_products: number
  active_api_keys: number
  recent_activity: ActivityEntry[]
}

export async function getSystemOverview(): Promise<SystemOverview> {
  return apiGet<SystemOverview>(ADMIN_ENDPOINTS.overview)
}

export interface LogPage<T> {
  total: number
  latest_at: string | null
  items: T[]
}

export interface ChatSessionLog {
  session_id: string
  user_id: number
  email: string
  company: string | null
  last_question: string | null
  messages: number
  tokens: number
  last_at: string
}

export interface ChatMessageLog {
  id: number
  session_id: string
  email: string
  company: string | null
  role: "user" | "assistant" | null
  message: string | null
  tokens: number | null
  latency_ms: number | null
  created_at: string
}

export interface SearchLog {
  id: number
  email: string
  company: string | null
  query: string | null
  results: number | null
  similarity: number | null
  latency_ms: number | null
  created_at: string
}

export interface LogFilters {
  range: TimeRange
  user_id?: number
  search?: string
  session_id?: string
  has_results?: boolean
}

const EXPORT_PAGE_SIZE = 2000

function withParams(url: string, params: object): string {
  const query = new URLSearchParams()
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") query.set(name, String(value))
  }
  return `${url}?${query}`
}

function getLogs<T>(url: string, filters: LogFilters, page: number, pageSize: number): Promise<LogPage<T>> {
  return apiGet<LogPage<T>>(withParams(url, { ...filters, utc_offset: getUtcOffset(), page, page_size: pageSize }))
}

async function getAllLogs<T>(url: string, filters: LogFilters): Promise<T[]> {
  const items: T[] = []
  for (let page = 1; ; page++) {
    const result = await getLogs<T>(url, filters, page, EXPORT_PAGE_SIZE)
    items.push(...result.items)
    if (result.items.length < EXPORT_PAGE_SIZE) return items
  }
}

export const getChatLogs = (filters: LogFilters, page: number, pageSize: number) =>
  getLogs<ChatSessionLog>(`${ADMIN_ENDPOINTS.logs}/chats`, filters, page, pageSize)

export const getSearchLogs = (filters: LogFilters, page: number, pageSize: number) =>
  getLogs<SearchLog>(`${ADMIN_ENDPOINTS.logs}/searches`, filters, page, pageSize)

export const getAllMessageLogs = (filters: LogFilters) =>
  getAllLogs<ChatMessageLog>(`${ADMIN_ENDPOINTS.logs}/messages`, filters)

export const getAllSearchLogs = (filters: LogFilters) =>
  getAllLogs<SearchLog>(`${ADMIN_ENDPOINTS.logs}/searches`, filters)

// ==========================================
// ADMIN SETTINGS (Configuraciones Globales)
// ==========================================

export interface GlobalSettings {
  default_llm_model: string | null
  default_embedding_model: string | null
  default_welcome_message: string | null
  default_system_prompt: string | null
  supreme_system_prompt: string | null
  groq_api_key_hint: string | null
  maintenance_mode: boolean
  updated_at: string | null
}

export interface GlobalSettingsUpdate {
  default_llm_model: string
  default_welcome_message: string
  default_system_prompt: string
  supreme_system_prompt: string
  groq_api_key?: string
  maintenance_mode: boolean
}

export async function getAdminSettings(): Promise<GlobalSettings> {
  return apiGet<GlobalSettings>(ADMIN_ENDPOINTS.settings)
}

export async function updateAdminSettings(data: GlobalSettingsUpdate): Promise<GlobalSettings> {
  return apiPut<GlobalSettings>(ADMIN_ENDPOINTS.settings, { ...data })
}

export async function regenerateUserApiKey(userId: number): Promise<{ message: string, api_key: string }> {
  return apiPost<{ message: string, api_key: string }>(`${ADMIN_ENDPOINTS.users}/${userId}/api-key`, {})
}
// ==========================================
// USER & COMPANY-SPECIFIC FUNCTIONS
// ==========================================

export interface Company {
  platform: string
  company_id: string
  name: string
}

export type ChatIcon = "Bot" | "MessageSquare" | "Sparkles" | "Store"

export interface CompanyConfig {
  company_id: string
  selected_llm_model: string | null
  welcome_message: string | null
  system_prompt: string | null
  theme_color: string | null
  chat_icon: string | null
}

export type CompanyConfigUpdate = Partial<{
  selected_llm_model: string
  welcome_message: string
  system_prompt: string
  theme_color: string
  chat_icon: ChatIcon
}>

const forCompany = (url: string, companyId: string) => `${url}/${encodeURIComponent(companyId)}`

export async function getUserCompanies(): Promise<Company[]> {
  return apiGet<Company[]>(USER_ENDPOINTS.companies)
}

export async function getCompanyConfig(companyId: string): Promise<CompanyConfig> {
  return apiGet<CompanyConfig>(forCompany(USER_ENDPOINTS.config, companyId))
}

export async function updateCompanyConfig(companyId: string, changes: CompanyConfigUpdate): Promise<CompanyConfig> {
  return apiPut<CompanyConfig>(forCompany(USER_ENDPOINTS.config, companyId), changes)
}

export interface CatalogSummary {
  products: number
  indexed: number
  enriched: number
  out_of_stock: number
  last_sync_at: string | null
}

export interface CatalogProduct {
  variant_id: number
  sku: string | null
  name: string | null
  description: string | null
  price: number | null
  currency: string | null
  stock: number | null
  allow_out_of_stock_order: boolean
  category: string | null
  website_url: string | null
  image_128_url: string | null
  keywords: string[] | null
  is_indexed: boolean
  is_shared: boolean
  synced_at: string | null
}

export interface CatalogPage {
  total: number
  summary: CatalogSummary
  items: CatalogProduct[]
}

export interface CatalogFilters {
  search?: string
  in_stock?: boolean
}

export async function getCompanyProducts(
  companyId: string,
  filters: CatalogFilters,
  page: number,
  pageSize: number,
): Promise<CatalogPage> {
  return apiGet<CatalogPage>(
    withParams(forCompany(USER_ENDPOINTS.products, companyId), { ...filters, page, page_size: pageSize }),
  )
}

export interface CompanyMetrics extends UsageReport {
  catalog: CatalogSummary
  recent_activity: ActivityEntry[]
}

export async function getCompanyMetrics(companyId: string, range: TimeRange): Promise<CompanyMetrics> {
  return apiGet<CompanyMetrics>(
    withParams(forCompany(USER_ENDPOINTS.dashboardMetrics, companyId), { range, utc_offset: getUtcOffset() }),
  )
}

export const getCompanyChats = (companyId: string, filters: LogFilters, page: number, pageSize: number) =>
  getLogs<ChatSessionLog>(forCompany(USER_ENDPOINTS.chatHistory, companyId), filters, page, pageSize)

export const getCompanySearches = (companyId: string, filters: LogFilters, page: number, pageSize: number) =>
  getLogs<SearchLog>(forCompany(USER_ENDPOINTS.searchHistory, companyId), filters, page, pageSize)

export const getAllCompanyMessages = (companyId: string, filters: LogFilters) =>
  getAllLogs<ChatMessageLog>(forCompany(USER_ENDPOINTS.messageHistory, companyId), filters)

export const getAllCompanySearches = (companyId: string, filters: LogFilters) =>
  getAllLogs<SearchLog>(forCompany(USER_ENDPOINTS.searchHistory, companyId), filters)

// User Settings
export async function updateUserPassword(data: { current_password: string; new_password: string }): Promise<{ message: string }> {
  return apiPut<{ message: string }>(USER_ENDPOINTS.settings.password, data)
}

export async function logoutAllDevices(): Promise<{ message: string }> {
  return apiPost<{ message: string }>(USER_ENDPOINTS.settings.logoutAll, {})
}

export async function regenerateMyApiKey(): Promise<{ message: string, api_key: string }> {
  return apiPost<{ message: string, api_key: string }>(USER_ENDPOINTS.settings.regenerateApiKey, {})
}

// ==========================================
// RAG SEMANTIC SEARCH widget
// ==========================================

export interface SearchResult {
  variant_id: number;
  sku: string;
  name: string;
  price: number;
  stock: number;
  in_stock: boolean;
  category: string;
  currency?: string | null;
  image_url?: string;
  url?: string | null;
}

export interface SearchFilters {
  category?: string
  min_price?: number
  max_price?: number
}

export interface SearchFilterOptions {
  categories: string[]
  min_price: number | null
  max_price: number | null
  currency: string | null
}

export async function getSearchFilters(companyId: string, apiKey: string): Promise<SearchFilterOptions> {
  const response = await fetch(`${RAG_ENDPOINTS.search}filters?company_id=${encodeURIComponent(companyId)}`, {
    headers: { "x-api-key": apiKey },
  })
  if (!response.ok) throw new Error("The search filters are not available.")
  return response.json()
}

export async function testSemanticSearch(
  query: string,
  companyId: string,
  apiKey: string,
  sessionId?: string,
  filters: SearchFilters = {},
  signal?: AbortSignal,
): Promise<SearchResult[]> {
  const url = `${RAG_ENDPOINTS.search}`;

  if (!apiKey) throw new Error("Missing API key for the search.");

  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": apiKey
    },
    body: JSON.stringify({ query: query, company_id: companyId, session_id: sessionId, ...filters }),
    signal,
  });

  if (!response.ok) {
    throw new Error("The semantic search failed.");
  }

  const data = await response.json();
  return data.results;
}

// ==========================================
// PRODUCT CLICKS (el comprador va a la página del producto en la tienda)
// ==========================================

export interface ProductClick {
  company_id: string
  variant_id: number
  source: "search" | "chat"
  session_id?: string
}

// `keepalive` termina el envío aunque la página cambie; un fallo nunca impide abrir la tienda
export function trackProductClick(click: ProductClick, apiKey?: string): void {
  if (!apiKey) return
  fetch(RAG_ENDPOINTS.clicks, {
    method: "POST",
    keepalive: true,
    headers: { "Content-Type": "application/json", "x-api-key": apiKey },
    body: JSON.stringify(click),
  }).catch(() => {})
}

// ==========================================
// RAG CHAT web demo
// ==========================================

export interface ChatMessagePayload {
  message: string;
  session_id: string;
  company_id: string;
  reply_to_variant_id?: number; // producto al que responde el cliente
}

// Producto recomendado por el asistente (tarjeta dentro del mensaje + vista de detalle)
export interface RagProduct {
  variant_id: number;
  sku?: string | null;
  name: string;
  price: number;
  currency?: string | null;
  stock: number;
  in_stock: boolean;
  category?: string | null;
  image_url?: string | null;
  image_128_url?: string | null;
  url?: string | null;
  description?: string | null;
}

export interface RagChatResponse {
  reply?: string;
  answer?: string;
  // Texto antes y después de la lista de productos (MS3 los separa con el marcador del LLM)
  reply_before?: string;
  reply_after?: string;
  products_referenced?: RagProduct[];
  session_id?: string;
  blocked?: boolean;
  error?: string;
}

export async function sendRagMessage(payload: ChatMessagePayload, apiKey: string): Promise<RagChatResponse> {
  // Usamos tu RAG_ENDPOINTS.chat centralizado
  const response = await fetch(RAG_ENDPOINTS.chat, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": apiKey
    },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    throw new Error("Could not reach the assistant.");
  }

  return response.json();
}