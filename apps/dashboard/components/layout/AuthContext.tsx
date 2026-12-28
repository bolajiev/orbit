"use client";

import { createContext, useContext } from "react";
import type { User } from "@/lib/types";

export interface AuthContextValue {
  user: User | null;
  refreshUser: () => Promise<void>;
}

export const AuthContext = createContext<AuthContextValue>({
  user: null,
  refreshUser: async () => {},
});

export function useAuth() {
  return useContext(AuthContext);
}
