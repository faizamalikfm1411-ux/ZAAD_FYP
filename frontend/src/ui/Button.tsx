import type { ButtonHTMLAttributes, ReactNode } from 'react'

type Variant = 'primary' | 'secondary' | 'ghost' | 'dark'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant
  block?: boolean
  leading?: ReactNode
  trailing?: ReactNode
}

/** Figma "Button" (Large). Primary = yellow, Secondary = outlined, Ghost = text, Dark = inverse fill. */
export default function Button({ variant = 'primary', block = false, leading, trailing, className = '', children, type = 'button', ...rest }: Props) {
  return (
    <button type={type} className={`btn btn-${variant} ${block ? 'btn-block' : ''} ${className}`} {...rest}>
      {leading}
      <span className="t-label">{children}</span>
      {trailing}
    </button>
  )
}
