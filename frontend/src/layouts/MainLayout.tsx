import React from 'react';
import { Outlet, useLocation } from 'react-router-dom';
// Footer ("Made with ❤ by GK") is hidden for now. To bring it back, uncomment this import
// and the <Footer /> block below. components/Footer.tsx is unchanged.
// import Footer from '../components/Footer';
import { CartProvider } from '../context/CartContext';
import { useAuth } from '../context/AuthContext';

const MainLayout: React.FC = () => {
  useAuth();
  const location = useLocation();
  void location; // used by the hidden footer below
  
  // Note: Header visibility handled within individual pages/components if needed

  return (
    <CartProvider>
      <div className="flex flex-col min-h-screen">
        <main className="flex-grow">
          <Outlet />
        </main>
        {/* Footer hidden for now (see note at the top):
        <div className={location.pathname.startsWith('/shop/') || location.pathname.startsWith('/profile') ? 'hidden md:block' : ''}>
          <Footer />
        </div>
        */}
      </div>
    </CartProvider>
  );
};

export default MainLayout;