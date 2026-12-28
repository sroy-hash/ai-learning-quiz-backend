import { BrowserRouter } from 'react-router-dom';
import { ToastProvider } from '@/context/ToastContext';
import { AppProviders } from '@/context/AppDataContext';
import { ToastHost } from '@/components/common/ToastHost';
import { AppRoutes } from '@/routes/AppRoutes';

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AppProviders>
          <AppRoutes />
          <ToastHost />
        </AppProviders>
      </ToastProvider>
    </BrowserRouter>
  );
}
