import { useId, useState, type InputHTMLAttributes } from 'react'
import Icon from './Icon'
import { icons } from './icons'

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> & {
  label: string
  helper?: string
  error?: string
  showRequired?: boolean
}

/** Figma "Input Field": label row, 48px field, optional helper/error. Password fields get the eye toggle. */
export default function InputField({ label, helper, error, showRequired = false, type = 'text', className = '', ...rest }: Props) {
  const id = useId()
  const [reveal, setReveal] = useState(false)
  const isPassword = type === 'password'
  const describedBy = error || helper ? `${id}-help` : undefined
  return (
    <div className={`field ${error ? 'field-error' : ''} ${className}`}>
      <label htmlFor={id} className="field-label t-label">
        {label}
        {showRequired && <span className="field-required" aria-hidden="true">*</span>}
      </label>
      <div className="field-box">
        <input
          id={id}
          className="field-input t-body"
          type={isPassword && reveal ? 'text' : type}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          {...rest}
        />
        {isPassword && (
          <button type="button" className="field-trailing" onClick={() => setReveal((v) => !v)} aria-label={reveal ? 'Hide password' : 'Show password'} aria-pressed={reveal}>
            <Icon src={icons.eye} size={20} />
          </button>
        )}
      </div>
      {(error || helper) && <p id={describedBy} className="field-help t-caption">{error ?? helper}</p>}
    </div>
  )
}
