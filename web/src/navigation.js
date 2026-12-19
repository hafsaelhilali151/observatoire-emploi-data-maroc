import { BookOpen, Briefcase, Code2, LayoutDashboard, MapPin, MessageSquare } from 'lucide-react'

// Pages de l'application (ordre du menu)
export const PAGES = [
  { id: 'tableau', titre: 'Tableau de bord', icone: LayoutDashboard },
  { id: 'competences', titre: 'Compétences', icone: Code2 },
  { id: 'villes', titre: 'Villes', icone: MapPin },
  { id: 'offres', titre: 'Offres', icone: Briefcase },
  { id: 'assistant', titre: 'Assistant IA', icone: MessageSquare, badge: 'bientôt' },
  { id: 'methodo', titre: 'Méthodologie', icone: BookOpen },
]
