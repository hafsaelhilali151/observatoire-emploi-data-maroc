import { useEffect, useRef, useState } from 'react'
import Markdown from 'react-markdown'
import { ExternalLink, MessageSquare, Send } from 'lucide-react'
import { NIVEAUX_COURTS, formatDate, getJSON, postJSON } from '../api.js'
import { Carte } from '../components/Widgets.jsx'

const EXEMPLES = [
  'Quelles compétences pour un Data Engineer junior à Casablanca ?',
  'Je cherche un stage PFE en data science à Rabat',
  'Power BI ou Tableau : lequel est le plus demandé ?',
  'Quels outils pour un Data Analyst ?',
]

export default function Assistant() {
  const [messages, setMessages] = useState([]) // { role: 'user' | 'assistant' | 'erreur', ... }
  const [question, setQuestion] = useState('')
  const [enCours, setEnCours] = useState(false)
  const finRef = useRef(null)
  const [quota, setQuota] = useState(null) // questions restantes (chaque question coûte un appel LLM)

  useEffect(() => { finRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [messages, enCours])
  useEffect(() => { getJSON('/chat/quota').then(setQuota).catch(() => {}) }, [messages.length])

  const envoyer = async (texte) => {
    const q = texte.trim()
    if (q.length < 3 || enCours) return
    setQuestion('')
    setMessages((m) => [...m, { role: 'user', texte: q }])
    setEnCours(true)
    try {
      const r = await postJSON('/chat', { question: q })
      setMessages((m) => [...m, { role: 'assistant', ...r }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'erreur', texte: e.message }])
    } finally {
      setEnCours(false)
    }
  }

  return (
    <Carte titre="Assistant carrière"
      note="Répond à partir des offres collectées : chiffres (SQL) + offres proches (recherche vectorielle) + rédaction par Claude"
      action={quota && (
        <span className={`chip ${quota.restantes === 0 ? 'chip-releche' : ''}`}
          title="Chaque question déclenche un appel à un modèle d'IA payant : le nombre de questions est limité.">
          {quota.restantes}/{quota.limite} questions aujourd'hui
        </span>
      )}>
      <div className="chat">
        {messages.length === 0 && (
          <div className="chat-accueil">
            <MessageSquare size={30} strokeWidth={1.5} className="assistant-icone" />
            <p>Pose une question sur le marché Data/IA au Maroc. Exemples :</p>
            <div className="exemples">
              {EXEMPLES.map((e) => (
                <button key={e} className="chip chip-exemple" onClick={() => envoyer(e)}>{e}</button>
              ))}
            </div>
          </div>
        )}

        <div className="chat-fil" aria-live="polite">
          {messages.map((m, i) => (
            <Message key={i} message={m} />
          ))}
          {enCours && (
            <div className="bulle assistant attente">
              Recherche des offres pertinentes et rédaction de la réponse… (≈ 20 s)
            </div>
          )}
          <div ref={finRef} />
        </div>

        <form className="chat-saisie" onSubmit={(e) => { e.preventDefault(); envoyer(question) }}>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} maxLength={500}
            placeholder="Ex : quelles compétences pour un Data Scientist confirmé ?"
            aria-label="Ta question" disabled={enCours} />
          <button type="submit" disabled={enCours || question.trim().length < 3} aria-label="Envoyer">
            <Send size={16} /> <span>Envoyer</span>
          </button>
        </form>
      </div>
    </Carte>
  )
}

function Message({ message: m }) {
  if (m.role === 'user') return <div className="bulle user">{m.texte}</div>
  if (m.role === 'erreur') return <div className="bulle erreur">L'assistant n'a pas pu répondre : {m.texte}</div>

  const filtres = Object.entries(m.filtres).filter(([, v]) => v)
  return (
    <div className="bulle assistant">
      <div className="chat-contexte">
        {filtres.length === 0 && <span className="chip">tout le marché</span>}
        {filtres.map(([k, v]) => (
          <span key={k} className={`chip ${m.filtres_releches.includes(k) ? 'chip-releche' : ''}`}
            title={m.filtres_releches.includes(k) ? 'Filtre relâché pour trouver des exemples' : ''}>
            {k === 'niveau' ? NIVEAUX_COURTS[v] : v}
          </span>
        ))}
        <span className="chat-total">
          {m.statistiques.total} poste{m.statistiques.total > 1 ? 's' : ''} analysé{m.statistiques.total > 1 ? 's' : ''}
        </span>
      </div>
      <div className="markdown"><Markdown>{m.reponse}</Markdown></div>
      {m.sources.length > 0 && (
        <details className="sources">
          <summary>{m.sources.length} offres citées</summary>
          <ol>
            {m.sources.map((s) => (
              <li key={s.numero}>
                <a href={s.url} target="_blank" rel="noreferrer">
                  [{s.numero}] {s.titre}{s.entreprise ? ` · ${s.entreprise}` : ''} <ExternalLink size={12} />
                </a>
                <span className="source-meta">publiée le {formatDate(s.publie_le)} · similarité {s.similarite}</span>
              </li>
            ))}
          </ol>
        </details>
      )}
    </div>
  )
}
