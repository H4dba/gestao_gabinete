import { useEffect, useState } from 'react';
import { client } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Switch } from '@/components/ui/switch';
import { Users, Trash2, Plus } from 'lucide-react';
import { toast } from 'sonner';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from '@/components/ui/dialog';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Area, AgentSummary } from '@/lib/types';

interface Props {
  areas: Area[];
  agents: AgentSummary[];
  reload: () => void;
}

export default function AdminAreasTab({ agents, reload }: Props) {
  const [areas, setAreas] = useState<Area[]>([]);
  const [newName, setNewName] = useState('');
  const [adding, setAdding] = useState(false);

  const fetchAreas = async () => {
    try {
      const res = await client.apiCall.invoke({ url: '/api/v1/admin/areas', method: 'GET' });
      setAreas(res.data.items || []);
    } catch {
      toast.error('Erro ao carregar áreas');
    }
  };

  useEffect(() => { fetchAreas(); }, []);

  const addArea = async () => {
    if (!newName.trim()) { toast.error('Informe o nome da área'); return; }
    setAdding(true);
    try {
      await client.apiCall.invoke({ url: '/api/v1/admin/areas', method: 'POST', data: { name: newName.trim() } });
      setNewName('');
      await fetchAreas();
      reload();
      toast.success('Área criada');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao criar área');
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
      toast.error(err?.data?.detail || 'Erro ao atualizar área');
    }
  };

  const deleteArea = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/areas/${id}`, method: 'DELETE' });
      await fetchAreas();
      reload();
      toast.success('Área excluída');
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir área');
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="p-4">
          <p className="text-sm font-semibold mb-2 flex items-center gap-1"><Plus className="w-4 h-4" /> Nova Área</p>
          <div className="flex flex-col sm:flex-row gap-2">
            <Input placeholder="Nome da área" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <Button onClick={addArea} disabled={adding}>Cadastrar</Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-2 md:grid-cols-2">
        {areas.map((area) => (
          <Card key={area.id} className="shadow-sm">
            <CardContent className="py-3 px-4">
              <div className="flex items-center justify-between mb-2">
                <p className="text-sm font-medium truncate">{area.name}</p>
                {!area.active && <Badge variant="outline" className="text-[10px]">Inativa</Badge>}
              </div>
              <div className="flex items-center gap-3 text-xs text-muted-foreground mb-2">
                <span>{area.member_count ?? 0} responsável(is)</span>
                <span>{area.demand_count ?? 0} demanda(s)</span>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <ManageMembersDialog area={area} agents={agents} onChanged={() => { fetchAreas(); reload(); }} />
                <label className="flex items-center gap-1 text-xs">
                  <Switch checked={!!area.active} onCheckedChange={() => toggleActive(area)} /> Ativa
                </label>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button size="sm" variant="destructive" className="h-7 text-xs gap-1"><Trash2 className="w-3.5 h-3.5" /> Excluir</Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Excluir área</AlertDialogTitle>
                      <AlertDialogDescription>
                        Excluir a área <strong>{area.name}</strong>? Os vínculos de responsáveis serão removidos. As demandas existentes mantêm o nome da área.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancelar</AlertDialogCancel>
                      <AlertDialogAction onClick={() => deleteArea(area.id)} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Excluir</AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}

function ManageMembersDialog({ area, agents, onChanged }: { area: Area; agents: AgentSummary[]; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [memberIds, setMemberIds] = useState<Set<number>>(new Set());
  const [loading, setLoading] = useState(false);

  const loadMembers = async () => {
    setLoading(true);
    try {
      const res = await client.apiCall.invoke({ url: `/api/v1/admin/areas/${area.id}/members`, method: 'GET' });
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
        await client.apiCall.invoke({ url: `/api/v1/admin/areas/${area.id}/members/${agentId}`, method: 'DELETE' });
        setMemberIds((prev) => { const n = new Set(prev); n.delete(agentId); return n; });
      } else {
        await client.apiCall.invoke({ url: `/api/v1/admin/areas/${area.id}/members`, method: 'POST', data: { agent_id: agentId } });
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
        <Button size="sm" variant="outline" className="h-7 text-xs gap-1"><Users className="w-3.5 h-3.5" /> Responsáveis</Button>
      </DialogTrigger>
      <DialogContent className="max-h-[80vh] overflow-y-auto">
        <DialogHeader><DialogTitle>Responsáveis — {area.name}</DialogTitle></DialogHeader>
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
