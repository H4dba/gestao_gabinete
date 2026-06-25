import { TERMINAL_STATUSES } from './status';

const BR_TZ = 'America/Sao_Paulo';

/** Format an ISO/date string as DD/MM/AAAA HH:MM in Brasília time. */
export function formatDateTimeBR(value?: string | null): string {
  if (!value) return '';
  const d = new Date(value);
  if (isNaN(d.getTime())) return '';
  const parts = new Intl.DateTimeFormat('pt-BR', {
    timeZone: BR_TZ,
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).formatToParts(d);
  const get = (t: string) => parts.find((p) => p.type === t)?.value || '';
  return `${get('day')}/${get('month')}/${get('year')} ${get('hour')}:${get('minute')}`;
}

export function formatDateBR(value?: string | null): string {
  if (!value) return '';
  const d = new Date(value);
  if (isNaN(d.getTime())) return '';
  return new Intl.DateTimeFormat('pt-BR', { timeZone: BR_TZ }).format(d);
}

/** Immutable signature shown on every demand. */
export function signatureText(agentName: string, createdAt?: string | null): string {
  const dt = formatDateTimeBR(createdAt);
  const [date, time] = dt.split(' ');
  return `Solicitação registrada por ${agentName} em ${date} às ${time}`;
}

export interface OpenDaysInfo {
  days: number;
  frozen: boolean;
  label: string;
  color: string; // tailwind text/bg classes
}

/** Open-days counter. Counts up while active; freezes on terminal status. */
export function openDaysInfo(
  createdAt?: string | null,
  status?: string,
  updatedAt?: string | null
): OpenDaysInfo {
  const start = createdAt ? new Date(createdAt) : null;
  if (!start || isNaN(start.getTime())) {
    return { days: 0, frozen: false, label: '0 dias', color: 'bg-green-100 text-green-700' };
  }
  const frozen = !!status && TERMINAL_STATUSES.has(status);
  const end = frozen && updatedAt ? new Date(updatedAt) : new Date();
  const days = Math.max(0, Math.floor((end.getTime() - start.getTime()) / 86400000));

  let color = 'bg-green-100 text-green-700';
  if (days > 7) color = 'bg-red-100 text-red-700';
  else if (days >= 4) color = 'bg-yellow-100 text-yellow-700';

  let label: string;
  if (frozen) {
    const verb = status === 'concluida' ? 'Concluída' : 'Encerrada';
    label = `${verb} em ${days} ${days === 1 ? 'dia' : 'dias'}`;
  } else {
    label = `${days} ${days === 1 ? 'dia' : 'dias'} em aberto`;
  }
  return { days, frozen, label, color };
}
