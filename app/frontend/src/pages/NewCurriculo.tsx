import { useAuth } from '@/lib/auth-context';
import { client, uploadPdf } from '@/lib/api';
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { ArrowLeft, FileText, Loader2, Upload, X, Home, Plus, LogOut } from 'lucide-react';
import { toast } from 'sonner';
import { EDUCATION_OPTIONS, PROFESSIONS, validatePdf } from '@/lib/catalogs';
import BottomNav from '@/components/BottomNav';

export default function NewCurriculo() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  // 1. Dados pessoais
  const [fullName, setFullName] = useState('');
  const [birthDate, setBirthDate] = useState('');
  const [address, setAddress] = useState('');
  const [neighborhood, setNeighborhood] = useState('');
  const [profession, setProfession] = useState('');

  // 2. Escolaridade (escolha única) e os passaportes que cada nível libera
  const [education, setEducation] = useState('');
  const [passaporteUniversitario, setPassaporteUniversitario] = useState(false);
  const [passaporteTecnico, setPassaporteTecnico] = useState(false);

  // 3. Anexo
  const [pdf, setPdf] = useState<File | null>(null);

  // 4. Indicação
  const [referredBy, setReferredBy] = useState('');

  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user && user.role !== 'agent' && user.role !== 'admin') {
      navigate('/');
    }
  }, [user, navigate]);

  // Trocar de escolaridade descarta o passaporte que pertencia ao nível anterior.
  const handleEducationChange = (value: string) => {
    setEducation(value);
    if (value !== 'superior') setPassaporteUniversitario(false);
    if (value !== 'tecnico') setPassaporteTecnico(false);
  };

  const handlePdfSelected = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ''; // permite reescolher o mesmo arquivo depois de um erro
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

    if (!fullName.trim()) {
      toast.error('Informe o nome completo');
      return;
    }
    if (!education) {
      toast.error('Selecione a escolaridade');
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
        url: '/api/v1/curriculos',
        method: 'POST',
        data: {
          full_name: fullName.trim(),
          birth_date: birthDate || null,
          address: address || null,
          neighborhood: neighborhood.trim() || null,
          profession: profession || null,
          education,
          passaporte_universitario: passaporteUniversitario,
          passaporte_tecnico: passaporteTecnico,
          file_key: fileKey,
          filename,
          content_type: contentType,
          referred_by: referredBy || null,
        },
      });

      toast.success('Currículo cadastrado com sucesso!');
      navigate('/agent');
    } catch (err: any) {
      console.error('Error creating curriculo:', err);
      toast.error(err?.data?.detail || 'Erro ao cadastrar currículo');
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
          <h1 className="text-lg font-bold text-primary">Novo Currículo</h1>
        </div>
      </header>

      <main className="p-4 max-w-lg mx-auto pb-24">
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* 1. DADOS PESSOAIS */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">1. Dados Pessoais</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="full_name" className="text-xs">Nome Completo *</Label>
                <Input id="full_name" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Nome completo do candidato" />
              </div>
              <div>
                <Label htmlFor="birth_date" className="text-xs">Data de Nascimento</Label>
                <Input id="birth_date" type="date" value={birthDate} onChange={(e) => setBirthDate(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="address" className="text-xs">Endereço</Label>
                <Input id="address" value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Rua, número" />
              </div>
              <div>
                <Label htmlFor="neighborhood" className="text-xs">Bairro</Label>
                <Input id="neighborhood" value={neighborhood} onChange={(e) => setNeighborhood(e.target.value)} placeholder="Bairro" />
              </div>
              <div>
                <Label htmlFor="profession" className="text-xs">Área de Atuação / Profissão</Label>
                <Select value={profession} onValueChange={setProfession}>
                  <SelectTrigger id="profession">
                    <SelectValue placeholder="Selecione a profissão" />
                  </SelectTrigger>
                  <SelectContent className="max-h-72">
                    {PROFESSIONS.map((p) => (
                      <SelectItem key={p} value={p}>{p}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </CardContent>
          </Card>

          {/* 2. ESCOLARIDADE */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">2. Escolaridade *</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <RadioGroup value={education} onValueChange={handleEducationChange} className="space-y-2">
                {EDUCATION_OPTIONS.map((opt) => (
                  <div key={opt.value} className="flex items-center space-x-2">
                    <RadioGroupItem value={opt.value} id={`education_${opt.value}`} />
                    <Label htmlFor={`education_${opt.value}`} className="text-xs font-normal cursor-pointer">
                      {opt.label}
                    </Label>
                  </div>
                ))}
              </RadioGroup>

              {education === 'superior' && (
                <div className="flex items-center space-x-2 pt-2 border-t">
                  <Checkbox
                    id="passaporte_universitario"
                    checked={passaporteUniversitario}
                    onCheckedChange={(c) => setPassaporteUniversitario(c === true)}
                  />
                  <Label htmlFor="passaporte_universitario" className="text-xs font-normal cursor-pointer">
                    Formado pelo Passaporte Universitário
                  </Label>
                </div>
              )}

              {education === 'tecnico' && (
                <div className="flex items-center space-x-2 pt-2 border-t">
                  <Checkbox
                    id="passaporte_tecnico"
                    checked={passaporteTecnico}
                    onCheckedChange={(c) => setPassaporteTecnico(c === true)}
                  />
                  <Label htmlFor="passaporte_tecnico" className="text-xs font-normal cursor-pointer">
                    Passaporte Técnico
                  </Label>
                </div>
              )}
            </CardContent>
          </Card>

          {/* 3. ANEXO DO CURRÍCULO */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">3. Currículo em PDF</CardTitle>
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
                <Upload className="w-4 h-4 mr-2" /> {pdf ? 'Trocar arquivo' : 'Anexar currículo (PDF)'}
              </Button>
              <p className="text-[11px] text-muted-foreground">
                Opcional. Apenas PDF, no máximo 5MB.
              </p>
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

          {/* 4. INDICAÇÃO */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">4. Indicação</CardTitle>
            </CardHeader>
            <CardContent>
              <div>
                <Label htmlFor="referred_by" className="text-xs">Indicado por</Label>
                <Input id="referred_by" value={referredBy} onChange={(e) => setReferredBy(e.target.value)} placeholder="Nome de quem indicou" />
              </div>
            </CardContent>
          </Card>

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? (
              <><Loader2 className="w-4 h-4 animate-spin mr-2" />Cadastrando...</>
            ) : (
              'Cadastrar Currículo'
            )}
          </Button>
        </form>
      </main>

      <BottomNav
        items={[
          { label: 'Início', icon: Home, onClick: () => navigate('/agent') },
          { label: 'Novo', icon: Plus, active: true, onClick: () => navigate('/agent/curriculos/new') },
          { label: 'Sair', icon: LogOut, onClick: logout },
        ]}
      />
    </div>
  );
}
