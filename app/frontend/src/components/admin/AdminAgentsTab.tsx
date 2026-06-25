import { useState } from 'react';
import { client } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Eye, Trash2, KeyRound, UserPlus } from 'lucide-react';
import { toast } from 'sonner';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { AgentSummary } from '@/lib/types';

interface Props {
  agents: AgentSummary[];
  reload: () => void;
  navigate: (path: string) => void;
}

export default function AdminAgentsTab({ agents, reload, navigate }: Props) {
  const [newName, setNewName] = useState('');
  const [adding, setAdding] = useState(false);

  const addAgent = async () => {
    if (!newName.trim()) { toast.error('Informe o nome completo'); return; }
    setAdding(true);
    try {
      const res = await client.apiCall.invoke({ url: '/api/v1/admin/agents', method: 'POST', data: { name: newName.trim() } });
      toast.success(`Agente criado: ${res.data.username} / senha ${res.data.pin}`);
      setNewName('');
      reload();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao criar agente');
    } finally {
      setAdding(false);
    }
  };

  const resetPassword = async (id: number) => {
    try {
      const res = await client.apiCall.invoke({ url: `/api/v1/admin/agents/${id}/reset-password`, method: 'POST' });
      toast.success(`Nova senha: ${res.data.pin}`);
      reload();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao redefinir senha');
    }
  };

  const deleteAgent = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/agents/${id}`, method: 'DELETE' });
      toast.success('Agente excluído');
      reload();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir agente');
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardContent className="p-4">
          <p className="text-sm font-semibold mb-2 flex items-center gap-1"><UserPlus className="w-4 h-4" /> Novo Agente</p>
          <div className="flex flex-col sm:flex-row gap-2">
            <Input placeholder="Nome completo" value={newName} onChange={(e) => setNewName(e.target.value)} />
            <Button onClick={addAgent} disabled={adding}>Cadastrar</Button>
          </div>
          <p className="text-[11px] text-muted-foreground mt-2">Usuário e senha (4 dígitos) são gerados automaticamente.</p>
        </CardContent>
      </Card>

      <div className="grid gap-2 md:grid-cols-2">
        {agents.map((agent) => (
          <Card key={agent.id} className="shadow-sm">
            <CardContent className="py-3 px-4">
              <div className="flex items-center justify-between mb-1">
                <p className="text-sm font-medium truncate">{agent.name}</p>
                <Badge variant="secondary">Agente</Badge>
              </div>
              <div className="flex items-center gap-4 text-xs text-muted-foreground mb-2 flex-wrap">
                <span>Usuário: <span className="font-mono font-medium text-foreground">{agent.username}</span></span>
                {agent.pin && <span>Senha: <span className="font-mono font-medium text-foreground">{agent.pin}</span></span>}
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => navigate(`/admin/agent/${agent.id}`)}>
                  <Eye className="w-3.5 h-3.5" /> Perfil
                </Button>
                <Button size="sm" variant="outline" className="h-7 text-xs gap-1" onClick={() => resetPassword(agent.id)}>
                  <KeyRound className="w-3.5 h-3.5" /> Nova senha
                </Button>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button size="sm" variant="destructive" className="h-7 text-xs gap-1"><Trash2 className="w-3.5 h-3.5" /> Excluir</Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>Confirmar exclusão</AlertDialogTitle>
                      <AlertDialogDescription>
                        Excluir o agente <strong>{agent.name}</strong>? As demandas cadastradas por ele permanecem no sistema.
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>Cancelar</AlertDialogCancel>
                      <AlertDialogAction onClick={() => deleteAgent(agent.id)} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Excluir</AlertDialogAction>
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
