import { Link, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import AdvisoryNote from '../../ui/AdvisoryNote'
import DishCard from '../../ui/DishCard'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { BackButton } from '../../ui/Controls'
import { isLiveApi } from '../../lib/api'
import { useApp } from '../../app/AppState'
import { usePicks, useReasonText } from '../../app/usePicks'

/** "See all" from Home — every dish ARIA picks for this user, each with its reason. */
export default function PicksScreen() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { menuStatus, favourites, toggleFavourite } = useApp()
  const { picks, reasons, status } = usePicks()
  const reasonText = useReasonText()

  return (
    <div className="screen-pad stack-4">
      <div className="row-gap title-row picks-head">
        <BackButton to="/home" />
        <h1 className="t-h2 icon-heading"><Icon src={icons.sparkle} size={22} className="text-accent" />{t('home.picked')}</h1>
      </div>
      {menuStatus === 'loading' && <p className="t-body text-secondary">{t('common.loading')}</p>}
      {menuStatus === 'ready' && (picks.length > 0 ? (
        <>
          <div className="row-between align-start">
            <p className="t-body text-secondary">{t('aria.picksIntro')}</p>
            <span className="t-body-sm text-secondary nowrap">{t('home.dishCount', { count: picks.length })}</span>
          </div>
          <div className="card-grid">
            {picks.map((d) => (
              <DishCard
                key={d.id}
                dish={d}
                layout="vertical"
                status="SAFE"
                reason={isLiveApi ? reasons.get(d.id) : reasonText(d)}
                favourite={favourites.includes(d.id)}
                onToggleFavourite={() => toggleFavourite(d.id)}
                onOpen={() => navigate(`/dish/${d.id}`)}
              />
            ))}
          </div>
        </>
      ) : (
        <div className="empty stack-2">
          <Icon src={icons.sparkle} size={32} className="text-tertiary" />
          <p className="t-h4">{t(status === 'loading' ? 'common.loading' : status === 'unavailable' ? 'picks.unavailable' : 'picks.emptyTitle')}</p>
          {status === 'ready' && <p className="t-body text-secondary">{t('picks.emptyBody')}</p>}
        </div>
      ))}
      <Link to="/aria" className="link t-label icon-heading"><Icon src={icons.sparkle} size={16} className="text-accent" />{t('picks.askAria')}</Link>
      <AdvisoryNote />
    </div>
  )
}
