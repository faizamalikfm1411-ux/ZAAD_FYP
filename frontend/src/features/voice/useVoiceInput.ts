import { useCallback, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

type Recognition = {
  lang: string
  interimResults: boolean
  onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onend: (() => void) | null
  onerror: (() => void) | null
  start: () => void
  stop: () => void
}

/**
 * Browser speech-to-text (Web Speech API). Asked for only when the user taps
 * the mic, never on page load. Returns supported=false where unavailable (e.g. Firefox).
 */
export function useVoiceInput(onText: (text: string) => void) {
  const { i18n } = useTranslation()
  const [listening, setListening] = useState(false)
  const [error, setError] = useState(false)
  const rec = useRef<Recognition | null>(null)
  const w = window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }
  const Ctor = w.SpeechRecognition ?? w.webkitSpeechRecognition

  const start = useCallback(() => {
    if (!Ctor) return
    if (listening) { rec.current?.stop(); return }
    const r = new Ctor()
    r.lang = i18n.language === 'ur' ? 'ur-PK' : 'en-US'
    r.interimResults = false
    r.onresult = (e) => onText(e.results[0][0].transcript)
    r.onend = () => setListening(false)
    r.onerror = () => { setError(true); setListening(false) }
    rec.current = r
    setError(false)
    setListening(true)
    r.start()
  }, [Ctor, i18n.language, listening, onText])

  return { supported: Boolean(Ctor), listening, error, start }
}

/** Reads text aloud with the browser voice (ARIA voice guidance). */
export function speak(text: string, lang: string) {
  if (!('speechSynthesis' in window)) return
  window.speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text)
  u.lang = lang === 'ur' ? 'ur-PK' : 'en-US'
  window.speechSynthesis.speak(u)
}
