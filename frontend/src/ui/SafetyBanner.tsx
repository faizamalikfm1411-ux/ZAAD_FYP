import type { SafetyResult } from '../features/dish-ar/safetyModelGate'

type Props = {
  result: SafetyResult
  dishName: string
  alternative?: string
}

export default function SafetyBanner({ result, dishName, alternative }: Props) {
  const danger = result === 'DANGER'
  return (
    <section
      className={`safety-banner safety-banner-${result.toLowerCase()}`}
      role={danger ? 'alert' : 'status'}
      aria-live={danger ? 'assertive' : 'polite'}
      data-safety-result={result}
    >
      <strong>{result}</strong>
      <p>{dishName}</p>
      {danger && alternative && <p>Try this safe alternative: {alternative}.</p>}
    </section>
  )
}
