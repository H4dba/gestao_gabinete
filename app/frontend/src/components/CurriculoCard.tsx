import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Paperclip, FileX2 } from 'lucide-react';
import { Curriculo } from '@/lib/types';
import { curriculoStatusMeta } from '@/lib/status';
import { educationLabel } from '@/lib/catalogs';
import { formatDateBR } from '@/lib/format';

interface CurriculoCardProps {
  curriculo: Curriculo;
  onClick?: () => void;
}

export default function CurriculoCard({ curriculo, onClick }: CurriculoCardProps) {
  const meta = curriculoStatusMeta(curriculo.status);

  return (
    <Card
      className={`shadow-sm transition ${onClick ? 'cursor-pointer hover:shadow-md active:scale-[0.99]' : ''}`}
      onClick={onClick}
    >
      <CardHeader className="pb-2 pt-3 px-4">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <CardTitle className="text-sm font-medium truncate">{curriculo.full_name}</CardTitle>
            <p className="text-xs text-muted-foreground truncate">
              {curriculo.profession || 'Profissão não informada'}
            </p>
          </div>
          <Badge variant="outline" className={`${meta.badge} shrink-0`}>{meta.dot} {meta.label}</Badge>
        </div>
      </CardHeader>
      <CardContent className="px-4 pb-3">
        <div className="flex items-center justify-between flex-wrap gap-1">
          <div className="flex items-center gap-2 min-w-0">
            <Badge variant="secondary" className="text-xs truncate max-w-[140px]">
              {educationLabel(curriculo.education)}
            </Badge>
            {curriculo.neighborhood && (
              <span className="text-xs text-muted-foreground truncate">{curriculo.neighborhood}</span>
            )}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {curriculo.has_pdf ? (
              <span className="flex items-center gap-1 text-[11px] text-green-700" title="Currículo anexado">
                <Paperclip className="w-3.5 h-3.5" /> PDF
              </span>
            ) : (
              <span className="flex items-center gap-1 text-[11px] text-muted-foreground" title="Sem currículo anexado">
                <FileX2 className="w-3.5 h-3.5" /> sem PDF
              </span>
            )}
            <span className="text-xs text-muted-foreground">{formatDateBR(curriculo.created_at)}</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
