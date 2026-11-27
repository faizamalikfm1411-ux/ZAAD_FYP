import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import en from '../data/en.json'
import ur from '../data/ur.json'

export type Lang = 'en' | 'ur'

function readSavedLanguage(): Lang {
  try {
    return localStorage.getItem('lang') === 'ur' ? 'ur' : 'en'
  } catch {
    return 'en'
  }
}

function applyLanguage(lang: Lang) {
  document.documentElement.lang = lang
  document.documentElement.dir = lang === 'ur' ? 'rtl' : 'ltr'
}

const initialLanguage = readSavedLanguage()

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ur: { translation: ur } },
  lng: initialLanguage,
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
})

applyLanguage(initialLanguage)

i18n.on('languageChanged', (language) => {
  const nextLanguage: Lang = language === 'ur' ? 'ur' : 'en'
  applyLanguage(nextLanguage)
  try {
    localStorage.setItem('lang', nextLanguage)
  } catch {
    // Storage can be unavailable in privacy-restricted browser contexts.
  }
})

export default i18n
