import { useAuth } from '@/lib/auth-context';
import { client, fileUrl } from '@/lib/api';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ArrowLeft, FileText, History, Loader2, Home, Plus, LogOut } from 'lucide-react';
import { toast } from 'sonner';
import { Curriculo, CurriculoStatusEntry } from '@/lib/types';
import { curriculoStatusMeta } from '@/lib/status';
import { educationLabel } from '@/lib/catalogs';
import { formatDateBR, formatDateTimeBR } from '@/lib/format';
import BottomNav from '@/components/BottomNav';

export default function CurriculoDetail() {
  const { id } = useParams();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [curriculo, setCurriculo] = useState<Curriculo | null>(null);
  const [history, setHistory] = useState<CurriculoStatusEntry[]>([]);
  const [dataLoading, setDataLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [detail, hist] = await Promise.all([
        client.apiCall.invoke({ url: `/api/v1/curriculos/${id}`, method: 'GET' }),
        client.apiCall.invoke({ url: `/api/v1/curriculos/${id}/history`, method: 'GET' }),
      ]);
      setCurriculo(detail.data);
      setHistory(hist.data.status_history || []);
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao carregar currículo');
      navigate('/agent');
    } finally {
      setDataLoading(false);
    }
  }, [id, navigate]);

  useEffect(() => {
    if (!user) { navigate('/'); return; }
    load();
  }, [user, navigate, load]);

  if (dataLoading || !curriculo) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  const meta = curriculoStatusMeta(curriculo.status);

  return (
    <div className="min-h-screen bg-background pb-24 md:pb-10">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center gap-3 p-4 max-w-2xl mx-auto">
          <Button variant="ghost" size="sm" onClick={() => navigate(-1)}>
            <ArrowLeft className="w-4 h-4" />
          </Button>
          <h1 className="text-lg font-bold text-primary truncate">Detalhes do Currículo</h1>
        </div>
      </header>

      <main className="p-4 max-w-2xl mx-auto space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline" className={meta.badge}>{meta.dot} {meta.label}</Badge>
          <Badge variant="secondary">{educationLabel(curriculo.education)}</Badge>
        </div>

        <p className="text-xs text-muted-foreground italic">
          Cadastrado por {curriculo.agent_name} em {formatDateTimeBR(curriculo.created_at)}
        </p>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Dados Pessoais</CardTitle></CardHeader>
          <CardContent className="text-sm space-y-1">
            <Row label="Nome" value={curriculo.full_name} />
            <Row label="Nascimento" value={formatDateOnly(curriculo.birth_date)} />
            <Row label="Endereço" value={curriculo.address} />
            <Row label="Bairro" value={curriculo.neighborhood} />
            <Row label="Profissão" value={curriculo.profession} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Escolaridade</CardTitle></CardHeader>
          <CardContent className="text-sm space-y-1">
            <Row label="Nível" value={educationLabel(curriculo.education)} />
            {curriculo.passaporte_universitario && (
              <Row label="Passaporte Universitário" value="Sim" />
            )}
            {curriculo.passaporte_tecnico && <Row label="Passaporte Técnico" value="Sim" />}
            <Row label="Indicado por" value={curriculo.referred_by} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Currículo em PDF</CardTitle></CardHeader>
          <CardContent>
            {curriculo.file_key ? (
              <a
                href={fileUrl(curriculo.file_key)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 text-sm text-blue-600"
              >
                <FileText className="w-4 h-4" /> {curriculo.filename || 'Abrir currículo'}
              </a>
            ) : (
              <p className="text-sm text-muted-foreground">Nenhum currículo anexado.</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm flex items-center gap-1">
              <History className="w-4 h-4" /> Histórico de Status
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {history.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhuma mudança registrada.</p>
            ) : (
              history.map((h) => {
                const hMeta = curriculoStatusMeta(h.to_status);
                return (
                  <div key={h.id} className="flex items-center justify-between gap-2 text-sm">
                    <span className="min-w-0 truncate">{hMeta.dot} {hMeta.label}</span>
                    <span className="text-[11px] text-muted-foreground shrink-0">
                      {formatDateTimeBR(h.created_at)}
                    </span>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, active: true, onClick: () => navigate('/agent') },
          { label: 'Novo', icon: Plus, onClick: () => navigate('/agent/curriculos/new') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}

/** birth_date chega como "AAAA-MM-DD"; o Date nativo leria isso como UTC. */
function formatDateOnly(value?: string): string {
  if (!value) return '';
  return formatDateBR(`${value}T12:00:00`);
}

function Row({ label, value }: { label: string; value?: string | null }) {
  if (!value) return null;
  return (
    <div className="flex justify-between gap-3">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right font-medium">{value}</span>
    </div>
  );
}
