import { Carte } from '../components/Widgets.jsx'

const ETAPES = [
  ['Collecte', 'Scraper Python (Requests + BeautifulSoup) sur la catégorie Data de Dreamjob.ma, dont le robots.txt autorise la collecte. Déduplication par URL.'],
  ['Stockage', 'PostgreSQL : les articles bruts sont conservés tels quels (schéma raw), selon le principe ELT.'],
  ['Extraction IA', 'Claude Haiku lit chaque annonce et renvoie un JSON (poste, ville, niveau, expérience, compétences), validé par Pydantic. Une annonce peut contenir plusieurs postes.'],
  ['Transformation', 'dbt : nettoyage, normalisation des compétences (référentiel), tables de faits et chiffres clés, 34 tests de qualité.'],
  ['Orchestration', 'Le site refuse les serveurs cloud : la collecte passe par une connexion autorisée (Airflow sur le PC, 8h, rattrapage au démarrage), le reste tourne aussi dans GitHub Actions (7h). Base de production commune (Neon), étapes idempotentes, alertes Telegram des nouvelles offres.'],
  ['Assistant (RAG)', 'Chaque poste est vectorisé par un modèle multilingue local (pgvector). Une question est traitée en 4 temps : filtres détectés par règles, chiffres calculés en SQL, offres proches trouvées par similarité, réponse rédigée par Claude (LangChain) en citant ses sources.'],
  ['Restitution', 'API FastAPI en lecture seule sur les tables finales, dashboard React + Recharts.'],
]

const LIMITES = [
  'Une seule source pour l\'instant : les offres publiées ailleurs (LinkedIn, sites carrières) ne sont pas couvertes.',
  'Collecte quotidienne depuis le 8 oct. 2026 (historique plus ancien partiel) : les tendances sont exprimées en part des postes pour rester comparables entre mois partiels.',
  '43 % des postes Data n\'indiquent pas de niveau d\'expérience : le filtre junior/senior porte sur les autres.',
  'Qualité de l\'extraction mesurée : 100 % des villes et 95 % des compétences extraites se retrouvent dans le texte source (l\'écart vient surtout de la normalisation, ex : « Spark » → « Apache Spark »).',
  'Le niveau est calculé par une règle fixe quand l\'expérience est chiffrée (0-2 ans junior, 3-5 confirmé, 6+ senior).',
]

export default function Methodologie() {
  return (
    <div className="grille-2">
      <Carte titre="Comment les chiffres sont produits">
        <ol className="etapes">
          {ETAPES.map(([titre, texte], i) => (
            <li key={titre}><span className="etape-num">{i + 1}</span>
              <div><strong>{titre}</strong><p>{texte}</p></div></li>
          ))}
        </ol>
      </Carte>
      <Carte titre="Limites à connaître">
        <ul className="limites">{LIMITES.map((l) => <li key={l}>{l}</li>)}</ul>
      </Carte>
    </div>
  )
}
