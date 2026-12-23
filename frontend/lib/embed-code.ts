import { RAG_API_URL } from "./api"

const WIDGET_URL = process.env.NEXT_PUBLIC_WIDGET_URL || "https://rag-frontend-tan.vercel.app"

interface WidgetSettings {
  apiKey: string
  companyId: string
  color: string
  icon?: string
}

function buildSnippet(variable: string, script: string, settings: WidgetSettings): string {
  const config = JSON.stringify({ ...settings, apiUrl: RAG_API_URL }, null, 2).replace(/</g, "\\u003c")
  return `<script>
window.${variable} = ${config};
</script>
<script src="${WIDGET_URL}/${script}" async></script>`
}

export function chatbotSnippet(settings: WidgetSettings): string {
  return buildSnippet("RAG_CONFIG", "widget.js", settings)
}

export function searchSnippet(settings: WidgetSettings): string {
  return `<div id="rag-search-bar-container"></div>\n${buildSnippet("RAG_SEARCH_CONFIG", "search-widget.js", settings)}`
}
