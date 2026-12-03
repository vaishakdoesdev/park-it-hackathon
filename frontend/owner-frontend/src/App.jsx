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
  const { isAuthenticated, loadingSession, needsRegistration, dashboardError, refreshDashboard } = useOwner();
  const [activePage, setActivePage] = useState('home'); // 'home' | 'locations' | 'history'

  // Reset to home whenever a user logs in
  useEffect(() => {
    if (isAuthenticated && !needsRegistration) {
      setActivePage('home');
    }
  }, [isAuthenticated, needsRegistration]);

  if (loadingSession) {
    return (
      <div className="min-h-screen bg-paper dark:bg-midnight flex items-center justify-center text-sm text-textSoft dark:text-darkTextSoft">
        Checking admin session…
      </div>
    );
  }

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
          {dashboardError && (
            <div className="mb-4 p-3 rounded-xl bg-error-fill border border-error/40 text-xs font-medium text-error flex items-center justify-between gap-3">
              <span>{dashboardError}</span>
              <button
                type="button"
                onClick={refreshDashboard}
                className="px-3 py-1 rounded-button bg-white/80 text-midnight font-semibold hover:bg-white"
              >
                Retry
              </button>
            </div>
          )}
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
