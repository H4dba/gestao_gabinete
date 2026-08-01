import { useEffect, useState } from 'react';
import { client } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Users, Trash2, Plus, ChevronDown, ChevronUp } from 'lucide-react';
import { toast } from 'sonner';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from '@/components/ui/dialog';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Area, Subarea, AgentSummary } from '@/lib/types';

interface Props {
  areas: Area[];
  agents: AgentSummary[];
  reload: () => void;
}

export default function AdminAreasTab({ agents, reload }: Props) {
  const [areas, setAreas] = useState<Area[]>([]);
  const [newName, setNewName] = useState('');
  const [adding, setAdding] = useState(false);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());

  const fetchAreas = async () => {
    try {
      const res = await client.apiCall.invoke({ url: '/api/v1/admin/areas', method: 'GET' });
      setAreas(res.data.items || []);
    } catch {
      toast.error('Erro ao carregar categorias');
    }
  };

  useEffect(() => { fetchAreas(); }, []);

  const addArea = async () => {
    if (!newName.trim()) { toast.error('Informe o nome da categoria'); return; }
    setAdding(true);
    try {
      await client.apiCall.invoke({ url: '/api/v1/admin/areas', method: 'POST', data: { name: newName.trim() } });
      setNewName('');
      await fetchAreas();
      reload();
      toast.success('Categoria criada');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao criar categoria');
    } finally {
      setAdding(false);
    }
  };

  const toggleActive = async (area: Area) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/areas/${area.id}`, method: 'PUT', data: { active: !area.active } });
      await fetchAreas();
      reload();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao atualizar categoria');
    }
  };

  const deleteArea = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/areas/${id}`, method: 'DELETE' });
      await fetchAreas();
      reload();
      toast.success('Categoria excluída');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir categoria');
    }
  };

  const toggleExpanded = (id: number) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="p-4">
          <p className="text-sm font-semibold mb-2 flex items-center gap-1"><Plus className="w-4 h-4" /> Nova Categoria</p>
          <div className="flex flex-col sm:flex-row gap-2">
            <Input placeholder="Nome da categoria" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <Button onClick={addArea} disabled={adding}>Cadastrar</Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-2 md:grid-cols-2">
        {areas.map((area) => {
          const isOpen = expanded.has(area.id);
          return (
            <Card key={area.id} className="shadow-sm">
              <CardContent className="py-3 px-4">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-sm font-medium truncate">{area.name}</p>
                  {!area.active && <Badge variant="outline" className="text-[10px]">Inativa</Badge>}
                </div>
                <div className="flex items-center gap-3 text-xs text-muted-foreground mb-2">
                  <span>{area.member_count ?? 0} responsável(is)</span>
                  <span>{area.demand_count ?? 0} demanda(s)</span>
                  <span>{area.subareas?.length ?? 0} subcategoria(s)</span>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <ManageMembersDialog
                    title={`Responsáveis — ${area.name}`}
                    baseUrl={`/api/v1/admin/areas/${area.id}/members`}
                    agents={agents}
                    onChanged={() => { fetchAreas(); reload(); }}
                  />
                  <label className="flex items-center gap-1 text-xs">
                    <Switch checked={!!area.active} onCheckedChange={() => toggleActive(area)} /> Ativa
                  </label>
                  <Button
                    size="sm" variant="ghost" className="h-7 text-xs gap-1"
                    onClick={() => toggleExpanded(area.id)}
                  >
                    Subcategorias {isOpen ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                  </Button>
                  <AlertDialog>
                    <AlertDialogTrigger asChild>
                      <Button size="sm" variant="destructive" className="h-7 text-xs gap-1"><Trash2 className="w-3.5 h-3.5" /> Excluir</Button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>Excluir categoria</AlertDialogTitle>
                        <AlertDialogDescription>
                          Excluir a categoria <strong>{area.name}</strong>? As subcategorias e os vínculos de responsáveis serão removidos. As demandas existentes mantêm o nome da categoria.
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>Cancelar</AlertDialogCancel>
                        <AlertDialogAction onClick={() => deleteArea(area.id)} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Excluir</AlertDialogAction>
                      </AlertDialogFooter>
                    </AlertDialogContent>
                  </AlertDialog>
                </div>

                {isOpen && (
                  <SubareasPanel
                    area={area}
                    agents={agents}
                    onChanged={() => { fetchAreas(); reload(); }}
                  />
                )}
              </CardContent>
            </Card>
          );
        })}
      </div>
    </div>
  );
}

function SubareasPanel({ area, agents, onChanged }: { area: Area; agents: AgentSummary[]; onChanged: () => void }) {
  const [newName, setNewName] = useState('');
  const [adding, setAdding] = useState(false);

  const addSubarea = async () => {
    if (!newName.trim()) { toast.error('Informe o nome da subcategoria'); return; }
    setAdding(true);
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/areas/${area.id}/subareas`, method: 'POST', data: { name: newName.trim() },
      });
      setNewName('');
      onChanged();
      toast.success('Subcategoria criada');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao criar subcategoria');
    } finally {
      setAdding(false);
    }
  };

  const toggleActive = async (sub: Subarea) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/subareas/${sub.id}`, method: 'PUT', data: { active: !sub.active } });
      onChanged();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao atualizar subcategoria');
    }
  };

  const deleteSubarea = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/subareas/${id}`, method: 'DELETE' });
      onChanged();
      toast.success('Subcategoria excluída');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir subcategoria');
    }
  };

  return (
    <div className="mt-3 pt-3 border-t space-y-2">
      <div className="flex flex-col sm:flex-row gap-2">
        <Input
          placeholder="Nova subcategoria"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          className="h-8 text-xs"
        />
        <Button size="sm" className="h-8 text-xs" onClick={addSubarea} disabled={adding}>Adicionar</Button>
      </div>

      {(area.subareas ?? []).length === 0 ? (
        <p className="text-xs text-muted-foreground">Nenhuma subcategoria cadastrada.</p>
      ) : (
        <div className="space-y-1">
          {(area.subareas ?? []).map((sub) => (
            <div key={sub.id} className="flex items-center justify-between gap-2 py-1.5 border-b last:border-0">
              <div className="min-w-0">
                <p className="text-xs font-medium truncate">{sub.name}</p>
                <p className="text-[10px] text-muted-foreground">
                  {sub.member_count ?? 0} responsável(is) · {sub.demand_count ?? 0} demanda(s)
                  {!sub.active && ' · Inativa'}
                </p>
              </div>
              <div className="flex items-center gap-1 shrink-0">
                <ManageMembersDialog
                  title={`Responsáveis — ${area.name} › ${sub.name}`}
                  baseUrl={`/api/v1/admin/subareas/${sub.id}/members`}
                  agents={agents}
                  onChanged={onChanged}
                  trigger={<Button size="sm" variant="outline" className="h-6 text-[10px] px-2 gap-1"><Users className="w-3 h-3" /> Resp.</Button>}
                />
                <Switch checked={!!sub.active} onCheckedChange={() => toggleActive(sub)} className="scale-90" />
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button size="sm" variant="ghost" className="h-6 w-6 p-0 text-destructive"><Trash2 className="w-3.5 h-3.5" /></Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Excluir subcategoria</AlertDialogTitle>
                      <AlertDialogDescription>
                        Excluir <strong>{sub.name}</strong>? Os vínculos de responsáveis serão removidos. As demandas existentes mantêm o nome da subcategoria.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancelar</AlertDialogCancel>
                      <AlertDialogAction onClick={() => deleteSubarea(sub.id)} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Excluir</AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Manage who is responsible for a category or a subcategory — same shape of
 * endpoints (GET/POST base, DELETE base/:agentId), only the base URL differs. */
function ManageMembersDialog({
  title, baseUrl, agents, onChanged, trigger,
}: {
  title: string;
  baseUrl: string;
  agents: AgentSummary[];
  onChanged: () => void;
  trigger?: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const [memberIds, setMemberIds] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(false);

  const loadMembers = async () => {
    setLoading(true);
    try {
      const res = await client.apiCall.invoke({ url: baseUrl, method: 'GET' });
      setMemberIds(new Set((res.data.items || []).map((m: AgentSummary) => m.id)));
    } catch {
      toast.error('Erro ao carregar responsáveis');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { if (open) loadMembers(); /* eslint-disable-next-line */ }, [open]);

  const toggle = async (agentId: number, isMember: boolean) => {
    try {
      if (isMember) {
        await client.apiCall.invoke({ url: `${baseUrl}/${agentId}`, method: 'DELETE' });
        setMemberIds((prev) => { const n = new Set(prev); n.delete(agentId); return n; });
      } else {
        await client.apiCall.invoke({ url: baseUrl, method: 'POST', data: { agent_id: agentId } });
        setMemberIds((prev) => new Set(prev).add(agentId));
      }
      onChanged();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao atualizar responsável');
    }
  };

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        {trigger ?? <Button size="sm" variant="outline" className="h-7 text-xs gap-1"><Users className="w-3.5 h-3.5" /> Responsáveis</Button>}
      </DialogTrigger>
      <DialogContent className="max-h-[80vh] overflow-y-auto">
        <DialogHeader><DialogTitle>{title}</DialogTitle></DialogHeader>
        {loading ? (
          <p className="text-sm text-muted-foreground py-4">Carregando...</p>
        ) : (
          <div className="space-y-1">
            {agents.length === 0 && <p className="text-sm text-muted-foreground">Nenhum agente cadastrado.</p>}
            {agents.map((agent) => {
              const isMember = memberIds.has(agent.id);
              return (
                <label key={agent.id} className="flex items-center justify-between py-2 border-b last:border-0">
                  <span className="text-sm">{agent.name}</span>
                  <Switch checked={isMember} onCheckedChange={() => toggle(agent.id, isMember)} />
                </label>
              );
            })}
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
