import { useState } from "react";
import { Capacitor } from "@capacitor/core";
import { createSyncStoragePersister } from "@tanstack/query-sync-storage-persister";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./layout/AppShell";
import { AuthProvider, RequireAuth } from "./auth/AuthContext";
import { getServerBaseUrl } from "./api/serverConfig";
import { queryClient } from "./lib/queryClient";
import { OfflineBanner } from "./layout/OfflineBanner";
import ConnectToServer from "./pages/ConnectToServer";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import FarmerFilingList from "./pages/FarmerFilingList";
import FarmersDirectory from "./pages/FarmersDirectory";
import FarmerLedger from "./pages/FarmerLedger";
import FarmerFilingWizard from "./pages/FarmerFilingWizard";
import QuotationDrafting from "./pages/QuotationDrafting";
import Quotations from "./pages/Quotations";
import QuotationDetail from "./pages/QuotationDetail";
import QuotationSettings from "./pages/QuotationSettings";
import InvoiceDetail from "./pages/InvoiceDetail";
import SchemeDashboard from "./pages/SchemeDashboard";
import SchemeSettings from "./pages/SchemeSettings";
import Purchase from "./pages/Purchase";
import Sales from "./pages/Sales";
import StockRegister from "./pages/StockRegister";
import Products from "./pages/Products";
import Suppliers from "./pages/Suppliers";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import DripLayout from "./pages/DripLayout";
import SearchResults from "./pages/SearchResults";
import PrintDocuments from "./pages/PrintDocuments";
import UnitConverter from "./pages/UnitConverter";
import Vouchers from "./pages/Vouchers";
import CashVoucher from "./pages/CashVoucher";
import CreditDebitNotes from "./pages/CreditDebitNotes";
import CompanyAccount from "./pages/CompanyAccount";
import GstSummary from "./pages/GstSummary";
import TallyExport from "./pages/TallyExport";
import BillFormat from "./pages/BillFormat";

// Keeps previously-loaded data (farmers, quotations, stock, ...) showing
// even after a full reload/app restart with no connection at all -- the
// in-memory cache alone wouldn't survive that, only this session's own
// open tab. try/catch everywhere storage is touched: a private window or
// blocked storage makes this a harmless no-op (the app still works, it
// just can't show anything before the first successful fetch).
const persister = createSyncStoragePersister({
  storage: (() => {
    try {
      return window.localStorage;
    } catch {
      return undefined;
    }
  })(),
  key: "pk-query-cache",
});

export default function App() {
  // Meaningless on desktop/web -- Capacitor.isNativePlatform() is always
  // false there, so this stays true from the start and the gate below
  // never renders. Only the Android app, which has no backend of its own
  // to fall back to, needs a shop-PC address before anything else can
  // even be attempted.
  const [serverReady, setServerReady] = useState(() => !Capacitor.isNativePlatform() || !!getServerBaseUrl());

  if (!serverReady) {
    return <ConnectToServer onConnected={() => setServerReady(true)} />;
  }

  return (
    <PersistQueryClientProvider client={queryClient} persistOptions={{ persister, maxAge: 1000 * 60 * 60 * 24 }}>
      <BrowserRouter>
        <AuthProvider>
          <OfflineBanner />
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route
              element={
                <RequireAuth>
                  <AppShell />
                </RequireAuth>
              }
            >
              <Route index element={<Dashboard />} />
              <Route path="/quotation-drafting" element={<QuotationDrafting />} />
              <Route path="/quotations" element={<Quotations />} />
              <Route path="/quotations/:id" element={<QuotationDetail />} />
              <Route path="/quotation-settings" element={<QuotationSettings />} />
              <Route path="/invoices/:id" element={<InvoiceDetail />} />
              <Route path="/scheme-dashboard" element={<SchemeDashboard />} />
              <Route path="/purchase" element={<Purchase />} />
              <Route path="/sales" element={<Sales />} />
              <Route path="/stock-register" element={<StockRegister />} />
              <Route path="/farmers" element={<FarmersDirectory />} />
              <Route path="/farmer-ledger" element={<FarmerLedger />} />
              <Route path="/print-documents" element={<PrintDocuments />} />
              <Route path="/unit-converter" element={<UnitConverter />} />
              <Route path="/vouchers" element={<Vouchers />} />
              <Route path="/cash-voucher" element={<CashVoucher />} />
              <Route path="/credit-debit-notes" element={<CreditDebitNotes />} />
              <Route path="/company-account" element={<CompanyAccount />} />
              <Route path="/gst-summary" element={<GstSummary />} />
              <Route path="/tally-export" element={<TallyExport />} />
              <Route path="/bill-format" element={<BillFormat />} />
              <Route path="/farmer-filing" element={<FarmerFilingList />} />
              <Route path="/farmer-filing/:id" element={<FarmerFilingWizard />} />
              <Route path="/drip-layout" element={<DripLayout />} />
              <Route path="/scheme-settings" element={<SchemeSettings />} />
              <Route path="/products" element={<Products />} />
              <Route path="/suppliers" element={<Suppliers />} />
              <Route path="/reports" element={<Reports />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/search" element={<SearchResults />} />
            </Route>
          </Routes>
        </AuthProvider>
      </BrowserRouter>
    </PersistQueryClientProvider>
  );
}
