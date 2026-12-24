import { Fragment } from "react"

// Mismas reglas que appendRichText en public/widget.js: negritas, viñetas y enlaces, siempre como texto
const RICH_TEXT = /\*\*([^*\n]+)\*\*|\[([^[\]\n]+)\]\((https?:\/\/[^\s()]+)\)|\b((?:https?:\/\/|www\.|wa\.me\/)[^\s<>()[\]"*]*[^\s<>()[\]"*.,;:!?])/gi

function toLines(text: string): string {
  return text
    .replace(/^[ \t]*[-*][ \t]+/gm, "• ")
    .replace(/^#{1,6}[ \t]+(.+)$/gm, (_, title: string) => `**${title.replace(/\*\*/g, "")}**`)
}

function inline(text: string, color?: string): React.ReactNode[] {
  const nodes: React.ReactNode[] = []
  let position = 0
  for (const match of text.matchAll(RICH_TEXT)) {
    const [whole, bold, label, labelUrl, address] = match
    nodes.push(text.slice(position, match.index))
    if (bold) {
      nodes.push(<strong key={match.index}>{inline(bold, color)}</strong>)
    } else {
      const url = labelUrl ?? address
      nodes.push(
        <a
          key={match.index}
          href={/^https?:/i.test(url) ? url : `https://${url}`}
          target="_blank"
          rel="noopener noreferrer"
          className="font-medium underline break-words"
          style={{ color }}
        >
          {label ?? address}
        </a>,
      )
    }
    position = match.index + whole.length
  }
  nodes.push(text.slice(position))
  return nodes
}

export function RichText({ text, color }: { text: string; color?: string }) {
  return <Fragment>{inline(toLines(text), color)}</Fragment>
}
