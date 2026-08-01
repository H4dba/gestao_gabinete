// Demand status metadata: labels, colors and ordering.

export type DemandStatus =
  | 'enviada'
  | 'recebida'
  | 'em_andamento'
  | 'concluida'
  | 'recusada';

export interface StatusMeta {
  label: string;
  dot: string; // emoji indicator
  badge: string; // tailwind classes for the badge
}

export const STATUS_META: Record<string, StatusMeta> = {
  enviada: { label: 'Enviada', dot: '🔵', badge: 'bg-blue-100 text-blue-800 border-blue-200' },
  recebida: { label: 'Recebida', dot: '🟡', badge: 'bg-yellow-100 text-yellow-800 border-yellow-200' },
  em_andamento: { label: 'Em andamento', dot: '🟠', badge: 'bg-orange-100 text-orange-800 border-orange-200' },
  concluida: { label: 'Concluída', dot: '🟢', badge: 'bg-green-100 text-green-800 border-green-200' },
  recusada: { label: 'Recusada', dot: '🔴', badge: 'bg-red-100 text-red-800 border-red-200' },
};

export const STATUS_ORDER: DemandStatus[] = [
  'enviada',
  'recebida',
  'em_andamento',
  'concluida',
  'recusada',
];

export const TERMINAL_STATUSES = new Set(['concluida', 'recusada']);

const FALLBACK_META: StatusMeta = { label: '', dot: '⚪', badge: 'bg-gray-100 text-gray-700 border-gray-200' };

export function statusMeta(status: string): StatusMeta {
  return STATUS_META[status] || { ...FALLBACK_META, label: status };
}

// Situação profissional do candidato cadastrado na aba Currículos.
export type CurriculoStatus = 'aguardando_vaga' | 'trabalhando' | 'demitido';

export const CURRICULO_STATUS_META: Record<string, StatusMeta> = {
  aguardando_vaga: { label: 'Aguardando Vaga', dot: '🟡', badge: 'bg-yellow-100 text-yellow-800 border-yellow-200' },
  trabalhando: { label: 'Trabalhando', dot: '🟢', badge: 'bg-green-100 text-green-800 border-green-200' },
  demitido: { label: 'Demitido', dot: '🔴', badge: 'bg-red-100 text-red-800 border-red-200' },
};

export const CURRICULO_STATUS_ORDER: CurriculoStatus[] = [
  'aguardando_vaga',
  'trabalhando',
  'demitido',
];

export function curriculoStatusMeta(status: string): StatusMeta {
  return CURRICULO_STATUS_META[status] || { ...FALLBACK_META, label: status };
}
