import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(iso: string): string {
  return new Intl.DateTimeFormat('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(iso));
}

export const ERROR_TYPE_LABELS: Record<string, string> = {
  calcul: 'Erreur de calcul',
  methode: 'Erreur de méthode',
  comprehension: 'Erreur de compréhension',
  inattention: "Erreur d'inattention",
};

export const PALIER_LABELS: Record<number, string> = {
  1: 'Indice',
  2: 'Piste',
  3: 'Étape guidée',
  4: 'Corrigé complet',
};

export const DIFFICULTY_LABELS: Record<number, string> = {
  1: 'Application directe',
  2: 'Plusieurs étapes',
  3: 'Synthèse de règles',
  4: 'Problème concret',
};
