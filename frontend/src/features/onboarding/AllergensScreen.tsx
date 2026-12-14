import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import Chip from '../../ui/Chip'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { StepBar } from '../../ui/Controls'
import { useApp, useUser } from '../../app/AppState'
import { ALLERGENS } from '../../lib/options'

/** 02 Allergens (step 1/3). */
export default function AllergensScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const user = useUser()
  const { updateProfile } = useApp()
  const [selected, setSelected] = useState<string[]>(user.allergens)
  const [none, setNone] = useState(false)
  const [saving, setSaving] = useState(false)

  const toggle = (id: string) => {
    setNone(false)
    setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]))
  }

  const next = async () => {
    setSaving(true)
    try {
      await updateProfile({ allergens: none ? [] : selected })
      navigate('/onboarding/goal')
    } finally {
      setSaving(false)
    }
  }

  const names = selected.map((id) => t(`allergen.${id}`)).join(', ')

  return (
    <main className="screen screen-pad">
      <StepBar step={1} back="/onboarding/language" />
      <div className="stack-2">
        <h1 className="t-h1">{t('onboarding.allergensTitle')}</h1>
        <p className="t-body text-secondary">{t('onboarding.allergensBody')}</p>
      </div>
      <div className="chip-wrap">
        {ALLERGENS.map((id) => (
          <Chip key={id} selected={!none && selected.includes(id)} onClick={() => toggle(id)}>{t(`allergen.${id}`)}</Chip>
        ))}
      </div>
      <Chip selected={none} onClick={() => { setNone((v) => !v); setSelected([]) }} className="self-start">{t('onboarding.noAllergies')}</Chip>
      <div className="summary-box" aria-live="polite">
        <Icon src={icons.shield} size={20} />
        <p className="t-body-sm">
          {none ? t('onboarding.noneSelected') : selected.length ? t('onboarding.selectedCount', { count: selected.length, names }) : t('onboarding.pickOrNone')}
        </p>
      </div>
      <div className="grow" />
      <Button block disabled={saving || (!none && selected.length === 0)} onClick={next}>{t('common.continue')}</Button>
    </main>
  )
}
