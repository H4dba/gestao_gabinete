import { useRef, useState } from 'react';
import { client, fileUrl, uploadFile } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Paperclip, Upload, Loader2, FileText, Video, Image as ImageIcon, X } from 'lucide-react';
import { toast } from 'sonner';
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent,
  AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Attachment } from '@/lib/types';
import { formatDateTimeBR } from '@/lib/format';

const ACCEPT =
  'image/*,video/*,application/pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt,.csv,.odt,.ods';

function isImage(a: Attachment): boolean {
  const t = a.content_type || '';
  if (t.startsWith('image/')) return true;
  return /\.(jpg|jpeg|png|webp|gif|heic)$/i.test(a.file_key);
}

function isVideo(a: Attachment): boolean {
  const t = a.content_type || '';
  if (t.startsWith('video/')) return true;
  return /\.(mp4|mov|webm|avi|mkv|m4v|3gp)$/i.test(a.file_key);
}

interface Props {
  demandId: number | string;
  attachments: Attachment[];
  canEdit: boolean;
  currentUserId?: number;
  isAdmin?: boolean;
  onChange: () => void; // reload after upload/delete
}

export default function DemandAttachments({
  demandId,
  attachments,
  canEdit,
  currentUserId,
  isAdmin,
  onChange,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const handleSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;
    setUploading(true);
    // Each file is independent: one failing must not stop the rest from
    // uploading, and we tell the user exactly how many succeeded/failed.
    let succeeded = 0;
    for (const file of files) {
      try {
        const res = await uploadFile(file);
        await client.apiCall.invoke({
          url: `/api/v1/demands/${demandId}/attachments`,
          method: 'POST',
          data: {
            file_key: res.key,
            filename: res.filename || file.name,
            content_type: res.content_type || file.type,
          },
        });
        succeeded += 1;
      } catch (err: any) {
        toast.error(`${file.name}: ${err?.data?.detail || 'erro ao enviar'}`);
      }
    }
    if (succeeded > 0) {
      toast.success(succeeded === 1 ? 'Anexo enviado com sucesso' : `${succeeded} anexos enviados com sucesso`);
      onChange();
    }
    setUploading(false);
    if (inputRef.current) inputRef.current.value = '';
  };

  const handleDelete = async (a: Attachment) => {
    setDeletingId(a.id);
    try {
      await client.apiCall.invoke({
        url: `/api/v1/demands/${demandId}/attachments/${a.id}`,
        method: 'DELETE',
      });
      toast.success('Anexo removido');
      onChange();
    } catch (err: any) {
      toast.error(err?.data?.detail || 'Erro ao remover anexo');
    } finally {
      setDeletingId(null);
    }
  };

  const canDelete = (a: Attachment) => isAdmin || (currentUserId != null && a.uploaded_by_id === currentUserId);

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm flex items-center gap-1">
          <Paperclip className="w-4 h-4" /> Anexos (documentos, fotos, vídeos)
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {attachments.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhum anexo ainda.</p>
        ) : (
          <div className="space-y-2">
            {attachments.map((a) => (
              <div key={a.id} className="flex items-start gap-3 border rounded p-2">
                <div className="shrink-0">
                  {isImage(a) ? (
                    <a href={fileUrl(a.file_key)} target="_blank" rel="noreferrer" className="block w-16 h-16 rounded overflow-hidden border">
                      <img src={fileUrl(a.file_key)} alt={a.filename || 'anexo'} className="w-full h-full object-cover" />
                    </a>
                  ) : isVideo(a) ? (
                    <video src={fileUrl(a.file_key)} className="w-16 h-16 rounded border object-cover" controls />
                  ) : (
                    <div className="w-16 h-16 rounded border flex items-center justify-center bg-muted">
                      <FileText className="w-6 h-6 text-muted-foreground" />
                    </div>
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <a href={fileUrl(a.file_key)} target="_blank" rel="noreferrer" className="text-sm text-blue-600 break-all inline-flex items-center gap-1">
                    {isVideo(a) ? <Video className="w-3 h-3" /> : isImage(a) ? <ImageIcon className="w-3 h-3" /> : <FileText className="w-3 h-3" />}
                    {a.filename || a.file_key}
                  </a>
                  <p className="text-[11px] text-muted-foreground mt-0.5">
                    {a.uploaded_by} · {formatDateTimeBR(a.created_at)}
                  </p>
                </div>
                {canEdit && canDelete(a) && (
                  <AlertDialog>
                    <AlertDialogTrigger asChild>
                      <button
                        type="button"
                        disabled={deletingId === a.id}
                        className="shrink-0 text-muted-foreground hover:text-red-600"
                        aria-label="Remover anexo"
                      >
                        {deletingId === a.id ? <Loader2 className="w-4 h-4 animate-spin" /> : <X className="w-4 h-4" />}
                      </button>
                    </AlertDialogTrigger>
                    <AlertDialogContent>
                      <AlertDialogHeader>
                        <AlertDialogTitle>Remover anexo</AlertDialogTitle>
                        <AlertDialogDescription>
                          Remover <strong>{a.filename || a.file_key}</strong>? Esta ação não pode ser desfeita.
                        </AlertDialogDescription>
                      </AlertDialogHeader>
                      <AlertDialogFooter>
                        <AlertDialogCancel>Cancelar</AlertDialogCancel>
                        <AlertDialogAction onClick={() => handleDelete(a)} className="bg-destructive text-destructive-foreground hover:bg-destructive/90">Remover</AlertDialogAction>
                      </AlertDialogFooter>
                    </AlertDialogContent>
                  </AlertDialog>
                )}
              </div>
            ))}
          </div>
        )}

        {canEdit && (
          <div>
            <Button type="button" variant="outline" size="sm" className="gap-1" disabled={uploading} onClick={() => inputRef.current?.click()}>
              {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
              Adicionar anexo
            </Button>
            <input ref={inputRef} type="file" multiple accept={ACCEPT} className="hidden" onChange={handleSelect} />
            <p className="text-[11px] text-muted-foreground mt-1">Documentos, fotos ou vídeos (máx. 50MB cada).</p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
