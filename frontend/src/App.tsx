import React, { useState } from 'react';
import { TerminalProvider, useTerminal } from './context/TerminalContext';
import { Sidebar } from './components/layout/Sidebar';
import { TopBar } from './components/layout/TopBar';
import { ExplainModal } from './components/common/Common';
import { LiveMarketPage } from './pages/LiveMarketPage';
import { PortfolioPage } from './pages/PortfolioPage';
import { ArdlPage } from './pages/ArdlPage';
import { BacktestPage } from './pages/BacktestPage';
import { MlLabPage } from './pages/MlLabPage';
import { RegimeStressPage } from './pages/RegimeStressPage';
import { ScenarioReportPage } from './pages/ScenarioReportPage';
import { PaperAlertsPage } from './pages/PaperAlertsPage';
import { SettingsPage } from './pages/SettingsPage';

const TerminalShell: React.FC = () => {
  const { activeTab } = useTerminal();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const renderPage = () => {
    switch (activeTab) {
      case 'live':
        return <LiveMarketPage />;
      case 'portfolio':
        return <PortfolioPage />;
      case 'ardl':
        return <ArdlPage />;
      case 'backtest':
        return <BacktestPage />;
      case 'ml':
        return <MlLabPage />;
      case 'regime':
        return <RegimeStressPage />;
      case 'scenario':
        return <ScenarioReportPage />;
      case 'paper':
        return <PaperAlertsPage />;
      case 'settings':
        return <SettingsPage />;
      default:
        return <LiveMarketPage />;
    }
  };

  return (
    <div className="min-h-screen flex bg-terminal-bg text-terminal-text">
      <Sidebar mobileOpen={mobileNavOpen} onCloseMobile={() => setMobileNavOpen(false)} />
      <div className="flex-1 flex flex-col min-w-0">
        <TopBar onOpenMobileNav={() => setMobileNavOpen(true)} />
        <main className="flex-1 p-4 md:p-5 overflow-x-hidden max-w-[1600px] w-full mx-auto">
          {renderPage()}
        </main>
      </div>
      <ExplainModal />
    </div>
  );
};

export function App() {
  return (
    <TerminalProvider>
      <TerminalShell />
    </TerminalProvider>
  );
}

export default App;
