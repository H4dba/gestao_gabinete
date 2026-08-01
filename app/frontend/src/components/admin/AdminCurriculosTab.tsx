import { useState, useEffect, useCallback } from 'react';
import { client, downloadAuthed, fileUrl } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Download, FileText, Paperclip, FileX2, Trash2, Eye } from 'lucide-react';
import { toast } from 'sonner';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from '@/components/ui/dialog';
import { AgentSummary, Curriculo, CurriculoCounters, CurriculoStatusEntry } from '@/lib/types';
import { CURRICULO_STATUS_ORDER, curriculoStatusMeta } from '@/lib/status';
import { EDUCATION_OPTIONS, educationLabel } from '@/lib/catalogs';
import { formatDateBR, formatDateTimeBR } from '@/lib/format';

interface Props {
  agents: AgentSummary[];
}

const EMPTY_COUNTERS: CurriculoCounters = { aguardando_vaga: 0, trabalhando: 0, demitido: 0 };

export default function AdminCurriculosTab({ agents }: Props) {
  const [curriculos, setCurriculos] = useState<Curriculo[]>([]);
  const [counters, setCounters] = useState<CurriculoCounters>(EMPTY_COUNTERS);
  const [facets, setFacets] = useState<{ professions: string[]; neighborhoods: string[] }>({
    professions: [],
    neighborhoods: [],
  });
  const [loading, setLoading] = useState(true);

  const [filterEducation, setFilterEducation] = useState('all');
  const [filterProfession, setFilterProfession] = useState('all');
  const [filterNeighborhood, setFilterNeighborhood] = useState('all');
  const [filterUniversitario, setFilterUniversitario] = useState('all');
  const [filterTecnico, setFilterTecnico] = useState('all');
  const [filterPdf, setFilterPdf] = useState('all');
  const [filterStatus, setFilterStatus] = useState('all');
  const [filterAgent, setFilterAgent] = useState('all');
  const [search, setSearch] = useState('');

  const buildQuery = useCallback(() => {
    const q = new URLSearchParams();
    if (filterEducation !== 'all') q.set('education', filterEducation);
    if (filterProfession !== 'all') q.set('profession', filterProfession);
    if (filterNeighborhood !== 'all') q.set('neighborhood', filterNeighborhood);
    if (filterUniversitario !== 'all') q.set('passaporte_universitario', filterUniversitario);
    if (filterTecnico !== 'all') q.set('passaporte_tecnico', filterTecnico);
    if (filterPdf !== 'all') q.set('has_pdf', filterPdf);
    if (filterStatus !== 'all') q.set('status', filterStatus);
    if (filterAgent !== 'all') q.set('agent_id', filterAgent);
    if (search.trim()) q.set('q', search.trim());
    return q.toString();
  }, [filterEducation, filterProfession, filterNeighborhood, filterUniversitario, filterTecnico,
      filterPdf, filterStatus, filterAgent, search]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await client.apiCall.invoke({
        url: `/api/v1/admin/curriculos?${buildQuery()}`,
        method: 'GET',
      });
      setCurriculos(res.data.items || []);
      setCounters(res.data.counters || EMPTY_COUNTERS);
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao carregar currículos');
    } finally {
      setLoading(false);
    }
  }, [buildQuery]);

  // Profissões e bairros do filtro saem do que já foi cadastrado, não de uma
  // lista fixa — o filtro nunca mostra opções sem resultado.
  const loadFacets = useCallback(async () => {
    try {
      const res = await client.apiCall.invoke({
        url: '/api/v1/admin/curriculos/facets',
        method: 'GET',
      });
      setFacets({ professions: res.data.professions || [], neighborhoods: res.data.neighborhoods || [] });
    } catch {
      // filtros continuam utilizáveis sem as facetas
    }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { loadFacets(); }, [loadFacets]);

  const handleExport = async () => {
    try {
      await downloadAuthed(
        `/api/v1/admin/curriculos/export.xlsx?${buildQuery()}`,
        `curriculos_${new Date().toISOString().slice(0, 10)}.xlsx`,
      );
    } catch {
      toast.error('Erro ao exportar Excel');
    }
  };

  const reload = () => { load(); loadFacets(); };

  const deleteCurriculo = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/curriculos/${id}`, method: 'DELETE' });
      toast.success('Currículo excluído');
      reload();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir currículo');
    }
  };

  const counterItems = [
    { label: 'Aguardando vaga', value: counters.aguardando_vaga, color: 'text-yellow-600' },
    { label: 'Trabalhando', value: counters.trabalhando, color: 'text-green-600' },
    { label: 'Demitidos', value: counters.demitido, color: 'text-red-600' },
  ];

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-3 gap-2">
        {counterItems.map((it) => (
          <Card key={it.label}>
            <CardContent className="p-3 text-center">
              <p className={`text-2xl font-bold ${it.color}`}>{it.value}</p>
              <p className="text-[11px] text-muted-foreground leading-tight">{it.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
        <Input
          className="h-9 text-xs"
          placeholder="Buscar por nome"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select value={filterStatus} onValueChange={setFilterStatus}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Status" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos status</SelectItem>
            {CURRICULO_STATUS_ORDER.map((s) => (
              <SelectItem key={s} value={s}>{curriculoStatusMeta(s).dot} {curriculoStatusMeta(s).label}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={filterEducation} onValueChange={setFilterEducation}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Escolaridade" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Toda escolaridade</SelectItem>
            {EDUCATION_OPTIONS.map((o) => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterProfession} onValueChange={setFilterProfession}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Profissão" /></SelectTrigger>
          <SelectContent className="max-h-72">
            <SelectItem value="all">Todas profissões</SelectItem>
            {facets.professions.map((p) => <SelectItem key={p} value={p}>{p}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterNeighborhood} onValueChange={setFilterNeighborhood}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Bairro" /></SelectTrigger>
          <SelectContent className="max-h-72">
            <SelectItem value="all">Todos bairros</SelectItem>
            {facets.neighborhoods.map((n) => <SelectItem key={n} value={n}>{n}</SelectItem>)}
          </SelectContent>
        </Select>
        <Select value={filterUniversitario} onValueChange={setFilterUniversitario}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Passap. Universitário" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Passap. Universitário</SelectItem>
            <SelectItem value="true">Com Passap. Universitário</SelectItem>
            <SelectItem value="false">Sem Passap. Universitário</SelectItem>
          </SelectContent>
        </Select>
        <Select value={filterTecnico} onValueChange={setFilterTecnico}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Passap. Técnico" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Passap. Técnico</SelectItem>
            <SelectItem value="true">Com Passap. Técnico</SelectItem>
            <SelectItem value="false">Sem Passap. Técnico</SelectItem>
          </SelectContent>
        </Select>
        <Select value={filterPdf} onValueChange={setFilterPdf}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Anexo" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Com ou sem PDF</SelectItem>
            <SelectItem value="true">Com PDF anexado</SelectItem>
            <SelectItem value="false">Sem PDF anexado</SelectItem>
          </SelectContent>
        </Select>
        <Select value={filterAgent} onValueChange={setFilterAgent}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Agente" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos agentes</SelectItem>
            {agents.map((a) => <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      <div className="flex justify-end">
        <Button size="sm" variant="outline" className="h-8 text-xs" onClick={handleExport}>
          <Download className="w-3.5 h-3.5 mr-1" /> Exportar para Excel
        </Button>
      </div>

      {loading ? (
        <div className="flex justify-center py-12"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" /></div>
      ) : curriculos.length === 0 ? (
        <Card className="border-dashed"><CardContent className="flex flex-col items-center py-12">
          <FileText className="w-12 h-12 text-muted-foreground mb-3" />
          <p className="text-muted-foreground text-sm">Nenhum currículo encontrado</p>
        </CardContent></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {curriculos.map((c) => {
            const meta = curriculoStatusMeta(c.status);
            return (
              <Card key={c.id} className="shadow-sm">
                <CardContent className="py-3 px-4">
                  <div className="flex items-start justify-between gap-2 mb-1">
                    <div className="min-w-0">
                      <p className="text-sm font-medium truncate">{c.full_name}</p>
                      <p className="text-xs text-muted-foreground truncate">
                        {c.profession || 'Profissão não informada'}
                      </p>
                    </div>
                    <Badge variant="outline" className={`${meta.badge} shrink-0`}>{meta.dot} {meta.label}</Badge>
                  </div>

                  <div className="flex items-center gap-2 flex-wrap text-xs text-muted-foreground mb-2">
                    <Badge variant="secondary" className="text-[11px]">{educationLabel(c.education)}</Badge>
                    {c.neighborhood && <span className="truncate">{c.neighborhood}</span>}
                    <span>por {c.agent_name}</span>
                    <span>{formatDateBR(c.created_at)}</span>
                    {c.has_pdf ? (
                      <span className="flex items-center gap-1 text-green-700"><Paperclip className="w-3 h-3" /> PDF</span>
                    ) : (
                      <span className="flex items-center gap-1"><FileX2 className="w-3 h-3" /> sem PDF</span>
                    )}
                  </div>

                  <div className="flex items-center gap-2 flex-wrap">
                    <CurriculoDialog curriculo={c} onChanged={reload} />
                    {c.file_key && (
                      <Button asChild size="sm" variant="outline" className="h-7 text-xs gap-1">
                        <a href={fileUrl(c.file_key)} target="_blank" rel="noreferrer">
                          <FileText className="w-3.5 h-3.5" /> Ver PDF
                        </a>
                      </Button>
                    )}
                    <AlertDialog>
                      <AlertDialogTrigger asChild>
                        <Button size="sm" variant="destructive" className="h-7 text-xs gap-1">
                          <Trash2 className="w-3.5 h-3.5" /> Excluir
                        </Button>
                      </AlertDialogTrigger>
                      <AlertDialogContent>
                        <AlertDialogHeader>
                          <AlertDialogTitle>Confirmar exclusão</AlertDialogTitle>
                          <AlertDialogDescription>
                            Excluir o currículo de <strong>{c.full_name}</strong>? O histórico de status também será removido.
                          </AlertDialogDescription>
                        </AlertDialogHeader>
                        <AlertDialogFooter>
                          <AlertDialogCancel>Cancelar</AlertDialogCancel>
                          <AlertDialogAction
                            onClick={() => deleteCurriculo(c.id)}
                            className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                          >
                            Excluir
                          </AlertDialogAction>
                        </AlertDialogFooter>
                      </AlertDialogContent>
                    </AlertDialog>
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

/** Detalhe do currículo com a troca de status (exclusiva do admin) e o histórico. */
function CurriculoDialog({ curriculo, onChanged }: { curriculo: Curriculo; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [history, setHistory] = useState<CurriculoStatusEntry[]>([]);
  const [status, setStatus] = useState(curriculo.status);
  const [saving, setSaving] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const res = await client.apiCall.invoke({
        url: `/api/v1/curriculos/${curriculo.id}/history`,
        method: 'GET',
      });
      setHistory(res.data.status_history || []);
    } catch {
      setHistory([]);
    }
  }, [curriculo.id]);

  const onOpenChange = (next: boolean) => {
    setOpen(next);
    if (next) {
      setStatus(curriculo.status);
      loadHistory();
    }
  };

  const save = async (nextStatus: string) => {
    setSaving(true);
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/curriculos/${curriculo.id}/status`,
        method: 'PUT',
        data: { status: nextStatus },
      });
      setStatus(nextStatus);
      toast.success('Status atualizado');
      await loadHistory();
      onChanged();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao atualizar status');
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogTrigger asChild>
        <Button size="sm" variant="outline" className="h-7 text-xs gap-1">
          <Eye className="w-3.5 h-3.5" /> Detalhes
        </Button>
      </DialogTrigger>
      <DialogContent className="max-h-[80vh] overflow-y-auto">
        <DialogHeader><DialogTitle>{curriculo.full_name}</DialogTitle></DialogHeader>

        <div className="space-y-4">
          <div className="text-sm space-y-1">
            <Row label="Nascimento" value={formatDateOnly(curriculo.birth_date)} />
            <Row label="Endereço" value={curriculo.address} />
            <Row label="Bairro" value={curriculo.neighborhood} />
            <Row label="Profissão" value={curriculo.profession} />
            <Row label="Escolaridade" value={educationLabel(curriculo.education)} />
            {curriculo.passaporte_universitario && <Row label="Passaporte Universitário" value="Sim" />}
            {curriculo.passaporte_tecnico && <Row label="Passaporte Técnico" value="Sim" />}
            <Row label="Indicado por" value={curriculo.referred_by} />
            <Row label="Cadastrado por" value={curriculo.agent_name} />
            <Row label="Data de cadastro" value={formatDateTimeBR(curriculo.created_at)} />
          </div>

          {curriculo.file_key && (
            <a
              href={fileUrl(curriculo.file_key)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 text-sm text-blue-600"
            >
              <FileText className="w-4 h-4" /> {curriculo.filename || 'Abrir currículo'}
            </a>
          )}

          <div>
            <Label className="text-xs">Situação profissional</Label>
            <Select value={status} onValueChange={save} disabled={saving}>
              <SelectTrigger><SelectValue /></SelectTrigger>
              <SelectContent>
                {CURRICULO_STATUS_ORDER.map((s) => (
                  <SelectItem key={s} value={s}>
                    {curriculoStatusMeta(s).dot} {curriculoStatusMeta(s).label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            {status === 'demitido' && (
              <div className="mt-2 rounded-md border border-yellow-200 bg-yellow-50 p-2">
                <p className="text-xs text-yellow-900">
                  Candidato demitido está disponível para uma nova oportunidade.
                </p>
                <Button
                  size="sm"
                  variant="outline"
                  className="h-7 text-xs mt-2"
                  disabled={saving}
                  onClick={() => save('aguardando_vaga')}
                >
                  Marcar como Aguardando Vaga
                </Button>
              </div>
            )}
          </div>

          <div>
            <p className="text-xs font-semibold mb-2">Histórico de status</p>
            {history.length === 0 ? (
              <p className="text-xs text-muted-foreground">Nenhuma mudança registrada.</p>
            ) : (
              <div className="space-y-1">
                {history.map((h) => {
                  const hMeta = curriculoStatusMeta(h.to_status);
                  return (
                    <div key={h.id} className="flex items-center justify-between gap-2 text-xs">
                      <span className="min-w-0 truncate">
                        {hMeta.dot} {hMeta.label}
                        {h.changed_by && <span className="text-muted-foreground"> · {h.changed_by}</span>}
                      </span>
                      <span className="text-muted-foreground shrink-0">{formatDateTimeBR(h.created_at)}</span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </DialogContent>
    </Dialog>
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
