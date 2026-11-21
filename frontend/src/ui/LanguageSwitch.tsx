import { useTranslation } from 'react-i18next'

export default function LanguageSwitch() {
  const { t, i18n } = useTranslation()
  const nextLanguage = i18n.language === 'ur' ? 'en' : 'ur'

  return (
    <button
      type="button"
      onClick={() => void i18n.changeLanguage(nextLanguage)}
      className="language-switch"
      aria-label={t('switchTo')}
    >
      {t('switchTo')}
    </button>
  )
}
