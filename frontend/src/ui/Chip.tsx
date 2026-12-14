import type { ButtonHTMLAttributes } from 'react'
import Icon from './Icon'
import { icons } from './icons'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  selected?: boolean
  removable?: boolean
}

/** Figma "Chip": 32px pill; selected = subtle yellow fill, dark border, check icon. */
export default function Chip({ selected = false, removable = false, className = '', children, type = 'button', ...rest }: Props) {
  return (
    <button type={type} className={`chip ${selected ? 'chip-selected' : ''} ${className}`} aria-pressed={selected} {...rest}>
      {selected && <Icon src={icons.check} size={16} />}
      <span className="t-label">{children}</span>
      {removable && <Icon src={icons.remove} size={16} />}
    </button>
  )
}
