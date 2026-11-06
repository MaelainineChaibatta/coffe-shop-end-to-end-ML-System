import { Clock3 } from "lucide-react";
import type { SimulationState } from "../types";

interface SimulatorPanelProps {
  simulation: SimulationState;
}

const displayTime = (value: string) =>
  new Intl.DateTimeFormat("en", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));

export function SimulatorPanel({
  simulation,
}: SimulatorPanelProps) {
  const running = simulation.status === "running";

  return (
    <article className="panel simulator-panel" id="controls">
      <div className="simulator-glow" />
      <div className="panel-header compact simulator-heading">
        <div>
          <span className="eyebrow light">SIMULATION ENGINE</span>
          <h2>Virtual coffee shop</h2>
        </div>
        <div className={`status-orb ${running ? "orb-running" : ""}`}>
          <span />
        </div>
      </div>

      <div className="virtual-clock">
        <Clock3 size={18} />
        <div>
          <span>Virtual time</span>
          <strong>{displayTime(simulation.current_datetime)}</strong>
        </div>
      </div>

      <div className="simulation-status-row">
        <div>
          <span>Status</span>
          <strong className={running ? "running-text" : "paused-text"}>
            {simulation.status}
          </strong>
        </div>
        <div>
          <span>Cycle</span>
          <strong>{simulation.opening_hour}:00–{simulation.closing_hour}:59</strong>
        </div>
      </div>

      {simulation.last_error && (
        <p className="simulation-error">{simulation.last_error}</p>
      )}
    </article>
  );
}

