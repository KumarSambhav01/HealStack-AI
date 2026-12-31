"use client";

import { createContext, useContext } from "react";
import type { User } from "@/lib/types";

export const SessionContext = createContext<User | null>(null);

export function useUser() {
  const user = useContext(SessionContext);
  if (!user) throw new Error("useUser must be used on a page for signed-in users");
  return user;
}
