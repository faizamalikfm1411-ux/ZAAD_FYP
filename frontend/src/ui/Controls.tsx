import type { ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

/** 44px round back button (muted fill), as used on every pushed screen. */
export function BackButton({ to, className = '' }: { to?: string; className?: string }) {
  const navigate = useNavigate()
  const { t } = useTranslation()
  return (
    <button
      type="button"
      className={`icon-btn back-btn ${className}`}
      aria-label={t('common.back')}
      onClick={() => (to ? navigate(to) : window.history.length > 1 ? navigate(-1) : navigate('/home'))}
    >
      <Icon src={icons.back} size={20} className="flip-rtl" />
    </button>
  )
}

/** Back button + title row (Scan, ARIA, Edit profile). */
export function TopBar({ title, children, to }: { title: string; children?: ReactNode; to?: string }) {
  return (
    <header className="top-bar">
      <BackButton to={to} />
      <h1 className="t-h2 top-bar-title">{title}</h1>
      {children}
    </header>
  )
}

/** Figma radio: 20px ring; checked = dark ring with dot. Purely visual; the row is the control. */
export function RadioMark({ checked }: { checked: boolean }) {
  return <span className={`radio-mark ${checked ? 'is-on' : ''}`} aria-hidden="true" />
}

/** 44×24 switch (yellow when on). */
export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button type="button" role="switch" aria-checked={checked} aria-label={label} className={`toggle ${checked ? 'is-on' : ''}`} onClick={() => onChange(!checked)}>
      <span className="toggle-thumb" />
    </button>
  )
}

type SegOption<T extends string> = { value: T; label: string; lang?: string }

/** Figma "Segmented Control": muted track, raised white selected segment. */
export function Segmented<T extends string>({ options, value, onChange, label }: { options: SegOption<T>[]; value: T; onChange: (v: T) => void; label: string }) {
  return (
    <div className="segmented" role="radiogroup" aria-label={label}>
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          lang={option.lang}
          className={`segmented-option t-label ${value === option.value ? 'is-on' : ''}`}
          onClick={() => onChange(option.value)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

export type TagTone = 'success' | 'warning' | 'error' | 'neutral'
/** Figma "Tag": 24px, subtle status fill. */
export function Tag({ tone = 'neutral', children }: { tone?: TagTone; children: ReactNode }) {
  return <span className={`tag tag-${tone} t-label-sm`}>{children}</span>
}

/** Calorie budget bar: consumed (yellow) + this dish (accent) segments, as percentages of the goal. */
export function BudgetBar({ consumed, adding = 0, goal, label }: { consumed: number; adding?: number; goal: number; label: string }) {
  const pct = (v: number) => `${Math.max(0, Math.min(100, (v / goal) * 100))}%`
  const total = consumed + adding
  return (
    <div className={`budget-bar ${adding > 0 ? '' : 'is-single'}`} role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={goal} aria-valuenow={Math.min(total, goal)}>
      <span className="budget-consumed" style={{ width: pct(consumed) }} />
      {adding > 0 && <span className="budget-dish" style={{ insetInlineStart: pct(consumed), width: pct(Math.min(adding, Math.max(goal - consumed, 0))) }} />}
    </div>
  )
}

/** ZAAD logo tile (yellow, leaf) + wordmark. */
export function Brand({ size = 'md' }: { size?: 'sm' | 'md' }) {
  return (
    <div className={`brand brand-${size}`}>
      <span className="brand-tile"><Icon src={icons.leafLg} size={size === 'md' ? 22 : 18} /></span>
      <span className={size === 'md' ? 't-h2' : 't-h3'}>ZAAD</span>
    </div>
  )
}

/** Onboarding top bar: back button, 3-step progress, "1/3" label. */
export function StepBar({ step, total = 3, back }: { step: number; total?: number; back?: string }) {
  const { t } = useTranslation()
  return (
    <div className="step-bar">
      <BackButton to={back} />
      <div className="step-track" role="progressbar" aria-valuemin={1} aria-valuemax={total} aria-valuenow={step} aria-label={t('onboarding.progress', { step, total })}>
        {Array.from({ length: total }, (_, i) => <span key={i} className={i < step ? 'is-done' : ''} />)}
      </div>
      <span className="t-label-sm step-count">{step}/{total}</span>
    </div>
  )
}
