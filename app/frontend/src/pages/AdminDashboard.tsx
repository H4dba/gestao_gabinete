import { useAuth } from '@/lib/auth-context';
import { client, downloadAuthed } from '@/lib/api';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { LogOut, Users, BarChart3, ClipboardList, Download, Layers, FileText, FileStack } from 'lucide-react';
import { toast } from 'sonner';
import { Demand, Area, AgentSummary, taxonomyLabel } from '@/lib/types';
import { statusMeta, STATUS_ORDER } from '@/lib/status';
import { DISTRICT_OPTIONS } from '@/lib/catalogs';
import { openDaysInfo, formatDateBR } from '@/lib/format';
import AdminAgentsTab from '@/components/admin/AdminAgentsTab';
import AdminAreasTab from '@/components/admin/AdminAreasTab';
import AdminCurriculosTab from '@/components/admin/AdminCurriculosTab';
import AdminProtocolosTab from '@/components/admin/AdminProtocolosTab';
import { useAutoRefresh } from '@/hooks/use-auto-refresh';

interface Stats {
  by_status: Record<string, number>;
  by_agent: Record<string, number>;
  by_area: Record<string, number>;
  by_subarea: Record<string, number>;
  total: number;
}

type TabKey = 'demands' | 'curriculos' | 'protocolos' | 'stats' | 'agents' | 'areas';

export default function AdminDashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState<TabKey>('demands');
  const [demands, setDemands] = useState<Demand[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [areas, setAreas] = useState<Area[]>([]);
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const [filterStatus, setFilterStatus] = useState('all');
  const [filterArea, setFilterArea] = useState('all');
  const [filterSubarea, setFilterSubarea] = useState('all');
  const [filterAgent, setFilterAgent] = useState('all');
  const [filterDistrict, setFilterDistrict] = useState('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sort, setSort] = useState('-created_at');

  // Subcategory options follow the selected category.
  const subareaOptions = areas.find((a) => String(a.id) === filterArea)?.subareas ?? [];

  const handleFilterAreaChange = (value: string) => {
    setFilterArea(value);
    setFilterSubarea('all');
  };

  useEffect(() => {
    if (!user) { navigate('/', { replace: true }); return; }
    if (user.role !== 'admin') { navigate('/agent', { replace: true }); }
  }, [user, navigate]);

  const buildQuery = useCallback(() => {
    const q = new URLSearchParams();
    if (filterStatus !== 'all') q.set('status', filterStatus);
    if (filterArea !== 'all') q.set('area_id', filterArea);
    if (filterSubarea !== 'all') q.set('subarea_id', filterSubarea);
    if (filterAgent !== 'all') q.set('agent_id', filterAgent);
    if (filterDistrict !== 'all') q.set('district', filterDistrict);
    if (dateFrom) q.set('date_from', dateFrom);
    if (dateTo) q.set('date_to', dateTo);
    q.set('sort', sort);
    return q.toString();
  }, [filterStatus, filterArea, filterSubarea, filterAgent, filterDistrict, dateFrom, dateTo, sort]);

  const fetchDemands = useCallback(async ({ silent = false }: { silent?: boolean } = {}) => {
    if (!silent) setLoading(true);
    try {
      const res = await client.apiCall.invoke({ url: `/api/v1/admin/demands?${buildQuery()}`, method: 'GET' });
      setDemands(res.data.items || []);
    } catch (err) {
      if (!silent) toast.error('Erro ao carregar demandas');
    } finally {
      if (!silent) setLoading(false);
    }
  }, [buildQuery]);

  const fetchMeta = useCallback(async () => {
    try {
      const [statsRes, areasRes, agentsRes] = await Promise.all([
        client.apiCall.invoke({ url: '/api/v1/admin/stats', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/areas?include_inactive=true', method: 'GET' }),
        client.apiCall.invoke({ url: '/api/v1/admin/agents', method: 'GET' }),
      ]);
      setStats(statsRes.data);
      setAreas(areasRes.data.items || []);
      setAgents(agentsRes.data.items || []);
    } catch (err) {
      // ignore
    }
  }, []);

  useEffect(() => {
    if (user?.role === 'admin') fetchMeta();
  }, [user, fetchMeta]);

  useEffect(() => {
    if (user?.role === 'admin') fetchDemands();
  }, [user, fetchDemands]);

  // New demands show up without the admin refreshing the page.
  useAutoRefresh(() => {
    if (user?.role === 'admin') {
      fetchDemands({ silent: true });
      fetchMeta();
    }
  });

  const handleExport = async () => {
    try {
      const q = new URLSearchParams();
      if (filterStatus !== 'all') q.set('status', filterStatus);
      if (filterArea !== 'all') q.set('area_id', filterArea);
      if (filterSubarea !== 'all') q.set('subarea_id', filterSubarea);
      if (filterAgent !== 'all') q.set('agent_id', filterAgent);
      if (filterDistrict !== 'all') q.set('district', filterDistrict);
      if (dateFrom) q.set('date_from', dateFrom);
      if (dateTo) q.set('date_to', dateTo);
      await downloadAuthed(`/api/v1/admin/export.xlsx?${q.toString()}`, `demandas_${new Date().toISOString().slice(0, 10)}.xlsx`);
    } catch {
      toast.error('Erro ao exportar Excel');
    }
  };

  const tabs: { key: TabKey; label: string; icon: any }[] = [
    { key: 'demands', label: 'Demandas', icon: ClipboardList },
    { key: 'curriculos', label: 'Currículos', icon: FileText },
    { key: 'protocolos', label: 'Protocolos', icon: FileStack },
    { key: 'stats', label: 'Indicadores', icon: BarChart3 },
    { key: 'agents', label: 'Agentes', icon: Users },
    { key: 'areas', label: 'Categorias', icon: Layers },
  ];

  return (
    <div className="min-h-screen bg-background">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center justify-between p-4 max-w-5xl mx-auto">
          <h1 className="text-lg font-bold text-primary">Painel Administrativo</h1>
          <Button size="sm" variant="ghost" onClick={logout}><LogOut className="w-4 h-4" /></Button>
        </div>
        {/* Seis abas não cabem numa linha no celular; quebram em duas. */}
        <div className="grid grid-cols-3 sm:grid-cols-6 border-t max-w-5xl mx-auto">
          {tabs.map((t) => (
            <button
              key={t.key}
              onClick={() => setActiveTab(t.key)}
              className={`py-2 text-xs font-medium border-b-2 transition-colors ${activeTab === t.key ? 'border-primary text-primary' : 'border-transparent text-muted-foreground'}`}
            >
              <t.icon className="w-4 h-4 mx-auto mb-0.5" />
              {t.label}
            </button>
          ))}
        </div>
      </header>

      <main className="p-4 max-w-5xl mx-auto">
        {activeTab === 'demands' && (
          <DemandsTab
            demands={demands}
            loading={loading}
            areas={areas}
            agents={agents}
            filterStatus={filterStatus} setFilterStatus={setFilterStatus}
            filterArea={filterArea} onFilterAreaChange={handleFilterAreaChange}
            filterSubarea={filterSubarea} setFilterSubarea={setFilterSubarea}
            subareaOptions={subareaOptions}
            filterAgent={filterAgent} setFilterAgent={setFilterAgent}
            filterDistrict={filterDistrict} setFilterDistrict={setFilterDistrict}
            dateFrom={dateFrom} setDateFrom={setDateFrom}
            dateTo={dateTo} setDateTo={setDateTo}
            sort={sort} setSort={setSort}
            onExport={handleExport}
            navigate={navigate}
          />
        )}
        {activeTab === 'curriculos' && <AdminCurriculosTab agents={agents} />}
        {activeTab === 'protocolos' && <AdminProtocolosTab agents={agents} />}
        {activeTab === 'stats' && <StatsTab stats={stats} />}
        {activeTab === 'agents' && <AdminAgentsTab agents={agents} reload={fetchMeta} navigate={navigate} />}
        {activeTab === 'areas' && <AdminAreasTab areas={areas} agents={agents} reload={fetchMeta} />}
      </main>
    </div>
  );
}

function DemandsTab(props: any) {
  const {
    demands, loading, areas, agents,
    filterStatus, setFilterStatus,
    filterArea, onFilterAreaChange, filterSubarea, setFilterSubarea, subareaOptions,
    filterAgent, setFilterAgent, filterDistrict, setFilterDistrict,
    dateFrom, setDateFrom, dateTo, setDateTo, sort, setSort, onExport, navigate,
  } = props;

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
        <Select value={filterStatus} onValueChange={setFilterStatus}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Status" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos status</SelectItem>
            {STATUS_ORDER.map((s) => <SelectItem key={s} value={s}>{statusMeta(s).label}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterArea} onValueChange={onFilterAreaChange}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Categoria" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas categorias</SelectItem>
            {areas.map((a: Area) => <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterSubarea} onValueChange={setFilterSubarea} disabled={subareaOptions.length === 0}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Subcategoria" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todas subcategorias</SelectItem>
            {subareaOptions.map((s: Area) => <SelectItem key={s.id} value={String(s.id)}>{s.name}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterAgent} onValueChange={setFilterAgent}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Agente" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos agentes</SelectItem>
            {agents.map((a: AgentSummary) => <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterDistrict} onValueChange={setFilterDistrict}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Distrito" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos distritos</SelectItem>
            {DISTRICT_OPTIONS.map((d) => <SelectItem key={d} value={d}>Distrito {d}</SelectItem>)}
          </SelectContent>
        </Select>
        <Input type="date" className="h-9 text-xs" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        <Input type="date" className="h-9 text-xs" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        <Select value={sort} onValueChange={setSort}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Ordenar" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="-created_at">Mais recentes</SelectItem>
            <SelectItem value="open_time">Mais antigas (tempo aberto)</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="flex justify-end">
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={onExport}>
          <Download className="w-3.5 h-3.5 mr-1" /> Exportar Excel
        </Button>
      </div>

      {loading ? (
        <div className="flex justify-center py-12"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" /></div>
      ) : demands.length === 0 ? (
        <Card className="border-dashed"><CardContent className="flex flex-col items-center py-12">
          <ClipboardList className="w-12 h-12 text-muted-foreground mb-3" />
          <p className="text-muted-foreground text-sm">Nenhuma demanda encontrada</p>
        </CardContent></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {demands.map((demand: Demand) => {
            const meta = statusMeta(demand.status);
            const days = openDaysInfo(demand.created_at, demand.status, demand.updated_at);
            return (
              <Card key={demand.id} className="shadow-sm cursor-pointer hover:shadow-md transition" onClick={() => navigate(`/admin/demand/${demand.id}`)}>
                <CardHeader className="pb-2 pt-3 px-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <CardTitle className="text-sm font-medium truncate">{demand.requester_name}</CardTitle>
                      <p className="text-xs text-muted-foreground truncate">{demand.address}</p>
                    </div>
                    <Badge variant="outline" className={meta.badge}>{meta.dot} {meta.label}</Badge>
                  </div>
                </CardHeader>
                <CardContent className="px-4 pb-3">
                  <p className="text-xs text-foreground mb-2 line-clamp-2">{demand.description}</p>
                  <div className="flex items-center justify-between flex-wrap gap-1">
                    <div className="flex items-center gap-2 min-w-0">
                      {demand.area_name && <Badge variant="secondary" className="text-xs truncate max-w-[180px]">{taxonomyLabel(demand)}</Badge>}
                      <span className="text-xs text-muted-foreground truncate">por {demand.agent_name}</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge variant="outline" className={`${days.color} border-transparent text-[10px]`}>{days.label}</Badge>
                      <span className="text-xs text-muted-foreground">{formatDateBR(demand.created_at)}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}

function StatsTab({ stats }: { stats: Stats | null }) {
  if (!stats) {
    return <div className="flex justify-center py-12"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" /></div>;
  }
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card className="md:col-span-2">
        <CardHeader className="pb-2"><CardTitle className="text-sm">Total de Demandas</CardTitle></CardHeader>
        <CardContent><p className="text-3xl font-bold text-primary">{stats.total}</p></CardContent>
      </Card>
      <StatBlock title="Por Status" entries={Object.entries(stats.by_status)} renderKey={(k) => `${statusMeta(k).dot} ${statusMeta(k).label}`} />
      <StatBlock title="Por Categoria" entries={Object.entries(stats.by_area)} />
      <StatBlock title="Por Subcategoria" entries={Object.entries(stats.by_subarea || {})} />
      <Card className="md:col-span-2">
        <CardHeader className="pb-2"><CardTitle className="text-sm">Por Agente</CardTitle></CardHeader>
        <CardContent>
          <div className="space-y-2">
            {Object.entries(stats.by_agent).map(([k, v]) => (
              <div key={k} className="flex items-center justify-between"><span className="text-xs">{k}</span><span className="text-sm font-medium">{v}</span></div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

function StatBlock({ title, entries, renderKey }: { title: string; entries: [string, number][]; renderKey?: (k: string) => string }) {
  return (
    <Card>
      <CardHeader className="pb-2"><CardTitle className="text-sm">{title}</CardTitle></CardHeader>
      <CardContent>
        <div className="space-y-2">
          {entries.map(([k, v]) => (
            <div key={k} className="flex items-center justify-between"><span className="text-xs">{renderKey ? renderKey(k) : k}</span><span className="text-sm font-medium">{v}</span></div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
