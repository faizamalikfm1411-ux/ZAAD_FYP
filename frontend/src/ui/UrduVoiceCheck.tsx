import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

type RecognitionEvent = Event & { results: { [index: number]: { [index: number]: { transcript: string } } } }
type Recognition = {
  lang: string
  interimResults: boolean
  continuous: boolean
  start: () => void
  stop: () => void
  onresult: ((event: RecognitionEvent) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
}

type RecognitionConstructor = new () => Recognition

function getRecognitionConstructor() {
  const browserWindow = window as Window & { SpeechRecognition?: RecognitionConstructor; webkitSpeechRecognition?: RecognitionConstructor }
  return browserWindow.SpeechRecognition ?? browserWindow.webkitSpeechRecognition
}

export default function UrduVoiceCheck() {
  const { t } = useTranslation()
  const recognition = useRef<Recognition | undefined>(undefined)
  const [running, setRunning] = useState(false)
  const [transcript, setTranscript] = useState('')
  const [verdict, setVerdict] = useState<'idle' | 'passed' | 'unsupported' | 'failed'>('idle')

  function startTest() {
    const Recognition = getRecognitionConstructor()
    if (!Recognition) {
      setVerdict('unsupported')
      return
    }

    const nextRecognition = new Recognition()
    nextRecognition.lang = 'ur-PK'
    nextRecognition.interimResults = false
    nextRecognition.continuous = false
    nextRecognition.onresult = (event) => {
      const text = event.results[0]?.[0]?.transcript ?? ''
      setTranscript(text)
      setVerdict(text ? 'passed' : 'failed')
    }
    nextRecognition.onerror = () => {
      setRunning(false)
      setVerdict('failed')
    }
    nextRecognition.onend = () => setRunning(false)
    recognition.current = nextRecognition
    setTranscript('')
    setVerdict('idle')
    setRunning(true)
    nextRecognition.start()
  }

  function stopTest() {
    recognition.current?.stop()
    setRunning(false)
  }

  const status = verdict === 'passed' ? t('voicePassed') : verdict === 'unsupported' ? t('voiceUnsupported') : verdict === 'failed' ? t('voiceFailed') : running ? t('listening') : t('notTested')

  return (
    <section className="device-check" aria-labelledby="voice-check-title">
      <h2 id="voice-check-title">{t('voiceCheckTitle')}</h2>
      <p>{t('voiceCheckHelp')}</p>
      <div className="device-actions">
        <button type="button" className="device-button" onClick={running ? stopTest : startTest}>
          {running ? t('stopListening') : t('startUrduTest')} <span>{status}</span>
        </button>
      </div>
      {transcript && <p className="voice-transcript" lang="ur">{transcript}</p>}
    </section>
  )
}
