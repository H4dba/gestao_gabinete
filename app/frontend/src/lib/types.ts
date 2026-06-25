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
  demand_same_address?: boolean;
  demand_address?: string;
  demand_neighborhood?: string;
  demand_district?: string;
  demand_reference_point?: string;
  description: string;
  area_id?: number;
  area_name?: string;
  photo_keys?: string;
  is_at_location?: boolean;
  latitude?: number | null;
  longitude?: number | null;
  status: string;
  created_at?: string;
  updated_at?: string;
  is_new?: boolean;
}

export interface Area {
  id: number;
  name: string;
  active?: boolean;
  member_count?: number;
  demand_count?: number;
}

export interface AgentSummary {
  id: number;
  name: string;
  username: string;
  pin?: string;
  role?: string;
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
