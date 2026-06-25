import { useAuth } from '@/lib/auth-context';
import { client, uploadFile } from '@/lib/api';
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { ArrowLeft, Camera, MapPin, Loader2, X } from 'lucide-react';
import { toast } from 'sonner';
import { Area } from '@/lib/types';

export default function NewDemand() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [areas, setAreas] = useState<Area[]>([]);

  // Requester data
  const [requesterName, setRequesterName] = useState('');
  const [requesterBirthdate, setRequesterBirthdate] = useState('');
  const [requesterPhone, setRequesterPhone] = useState('');
  const [hasWhatsapp, setHasWhatsapp] = useState(false);
  const [acceptsUpdates, setAcceptsUpdates] = useState(false);
  const [address, setAddress] = useState('');
  const [neighborhood, setNeighborhood] = useState('');
  const [district, setDistrict] = useState('');
  const [referencePoint, setReferencePoint] = useState('');

  // Demand location
  const [demandSameAddress, setDemandSameAddress] = useState(true);
  const [demandAddress, setDemandAddress] = useState('');
  const [demandNeighborhood, setDemandNeighborhood] = useState('');
  const [demandDistrict, setDemandDistrict] = useState('');
  const [demandReferencePoint, setDemandReferencePoint] = useState('');

  // Demand details
  const [description, setDescription] = useState('');
  const [areaId, setAreaId] = useState('');

  // Photos
  const [photos, setPhotos] = useState<File[]>([]);
  const [photoPreviewUrls, setPhotoPreviewUrls] = useState<string[]>([]);

  // GPS
  const [isAtLocation, setIsAtLocation] = useState(false);
  const [latitude, setLatitude] = useState<number | null>(null);
  const [longitude, setLongitude] = useState<number | null>(null);
  const [gpsLoading, setGpsLoading] = useState(false);

  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user && user.role !== 'agent' && user.role !== 'admin') {
      navigate('/');
    }
  }, [user, navigate]);

  useEffect(() => {
    client.apiCall
      .invoke({ url: '/api/v1/areas', method: 'GET' })
      .then((res) => setAreas(res.data.items || []))
      .catch(() => toast.error('Erro ao carregar áreas'));
  }, []);

  const handleIsAtLocationChange = (checked: boolean) => {
    setIsAtLocation(checked);
    if (checked) {
      captureGPS();
    } else {
      setLatitude(null);
      setLongitude(null);
    }
  };

  const captureGPS = () => {
    if (!navigator.geolocation) {
      toast.error('GPS não disponível neste dispositivo');
      return;
    }
    setGpsLoading(true);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLatitude(position.coords.latitude);
        setLongitude(position.coords.longitude);
        setGpsLoading(false);
        toast.success('Localização capturada!');
      },
      (error) => {
        setGpsLoading(false);
        toast.error('Erro ao capturar localização: ' + error.message);
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handlePhotoSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (photos.length + files.length > 2) {
      toast.error('Máximo de 2 fotos permitidas');
      return;
    }
    const newPhotos = [...photos, ...files].slice(0, 2);
    setPhotos(newPhotos);
    setPhotoPreviewUrls(newPhotos.map((f) => URL.createObjectURL(f)));
  };

  const removePhoto = (index: number) => {
    const newPhotos = photos.filter((_, i) => i !== index);
    setPhotos(newPhotos);
    setPhotoPreviewUrls(newPhotos.map((f) => URL.createObjectURL(f)));
  };

  const uploadPhotos = async (): Promise<string[]> => {
    const keys: string[] = [];
    for (const photo of photos) {
      try {
        const res = await uploadFile(photo);
        keys.push(res.key);
      } catch (err) {
        console.error('Upload error:', err);
        toast.error(`Erro ao enviar foto: ${photo.name}`);
      }
    }
    return keys;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requesterName || !requesterPhone || !address || !description || !areaId) {
      toast.error('Preencha todos os campos obrigatórios');
      return;
    }

    setSubmitting(true);
    try {
      let photoKeys: string[] = [];
      if (photos.length > 0) {
        photoKeys = await uploadPhotos();
      }

      await client.apiCall.invoke({
        url: '/api/v1/demands/create',
        method: 'POST',
        data: {
          requester_name: requesterName,
          requester_birthdate: requesterBirthdate || null,
          requester_phone: requesterPhone,
          has_whatsapp: hasWhatsapp,
          accepts_updates: acceptsUpdates,
          address,
          neighborhood: neighborhood || null,
          district: district || null,
          reference_point: referencePoint || null,
          demand_same_address: demandSameAddress,
          demand_address: demandSameAddress ? null : demandAddress || null,
          demand_neighborhood: demandSameAddress ? null : demandNeighborhood || null,
          demand_district: demandSameAddress ? null : demandDistrict || null,
          demand_reference_point: demandSameAddress ? null : demandReferencePoint || null,
          description,
          area_id: Number(areaId),
          photo_keys: JSON.stringify(photoKeys),
          is_at_location: isAtLocation,
          latitude: isAtLocation ? latitude : null,
          longitude: isAtLocation ? longitude : null,
        },
      });

      toast.success('Demanda cadastrada com sucesso!');
      navigate('/agent');
    } catch (err: any) {
      console.error('Error creating demand:', err);
      toast.error(err?.data?.detail || 'Erro ao cadastrar demanda');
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
          <h1 className="text-lg font-bold text-primary">Nova Demanda</h1>
        </div>
      </header>

      <main className="p-4 max-w-lg mx-auto pb-24">
        <form onSubmit={handleSubmit} className="space-y-4">
          {/* 1. DADOS DO SOLICITANTE */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">1. Dados do Solicitante</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="requester_name" className="text-xs">Nome Completo *</Label>
                <Input id="requester_name" value={requesterName} onChange={(e) => setRequesterName(e.target.value)} placeholder="Nome completo do solicitante" />
              </div>
              <div>
                <Label htmlFor="requester_birthdate" className="text-xs">Data de Nascimento</Label>
                <Input id="requester_birthdate" type="date" value={requesterBirthdate} onChange={(e) => setRequesterBirthdate(e.target.value)} />
              </div>
              <div>
                <Label htmlFor="requester_phone" className="text-xs">Telefone *</Label>
                <Input id="requester_phone" value={requesterPhone} onChange={(e) => setRequesterPhone(e.target.value)} placeholder="(00) 00000-0000" type="tel" inputMode="numeric" />
              </div>
              <div className="flex items-center space-x-2">
                <Checkbox id="has_whatsapp" checked={hasWhatsapp} onCheckedChange={(c) => setHasWhatsapp(c === true)} />
                <Label htmlFor="has_whatsapp" className="text-xs font-normal cursor-pointer">Possui WhatsApp?</Label>
              </div>
              <div className="flex items-center space-x-2">
                <Checkbox id="accepts_updates" checked={acceptsUpdates} onCheckedChange={(c) => setAcceptsUpdates(c === true)} />
                <Label htmlFor="accepts_updates" className="text-xs font-normal cursor-pointer">Aceita receber comunicados e atualizações da demanda?</Label>
              </div>
              <div>
                <Label htmlFor="address" className="text-xs">Endereço *</Label>
                <Input id="address" value={address} onChange={(e) => setAddress(e.target.value)} placeholder="Rua, número" />
              </div>
              <div>
                <Label htmlFor="neighborhood" className="text-xs">Bairro</Label>
                <Input id="neighborhood" value={neighborhood} onChange={(e) => setNeighborhood(e.target.value)} placeholder="Bairro" />
              </div>
              <div>
                <Label htmlFor="district" className="text-xs">Distrito</Label>
                <Input id="district" value={district} onChange={(e) => setDistrict(e.target.value)} placeholder="Distrito" />
              </div>
              <div>
                <Label htmlFor="reference_point" className="text-xs">Ponto de Referência</Label>
                <Input id="reference_point" value={referencePoint} onChange={(e) => setReferencePoint(e.target.value)} placeholder="Próximo a..." />
              </div>
            </CardContent>
          </Card>

          {/* 2. LOCAL DA DEMANDA */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">2. Local da Demanda</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center space-x-2">
                <Checkbox id="demand_same_address" checked={demandSameAddress} onCheckedChange={(c) => setDemandSameAddress(c === true)} />
                <Label htmlFor="demand_same_address" className="text-xs font-normal cursor-pointer">A demanda é no mesmo endereço informado acima?</Label>
              </div>
              {!demandSameAddress && (
                <div className="space-y-3 pt-2 border-t">
                  <div>
                    <Label htmlFor="demand_address" className="text-xs">Endereço da Demanda</Label>
                    <Input id="demand_address" value={demandAddress} onChange={(e) => setDemandAddress(e.target.value)} placeholder="Rua, número" />
                  </div>
                  <div>
                    <Label htmlFor="demand_neighborhood" className="text-xs">Bairro</Label>
                    <Input id="demand_neighborhood" value={demandNeighborhood} onChange={(e) => setDemandNeighborhood(e.target.value)} placeholder="Bairro" />
                  </div>
                  <div>
                    <Label htmlFor="demand_district" className="text-xs">Distrito</Label>
                    <Input id="demand_district" value={demandDistrict} onChange={(e) => setDemandDistrict(e.target.value)} placeholder="Distrito" />
                  </div>
                  <div>
                    <Label htmlFor="demand_reference_point" className="text-xs">Ponto de Referência</Label>
                    <Input id="demand_reference_point" value={demandReferencePoint} onChange={(e) => setDemandReferencePoint(e.target.value)} placeholder="Próximo a..." />
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* 3. DESCRIÇÃO DA DEMANDA */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">3. Descrição da Demanda</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div>
                <Label htmlFor="area" className="text-xs">Área *</Label>
                <Select value={areaId} onValueChange={setAreaId}>
                  <SelectTrigger>
                    <SelectValue placeholder="Selecione a área" />
                  </SelectTrigger>
                  <SelectContent>
                    {areas.map((a) => (
                      <SelectItem key={a.id} value={String(a.id)}>{a.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label htmlFor="description" className="text-xs">Descrição *</Label>
                <Textarea id="description" value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Descreva a demanda em detalhes..." rows={4} />
              </div>

              {/* Photos */}
              <div>
                <Label className="text-xs">Fotos (máx. 2)</Label>
                <div className="flex gap-2 mt-2 mb-2">
                  {photoPreviewUrls.map((url, i) => (
                    <div key={i} className="relative w-20 h-20 rounded overflow-hidden border">
                      <img src={url} alt={`Foto ${i + 1}`} className="w-full h-full object-cover" />
                      <button type="button" onClick={() => removePhoto(i)} className="absolute top-0.5 right-0.5 bg-red-500 text-white rounded-full w-5 h-5 flex items-center justify-center">
                        <X className="w-3 h-3" />
                      </button>
                    </div>
                  ))}
                </div>
                {photos.length < 2 && (
                  <Button type="button" variant="outline" size="sm" onClick={() => fileInputRef.current?.click()} className="gap-1">
                    <Camera className="w-4 h-4" />
                    Adicionar Foto
                  </Button>
                )}
                <input ref={fileInputRef} type="file" accept="image/*" capture="environment" className="hidden" onChange={handlePhotoSelect} />
              </div>
            </CardContent>
          </Card>

          {/* 4. LOCALIZAÇÃO POR GPS */}
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">4. Localização por GPS</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex items-center space-x-2">
                <Checkbox id="is_at_location" checked={isAtLocation} onCheckedChange={(c) => handleIsAtLocationChange(c === true)} />
                <Label htmlFor="is_at_location" className="text-xs font-normal cursor-pointer">Você está neste momento no local da demanda?</Label>
              </div>
              {isAtLocation && (
                <div className="pt-2">
                  {gpsLoading ? (
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                      <Loader2 className="w-4 h-4 animate-spin" /> Capturando localização...
                    </div>
                  ) : latitude && longitude ? (
                    <div className="bg-green-50 rounded p-3 border border-green-200">
                      <div className="flex items-center gap-2 text-xs text-green-800">
                        <MapPin className="w-4 h-4" /> Localização capturada com sucesso!
                      </div>
                      <p className="text-xs text-muted-foreground mt-1 font-mono">Lat: {latitude.toFixed(6)}, Lng: {longitude.toFixed(6)}</p>
                    </div>
                  ) : (
                    <Button type="button" variant="outline" size="sm" onClick={captureGPS} className="gap-1">
                      <MapPin className="w-4 h-4" /> Tentar Capturar Novamente
                    </Button>
                  )}
                </div>
              )}
              {!isAtLocation && (
                <p className="text-xs text-muted-foreground">O sistema usará apenas o endereço digitado manualmente.</p>
              )}
            </CardContent>
          </Card>

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? (<><Loader2 className="w-4 h-4 animate-spin mr-2" />Cadastrando...</>) : 'Cadastrar Demanda'}
          </Button>
        </form>
      </main>
    </div>
  );
}
