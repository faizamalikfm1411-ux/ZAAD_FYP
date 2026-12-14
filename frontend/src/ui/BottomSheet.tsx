import { useEffect, useRef, type ReactNode } from 'react'

type Props = { open: boolean; onClose: () => void; labelledBy: string; children: ReactNode; centered?: boolean }

/** Figma "Bottom sheet": scrim + raised sheet with grabber. Closes on scrim tap or Escape. */
export default function BottomSheet({ open, onClose, labelledBy, children, centered = false }: Props) {
  const sheet = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    sheet.current?.focus()
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('keydown', onKey); previous?.focus() }
  }, [open, onClose])

  if (!open) return null
  return (
    <div className="sheet-layer">
      <div className="sheet-scrim" onClick={onClose} aria-hidden="true" />
      <div ref={sheet} className={`sheet ${centered ? 'sheet-centered' : ''}`} role="dialog" aria-modal="true" aria-labelledby={labelledBy} tabIndex={-1}>
        <div className="sheet-grabber" aria-hidden="true" />
        {children}
      </div>
    </div>
  )
}
