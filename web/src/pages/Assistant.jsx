import { MessageSquare } from 'lucide-react'
import { Carte } from '../components/Widgets.jsx'

const EXEMPLES = [
  'Quelles compétences pour un Data Engineer junior à Casablanca ?',
  'Quelles entreprises recrutent des Data Scientists en ce moment ?',
  'Power BI ou Tableau : lequel est le plus demandé ?',
  'Quels stages en IA sont proposés à Rabat ?',
]

export default function Assistant() {
  return (
    <Carte titre="Assistant carrière" note="Arrive en Phase 5 : RAG avec pgvector et LangChain">
      <div className="assistant">
        <MessageSquare size={32} strokeWidth={1.5} className="assistant-icone" />
        <p>
          L'assistant répondra à tes questions en s'appuyant sur les offres réellement collectées :
          il cherchera les annonces pertinentes (recherche vectorielle), ajoutera les chiffres
          des tables de tendances, puis rédigera une réponse en citant ses sources.
        </p>
        <ul className="exemples">
          {EXEMPLES.map((e) => <li key={e}><span className="chip">{e}</span></li>)}
        </ul>
        <div className="chatbot-bientot">
          <input disabled placeholder={EXEMPLES[0]} aria-label="Question (bientôt disponible)" />
          <button disabled>Envoyer</button>
        </div>
      </div>
    </Carte>
  )
}
