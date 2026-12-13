import type { InputHTMLAttributes } from 'react'
import Icon from './Icon'
import { icons } from './icons'

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> & { label: string }

/** Figma "Checkbox": 20px box with 2px border, body label. */
export default function Checkbox({ label, className = '', ...rest }: Props) {
  return (
    <label className={`checkbox ${className}`}>
      <input type="checkbox" className="checkbox-input" {...rest} />
      <span className="checkbox-box" aria-hidden="true"><Icon src={icons.check} size={14} /></span>
      <span className="t-body">{label}</span>
    </label>
  )
}
