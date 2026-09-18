import { Outlet } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { SetupBanner } from "./SetupBanner";

export function AppShell() {
  return (
    <div className="pk-app">
      <Sidebar />
      <div className="pk-main">
        <TopBar />
        <SetupBanner />
        <main className="pk-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
