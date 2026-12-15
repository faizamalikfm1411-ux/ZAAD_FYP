import { useTranslation } from 'react-i18next'
import Icon from './Icon'
import { icons } from './icons'

type Props = {
  value: string
  onChange: (value: string) => void
  onVoice?: () => void
  placeholder?: string
}

/** Figma "Search Bar": 48px muted pill with search + mic icons. */
export default function SearchBar({ value, onChange, onVoice, placeholder }: Props) {
  const { t } = useTranslation()
  return (
    <label className="search-bar">
      <Icon src={icons.search} size={20} className="search-icon" />
      <input
        type="search"
        className="search-input t-body"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder ?? t('home.searchPlaceholder')}
        aria-label={t('home.searchLabel')}
      />
      <button type="button" className="search-mic" onClick={onVoice} aria-label={t('home.voiceSearch')}>
        <Icon src={icons.mic} size={20} />
      </button>
    </label>
  )
}
