import { BackButton } from '../../ui/Controls'

/** Auth top bar (outlined back, centred wordmark) and 16px-radius hero photo. */
export default function AuthHero({ image, back }: { image: string; back: string }) {
  return (
    <>
      <div className="auth-topbar">
        <BackButton to={back} className="back-btn-outline" />
        <p className="t-h3">ZAAD</p>
        <span className="auth-topbar-spacer" />
      </div>
      <img className="auth-hero" src={image} alt="" />
    </>
  )
}
