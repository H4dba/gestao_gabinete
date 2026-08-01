// Listas fixas usadas nos formulários. O backend guarda a profissão como texto
// livre, então esta lista é a fonte da verdade do dropdown.

export const DISTRICT_OPTIONS = ['1', '2', '3', '4'];

export const EDUCATION_OPTIONS = [
  { value: 'fundamental', label: 'Ensino Fundamental' },
  { value: 'tecnico', label: 'Técnico' },
  { value: 'medio', label: 'Ensino Médio' },
  { value: 'superior', label: 'Ensino Superior' },
];

export function educationLabel(value?: string): string {
  return EDUCATION_OPTIONS.find((o) => o.value === value)?.label || value || '';
}

export const PROFESSIONS = [
  'Assistente administrativo',
  'Auxiliar de escritório',
  'Recepcionista',
  'Secretário(a)',
  'Auxiliar de RH',
  'Assistente financeiro',
  'Auxiliar contábil',
  'Office boy/girl',
  'Arquivista',
  'Operador(a) de caixa',
  'Cozinheiro(a)',
  'Auxiliar de cozinha',
  'Confeiteiro(a)',
  'Padeiro(a)',
  'Garçom/Garçonete',
  'Barista',
  'Churrasqueiro(a)',
  'Sushiman',
  'Pizzaiolo',
  'Auxiliar de lanchonete',
  'Pedreiro',
  'Servente de obras',
  'Pintor(a)',
  'Encanador(a)',
  'Eletricista',
  'Carpinteiro(a)',
  'Marceneiro(a)',
  'Azulejista',
  'Gesseiro',
  'Mestre de obras',
  'Auxiliar de enfermagem',
  'Cuidador(a) de idosos',
  'Técnico(a) de enfermagem',
  'Agente de saúde',
  'Cabeleireiro(a)',
  'Barbeiro',
  'Manicure/Pedicure',
  'Esteticista',
  'Maquiador(a)',
  'Massagista',
  'Vendedor(a)',
  'Promotor(a) de vendas',
  'Repositor(a)',
  'Atendente de loja',
  'Balconista',
  'Operador(a) de telemarketing',
  'Representante comercial',
  'Fiscal de loja',
  'Motorista',
  'Mototaxista',
  'Entregador(a)',
  'Operador(a) de empilhadeira',
  'Ajudante de caminhão',
  'Auxiliar de logística',
  'Carregador(a)',
  'Operador(a) de depósito',
  'Auxiliar de limpeza',
  'Zelador(a)',
  'Porteiro(a)',
  'Faxineiro(a)',
  'Jardineiro(a)',
  'Gari',
  'Lavador(a) de veículos',
  'Copeiro(a)',
  'Vigilante',
  'Segurança patrimonial',
  'Porteiro(a) de condomínio',
  'Controlador(a) de acesso',
  'Professor(a)',
  'Auxiliar de sala',
  'Monitor(a) escolar',
  'Educador(a) social',
  'Instrutor(a) de cursos',
  'Tutor(a)',
  'Técnico(a) em informática',
  'Suporte de TI',
  'Operador(a) de computador',
  'Desenvolvedor(a)',
  'Designer gráfico',
  'Social media',
  'Operador(a) de máquinas',
  'Auxiliar de produção',
  'Montador(a)',
  'Soldador(a)',
  'Torneiro mecânico',
  'Costureiro(a)',
  'Estampador(a)',
  'Trabalhador(a) rural',
  'Pescador(a)',
  'Auxiliar de veterinária',
  'Tratador(a) de animais',
  'Agricultor(a)',
  'Auxiliar de serviços gerais',
  'Faz-tudo',
  'Prestador(a) de serviços',
  'Autônomo(a)',
  'Freelancer',
  'Estudante',
  'Sem profissão definida',
];

/** PDF de currículo/protocolo: 5 MB, validado aqui e de novo no backend. */
export const MAX_PDF_BYTES = 5 * 1024 * 1024;

/** Returns an error message when the file is not an acceptable PDF, else null. */
export function validatePdf(file: File): string | null {
  const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');
  if (!isPdf) return 'Apenas arquivos PDF são permitidos';
  if (file.size > MAX_PDF_BYTES) return 'Arquivo muito grande (máx. 5MB)';
  return null;
}
