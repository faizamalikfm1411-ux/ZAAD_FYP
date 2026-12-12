import { useTranslation } from 'react-i18next'

type Props = { onOpenMenu: () => void }

export default function MarkerCardGuide({ onOpenMenu }: Props) {
  const { t } = useTranslation()
  const printUrl = import.meta.env.VITE_AR_MARKER_CARD_URL?.trim()
  return (
    <section className="marker-guide" aria-labelledby="marker-guide-title">
      <div className="marker-guide-art">
        <span className="section-kicker">ZAAD / 01</span>
        <img src="/ar-demo/marker-card-v2.png" alt={t('design.markerAlt')} width="1240" height="1748" />
        <span className="art-caption">{t('design.matchingCard')}</span>
      </div>
      <div className="marker-guide-copy">
        <p className="section-kicker">{t('design.arExperience')}</p>
        <h1 id="marker-guide-title">{t('design.cardTitle')}</h1>
        <p className="lead">{t('design.cardIntro')}</p>
        <ol className="guide-steps">
          {[1, 2, 3].map((step) => <li key={step}><span className="step-number">0{step}</span><div><h3>{t(`design.cardStep${step}`)}</h3><p>{t(`design.cardStep${step}Help`)}</p></div></li>)}
        </ol>
        <div className="action-row">
          {printUrl ? <a className="primary-button" href={printUrl} target="_blank" rel="noreferrer">{t('design.printCard')} <span aria-hidden="true">↗</span></a> : <p className="notice">{t('design.printUnavailable')}</p>}
          <button className="secondary-button" onClick={onOpenMenu}>{t('design.browseMenu')}</button>
        </div>
        <p className="marker-note">{t('design.qrNote')}</p>
      </div>
    </section>
  )
}
