import { useTranslation } from 'react-i18next'
import LanguageSwitch from '../ui/LanguageSwitch'

export default function App() {
  const { t } = useTranslation()

  return (
    <main className="app-shell">
      <section className="welcome-card" aria-labelledby="app-title">
        <div className="card-header">
          <div>
            <p className="eyebrow">AR MENU</p>
            <h1 id="app-title">ZAAD</h1>
          </div>
          <LanguageSwitch />
        </div>
        <div className="welcome-copy">
          <p className="welcome-title">{t('welcome')}</p>
          <p className="tagline">{t('tagline')}</p>
        </div>
      </section>
    </main>
  )
}
