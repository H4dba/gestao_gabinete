import { useAuth } from '@/lib/auth-context';
import { client, fileUrl } from '@/lib/api';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ArrowLeft, FileText, History, Loader2, Home, Plus, LogOut } from 'lucide-react';
import { toast } from 'sonner';
import { Protocolo, ProtocoloMovement } from '@/lib/types';
import { formatDateTimeBR } from '@/lib/format';
import BottomNav from '@/components/BottomNav';

export default function ProtocoloDetail() {
  const { id } = useParams();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [protocolo, setProtocolo] = useState<Protocolo | null>(null);
  const [movements, setMovements] = useState<ProtocoloMovement[]>([]);
  const [dataLoading, setDataLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const [detail, movs] = await Promise.all([
        client.apiCall.invoke({ url: `/api/v1/protocolos/${id}`, method: 'GET' }),
        client.apiCall.invoke({ url: `/api/v1/protocolos/${id}/movements`, method: 'GET' }),
      ]);
      setProtocolo(detail.data);
      setMovements(movs.data.items || []);
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao carregar protocolo');
      navigate('/agent');
    } finally {
      setDataLoading(false);
    }
  }, [id, navigate]);

  useEffect(() => {
    if (!user) { navigate('/'); return; }
    load();
  }, [user, navigate, load]);

  if (dataLoading || !protocolo) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background pb-24 md:pb-10">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center gap-3 p-4 max-w-2xl mx-auto">
          <Button variant="ghost" size="sm" onClick={() => navigate(-1)}>
            <ArrowLeft className="w-4 h-4" />
          </Button>
          <h1 className="text-lg font-bold text-primary truncate">Detalhes do Protocolo</h1>
        </div>
      </header>

      <main className="p-4 max-w-2xl mx-auto space-y-4">
        <p className="text-xs text-muted-foreground italic">
          Cadastrado por {protocolo.agent_name} em {formatDateTimeBR(protocolo.created_at)}
        </p>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">{protocolo.title}</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div>
              <p className="text-xs text-muted-foreground mb-1">Ementa</p>
              <p className="text-sm whitespace-pre-wrap">{protocolo.summary}</p>
            </div>
            {protocolo.file_key && (
              <a
                href={fileUrl(protocolo.file_key)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 text-sm text-blue-600"
              >
                <FileText className="w-4 h-4" /> {protocolo.filename || 'Abrir PDF'}
              </a>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm flex items-center gap-1">
              <History className="w-4 h-4" /> Histórico de Movimentação
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {movements.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhuma movimentação registrada ainda.</p>
            ) : (
              movements.map((m) => (
                <div key={m.id} className="border-l-2 border-blue-300 pl-3">
                  <p className="text-sm whitespace-pre-wrap">{m.description}</p>
                  {m.file_key && (
                    <a
                      href={fileUrl(m.file_key)}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-flex items-center gap-1 text-xs text-blue-600"
                    >
                      <FileText className="w-3.5 h-3.5" /> {m.filename || 'Abrir PDF'}
                    </a>
                  )}
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    {m.author} · {formatDateTimeBR(m.created_at)}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, active: true, onClick: () => navigate('/agent') },
          { label: 'Novo', icon: Plus, onClick: () => navigate('/agent/protocolos/new') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}
