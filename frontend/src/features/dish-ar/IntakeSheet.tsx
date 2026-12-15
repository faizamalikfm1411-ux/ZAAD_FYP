import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import BottomSheet from '../../ui/BottomSheet'
import Button from '../../ui/Button'
import DishCard from '../../ui/DishCard'
import { BudgetBar } from '../../ui/Controls'
import { useApp, type IntakeEntry } from '../../app/AppState'
import { formatNumber, dishName } from '../../lib/format'
import type { DishBudget } from './useDishBudget'
import type { Dish } from '../../lib/api'

/** 07 "I ate this" confirm sheet, then a short undo toast. Only confirmed dishes count. */
export default function IntakeSheet({ dish, budget, open, onClose }: { dish: Dish; budget: DishBudget; open: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const { logIntake, undoIntake, favourites, toggleFavourite } = useApp()
  const [logged, setLogged] = useState<IntakeEntry | null>(null)
  const lang = i18n.language
  const key = useRef<string | null>(null)
  const locked = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<'confirm' | 'undo' | null>(null)

  useEffect(() => {
    if (!logged || busy || error) return
    const timer = window.setTimeout(() => setLogged(null), 6000)
    return () => window.clearTimeout(timer)
  }, [logged, busy, error])

  async function submit(action: 'confirm' | 'undo') {
    if (locked.current || (action === 'confirm' && !budget)) return
    locked.current = true
    setBusy(true)
    setError(null)
    try {
      if (action === 'confirm') {
        key.current ??= crypto.randomUUID()
        const entry = await logIntake(dish, key.current)
        key.current = null
        setLogged(entry)
        onClose()
      } else if (logged) {
        await undoIntake(logged.id)
        setLogged(null)
      }
    } catch {
      setError(action)
    } finally {
      locked.current = false
      setBusy(false)
    }
  }

  return (
    <>
      <BottomSheet open={open} onClose={() => { if (!locked.current) onClose() }} labelledBy="intake-title">
        <div className="stack-1">
          <h2 id="intake-title" className="t-h2">{t('intake.title')}</h2>
          <p className="t-body text-secondary">{t('intake.body')}</p>
        </div>
        <DishCard dish={dish} layout="horizontal" favourite={favourites.includes(dish.id)} onToggleFavourite={() => toggleFavourite(dish.id)} />
        {budget ? (
          <div className="card stack-3">
            <div className="intake-stats">
              <div><p className="t-caption text-secondary">{t('intake.eaten')}</p><p className="t-h4">{t('kcal', { count: budget.consumed })}</p></div>
              <div><p className="t-caption text-secondary">{t('intake.after')}</p><p className="t-h4">{t('kcal', { count: budget.after })}</p></div>
              <div><p className="t-caption text-secondary">{t('intake.left')}</p><p className={`t-h4 ${budget.left >= 0 ? 'text-success' : 'text-error'}`}>{t('kcal', { count: budget.left })}</p></div>
            </div>
            <BudgetBar consumed={budget.consumed} adding={budget.added} goal={budget.goal} label={t('dish.budgetLabel')} />
            <div className="budget-legend t-caption text-secondary">
              <span>{t('intake.percent', { pct: Math.round((budget.after / budget.goal) * 100) })}</span>
              <span>{t('dish.legendGoal', { goal: formatNumber(budget.goal, lang) })}</span>
            </div>
          </div>
        ) : <p role="status">{t(budget === undefined ? 'common.loading' : 'intake.unavailable')}</p>}
        <div className="stack-2">
          {error === 'confirm' && <p role="alert">{t('intake.confirmError')}</p>}
          <Button block disabled={busy || !budget} onClick={() => void submit('confirm')}>{t('intake.yes')}</Button>
          <Button block variant="ghost" disabled={busy} onClick={onClose}>{t('intake.no')}</Button>
        </div>
      </BottomSheet>
      {logged && (
        <div className="toast" role="status">
          <span className="t-body-sm">{error === 'undo' ? t('intake.undoError') : t('intake.added', { name: dishName(dish, lang) })}</span>
          <button type="button" className="toast-action t-label" disabled={busy} onClick={() => void submit('undo')}>{t('intake.undo')}</button>
        </div>
      )}
    </>
  )
}
