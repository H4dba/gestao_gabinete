import { client } from '@/lib/api';
import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { ArrowLeft, Loader2 } from 'lucide-react';
import { toast } from 'sonner';
import { statusMeta } from '@/lib/status';
import { formatDateBR } from '@/lib/format';

interface TaskItem {
  id: number; requester_name: string; area_name?: string; subarea_name?: string;
  status: string; agent_name?: string; created_at?: string;
}

interface ProfileData {
  agent: { id: number; name: string; username: string; pin?: string; role: string; email?: string; notify_all?: boolean };
  stats: {
    total: number; by_status: Record<string, number>; by_area: Record<string, number>;
    task_count: number; tasks_by_status: Record<string, number>; tasks_by_area: Record<string, number>;
  };
  areas: { id: number; name: string }[];
  subareas: { id: number; name: string; area_name: string }[];
  demands: { id: number; requester_name: string; area_name?: string; subarea_name?: string; status: string; description: string; created_at?: string }[];
  tasks: TaskItem[];
}

export default function AgentProfile() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState<ProfileData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const load = async () => {
      try {
        const res = await client.apiCall.invoke({ url: `/api/v1/admin/agents/${id}/profile`, method: 'GET' });
        setData(res.data);
      } catch (err: any) {
        toast.error(err?.data?.detail || 'Erro ao carregar perfil');
        navigate('/admin');
      } finally {
        setLoading(false);
      }
    };
    if (id) load();
  }, [id, navigate]);

  if (loading || !data) {
    return <div className="min-h-screen flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>;
  }

  return (
    <div className="min-h-screen bg-background pb-10">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center gap-3 p-4 max-w-2xl mx-auto">
          <Button variant="ghost" size="sm" onClick={() => navigate('/admin')}><ArrowLeft className="w-4 h-4" /></Button>
          <h1 className="text-lg font-bold text-primary truncate">{data.agent.name}</h1>
        </div>
      </header>

      <main className="p-4 max-w-2xl mx-auto space-y-4">
        <Card>
          <CardContent className="p-4 text-sm space-y-1">
            <div className="flex justify-between"><span className="text-muted-foreground">Usuário</span><span className="font-mono">{data.agent.username}</span></div>
            {data.agent.pin && <div className="flex justify-between"><span className="text-muted-foreground">Senha</span><span className="font-mono">{data.agent.pin}</span></div>}
            {data.agent.email && <div className="flex justify-between"><span className="text-muted-foreground">E-mail</span><span className="truncate">{data.agent.email}</span></div>}
            {data.agent.notify_all && <div className="flex justify-between"><span className="text-muted-foreground">Notificações</span><span>Recebe todas as movimentações</span></div>}
          </CardContent>
        </Card>

        <div className="grid grid-cols-2 gap-2">
          <Card><CardContent className="p-3 text-center"><p className="text-2xl font-bold text-primary">{data.stats.total}</p><p className="text-[11px] text-muted-foreground">Demandas criadas</p></CardContent></Card>
          <Card><CardContent className="p-3 text-center"><p className="text-2xl font-bold text-primary">{data.stats.task_count}</p><p className="text-[11px] text-muted-foreground">Tarefas atribuídas</p></CardContent></Card>
        </div>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Categorias de responsabilidade</CardTitle></CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {data.areas.length === 0 ? <p className="text-sm text-muted-foreground">Nenhuma categoria vinculada.</p> :
              data.areas.map((a) => <Badge key={a.id} variant="secondary">{a.name}</Badge>)}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Subcategorias de responsabilidade</CardTitle></CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {data.subareas.length === 0 ? <p className="text-sm text-muted-foreground">Nenhuma subcategoria vinculada.</p> :
              data.subareas.map((s) => <Badge key={s.id} variant="secondary">{s.area_name} › {s.name}</Badge>)}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Demandas — por status</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {Object.entries(data.stats.by_status).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between text-sm"><span>{statusMeta(k).dot} {statusMeta(k).label}</span><span className="font-medium">{v}</span></div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Tarefas — por status</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {Object.keys(data.stats.tasks_by_status).length === 0 ? <p className="text-sm text-muted-foreground">Nenhuma tarefa.</p> :
              Object.entries(data.stats.tasks_by_status).map(([k, v]) => (
                <div key={k} className="flex items-center justify-between text-sm"><span>{statusMeta(k).dot} {statusMeta(k).label}</span><span className="font-medium">{v}</span></div>
              ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Demandas cadastradas</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {data.demands.length === 0 ? <p className="text-sm text-muted-foreground">Nenhuma demanda.</p> :
              data.demands.map((d) => (
                <div key={d.id} className="flex items-center justify-between border-b last:border-0 py-1.5 cursor-pointer" onClick={() => navigate(`/admin/demand/${d.id}`)}>
                  <div className="min-w-0">
                    <p className="text-sm truncate">{d.requester_name}</p>
                    <p className="text-[11px] text-muted-foreground truncate">
                      {d.area_name}{d.subarea_name ? ` › ${d.subarea_name}` : ''} · {formatDateBR(d.created_at)}
                    </p>
                  </div>
                  <Badge variant="outline" className={statusMeta(d.status).badge}>{statusMeta(d.status).label}</Badge>
                </div>
              ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Tarefas atribuídas</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {data.tasks.length === 0 ? <p className="text-sm text-muted-foreground">Nenhuma tarefa.</p> :
              data.tasks.map((t) => (
                <div key={t.id} className="flex items-center justify-between border-b last:border-0 py-1.5 cursor-pointer" onClick={() => navigate(`/admin/demand/${t.id}`)}>
                  <div className="min-w-0">
                    <p className="text-sm truncate">{t.requester_name}</p>
                    <p className="text-[11px] text-muted-foreground truncate">
                      {t.area_name}{t.subarea_name ? ` › ${t.subarea_name}` : ''} · cadastrada por {t.agent_name} · {formatDateBR(t.created_at)}
                    </p>
                  </div>
                  <Badge variant="outline" className={statusMeta(t.status).badge}>{statusMeta(t.status).label}</Badge>
                </div>
              ))}
          </CardContent>
        </Card>
      </main>
    </div>
  );
}
