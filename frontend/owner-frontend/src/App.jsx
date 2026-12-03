import React, { useState, useEffect } from 'react';
import { OwnerProvider, useOwner } from './context/OwnerContext';
import Sidebar from './components/layout/Sidebar';
import TopBar from './components/layout/TopBar';
import Toast from './components/layout/Toast';
import LoginPage from './pages/LoginPage';
import RegisterSpotPage from './pages/RegisterSpotPage';
import HomePage from './pages/HomePage';
import LocationDetailsPage from './pages/LocationDetailsPage';
import TransactionHistoryPage from './pages/TransactionHistoryPage';

function OwnerPortalShell() {
  const { isAuthenticated, needsRegistration } = useOwner();
  const [activePage, setActivePage] = useState('home'); // 'home' | 'locations' | 'history'

  // Reset to home whenever a user logs in
  useEffect(() => {
    if (isAuthenticated && !needsRegistration) {
      setActivePage('home');
    }
  }, [isAuthenticated, needsRegistration]);

  // Step 1: Login
  if (!isAuthenticated) {
    return <LoginPage />;
  }

  // Step 2: Register Your Spot (mandatory for owners with no registered locations yet)
  if (needsRegistration) {
    return (
      <>
        <RegisterSpotPage isStandaloneFlow={true} />
        <Toast />
      </>
    );
  }

  // Step 3: Home / Location Details / Transaction History
  const pageTitle =
    activePage === 'home'
      ? 'Home'
      : activePage === 'locations'
      ? 'Location Details'
      : 'Transaction History';

  return (
    <div className="min-h-screen bg-paper dark:bg-midnight flex flex-col md:flex-row text-midnight dark:text-white">
      <Sidebar activePage={activePage} onNavigate={setActivePage} />

      <div className="flex-1 flex flex-col min-w-0">
        <TopBar
          pageTitle={pageTitle}
          onJumpToReview={() => {
            setActivePage('home');
            setTimeout(() => {
              document.getElementById('needs-review-card')?.scrollIntoView({ behavior: 'smooth' });
            }, 50);
          }}
        />

        <main className="flex-1 w-full max-w-[1200px] mx-auto px-4 sm:px-6 lg:px-8 py-6">
          {activePage === 'home' && <HomePage />}
          {activePage === 'locations' && <LocationDetailsPage />}
          {activePage === 'history' && <TransactionHistoryPage />}
        </main>
      </div>

      <Toast />
    </div>
  );
}

export default function App() {
  return (
    <OwnerProvider>
      <OwnerPortalShell />
    </OwnerProvider>
  );
}
