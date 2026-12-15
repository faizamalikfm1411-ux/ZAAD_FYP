import Icon from './Icon'
import { icons } from './icons'

const logos = { google: icons.logoGoogle, facebook: icons.logoFacebook, apple: icons.logoApple }

type Props = { provider: keyof typeof logos; label: string; onClick?: () => void }

/** Figma "Social Button": outlined 48px button with provider logo. */
export default function SocialButton({ provider, label, onClick }: Props) {
  return (
    <button type="button" className={`social-btn social-${provider}`} onClick={onClick}>
      <Icon src={logos[provider]} size={20} mode={provider === 'apple' ? 'tint' : 'original'} />
      <span className="t-label">{label}</span>
    </button>
  )
}
