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

export function statusMeta(status: string): StatusMeta {
  return STATUS_META[status] || { label: status, dot: '⚪', badge: 'bg-gray-100 text-gray-700 border-gray-200' };
}
