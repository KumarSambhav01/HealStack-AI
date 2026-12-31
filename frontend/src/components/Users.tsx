"use client";

import { useAction } from "@/hooks/useAction";
import { usePolling } from "@/hooks/usePolling";
import { useSiteOptions } from "@/hooks/useSiteOptions";
import { dateTime, toMs } from "@/lib/format";
import { getUsers, setBlocked } from "@/services/api";

/** For the owner: who uses this site. */
export function Users() {
  const { data: users, refresh } = usePolling(getUsers, 30_000);
  const { busy, error, run } = useAction();
  const options = useSiteOptions();

  return (
    <section aria-labelledby="users-heading">
      <h2 id="users-heading">Users</h2>
      <p className="lead">
        {options?.sign_up_open
          ? "Everyone can sign up. To close that, set SIGN_UP_OPEN=false in .env and restart the backend."
          : "Nobody can sign up. The guide in docs/DEPLOY.md explains how to open HealStack to others."}
      </p>
      {users && (
        <div className="panel table-scroll">
          <table className="stacking">
            <thead>
              <tr>
                <th scope="col">User</th>
                <th scope="col">Backends</th>
                <th scope="col">Since</th>
                <th scope="col"><span className="visually-hidden">Block</span></th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td className="address">
                    <strong>{user.username}</strong>
                    {user.is_admin && <p>Owner</p>}
                    {user.is_blocked && <p>Blocked: can&apos;t sign in, nothing is checked</p>}
                  </td>
                  <td><span className="only-narrow">Backends: </span>{user.backends}</td>
                  <td className="nowrap">{dateTime(toMs(user.created_at))}</td>
                  <td>
                    {!user.is_admin && (
                      <button
                        type="button"
                        className="secondary"
                        disabled={busy}
                        onClick={() => run(async () => {
                          await setBlocked(user.id, !user.is_blocked);
                          refresh();
                        })}
                      >
                        {user.is_blocked ? "Unblock" : "Block"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="form-error" role="alert">{error}</p>
    </section>
  );
}
