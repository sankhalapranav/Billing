import { createSyncStoragePersister } from "@tanstack/query-sync-storage-persister";
import { PersistQueryClientProvider } from "@tanstack/react-query-persist-client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "./layout/AppShell";
import { AuthProvider, RequireAuth } from "./auth/AuthContext";
import { BusinessProvider, RequireBusiness } from "./business/BusinessContext";
import RegisterBusiness from "./pages/RegisterBusiness";
import JoinBusiness from "./pages/JoinBusiness";
import { queryClient, QUERY_PERSIST_STORAGE_KEY } from "./lib/queryClient";
import { startSyncEngine } from "./lib/syncEngine";
import { startResponsiveTableLabels } from "./lib/responsiveTableLabels";
import { pruneStaleEntriesOnce } from "./lib/readCache";
import { OfflineBanner } from "./layout/OfflineBanner";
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
import CashSale from "./pages/CashSale";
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
import MyProfile from "./pages/MyProfile";
import CompanyProfile from "./pages/CompanyProfile";
import ManufacturerRequestsAdmin from "./pages/ManufacturerRequestsAdmin";
import ManufacturerMasterList from "./pages/ManufacturerMasterList";
import SyncStatus from "./pages/SyncStatus";
import DripLayout from "./pages/DripLayout";
import SearchResults from "./pages/SearchResults";
import PrintDocuments from "./pages/PrintDocuments";
import UnitConverter from "./pages/UnitConverter";
import Vouchers from "./pages/Vouchers";
import CashVoucher from "./pages/CashVoucher";
import CreditDebitNotes from "./pages/CreditDebitNotes";
import CompanyAccount from "./pages/CompanyAccount";
import GstSummary from "./pages/GstSummary";
import SubsidyReceivable from "./pages/SubsidyReceivable";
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
  key: QUERY_PERSIST_STORAGE_KEY,
});

// Drains any writes queued offline (lib/offlineOutbox.ts) the moment a
// connection is available -- started once, here, rather than inside the
// component (no React lifecycle involved, and it must already be running
// before the first page mounts in case there's a backlog from a previous
// offline session).
startSyncEngine();
startResponsiveTableLabels();
pruneStaleEntriesOnce();

export default function App() {
  return (
    <PersistQueryClientProvider client={queryClient} persistOptions={{ persister, maxAge: 1000 * 60 * 60 * 24 }}>
      <BrowserRouter>
        <AuthProvider>
          <BusinessProvider>
            <OfflineBanner />
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route
                path="/register-business"
                element={
                  <RequireAuth>
                    <RegisterBusiness />
                  </RequireAuth>
                }
              />
              <Route
                path="/join-business"
                element={
                  <RequireAuth>
                    <JoinBusiness />
                  </RequireAuth>
                }
              />
              <Route
                element={
                  <RequireAuth>
                    <RequireBusiness>
                      <AppShell />
                    </RequireBusiness>
                  </RequireAuth>
                }
              >
                <Route index element={<Dashboard />} />
              <Route path="/quotation-drafting" element={<QuotationDrafting />} />
              <Route path="/quotations" element={<Quotations />} />
              <Route path="/quotations/:id" element={<QuotationDetail />} />
              <Route path="/quotation-settings" element={<QuotationSettings />} />
              <Route path="/cash-sale" element={<CashSale />} />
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
              <Route path="/subsidy-receivable" element={<SubsidyReceivable />} />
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
              <Route path="/my-profile" element={<MyProfile />} />
              <Route path="/company-profile" element={<CompanyProfile />} />
              <Route path="/manufacturer-requests-admin" element={<ManufacturerRequestsAdmin />} />
              <Route path="/manufacturer-master" element={<ManufacturerMasterList />} />
              <Route path="/sync-status" element={<SyncStatus />} />
              <Route path="/search" element={<SearchResults />} />
            </Route>
            </Routes>
          </BusinessProvider>
        </AuthProvider>
      </BrowserRouter>
    </PersistQueryClientProvider>
  );
}
