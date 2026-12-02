import { Fragment } from 'react'
import { formatSourceChipLabel } from '../api/client'

function renderInlineSegments(text, sources, activeSourceIndex, onSelectSource, keyPrefix) {
  // Split on [SOURCE N] / [SOURCE 1, 2], **bold**, *italic*, and `code`
  const tokenRegex = /(\[SOURCE\s+\d+(?:\s*,\s*\d+)*\]|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/gi
  const parts = text.split(tokenRegex)
  const sourceMap = new Map((sources || []).map((s) => [s.index, s]))

  return parts.map((part, idx) => {
    if (!part) return null
    const key = `${keyPrefix}-${idx}`

    const sourceMatch = part.match(/^\[SOURCE\s+([\d,\s]+)\]$/i)
    if (sourceMatch) {
      const nums = sourceMatch[1]
        .split(',')
        .map((n) => Number(n.trim()))
        .filter(Boolean)

      return (
        <span key={key} className="inline-flex flex-wrap gap-1 mx-0.5 align-baseline">
          {nums.map((num) => {
            const src = sourceMap.get(num)
            const isActive = activeSourceIndex === num
            return (
              <button
                key={`${key}-${num}`}
                type="button"
                onClick={() => onSelectSource?.(num)}
                title={
                  src
                    ? `${formatSourceChipLabel(src)}${src.section_title ? ` — ${src.section_title}` : ''}`
                    : `Source ${num}`
                }
                className={`inline-flex items-center text-[11px] font-semibold px-2 py-0.5 rounded border transition-colors cursor-pointer ${
                  isActive
                    ? 'bg-turmeric text-[#1A1410] border-turmeric'
                    : 'bg-herb/15 text-herbbright border-herb/45 hover:bg-herb/25'
                }`}
              >
                {src ? formatSourceChipLabel(src) : `SOURCE ${num}`}
              </button>
            )
          })}
        </span>
      )
    }

    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={key} className="font-semibold text-[#F5EFDE]">
          {renderInlineSegments(
            part.slice(2, -2),
            sources,
            activeSourceIndex,
            onSelectSource,
            `${key}-b`,
          )}
        </strong>
      )
    }

    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return (
        <em key={key} className="italic">
          {renderInlineSegments(
            part.slice(1, -1),
            sources,
            activeSourceIndex,
            onSelectSource,
            `${key}-i`,
          )}
        </em>
      )
    }

    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code
          key={key}
          className="bg-parchment/10 text-parchment px-1.5 py-0.5 rounded text-[0.9em]"
        >
          {part.slice(1, -1)}
        </code>
      )
    }

    return <Fragment key={key}>{part}</Fragment>
  })
}

function MarkdownMessage({ text, sources = [], activeSourceIndex = null, onSelectSource }) {
  const lines = (text || '').split('\n')
  const blocks = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]
    const trimmed = line.trim()

    if (!trimmed) {
      i += 1
      continue
    }

    // Heading
    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/)
    if (headingMatch) {
      blocks.push({ type: 'heading', level: headingMatch[1].length, text: headingMatch[2] })
      i += 1
      continue
    }

    // Unordered list (* or -)
    if (/^[-*]\s+/.test(trimmed)) {
      const items = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push({ type: 'ul', items })
      continue
    }

    // Ordered list (1. )
    if (/^\d+\.\s+/.test(trimmed)) {
      const items = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''))
        i += 1
      }
      blocks.push({ type: 'ol', items })
      continue
    }

    // Paragraph (collect consecutive non-empty, non-list/heading lines)
    const paraLines = []
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,3})\s+/.test(lines[i].trim()) &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim())
      i += 1
    }
    blocks.push({ type: 'p', text: paraLines.join(' ') })
  }

  return (
    <div className="space-y-3 text-[14.5px] leading-relaxed text-parchment/95">
      {blocks.map((block, bIdx) => {
        if (block.type === 'heading') {
          return (
            <h4
              key={bIdx}
              className="font-display text-[16px] font-semibold text-[#F5EFDE] pt-1"
            >
              {renderInlineSegments(
                block.text,
                sources,
                activeSourceIndex,
                onSelectSource,
                `h-${bIdx}`,
              )}
            </h4>
          )
        }

        if (block.type === 'ul') {
          return (
            <ul key={bIdx} className="list-disc pl-5 space-y-1.5 marker:text-turmericbright">
              {block.items.map((item, itemIdx) => (
                <li key={itemIdx}>
                  {renderInlineSegments(
                    item,
                    sources,
                    activeSourceIndex,
                    onSelectSource,
                    `ul-${bIdx}-${itemIdx}`,
                  )}
                </li>
              ))}
            </ul>
          )
        }

        if (block.type === 'ol') {
          return (
            <ol key={bIdx} className="list-decimal pl-5 space-y-1.5 marker:text-turmericbright">
              {block.items.map((item, itemIdx) => (
                <li key={itemIdx}>
                  {renderInlineSegments(
                    item,
                    sources,
                    activeSourceIndex,
                    onSelectSource,
                    `ol-${bIdx}-${itemIdx}`,
                  )}
                </li>
              ))}
            </ol>
          )
        }

        return (
          <p key={bIdx}>
            {renderInlineSegments(
              block.text,
              sources,
              activeSourceIndex,
              onSelectSource,
              `p-${bIdx}`,
            )}
          </p>
        )
      })}
    </div>
  )
}

export default MarkdownMessage
