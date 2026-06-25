import { useAuth } from '@/lib/auth-context';
import { client } from '@/lib/api';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Card, CardContent } from '@/components/ui/card';
import { Loader2, LogOut, Plus, ClipboardList, Home, FileText } from 'lucide-react';
import { toast } from 'sonner';
import DemandCard from '@/components/DemandCard';
import BottomNav from '@/components/BottomNav';
import { Demand } from '@/lib/types';

interface Counters {
  pendentes: number;
  em_andamento: number;
  concluidas: number;
}

function CounterPanel({ counters }: { counters: Counters }) {
  const items = [
    { label: 'Pendentes', value: counters.pendentes, color: 'text-yellow-600' },
    { label: 'Em andamento', value: counters.em_andamento, color: 'text-orange-600' },
    { label: 'Concluídas', value: counters.concluidas, color: 'text-green-600' },
  ];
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
  const [taskCounters, setTaskCounters] = useState<Counters>({ pendentes: 0, em_andamento: 0, concluidas: 0 });
  const [dataLoading, setDataLoading] = useState(true);

  useEffect(() => {
    if (!loading && !user) navigate('/');
    if (!loading && user && user.role === 'admin') navigate('/admin');
  }, [user, loading, navigate]);

  const loadData = async () => {
    setDataLoading(true);
    try {
      const [demandsRes, tasksRes] = await Promise.all([
        client.apiCall.invoke({ url: '/api/v1/demands/my', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/tasks/my', method: 'GET' }),
      ]);
      setMyDemands(demandsRes.data.items || []);
      setTasks(tasksRes.data.items || []);
      setTaskCounters(tasksRes.data.counters || { pendentes: 0, em_andamento: 0, concluidas: 0 });
    } catch (err) {
      toast.error('Erro ao carregar dados');
    } finally {
      setDataLoading(false);
    }
  };

  useEffect(() => {
    if (user && user.role !== 'admin') loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const demandCounters: Counters = {
    pendentes: myDemands.filter((d) => d.status === 'enviada' || d.status === 'recebida').length,
    em_andamento: myDemands.filter((d) => d.status === 'em_andamento').length,
    concluidas: myDemands.filter((d) => d.status === 'concluida').length,
  };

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
          <TabsList className="grid grid-cols-2 w-full">
            <TabsTrigger value="demandas">
              Minhas Demandas
              {newDemands > 0 && <span className="ml-1 inline-flex items-center justify-center text-[10px] bg-blue-600 text-white rounded-full w-4 h-4">{newDemands}</span>}
            </TabsTrigger>
            <TabsTrigger value="tarefas">
              Minhas Tarefas
              {newTasks > 0 && <span className="ml-1 inline-flex items-center justify-center text-[10px] bg-blue-600 text-white rounded-full w-4 h-4">{newTasks}</span>}
            </TabsTrigger>
          </TabsList>

          <TabsContent value="demandas" className="space-y-4 mt-4">
            <CounterPanel counters={demandCounters} />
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
            <CounterPanel counters={taskCounters} />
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
        </Tabs>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, active: true, onClick: () => navigate('/agent') },
          { label: 'Nova', icon: Plus, onClick: () => navigate('/agent/new-demand') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}
