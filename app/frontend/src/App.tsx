import { Toaster } from '@/components/ui/sonner';
import { TooltipProvider } from '@/components/ui/tooltip';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Routes, Route } from 'react-router-dom';
import { AuthProvider } from '@/lib/auth-context';
import Index from './pages/Index';
import AgentDashboard from './pages/AgentDashboard';
import NewDemand from './pages/NewDemand';
import DemandDetail from './pages/DemandDetail';
import NewCurriculo from './pages/NewCurriculo';
import CurriculoDetail from './pages/CurriculoDetail';
import NewProtocolo from './pages/NewProtocolo';
import ProtocoloDetail from './pages/ProtocoloDetail';
import AdminDashboard from './pages/AdminDashboard';
import AdminDemandDetail from './pages/AdminDemandDetail';
import AgentProfile from './pages/AgentProfile';

const queryClient = new QueryClient();

const AppRoutes = () => (
  <Routes>
    <Route path="/" element={<Index />} />
    <Route path="/agent" element={<AgentDashboard />} />
    <Route path="/agent/new-demand" element={<NewDemand />} />
    <Route path="/agent/demand/:id" element={<DemandDetail />} />
    <Route path="/agent/curriculos/new" element={<NewCurriculo />} />
    <Route path="/agent/curriculo/:id" element={<CurriculoDetail />} />
    <Route path="/agent/protocolos/new" element={<NewProtocolo />} />
    <Route path="/agent/protocolo/:id" element={<ProtocoloDetail />} />
    <Route path="/admin" element={<AdminDashboard />} />
    <Route path="/admin/demand/:id" element={<AdminDemandDetail />} />
    <Route path="/admin/agent/:id" element={<AgentProfile />} />
  </Routes>
);

const App = () => (
  <QueryClientProvider client={queryClient}>
    <TooltipProvider>
      <Toaster />
      <BrowserRouter>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </BrowserRouter>
    </TooltipProvider>
  </QueryClientProvider>
);

export default App;
export { AppRoutes };
