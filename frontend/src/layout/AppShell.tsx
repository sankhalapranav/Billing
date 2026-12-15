import { Outlet } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { SetupBanner } from "./SetupBanner";
import { BottomNav } from "./BottomNav";

export function AppShell() {
  return (
    <div className="pk-app">
      <Sidebar />
      {/* Only rendered visibly on phone-width screens (see index.css) --
          tapping outside the open drawer closes it, the same gesture
          every other off-canvas menu uses. */}
      <div
        className="pk-sidebar-backdrop"
        onClick={() => document.body.classList.add("pk-sidebar-collapsed")}
      />
      <div className="pk-main">
        <TopBar />
        <SetupBanner />
        <main className="pk-content">
          <Outlet />
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
