import { useAuth } from '@/lib/auth-context';
import { client, uploadPdf } from '@/lib/api';
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { ArrowLeft, FileText, Loader2, Upload, X, Home, Plus, LogOut } from 'lucide-react';
import { toast } from 'sonner';
import { validatePdf } from '@/lib/catalogs';
import BottomNav from '@/components/BottomNav';

export default function NewProtocolo() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [title, setTitle] = useState('');
  const [summary, setSummary] = useState('');
  const [pdf, setPdf] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user && user.role !== 'agent' && user.role !== 'admin') {
      navigate('/');
    }
  }, [user, navigate]);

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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!title.trim()) {
      toast.error('Informe o título do protocolo');
      return;
    }
    if (!summary.trim()) {
      toast.error('Informe a ementa do protocolo');
      return;
    }

    setSubmitting(true);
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
        url: '/api/v1/protocolos',
        method: 'POST',
        data: {
          title: title.trim(),
          summary: summary.trim(),
          file_key: fileKey,
          filename,
          content_type: contentType,
        },
      });

      toast.success('Protocolo cadastrado com sucesso!');
      navigate('/agent');
    } catch (err: any) {
      console.error('Error creating protocolo:', err);
      toast.error(err?.data?.detail || 'Erro ao cadastrar protocolo');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <header className="bg-white border-b sticky top-0 z-10">
        <div className="flex items-center gap-3 p-4">
          <Button variant="ghost" size="sm" onClick={() => navigate('/agent')}>
            <ArrowLeft className="w-4 h-4" />
          </Button>
          <h1 className="text-lg font-bold text-primary">Novo Protocolo</h1>
        </div>
      </header>

      <main className="p-4 max-w-lg mx-auto pb-24">
        <form onSubmit={handleSubmit} className="space-y-4">
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">1. Protocolo</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="title" className="text-xs">Título *</Label>
                <Input id="title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Título do protocolo" />
              </div>
              <div>
                <Label htmlFor="summary" className="text-xs">Ementa *</Label>
                <Textarea
                  id="summary"
                  value={summary}
                  onChange={(e) => setSummary(e.target.value)}
                  rows={5}
                  placeholder="Resumo do objeto do protocolo..."
                />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">2. Anexo em PDF</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf,.pdf"
                onChange={handlePdfSelected}
                className="hidden"
              />
              <Button type="button" variant="outline" className="w-full" onClick={() => fileInputRef.current?.click()}>
                <Upload className="w-4 h-4 mr-2" /> {pdf ? 'Trocar arquivo' : 'Anexar PDF'}
              </Button>
              <p className="text-[11px] text-muted-foreground">Opcional. Apenas PDF, no máximo 5MB.</p>
              {pdf && (
                <div className="flex items-center gap-2 rounded-md border p-2">
                  <FileText className="w-4 h-4 shrink-0 text-primary" />
                  <span className="text-xs truncate min-w-0 flex-1">{pdf.name}</span>
                  <span className="text-[11px] text-muted-foreground shrink-0">
                    {(pdf.size / 1024 / 1024).toFixed(1)} MB
                  </span>
                  <button
                    type="button"
                    onClick={() => setPdf(null)}
                    className="shrink-0 text-muted-foreground hover:text-destructive"
                    aria-label="Remover anexo"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              )}
            </CardContent>
          </Card>

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? (
              <><Loader2 className="w-4 h-4 animate-spin mr-2" />Cadastrando...</>
            ) : (
              'Cadastrar Protocolo'
            )}
          </Button>
        </form>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, onClick: () => navigate('/agent') },
          { label: 'Novo', icon: Plus, active: true, onClick: () => navigate('/agent/protocolos/new') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}
