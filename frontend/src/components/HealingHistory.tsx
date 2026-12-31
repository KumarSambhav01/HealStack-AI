import { dateTime, toMs } from "@/lib/format";
import { ACTION_NAMES, outcome } from "@/lib/healing";
import type { HealingAction } from "@/lib/types";
import { StatusIcon } from "./StatusIcon";

export function HealingHistory({ actions }: { actions: HealingAction[] }) {
  if (actions.length === 0) {
    return (
      <p className="empty">
        Nothing has been healed yet. Start a test below, then press Heal on the
        dashboard.
      </p>
    );
  }

  return (
    <div className="table-scroll">
      <table className="stacking">
        <thead>
          <tr>
            <th scope="col">Result</th>
            <th scope="col">Action</th>
            <th scope="col">Incident</th>
            <th scope="col">Started</th>
          </tr>
        </thead>
        <tbody>
          {actions.map((action) => {
            const { tone, label } = outcome(action);
            return (
              <tr key={action.id}>
                <td>
                  <span className="status">
                    <StatusIcon tone={tone} size={18} />
                    {label}
                  </span>
                </td>
                <td>
                  <strong>{ACTION_NAMES[action.action_type] ?? action.action_type}</strong>
                  {action.logs.split("\n").filter(Boolean).map((line, i) => (
                    <p key={i}>{line}</p>
                  ))}
                  {action.error_message && <p>{action.error_message}</p>}
                </td>
                <td>
                  {action.incident_title} (#{action.incident_id})
                </td>
                <td className="nowrap">{dateTime(toMs(action.started_at ?? action.created_at))}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
