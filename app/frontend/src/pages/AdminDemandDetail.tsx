import { client, fileUrl } from '@/lib/api';
import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '@/lib/auth-context';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { ArrowLeft, Loader2, MapPin, MessageSquare, History, Save, UserPlus, X } from 'lucide-react';
import { toast } from 'sonner';
import { Demand, Attachment, AgentSummary, Assignee, parsePhotoKeys, taxonomyLabel } from '@/lib/types';
import { statusMeta, STATUS_ORDER } from '@/lib/status';
import { openDaysInfo, signatureText, formatDateTimeBR } from '@/lib/format';
import DemandAttachments from '@/components/DemandAttachments';

interface FeedbackItem { author?: string; message: string; created_at?: string; }
interface StatusItem { from_status?: string; to_status: string; changed_by?: string; created_at?: string; }

export default function AdminDemandDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [demand, setDemand] = useState<Demand | null>(null);
  const [feedbacks, setFeedbacks] = useState<FeedbackItem[]>([]);
  const [statusHistory, setStatusHistory] = useState<StatusItem[]>([]);
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [assignees, setAssignees] = useState<Assignee[]>([]);
  const [agents, setAgents] = useState<AgentSummary[]>([]);
  const [loading, setLoading] = useState(true);

  const [newStatus, setNewStatus] = useState('');
  const [feedback, setFeedback] = useState('');
  const [saving, setSaving] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const [d, h, a] = await Promise.all([
        client.apiCall.invoke({ url: `/api/v1/demands/${id}`, method: 'GET' }),
        client.apiCall.invoke({ url: `/api/v1/demands/${id}/history`, method: 'GET' }),
        client.apiCall.invoke({ url: `/api/v1/admin/demands/${id}/assignees`, method: 'GET' }),
      ]);
      setDemand(d.data);
      setNewStatus(d.data.status);
      setFeedbacks(h.data.feedbacks || []);
      setStatusHistory(h.data.status_history || []);
      setAttachments(h.data.attachments || []);
      setAssignees(a.data.items || []);
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao carregar demanda');
      navigate('/admin');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { if (id) load(); /* eslint-disable-next-line */ }, [id]);

  useEffect(() => {
    client.apiCall.invoke({ url: '/api/v1/admin/agents', method: 'GET' })
      .then((res) => setAgents(res.data.items || []))
      .catch(() => {});
  }, []);

  const assignAgent = async (agentId: string) => {
    if (!demand || !agentId) return;
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/demands/${demand.id}/assignees`, method: 'POST', data: { agent_id: Number(agentId) },
      });
      toast.success('Tarefa atribuída');
      await load();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao atribuir tarefa');
    }
  };

  const unassignAgent = async (agentId: number) => {
    if (!demand) return;
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/demands/${demand.id}/assignees/${agentId}`, method: 'DELETE',
      });
      toast.success('Atribuição removida');
      await load();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao remover atribuição');
    }
  };

  const handleSave = async () => {
    if (!demand) return;
    if (newStatus === 'recusada' && !feedback.trim()) {
      toast.error('Informe o motivo da recusa.');
      return;
    }
    setSaving(true);
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/demands/${demand.id}/status`,
        method: 'PUT',
        data: {
          status: newStatus !== demand.status ? newStatus : null,
          feedback: feedback.trim() || null,
        },
      });
      setFeedback('');
      toast.success('Demanda atualizada');
      await load();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao salvar');
    } finally {
      setSaving(false);
    }
  };

  if (loading || !demand) {
    return <div className="min-h-screen flex items-center justify-center"><Loader2 className="w-8 h-8 animate-spin text-primary" /></div>;
  }

  const meta = statusMeta(demand.status);
  const days = openDaysInfo(demand.created_at, demand.status, demand.updated_at);
  const photos = parsePhotoKeys(demand.photo_keys);
  const showDemandAddr = demand.demand_same_address === false;

  return (
    <div className="min-h-screen bg-background pb-10">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center gap-3 p-4 max-w-2xl mx-auto">
          <Button variant="ghost" size="sm" onClick={() => navigate('/admin')}><ArrowLeft className="w-4 h-4" /></Button>
          <h1 className="text-lg font-bold text-primary truncate">Demanda #{demand.id}</h1>
        </div>
      </header>

      <main className="p-4 max-w-2xl mx-auto space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline" className={meta.badge}>{meta.dot} {meta.label}</Badge>
          <Badge variant="outline" className={`${days.color} border-transparent`}>{days.label}</Badge>
          {demand.area_name && <Badge variant="secondary">{taxonomyLabel(demand)}</Badge>}
        </div>
        <p className="text-xs text-muted-foreground italic">{signatureText(demand.agent_name, demand.created_at)}</p>

        {/* Update status + feedback */}
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Atualizar Demanda</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div>
              <Label className="text-xs">Status</Label>
              <Select value={newStatus} onValueChange={setNewStatus}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {STATUS_ORDER.map((s) => <SelectItem key={s} value={s}>{statusMeta(s).dot} {statusMeta(s).label}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs">
                Feedback {newStatus === 'recusada' && <span className="text-red-600">(motivo obrigatório)</span>}
              </Label>
              <Textarea value={feedback} onChange={(e) => setFeedback(e.target.value)} rows={3} placeholder="Escreva um feedback para o agente/responsáveis..." />
            </div>
            <Button onClick={handleSave} disabled={saving} className="w-full gap-1">
              {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />} Salvar
            </Button>
          </CardContent>
        </Card>

        {/* Requester */}
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Solicitante</CardTitle></CardHeader>
          <CardContent className="text-sm space-y-1">
            <Row label="Nome" value={demand.requester_name} />
            <Row label="Nascimento" value={demand.requester_birthdate} />
            <Row label="Telefone" value={demand.requester_phone} />
            <Row label="WhatsApp" value={demand.has_whatsapp ? 'Sim' : 'Não'} />
            <Row label="Aceita comunicados" value={demand.accepts_updates ? 'Sim' : 'Não'} />
            <Row label="Endereço" value={demand.address} />
            <Row label="Bairro" value={demand.neighborhood} />
            <Row label="Distrito" value={demand.district} />
            <Row label="Ponto de referência" value={demand.reference_point} />
          </CardContent>
        </Card>

        {showDemandAddr && (
          <Card>
            <CardHeader className="pb-2"><CardTitle className="text-sm">Local da Demanda</CardTitle></CardHeader>
            <CardContent className="text-sm space-y-1">
              <Row label="Endereço" value={demand.demand_address} />
              <Row label="Bairro" value={demand.demand_neighborhood} />
              <Row label="Distrito" value={demand.demand_district} />
              <Row label="Ponto de referência" value={demand.demand_reference_point} />
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm">Descrição</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <p className="text-sm whitespace-pre-wrap">{demand.description}</p>
            {photos.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {photos.map((key) => (
                  <a key={key} href={fileUrl(key)} target="_blank" rel="noreferrer" className="block w-28 h-28 rounded overflow-hidden border">
                    <img src={fileUrl(key)} alt="Foto da demanda" className="w-full h-full object-cover" />
                  </a>
                ))}
              </div>
            )}
            {demand.latitude != null && demand.longitude != null && (
              <a className="text-sm text-blue-600 inline-flex items-center gap-1" target="_blank" rel="noreferrer"
                 href={`https://www.google.com/maps?q=${demand.latitude},${demand.longitude}`}>
                <MapPin className="w-4 h-4" /> Ver localização GPS
              </a>
            )}
          </CardContent>
        </Card>

        {/* Responsibles: automatic (by category/subcategory) + manual assignment */}
        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm flex items-center gap-1"><UserPlus className="w-4 h-4" /> Responsáveis pela tarefa</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {assignees.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhum responsável vinculado a esta demanda ainda.</p>
            ) : (
              <div className="space-y-2">
                {assignees.map((a) => (
                  <div key={a.id} className="flex items-center justify-between gap-2 text-sm">
                    <div className="min-w-0">
                      <p className="font-medium truncate">{a.name}</p>
                      <p className="text-[11px] text-muted-foreground truncate">{a.reasons.join(' · ')}</p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <Badge variant={a.manual ? 'default' : 'outline'} className="text-[10px]">
                        {a.manual ? 'Manual' : 'Automático'}
                      </Badge>
                      {a.manual && (
                        <Button size="sm" variant="ghost" className="h-6 w-6 p-0" onClick={() => unassignAgent(a.id)}>
                          <X className="w-3.5 h-3.5" />
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
            <div>
              <Label className="text-xs">Atribuir manualmente a outro usuário</Label>
              <Select value="" onValueChange={assignAgent}>
                <SelectTrigger><SelectValue placeholder="Selecione um usuário" /></SelectTrigger>
                <SelectContent>
                  {agents.filter((ag) => !assignees.some((a) => a.id === ag.id)).map((ag) => (
                    <SelectItem key={ag.id} value={String(ag.id)}>{ag.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm flex items-center gap-1"><MessageSquare className="w-4 h-4" /> Feedbacks</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {feedbacks.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nenhum feedback ainda.</p>
            ) : feedbacks.map((f, i) => (
              <div key={i} className="border-l-2 border-blue-300 pl-3">
                <p className="text-sm whitespace-pre-wrap">{f.message}</p>
                <p className="text-[11px] text-muted-foreground mt-0.5">{f.author} · {formatDateTimeBR(f.created_at)}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Attachments (documents, photos, videos) */}
        <DemandAttachments
          demandId={demand.id}
          attachments={attachments}
          canEdit
          currentUserId={user?.id}
          isAdmin={user?.role === 'admin'}
          onChange={load}
        />

        <Card>
          <CardHeader className="pb-2"><CardTitle className="text-sm flex items-center gap-1"><History className="w-4 h-4" /> Histórico de Status</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {statusHistory.map((h, i) => (
              <div key={i} className="flex items-center justify-between text-sm">
                <span>{statusMeta(h.to_status).dot} {statusMeta(h.to_status).label} {h.changed_by && <span className="text-muted-foreground text-xs">por {h.changed_by}</span>}</span>
                <span className="text-[11px] text-muted-foreground">{formatDateTimeBR(h.created_at)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </main>
    </div>
  );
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
