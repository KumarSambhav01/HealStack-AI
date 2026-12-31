"use client";

import { useState } from "react";
import { HealControls } from "@/components/HealControls";
import { Offline } from "@/components/Offline";
import { StatusIcon, type Tone } from "@/components/StatusIcon";
import { useSystem } from "@/context/SystemContext";
import { duration, toMs } from "@/lib/format";
import { isActive, type Container, type ContainerList } from "@/lib/types";

function heading(list: ContainerList) {
  const total = list.managed.length;
  const working = list.managed.filter((c) => c.is_working).length;
  if (!list.docker_available)
    return { title: "Docker isn't answering", detail: "Start Docker Desktop. This page updates by itself." };
  if (total === 0)
    return {
      title: "No containers to look after yet",
      detail: "Run docker compose up -d in the project folder to create the demo container.",
    };
  return {
    title: working === total ? "All containers are working" : `${working} of ${total} containers are working`,
    detail: "HealStack checks them every 10 seconds.",
  };
}

function condition(container: Container): { tone: Tone; label: string } {
  if (container.problem) return { tone: "critical", label: "Down" };
  if (container.is_working) return { tone: "good", label: "Working" };
  return { tone: "waiting", label: container.state === "running" ? "Starting" : container.state };
}

export default function ContainersPage() {
  const { state, failed, containers, refresh } = useSystem();
  const [message, setMessage] = useState("");

  if (!containers) {
    return (
      <main>
        <div className="hero">
          <h1>Containers</h1>
        </div>
        {failed && <Offline />}
      </main>
    );
  }

  const { title, detail } = heading(containers);
  const others = containers.other_count;

  return (
    <main>
      <div className="hero">
        <div>
          <h1>{title}</h1>
          <p>{detail}</p>
        </div>
      </div>

      <p className="result-message" role="status">{message}</p>

      {containers.managed.length > 0 && (
        <ul className="panel containers">
          {containers.managed.map((container) => {
            const { tone, label } = condition(container);
            const incident = state?.incidents.find(
              (i) => isActive(i) && i.incident_type === "CONTAINER_DOWN" && i.target === container.name,
            );
            const sinceMs = toMs(container.since);
            return (
              <li key={container.name}>
                <StatusIcon tone={tone} size={28} />
                <div className="container-name">
                  <h2>{container.name}</h2>
                  <p>{container.image}</p>
                </div>
                <div className="container-state">
                  <strong>
                    {label}
                    {/* Docker uses year 1 for "never". */}
                    {state && sinceMs > 0 && ` for ${duration(Math.max(state.fetchedAt - sinceMs, 0))}`}
                  </strong>
                  <p>
                    {container.problem
                      ? `It ${container.problem}.`
                      : container.health
                        ? `Health check: ${container.health}.`
                        : "It has no health check."}
                  </p>
                </div>
                {incident && (
                  <HealControls incident={incident} onChanged={refresh} onMessage={setMessage} />
                )}
              </li>
            );
          })}
        </ul>
      )}

      <section aria-labelledby="add-heading">
        <h2 id="add-heading">Add a container</h2>
        <div className="add-container">
          <p>
            HealStack only looks after containers that you mark. Add this label
            to a service in its docker-compose.yml, then run docker compose up -d
            again.
            {others > 0 &&
              ` ${others === 1 ? "1 other container" : `${others} other containers`} on this computer ${
                others === 1 ? "has" : "have"
              } no label and will never be touched.`}
          </p>
          <pre className="panel">{`labels:\n  healstack.managed: "true"`}</pre>
        </div>
      </section>
    </main>
  );
}
