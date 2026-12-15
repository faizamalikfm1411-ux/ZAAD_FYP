import type { CSSProperties } from 'react'

type Props = {
  /** URL of an SVG exported from Figma (imported from src/assets/icons). */
  src: string
  size?: number
  /**
   * 'tint' paints the icon shape with the current text colour, so one SVG
   * follows light/dark themes and active states. 'original' keeps the
   * exported colours (logos, multi-colour icons).
   */
  mode?: 'tint' | 'original'
  className?: string
  label?: string
}

export default function Icon({ src, size = 24, mode = 'tint', className = '', label }: Props) {
  const a11y = label ? { role: 'img', 'aria-label': label } : { 'aria-hidden': true }
  if (mode === 'original') {
    return <img src={src} width={size} height={size} className={`icon ${className}`} alt={label ?? ''} {...(label ? {} : { 'aria-hidden': true })} />
  }
  const style = { '--icon-src': `url("${src}")`, width: size, height: size } as CSSProperties
  return <span className={`icon icon-tint ${className}`} style={style} {...a11y} />
}
