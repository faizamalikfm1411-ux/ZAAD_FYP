import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import Button from '../../ui/Button'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { Brand, RadioMark } from '../../ui/Controls'
import { useApp } from '../../app/AppState'
import { asset } from '../../lib/asset'

type Lang = 'en' | 'ur'

/** 01 Language — first screen of a fresh install, and the first step after sign-up. */
export default function LanguageScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const { user, updateProfile } = useApp()
  const [lang, setLang] = useState<Lang>(i18n.language === 'ur' ? 'ur' : 'en')

  const choose = (value: Lang) => {
    setLang(value)
    void i18n.changeLanguage(value)
  }

  const options: { value: Lang; title: string; desc: string }[] = [
    { value: 'en', title: 'English', desc: 'Menu, ARIA and voice in English' },
    { value: 'ur', title: 'اردو', desc: 'مینو، آریا اور آواز اردو میں' },
  ]

  return (
    <main className="screen screen-pad onboarding-lang">
      <Brand />
      <img className="lang-hero" src={asset('/dishes/chicken-biryani.png')} alt="" />
      <div className="stack-1">
        <h1 className="t-h1">{t('language.title')}</h1>
        <p className="lang-sub" lang="ur" dir="rtl">اپنی زبان منتخب کریں</p>
      </div>
      <div className="stack-3" role="radiogroup" aria-label={t('language.title')}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            role="radio"
            aria-checked={lang === option.value}
            lang={option.value}
            dir={option.value === 'ur' ? 'rtl' : 'ltr'}
            className={`option-card ${lang === option.value ? 'is-on' : ''}`}
            onClick={() => choose(option.value)}
          >
            <span className="option-globe"><Icon src={icons.globe} size={22} /></span>
            <span className="option-text">
              <span className="t-h4">{option.title}</span>
              <span className="t-body-sm text-secondary">{option.desc}</span>
            </span>
            <RadioMark checked={lang === option.value} />
          </button>
        ))}
      </div>
      <p className="t-body-sm text-tertiary">{t('language.note')}</p>
      <div className="grow" />
      <Button block onClick={() => {
        if (!user) return navigate('/signin')
        void updateProfile({ language: lang }).catch(() => undefined)
        navigate(user.profileComplete ? '/home' : '/onboarding/allergens')
      }}>{t('common.continue')}</Button>
    </main>
  )
}
