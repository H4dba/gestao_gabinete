import { useState, useEffect, useCallback, useRef } from 'react';
import { client, fileUrl, uploadPdf } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { FileStack, FileText, Loader2, Paperclip, Trash2, Eye, Upload, X } from 'lucide-react';
import { toast } from 'sonner';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger,
} from '@/components/ui/dialog';
import { AgentSummary, Protocolo, ProtocoloMovement } from '@/lib/types';
import { validatePdf } from '@/lib/catalogs';
import { formatDateBR, formatDateTimeBR } from '@/lib/format';

interface Props {
  agents: AgentSummary[];
}

export default function AdminProtocolosTab({ agents }: Props) {
  const [protocolos, setProtocolos] = useState<Protocolo[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [filterAgent, setFilterAgent] = useState('all');

  const buildQuery = useCallback(() => {
    const q = new URLSearchParams();
    if (search.trim()) q.set('q', search.trim());
    if (filterAgent !== 'all') q.set('agent_id', filterAgent);
    return q.toString();
  }, [search, filterAgent]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await client.apiCall.invoke({
        url: `/api/v1/admin/protocolos?${buildQuery()}`,
        method: 'GET',
      });
      setProtocolos(res.data.items || []);
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao carregar protocolos');
    } finally {
      setLoading(false);
    }
  }, [buildQuery]);

  useEffect(() => { load(); }, [load]);

  const deleteProtocolo = async (id: number) => {
    try {
      await client.apiCall.invoke({ url: `/api/v1/admin/protocolos/${id}`, method: 'DELETE' });
      toast.success('Protocolo excluído');
      load();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir protocolo');
    }
  };

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <Input
          className="h-9 text-xs sm:col-span-2"
          placeholder="Buscar por título ou ementa"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <Select value={filterAgent} onValueChange={setFilterAgent}>
          <SelectTrigger className="h-9 text-xs"><SelectValue placeholder="Agente" /></SelectTrigger>
          <SelectContent>
            <SelectItem value="all">Todos agentes</SelectItem>
            {agents.map((a) => <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>)}
          </SelectContent>
        </Select>
      </div>

      {loading ? (
        <div className="flex justify-center py-12"><div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" /></div>
      ) : protocolos.length === 0 ? (
        <Card className="border-dashed"><CardContent className="flex flex-col items-center py-12">
          <FileStack className="w-12 h-12 text-muted-foreground mb-3" />
          <p className="text-muted-foreground text-sm">Nenhum protocolo encontrado</p>
        </CardContent></Card>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {protocolos.map((p) => (
            <Card key={p.id} className="shadow-sm">
              <CardContent className="py-3 px-4">
                <div className="flex items-start justify-between gap-2 mb-1">
                  <p className="text-sm font-medium truncate min-w-0">{p.title}</p>
                  {p.has_pdf && <Paperclip className="w-3.5 h-3.5 text-green-700 shrink-0 mt-0.5" />}
                </div>
                <p className="text-xs text-muted-foreground line-clamp-2 mb-2">{p.summary}</p>
                <div className="flex items-center gap-2 flex-wrap text-xs text-muted-foreground mb-2">
                  <Badge variant="secondary" className="text-[11px]">
                    {p.movements_count || 0} movimentaç{(p.movements_count || 0) === 1 ? 'ão' : 'ões'}
                  </Badge>
                  <span>por {p.agent_name}</span>
                  <span>{formatDateBR(p.created_at)}</span>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <ProtocoloDialog protocolo={p} onChanged={load} />
                  {p.file_key && (
                    <Button asChild size="sm" variant="outline" className="h-7 text-xs gap-1">
                      <a href={fileUrl(p.file_key)} target="_blank" rel="noreferrer">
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
                          Excluir o protocolo <strong>{p.title}</strong>? Todo o histórico de movimentação será removido.
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>Cancelar</AlertDialogCancel>
                        <AlertDialogAction
                          onClick={() => deleteProtocolo(p.id)}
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
          ))}
        </div>
      )}
    </div>
  );
}

/** Ementa completa, timeline de movimentação e o lançamento de novos andamentos. */
function ProtocoloDialog({ protocolo, onChanged }: { protocolo: Protocolo; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [movements, setMovements] = useState<ProtocoloMovement[]>([]);
  const [description, setDescription] = useState('');
  const [pdf, setPdf] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const loadMovements = useCallback(async () => {
    try {
      const res = await client.apiCall.invoke({
        url: `/api/v1/protocolos/${protocolo.id}/movements`,
        method: 'GET',
      });
      setMovements(res.data.items || []);
    } catch {
      setMovements([]);
    }
  }, [protocolo.id]);

  const onOpenChange = (next: boolean) => {
    setOpen(next);
    if (next) {
      setDescription('');
      setPdf(null);
      loadMovements();
    }
  };

  const handlePdfSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    const error = validatePdf(file);
    if (error) {
      toast.error(error);
      return;
    }
    setPdf(file);
  };

  const addMovement = async () => {
    if (!description.trim()) {
      toast.error('Descreva a movimentação');
      return;
    }
    setSaving(true);
    try {
      let fileKey: string | null = null;
      let filename: string | null = null;
      let contentType: string | null = null;
      if (pdf) {
        const uploaded = await uploadPdf(pdf);
        fileKey = uploaded.key;
        filename = uploaded.filename;
        contentType = uploaded.content_type;
      }

      await client.apiCall.invoke({
        url: `/api/v1/admin/protocolos/${protocolo.id}/movements`,
        method: 'POST',
        data: { description: description.trim(), file_key: fileKey, filename, content_type: contentType },
      });
      toast.success('Movimentação registrada');
      setDescription('');
      setPdf(null);
      await loadMovements();
      onChanged();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao registrar movimentação');
    } finally {
      setSaving(false);
    }
  };

  const deleteMovement = async (movementId: number) => {
    try {
      await client.apiCall.invoke({
        url: `/api/v1/admin/protocolos/${protocolo.id}/movements/${movementId}`,
        method: 'DELETE',
      });
      toast.success('Movimentação excluída');
      await loadMovements();
      onChanged();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao excluir movimentação');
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
        <DialogHeader><DialogTitle>{protocolo.title}</DialogTitle></DialogHeader>

        <div className="space-y-4">
          <div>
            <p className="text-xs text-muted-foreground mb-1">Ementa</p>
            <p className="text-sm whitespace-pre-wrap">{protocolo.summary}</p>
          </div>

          <p className="text-[11px] text-muted-foreground italic">
            Cadastrado por {protocolo.agent_name} em {formatDateTimeBR(protocolo.created_at)}
          </p>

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

          <div className="border-t pt-3">
            <p className="text-xs font-semibold mb-2">Histórico de movimentação</p>
            {movements.length === 0 ? (
              <p className="text-xs text-muted-foreground">Nenhuma movimentação registrada ainda.</p>
            ) : (
              <div className="space-y-3">
                {movements.map((m) => (
                  <div key={m.id} className="border-l-2 border-blue-300 pl-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm whitespace-pre-wrap min-w-0">{m.description}</p>
                      <button
                        type="button"
                        onClick={() => deleteMovement(m.id)}
                        className="shrink-0 text-muted-foreground hover:text-destructive"
                        aria-label="Excluir movimentação"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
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
                ))}
              </div>
            )}
          </div>

          <div className="border-t pt-3 space-y-2">
            <Label className="text-xs">Nova movimentação</Label>
            <Textarea
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              rows={3}
              placeholder="Descreva o andamento do protocolo..."
            />
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf,.pdf"
              onChange={handlePdfSelected}
              className="hidden"
            />
            <div className="flex items-center gap-2 flex-wrap">
              <Button
                type="button"
                size="sm"
                variant="outline"
                className="h-8 text-xs gap-1"
                onClick={() => fileInputRef.current?.click()}
              >
                <Upload className="w-3.5 h-3.5" /> {pdf ? 'Trocar PDF' : 'Anexar PDF'}
              </Button>
              {pdf && (
                <span className="flex items-center gap-1 text-xs min-w-0">
                  <FileText className="w-3.5 h-3.5 shrink-0 text-primary" />
                  <span className="truncate max-w-[160px]">{pdf.name}</span>
                  <button
                    type="button"
                    onClick={() => setPdf(null)}
                    className="text-muted-foreground hover:text-destructive"
                    aria-label="Remover anexo"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </span>
              )}
            </div>
            <p className="text-[11px] text-muted-foreground">Opcional. Apenas PDF, no máximo 5MB.</p>
            <Button size="sm" className="w-full" onClick={addMovement} disabled={saving}>
              {saving ? <><Loader2 className="w-4 h-4 animate-spin mr-2" />Registrando...</> : 'Registrar movimentação'}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
