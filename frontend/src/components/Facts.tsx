export interface Fact {
  label: string;
  value: string;
  note?: string;
}

/** A short row of headline numbers. */
export function Facts({ facts }: { facts: Fact[] }) {
  return (
    <dl className="facts">
      {facts.map((fact) => (
        <div key={fact.label}>
          <dt>{fact.label}</dt>
          <dd>
            {fact.value}
            {fact.note && <span>{fact.note}</span>}
          </dd>
        </div>
      ))}
    </dl>
  );
}
