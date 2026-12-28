import { lazy, Suspense } from 'react';
import { BrowserRouter } from 'react-router-dom';
import { LIVE } from '@/config';
import { ToastProvider } from '@/context/ToastContext';
import { ToastHost } from '@/components/common/ToastHost';
import { FullPageLoading } from '@/components/common/States';
import { AppRoutes } from '@/routes/AppRoutes';

// Only the chosen one is loaded, so sample accounts never reach a live build.
const Providers = LIVE
  ? lazy(() => import('@/context/LiveProviders'))
  : lazy(() => import('@/context/DemoProviders'));

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <Suspense fallback={<FullPageLoading />}>
          <Providers>
            <AppRoutes />
            <ToastHost />
          </Providers>
        </Suspense>
      </ToastProvider>
    </BrowserRouter>
  );
}
