export interface Demand {
  id: number;
  agent_id: number;
  agent_name: string;
  requester_name: string;
  requester_birthdate?: string;
  requester_phone: string;
  has_whatsapp?: boolean;
  accepts_updates?: boolean;
  address?: string;
  neighborhood?: string;
  district?: string;
  reference_point?: string;
  cep?: string;
  demand_same_address?: boolean;
  demand_cep?: string;
  demand_address?: string;
  demand_neighborhood?: string;
  demand_district?: string;
  demand_reference_point?: string;
  description: string;
  area_id?: number;
  area_name?: string;
  subarea_id?: number;
  subarea_name?: string;
  photo_keys?: string;
  is_at_location?: boolean;
  latitude?: number | null;
  longitude?: number | null;
  status: string;
  created_at?: string;
  updated_at?: string;
  is_new?: boolean;
  can_edit?: boolean;
}

export interface Attachment {
  id: number;
  file_key: string;
  filename?: string;
  content_type?: string;
  uploaded_by?: string;
  uploaded_by_id?: number;
  created_at?: string;
  url?: string;
}

/** Second level of the taxonomy. Always belongs to a category (area_id). */
export interface Subarea {
  id: number;
  area_id: number;
  name: string;
  active?: boolean;
  member_count?: number;
  demand_count?: number;
}

/** First level of the taxonomy — shown in the UI as "Categoria". */
export interface Area {
  id: number;
  name: string;
  active?: boolean;
  member_count?: number;
  demand_count?: number;
  subareas?: Subarea[];
}

export interface AgentSummary {
  id: number;
  name: string;
  username: string;
  pin?: string;
  role?: string;
  email?: string;
  notify_all?: boolean;
}

/** Someone responsible for a demand, automatically or assigned by the admin. */
export interface Assignee {
  id: number;
  name: string;
  username: string;
  manual: boolean;
  reasons: string[];
}

/** Currículo de alguém encaminhado pelo mandato ao mercado de trabalho. */
export interface Curriculo {
  id: number;
  agent_id: number;
  agent_name: string;
  full_name: string;
  birth_date?: string;
  address?: string;
  neighborhood?: string;
  profession?: string;
  education: string;
  education_label?: string;
  passaporte_universitario?: boolean;
  passaporte_tecnico?: boolean;
  file_key?: string | null;
  filename?: string | null;
  content_type?: string | null;
  file_url?: string | null;
  has_pdf?: boolean;
  referred_by?: string;
  status: string;
  status_label?: string;
  created_at?: string;
  updated_at?: string;
}

export interface CurriculoStatusEntry {
  id: number;
  from_status?: string | null;
  to_status: string;
  to_status_label?: string;
  changed_by?: string;
  created_at?: string;
}

export interface CurriculoCounters {
  aguardando_vaga: number;
  trabalhando: number;
  demitido: number;
}

export interface Protocolo {
  id: number;
  agent_id: number;
  agent_name: string;
  title: string;
  summary: string;
  file_key?: string | null;
  filename?: string | null;
  content_type?: string | null;
  file_url?: string | null;
  has_pdf?: boolean;
  movements_count?: number;
  created_at?: string;
  updated_at?: string;
}

/** Um andamento no histórico de movimentação do protocolo. */
export interface ProtocoloMovement {
  id: number;
  protocolo_id: number;
  description: string;
  file_key?: string | null;
  filename?: string | null;
  content_type?: string | null;
  file_url?: string | null;
  author?: string;
  author_id?: number;
  created_at?: string;
}

/** "Categoria › Subcategoria", or just the category when there is no subcategory. */
export function taxonomyLabel(demand: Pick<Demand, "area_name" | "subarea_name">): string {
  if (demand.area_name && demand.subarea_name) {
    return `${demand.area_name} › ${demand.subarea_name}`;
  }
  return demand.area_name || "Sem categoria";
}

export function parsePhotoKeys(photoKeys?: string): string[] {
  if (!photoKeys) return [];
  try {
    const parsed = JSON.parse(photoKeys);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}
