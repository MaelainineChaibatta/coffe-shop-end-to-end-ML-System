import {
  BarChart3,
  BrainCircuit,
  Coffee,
  LayoutDashboard,
  ReceiptText,
  Settings2,
  Sparkles,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

interface NavigationItem {
  label: string;
  icon: LucideIcon;
  target: string;
}

const navigation: NavigationItem[] = [
  { label: "Overview", icon: LayoutDashboard, target: "overview" },
  { label: "Live flow", icon: BarChart3, target: "performance" },
  { label: "Forecasts", icon: BrainCircuit, target: "forecasts" },
  { label: "Transactions", icon: ReceiptText, target: "transactions" },
  { label: "Controls", icon: Settings2, target: "controls" },
];

export function Sidebar() {
  const scrollTo = (target: string) => {
    document.getElementById(target)?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <aside className="sidebar" aria-label="Dashboard navigation">
      <div className="brand">
        <div className="brand-mark" aria-hidden="true">
          <Coffee size={22} strokeWidth={2.4} />
        </div>
        <div className="brand-copy">
          <strong>BrewPulse</strong>
          <span>AI operations</span>
        </div>
      </div>

      <nav className="sidebar-nav">
        {navigation.map(({ label, icon: Icon, target }, index) => (
          <button
            type="button"
            className={`nav-item ${index === 0 ? "nav-item-active" : ""}`}
            key={label}
            onClick={() => scrollTo(target)}
            title={label}
          >
            <Icon size={19} />
            <span>{label}</span>
          </button>
        ))}
      </nav>



      <div className="sidebar-footer">
        <div className="avatar">CS</div>
        <div>
          <strong>Coffee Shop</strong>
          <span>Operations lab</span>
        </div>
      </div>
    </aside>
  );
}

