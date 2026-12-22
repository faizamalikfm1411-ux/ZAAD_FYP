import fallbackCopy from '../../../../shared/rules/fallback-messages.json'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useLocation, useNavigate } from 'react-router'
import { useTranslation } from 'react-i18next'
import AllergenBanner from '../../ui/AllergenBanner'
import Chip from '../../ui/Chip'
import DishCard from '../../ui/DishCard'
import Icon from '../../ui/Icon'
import { icons } from '../../ui/icons'
import { BackButton } from '../../ui/Controls'
import { useReasonText } from '../../app/usePicks'
import { useApp, useUser } from '../../app/AppState'
import { useTasteMemory } from '../../app/useTasteMemory'
import AdvisoryNote from '../../ui/AdvisoryNote'
import { localPicks } from '../../lib/recommend'
import { api, isLiveApi, type Dish } from '../../lib/api'
import { capitalise, dishName, formatNumber } from '../../lib/format'
import { getDishSafety } from '../../safety/dishSafety'
import { speak, useVoiceInput } from '../voice/useVoiceInput'

/** picks = recommendation cards (each shows a reason); answer = a reply about one named dish. */
type Msg = {
  id: number
  from: 'aria' | 'user'
  text: string
  dishIds?: string[]
  cardReasons?: Record<string, string>
  kind?: 'picks' | 'answer'
  question?: string
  fallback?: boolean
}

/** 10 ARIA assistant. Every dish ARIA shows is re-checked on the device against the allergen profile. */
export default function AriaScreen() {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const location = useLocation()
  const user = useUser()
  const { safetyFor, menu, remaining, favourites, toggleFavourite, prefs } = useApp()
  const taste = useTasteMemory()
  const lang = i18n.language
  const first = user.name.split(' ')[0]
  const [messages, setMessages] = useState<Msg[]>(() => [
    { id: 0, from: 'aria', text: t('aria.welcome', { name: first, kcal: formatNumber(remaining, lang) }) },
  ])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const thread = useRef<HTMLDivElement>(null)
  const voice = useVoiceInput((text) => void send(text, 'voice'))
  const asked = useRef(false)

  useEffect(() => { thread.current?.scrollTo({ top: thread.current.scrollHeight, behavior: 'smooth' }) }, [messages, busy])

  async function send(text: string, inputMode: 'text' | 'voice' = 'text') {
    const q = text.trim()
    if (!q || busy) return
    setDraft('')
    setMessages((m) => [...m, { id: m.length, from: 'user', text: q }])
    setBusy(true)
    try {
      // A dish named in the question is answered locally with the safety engine.
      const named = menu.find((d) => q.toLowerCase().includes(d.name.toLowerCase()) || q.includes(d.nameUr))
      let reply: Msg
      if (!isLiveApi && named) {
        const s = getDishSafety(named, user)
        reply = { id: 0, from: 'aria', text: t(`aria.about.${s.result}`, { name: dishName(named, lang) }), dishIds: [named.id], kind: 'answer' }
      } else {
        try {
          const res = await api.ariaMessage(q, lang, inputMode)
          const cardReasons = Object.fromEntries((res.dishCards ?? []).map((c) => [c.dishId, c.reason]))
          reply = { id: 0, from: 'aria', text: res.reply, dishIds: res.dishIds, cardReasons, kind: 'picks', question: q }
        } catch {
          // Fallback: the ARIA service timed out (> 3s) or is down, so pick on the device with the same safety engine.
          if (isLiveApi) throw new Error('ARIA unavailable')
          const picks = localPicks(menu, { user, remaining, likedCategories: taste.categories, question: q })
          if (!picks.length) throw new Error('no picks')
          reply = { id: 0, from: 'aria', text: t('aria.fallback'), dishIds: picks.map((d) => d.id), kind: 'picks', question: q, fallback: true }
        }
      }
      setMessages((m) => [...m, { ...reply, id: m.length }])
      if (prefs.voiceGuidance && voice.supported) speak(reply.text, lang)
    } catch {
      setMessages((m) => [...m, { id: m.length, from: 'aria', text: isLiveApi ? fallbackCopy.messages.no_safe_dish[lang === 'ur' ? 'ur' : 'en'] : t('aria.error') }])
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    const ask = (location.state as { ask?: string } | null)?.ask
    if (ask && !asked.current) { asked.current = true; void send(ask) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const submit = (e: FormEvent) => { e.preventDefault(); void send(draft) }
  const otherLang = lang === 'ur' ? 'en' : 'ur'

  const bannerText = (d: Dish, result: string) => {
    if (result === 'DANGER') return t('aria.dangerShort', { name: dishName(d, lang) })
    if (result === 'UNAVAILABLE') return t('safety.unavailableMessage')
    return t('safety.cautionMessage', { detail: capitalise(d.ingredients.find((i) => /may contain|traces/i.test(i)) ?? t('safety.cautionGeneric')) })
  }

  const reasonText = useReasonText()

  const renderDish = (m: Msg) => (d: Dish) => {
    const s = safetyFor(d)
    if (!s || (m.kind === 'picks' && s.result !== 'SAFE')) return null
    return (
      <div key={d.id} className="stack-2">
        {s.result !== 'SAFE' && <AllergenBanner result={s.result} message={bannerText(d, s.result)} />}
        {s.result !== 'DANGER' && (
          <DishCard
            dish={d}
            layout="horizontal"
            status={s.result}
            reason={m.kind === 'picks' && s.result === 'SAFE' ? (m.cardReasons?.[d.id] || reasonText(d, m.question)) : undefined}
            favourite={favourites.includes(d.id)}
            onToggleFavourite={() => toggleFavourite(d.id)}
            onOpen={() => navigate(`/dish/${d.id}`)}
          />
        )}
      </div>
    )
  }

  return (
    <main className="aria-screen">
      <header className="aria-header">
        <BackButton />
        <span className="aria-avatar"><Icon src={icons.sparkleDark} size={22} /></span>
        <div className="grow">
          <p className="t-h4">ARIA</p>
          <p className="t-caption text-secondary online"><span className="online-dot" />{t('aria.subtitle')}</p>
        </div>
        <button type="button" className="lang-pill t-label-sm" onClick={() => void i18n.changeLanguage(otherLang)} aria-label={t('aria.switchLanguage')}>
          <Icon src={icons.globe} size={16} />{lang === 'ur' ? 'UR' : 'EN'}
        </button>
      </header>
      <div className="context-strip t-label-sm">
        <span><Icon src={icons.flameBudget} size={16} />{t('aria.kcalLeft', { kcal: formatNumber(remaining, lang) })}</span>
        <span><Icon src={icons.shield} size={16} />{t('aria.allergens', { list: user.allergens.length ? user.allergens.map((a) => t(`allergen.${a}`)).join(', ') : t('profile.none') })}</span>
      </div>
      <div className="thread" ref={thread} aria-live="polite">
        {messages.map((m, i) => (
          <div key={m.id} className={`msg msg-${m.from}`}>
            <div className={`bubble ${m.fallback ? 'is-fallback' : ''}`}>
              <p className="t-body">{m.text}</p>
              {m.dishIds?.map((id) => menu.find((d) => d.id === id)).filter((d): d is Dish => Boolean(d)).map(renderDish(m))}
              {m.kind === 'picks' && <AdvisoryNote />}
            </div>
            {i === 0 && messages.length === 1 && (
              <div className="chip-wrap quick-replies">
                <Chip onClick={() => void send(t('aria.quick1'))}>{t('aria.quick1')}</Chip>
                <Chip onClick={() => void send(t('aria.quick2'))}>{t('aria.quick2')}</Chip>
              </div>
            )}
          </div>
        ))}
        {busy && <div className="msg msg-aria"><div className="bubble typing" aria-label={t('aria.thinking')}><span /><span /><span /></div></div>}
      </div>
      <form className="composer" onSubmit={submit}>
        <div className="composer-row">
          <input className="composer-input t-body" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={t('aria.placeholder')} aria-label={t('aria.placeholder')} />
          {voice.supported && prefs.voiceCommands && (
            <button type="button" className={`mic-btn ${voice.listening ? 'is-live' : ''}`} onClick={voice.start} aria-label={voice.listening ? t('voice.stop') : t('voice.start')} aria-pressed={voice.listening}>
              <Icon src={icons.micLg} size={22} />
            </button>
          )}
          <button type="submit" className="send-btn" aria-label={t('aria.send')} disabled={!draft.trim() || busy}>
            <Icon src={icons.send} size={20} className="flip-rtl" />
          </button>
        </div>
        <p className="t-caption text-tertiary">{t('aria.advisory')}</p>
      </form>
    </main>
  )
}
