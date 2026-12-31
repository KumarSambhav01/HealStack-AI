import { dateTime, percent, toMs } from "@/lib/format";
import { METRICS, type Reading } from "@/lib/types";

const MAX_ROWS = 60;

/** The same data as the charts, for anyone who can't use a chart. */
export function ReadingsTable({ readings }: { readings: Reading[] }) {
  const newestFirst = readings.slice(-MAX_ROWS).reverse();

  return (
    <details className="readings">
      <summary>Show the latest readings as a table</summary>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Saved</th>
              {METRICS.map((m) => (
                <th scope="col" className="number" key={m.key}>{m.name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {newestFirst.map((reading) => (
              <tr key={reading.id}>
                <td>{dateTime(toMs(reading.created_at))}</td>
                {METRICS.map((m) => (
                  <td className="number" key={m.key}>{percent(reading[m.key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
