import { useTranslation } from 'react-i18next'
import { RadioMark } from '../../ui/Controls'
import { DIETS } from '../../lib/options'
import type { DietType } from '../../lib/api'

/** Bordered list of 56px diet rows with radios. */
export default function DietList({ value, onChange }: { value: DietType; onChange: (d: DietType) => void }) {
  const { t } = useTranslation()
  return (
    <div className="diet-list" role="radiogroup" aria-label={t('profile.dietType')}>
      {DIETS.map((diet) => (
        <button key={diet} type="button" role="radio" aria-checked={value === diet} className={`diet-row ${value === diet ? 'is-on' : ''}`} onClick={() => onChange(diet)}>
          <span className="diet-text">
            <span className="t-label">{t(`diet.${diet}.title`)}</span>
            <span className="t-caption text-secondary">{t(`diet.${diet}.desc`)}</span>
          </span>
          <RadioMark checked={value === diet} />
        </button>
      ))}
    </div>
  )
}
