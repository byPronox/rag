"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import {
  getSearchFilters, testSemanticSearch, trackProductClick, type SearchFilterOptions, type SearchResult,
} from "@/lib/api"
import { useAuth } from "@/lib/auth-context"
import { useCompany } from "@/lib/company-context"
import { Spinner } from "@/components/ui/spinner"

import { DemoHeader } from "@/components/demo/header"
import { SearchHero } from "@/components/demo/search-hero"
import { NO_FILTERS, SearchFilters, type FilterValues } from "@/components/demo/search-filters"
import { ProductGrid } from "@/components/demo/product-grid"
import { ChatWidget } from "@/components/demo/chat-widget"

const SEARCH_DELAY_MS = 400

function toPrice(value: string): number | undefined {
  const price = Number(value)
  return value !== "" && price >= 0 ? price : undefined
}

export default function DemoPage() {
  const { isAuthenticated, isLoading: isAuthLoading, user } = useAuth()
  const { activeCompany } = useCompany()

  const apiKey: string = (user as any)?.api_key ?? ""
  const companyId = activeCompany?.company_id ?? ""
  const canSearch = isAuthenticated && Boolean(companyId && apiKey)

  const [query, setQuery] = useState("")
  const [filterOptions, setFilterOptions] = useState<SearchFilterOptions | null>(null)
  const [filters, setFilters] = useState<FilterValues>(NO_FILTERS)
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [isSearching, setIsSearching] = useState(false)
  const [hasSearched, setHasSearched] = useState(false)
  const [showAuthCTA, setShowAuthCTA] = useState(false)
  const sessionIdRef = useRef<string>("")
  const searchedCompanyRef = useRef<string>("")
  const lastQueryRef = useRef<string>("")
  const requestRef = useRef<AbortController | null>(null)

  const minPrice = toPrice(filters.minPrice)
  const maxPrice = toPrice(filters.maxPrice)
  const isInvalidRange = minPrice !== undefined && maxPrice !== undefined && minPrice > maxPrice

  useEffect(() => {
    sessionIdRef.current = 'demo_search_' + Date.now()
  }, [])

  useEffect(() => {
    setFilters(NO_FILTERS)
    setFilterOptions(null)
    if (!canSearch) return
    let isCurrent = true
    getSearchFilters(companyId, apiKey)
      .then((options) => isCurrent && setFilterOptions(options))
      .catch((error) => console.warn("[RAG] Search filters are not available:", error))
    return () => { isCurrent = false }
  }, [canSearch, companyId, apiKey])

  const runSearch = useCallback(async (text: string) => {
    requestRef.current?.abort()
    const request = new AbortController()
    requestRef.current = request
    lastQueryRef.current = text
    setIsSearching(true)
    setHasSearched(true)
    setShowAuthCTA(false)
    try {
      const results = await testSemanticSearch(text, companyId, apiKey, sessionIdRef.current, {
        category: filters.category || undefined,
        min_price: minPrice,
        max_price: maxPrice,
      }, request.signal)
      if (request.signal.aborted) return
      searchedCompanyRef.current = companyId
      setSearchResults(results)
    } catch (error) {
      if (request.signal.aborted) return
      console.error("[RAG Error] Search failed:", error)
      setSearchResults([])
    }
    setIsSearching(false)
  }, [companyId, apiKey, filters.category, minPrice, maxPrice])

  // Busca al dejar de escribir o al cambiar un filtro
  useEffect(() => {
    if (!canSearch) return
    const text = query.trim()
    if (text && !isInvalidRange) {
      const timer = setTimeout(() => runSearch(text), SEARCH_DELAY_MS)
      return () => clearTimeout(timer)
    }
    requestRef.current?.abort()
    setIsSearching(false)
    if (!text) setHasSearched(false)
  }, [canSearch, query, isInvalidRange, runSearch])

  // Con sesión y compañía ya busca el efecto de arriba; aquí solo se repite la misma búsqueda o se guía a quien no puede buscar
  const handleSearch = (text: string) => {
    if (canSearch) {
      if (text.trim() === lastQueryRef.current && !isSearching && !isInvalidRange) runSearch(text.trim())
      return
    }
    if (isAuthenticated) {
      alert(activeCompany ? "Your account has no API key." : "Please select a company from the top menu to test your real catalog.")
      return
    }
    setIsSearching(true)
    setHasSearched(true)
    setShowAuthCTA(false)
    setTimeout(() => {
      setIsSearching(false)
      setShowAuthCTA(true)
    }, 1500)
  }

  const handleOpenProduct = (product: { id: string }) => {
    trackProductClick({
      company_id: searchedCompanyRef.current,
      variant_id: Number(product.id),
      source: "search",
      session_id: sessionIdRef.current,
    }, apiKey)
  }

  if (isAuthLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Spinner className="w-8 h-8 text-primary" />
      </div>
    )
  }

  return (
    <div className="bg-background text-foreground min-h-screen flex flex-col">
      <DemoHeader />
      
      <main className="flex-grow w-full max-w-[1280px] mx-auto px-6 py-8 flex flex-col gap-8">
        <SearchHero query={query} onQueryChange={setQuery} onSearch={handleSearch} />

        {filterOptions && (
          <SearchFilters options={filterOptions} values={filters} isInvalidRange={isInvalidRange} onChange={setFilters} />
        )}
        
        <ProductGrid 
          products={searchResults} 
          isSearching={isSearching} 
          hasSearched={hasSearched} 
          showAuthCTA={showAuthCTA}
          hasFilters={Object.values(filters).some(Boolean)}
          onOpenProduct={handleOpenProduct}
        />
      </main>
      
      <ChatWidget />
    </div>
  )
}