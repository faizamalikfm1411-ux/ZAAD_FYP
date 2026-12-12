import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import BottomSheet from '../../ui/BottomSheet'
import Button from '../../ui/Button'
import DishCard from '../../ui/DishCard'
import { BudgetBar } from '../../ui/Controls'
import { useApp, useUser, type IntakeEntry } from '../../app/AppState'
import { formatNumber, dishName } from '../../lib/format'
import type { Dish } from '../../lib/api'

/** 07 "I ate this" confirm sheet, then a short undo toast. Only confirmed dishes count. */
export default function IntakeSheet({ dish, open, onClose }: { dish: Dish; open: boolean; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const user = useUser()
  const { consumed, logIntake, undoIntake, favourites, toggleFavourite } = useApp()
  const [logged, setLogged] = useState<IntakeEntry | null>(null)
  const lang = i18n.language
  const goal = user.calorieGoal
  const after = consumed + dish.calories
  const left = goal - after

  const confirm = () => {
    const entry = logIntake(dish)
    setLogged(entry)
    onClose()
    window.setTimeout(() => setLogged((cur) => (cur?.id === entry.id ? null : cur)), 6000)
  }

  return (
    <>
      <BottomSheet open={open} onClose={onClose} labelledBy="intake-title">
        <div className="stack-1">
          <h2 id="intake-title" className="t-h2">{t('intake.title')}</h2>
          <p className="t-body text-secondary">{t('intake.body')}</p>
        </div>
        <DishCard dish={dish} layout="horizontal" favourite={favourites.includes(dish.id)} onToggleFavourite={() => toggleFavourite(dish.id)} />
        <div className="card stack-3">
          <div className="intake-stats">
            <div><p className="t-caption text-secondary">{t('intake.eaten')}</p><p className="t-h4">{t('kcal', { count: consumed })}</p></div>
            <div><p className="t-caption text-secondary">{t('intake.after')}</p><p className="t-h4">{t('kcal', { count: after })}</p></div>
            <div><p className="t-caption text-secondary">{t('intake.left')}</p><p className={`t-h4 ${left >= 0 ? 'text-success' : 'text-error'}`}>{t('kcal', { count: left })}</p></div>
          </div>
          <BudgetBar consumed={consumed} adding={dish.calories} goal={goal} label={t('dish.budgetLabel')} />
          <div className="budget-legend t-caption text-secondary">
            <span>{t('intake.percent', { pct: Math.round((after / goal) * 100) })}</span>
            <span>{t('dish.legendGoal', { goal: formatNumber(goal, lang) })}</span>
          </div>
        </div>
        <div className="stack-2">
          <Button block onClick={confirm}>{t('intake.yes')}</Button>
          <Button block variant="ghost" onClick={onClose}>{t('intake.no')}</Button>
        </div>
      </BottomSheet>
      {logged && (
        <div className="toast" role="status">
          <span className="t-body-sm">{t('intake.added', { name: dishName(dish, lang) })}</span>
          <button type="button" className="toast-action t-label" onClick={() => { undoIntake(logged.id); setLogged(null) }}>{t('intake.undo')}</button>
        </div>
      )}
    </>
  )
}
