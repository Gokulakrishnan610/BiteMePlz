import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { CartProvider } from './context/CartContext';
import { SiteConfigProvider } from './context/SiteConfigContext';
import { ToastProvider } from './components/ToastContainer';
import { Toaster } from './components/Toaster';
import { installImageFallback } from './lib/imageFallback';
import { installAppUpdates } from './lib/appUpdates';
import AppErrorBoundary from './components/AppErrorBoundary';

installImageFallback();
installAppUpdates();


createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppErrorBoundary>
    <BrowserRouter>
      <ToastProvider>
        <SiteConfigProvider>
          <AuthProvider>
            <CartProvider>
              <Toaster richColors position="bottom-right" />
              <App />
            </CartProvider>
          </AuthProvider>
        </SiteConfigProvider>
      </ToastProvider>
    </BrowserRouter>
    </AppErrorBoundary>
  </StrictMode>
);