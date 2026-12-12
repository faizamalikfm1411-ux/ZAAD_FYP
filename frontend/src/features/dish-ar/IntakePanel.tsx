import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type DailyIntake } from '../../lib/api'

export default function IntakePanel({ dishId }: { dishId: string }) {
  const { t } = useTranslation()
  const [summary, setSummary] = useState<DailyIntake>()
  const [key, setKey] = useState(() => crypto.randomUUID())
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  useEffect(() => {
    let active = true
    api.today().then(value => { if (active) setSummary(value) })
      .catch(() => { if (active) setMessage(t('calorieUnavailable')) })
    return () => { active = false }
  }, [t])

  const recorded = summary?.entries.filter(item => item.dishId === dishId).at(-1)

  async function run(action: 'check' | 'confirm' | 'undo') {
    if (busy) return
    setBusy(true)
    try {
      if (action === 'check') {
        const result = await api.evaluateIntake(dishId)
        setMessage(t('calorieResult', {
          status: t('intakeStatus.' + result.status),
          remaining: result.remainingAfter ?? t('unavailable'),
        }))
      } else if (action === 'undo' && recorded) {
        setSummary(await api.undo(recorded.confirmationId))
        setKey(crypto.randomUUID())
        setMessage(t('mealRemoved'))
      } else if (action === 'confirm') {
        const result = await api.confirmIntake(dishId, key)
        setSummary(result)
        setMessage(t(result.applied ? 'intakeConfirmed' : 'intakeAlreadyRecorded', result))
      }
    } catch {
      setMessage(t(action === 'check' ? 'calorieUnavailable' : 'mealUpdateFailed'))
    } finally {
      setBusy(false)
    }
  }

  return <section className="nutrition-section">
    <h2>{t('design.dishNutrition')}</h2>
    <p>{t('design.dishNutritionHelp')}</p>
    {summary && <p><strong>{t('mealSummary', summary)}</strong></p>}
    <div className="action-row">
      <button disabled={busy} className="device-button" onClick={() => void run('check')}>{t('checkCalories')}</button>
      <button disabled={busy || !summary} className="onboarding-next" onClick={() => void run(recorded ? 'undo' : 'confirm')}>
        {t(recorded ? 'undoMeal' : 'confirmConsumed')}
      </button>
    </div>
    <p role="status">{message}</p>
  </section>
}
