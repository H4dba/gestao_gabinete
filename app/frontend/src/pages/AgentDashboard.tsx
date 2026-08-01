import { useAuth } from '@/lib/auth-context';
import { client } from '@/lib/api';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Loader2, LogOut, Plus, ClipboardList, Home, FileText, FileStack, Paperclip } from 'lucide-react';
import { toast } from 'sonner';
import DemandCard from '@/components/DemandCard';
import CurriculoCard from '@/components/CurriculoCard';
import BottomNav from '@/components/BottomNav';
import { useAutoRefresh } from '@/hooks/use-auto-refresh';
import { Curriculo, Demand, Protocolo } from '@/lib/types';
import { formatDateBR } from '@/lib/format';

interface Counters {
  pendentes: number;
  em_andamento: number;
  concluidas: number;
}

interface CounterItem {
  label: string;
  value: number;
  color: string;
}

function CounterPanel({ items }: { items: CounterItem[] }) {
  return (
    <div className="grid grid-cols-3 gap-2">
      {items.map((it) => (
        <Card key={it.label}>
          <CardContent className="p-3 text-center">
            <p className={`text-2xl font-bold ${it.color}`}>{it.value}</p>
            <p className="text-[11px] text-muted-foreground leading-tight">{it.label}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

const newRouteForTab: Record<string, string> = {
  demandas: '/agent/new-demand',
  tarefas: '/agent/new-demand',
  curriculos: '/agent/curriculos/new',
  protocolos: '/agent/protocolos/new',
};

function EmptyState({ icon: Icon, text }: { icon: any; text: string }) {
  return (
    <div className="text-center py-12 text-muted-foreground">
      <Icon className="w-10 h-10 mx-auto mb-3 opacity-40" />
      <p className="text-sm">{text}</p>
    </div>
  );
}

export default function AgentDashboard() {
  const { user, loading, logout } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState('demandas');
  const [myDemands, setMyDemands] = useState<Demand[]>([]);
  const [tasks, setTasks] = useState<Demand[]>([]);
  const [curriculos, setCurriculos] = useState<Curriculo[]>([]);
  const [protocolos, setProtocolos] = useState<Protocolo[]>([]);
  const [taskCounters, setTaskCounters] = useState<Counters>({ pendentes: 0, em_andamento: 0, concluidas: 0 });
  const [dataLoading, setDataLoading] = useState(true);

  useEffect(() => {
    if (!loading && !user) navigate('/');
    if (!loading && user && user.role === 'admin') navigate('/admin');
  }, [user, loading, navigate]);

  const loadData = async ({ silent = false }: { silent?: boolean } = {}) => {
    if (!silent) setDataLoading(true);
    try {
      const [demandsRes, tasksRes, curriculosRes, protocolosRes] = await Promise.all([
        client.apiCall.invoke({ url: '/api/v1/demands/my', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/tasks/my', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/curriculos/my', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/protocolos/my', method: 'GET' }),
      ]);
      setMyDemands(demandsRes.data.items || []);
      setTasks(tasksRes.data.items || []);
      setCurriculos(curriculosRes.data.items || []);
      setProtocolos(protocolosRes.data.items || []);
      setTaskCounters(tasksRes.data.counters || { pendentes: 0, em_andamento: 0, concluidas: 0 });
    } catch (err) {
      // A failed background refresh must not spam the user with toasts.
      if (!silent) toast.error('Erro ao carregar dados');
    } finally {
      if (!silent) setDataLoading(false);
    }
  };

  useEffect(() => {
    if (user && user.role !== 'admin') loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  // New demands and tasks show up without the user refreshing the page.
  useAutoRefresh(() => {
    if (user && user.role !== 'admin') loadData({ silent: true });
  });

  const demandItems = (c: Counters): CounterItem[] => [
    { label: 'Pendentes', value: c.pendentes, color: 'text-yellow-600' },
    { label: 'Em andamento', value: c.em_andamento, color: 'text-orange-600' },
    { label: 'Concluídas', value: c.concluidas, color: 'text-green-600' },
  ];

  const demandCounters: Counters = {
    pendentes: myDemands.filter((d) => d.status === 'enviada' || d.status === 'recebida').length,
    em_andamento: myDemands.filter((d) => d.status === 'em_andamento').length,
    concluidas: myDemands.filter((d) => d.status === 'concluida').length,
  };

  const curriculoItems: CounterItem[] = [
    { label: 'Aguardando vaga', value: curriculos.filter((c) => c.status === 'aguardando_vaga').length, color: 'text-yellow-600' },
    { label: 'Trabalhando', value: curriculos.filter((c) => c.status === 'trabalhando').length, color: 'text-green-600' },
    { label: 'Demitidos', value: curriculos.filter((c) => c.status === 'demitido').length, color: 'text-red-600' },
  ];

  const newTasks = tasks.filter((t) => t.is_new).length;
  const newDemands = myDemands.filter((d) => d.is_new).length;

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background pb-20">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center justify-between p-4 max-w-3xl mx-auto">
          <div className="min-w-0">
            <h1 className="text-lg font-bold text-primary truncate">Gabinete Itinerante</h1>
            <p className="text-xs text-muted-foreground truncate">Olá, {user.name}</p>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={() => navigate('/agent/new-demand')} className="gap-1 hidden sm:inline-flex">
              <Plus className="w-4 h-4" /> Nova Demanda
            </Button>
            <Button size="sm" variant="ghost" onClick={logout}>
              <LogOut className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </header>

      <main className="p-4 max-w-3xl mx-auto space-y-4">
        <Tabs value={tab} onValueChange={setTab}>
          {/* Quatro abas não cabem numa linha no celular; quebram em duas. */}
          <TabsList className="grid grid-cols-2 sm:grid-cols-4 w-full h-auto">
            <TabsTrigger value="demandas">
              Minhas Demandas
              {newDemands > 0 && <span className="ml-1 inline-flex items-center justify-center text-[10px] bg-blue-600 text-white rounded-full w-4 h-4">{newDemands}</span>}
            </TabsTrigger>
            <TabsTrigger value="tarefas">
              Minhas Tarefas
              {newTasks > 0 && <span className="ml-1 inline-flex items-center justify-center text-[10px] bg-blue-600 text-white rounded-full w-4 h-4">{newTasks}</span>}
            </TabsTrigger>
            <TabsTrigger value="curriculos">Currículos</TabsTrigger>
            <TabsTrigger value="protocolos">Protocolos</TabsTrigger>
          </TabsList>

          <TabsContent value="demandas" className="space-y-4 mt-4">
            <CounterPanel items={demandItems(demandCounters)} />
            {dataLoading ? (
              <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-primary" /></div>
            ) : myDemands.length === 0 ? (
              <EmptyState icon={FileText} text="Você ainda não cadastrou demandas." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {myDemands.map((d) => (
                  <DemandCard key={d.id} demand={d} onClick={() => navigate(`/agent/demand/${d.id}`)} />
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="tarefas" className="space-y-4 mt-4">
            <CounterPanel items={demandItems(taskCounters)} />
            {dataLoading ? (
              <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-primary" /></div>
            ) : tasks.length === 0 ? (
              <EmptyState icon={ClipboardList} text="Nenhuma tarefa nas suas áreas no momento." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {tasks.map((t) => (
                  <DemandCard key={t.id} demand={t} onClick={() => navigate(`/agent/demand/${t.id}`)} />
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="curriculos" className="space-y-4 mt-4">
            <Button size="sm" className="w-full gap-1" onClick={() => navigate('/agent/curriculos/new')}>
              <Plus className="w-4 h-4" /> Novo Currículo
            </Button>
            <CounterPanel items={curriculoItems} />
            {dataLoading ? (
              <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-primary" /></div>
            ) : curriculos.length === 0 ? (
              <EmptyState icon={FileText} text="Você ainda não cadastrou currículos." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {curriculos.map((c) => (
                  <CurriculoCard key={c.id} curriculo={c} onClick={() => navigate(`/agent/curriculo/${c.id}`)} />
                ))}
              </div>
            )}
          </TabsContent>

          <TabsContent value="protocolos" className="space-y-4 mt-4">
            <Button size="sm" className="w-full gap-1" onClick={() => navigate('/agent/protocolos/new')}>
              <Plus className="w-4 h-4" /> Novo Protocolo
            </Button>
            {dataLoading ? (
              <div className="flex justify-center py-8"><Loader2 className="w-6 h-6 animate-spin text-primary" /></div>
            ) : protocolos.length === 0 ? (
              <EmptyState icon={FileStack} text="Você ainda não cadastrou protocolos." />
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {protocolos.map((p) => (
                  <Card
                    key={p.id}
                    className="shadow-sm cursor-pointer hover:shadow-md active:scale-[0.99] transition"
                    onClick={() => navigate(`/agent/protocolo/${p.id}`)}
                  >
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-medium truncate min-w-0">{p.title}</p>
                        {p.has_pdf && <Paperclip className="w-3.5 h-3.5 text-green-700 shrink-0 mt-0.5" />}
                      </div>
                      <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{p.summary}</p>
                      <div className="flex items-center justify-between gap-2 mt-2">
                        <Badge variant="secondary" className="text-[11px]">
                          {p.movements_count || 0} movimentaç{(p.movements_count || 0) === 1 ? 'ão' : 'ões'}
                        </Badge>
                        <span className="text-xs text-muted-foreground">{formatDateBR(p.created_at)}</span>
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>
            )}
          </TabsContent>
        </Tabs>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, active: true, onClick: () => navigate('/agent') },
          // O botão "Novo" segue a aba aberta, para o agente não precisar voltar ao topo.
          { label: 'Novo', icon: Plus, onClick: () => navigate(newRouteForTab[tab] || '/agent/new-demand') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}
