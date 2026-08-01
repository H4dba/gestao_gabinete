import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { MapPin, Phone, Calendar } from 'lucide-react';
import { Demand, taxonomyLabel } from '@/lib/types';
import { statusMeta } from '@/lib/status';
import { openDaysInfo, formatDateBR } from '@/lib/format';

interface DemandCardProps {
  demand: Demand;
  onClick?: () => void;
  /** Show the category/subcategory (useful in the "tasks" tab and admin list) */
  showArea?: boolean;
}

export default function DemandCard({ demand, onClick, showArea = true }: DemandCardProps) {
  const meta = statusMeta(demand.status);
  const days = openDaysInfo(demand.created_at, demand.status, demand.updated_at);
  const addr =
    demand.demand_same_address === false
      ? demand.demand_address
      : demand.address;

  return (
    <Card
      onClick={onClick}
      className={`cursor-pointer transition active:scale-[0.99] hover:shadow-md ${
        demand.is_new ? 'ring-2 ring-blue-400' : ''
      }`}
    >
      <CardContent className="p-4 space-y-2">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="font-semibold text-gray-900 truncate">{demand.requester_name}</p>
            {showArea && demand.area_name && (
              <p className="text-sm text-muted-foreground truncate">{taxonomyLabel(demand)}</p>
            )}
          </div>
          <div className="flex flex-col items-end gap-1 shrink-0">
            <Badge variant="outline" className={meta.badge}>
              {meta.dot} {meta.label}
            </Badge>
            {demand.is_new && (
              <span className="text-[10px] font-bold uppercase text-blue-600">● Novo</span>
            )}
          </div>
        </div>

        {addr && (
          <p className="text-sm text-gray-600 flex items-center gap-1 truncate">
            <MapPin className="w-3.5 h-3.5 shrink-0" /> {addr}
          </p>
        )}
        <p className="text-sm text-gray-600 flex items-center gap-1 truncate">
          <Phone className="w-3.5 h-3.5 shrink-0" /> {demand.requester_phone}
        </p>

        <div className="flex items-center justify-between pt-1">
          <span className="text-xs text-muted-foreground flex items-center gap-1">
            <Calendar className="w-3.5 h-3.5" /> {formatDateBR(demand.created_at)}
          </span>
          <Badge variant="outline" className={`${days.color} border-transparent`}>
            {days.label}
          </Badge>
        </div>
      </CardContent>
    </Card>
  );
}
