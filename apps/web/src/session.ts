import axios, { type InternalAxiosRequestConfig } from "axios";
import { create } from "zustand";

type User = {
  id: string;
  firstName: string;
  lastName: string;
  roles: string[];
};
type Session = { user: User; accessToken: string };
type Credentials = { email: string; password: string };
type Registration = Credentials & { firstName: string; lastName: string };
type AuthState = {
  user: User | null;
  accessToken: string | null;
  ready: boolean;
  login: (body: Credentials) => Promise<void>;
  register: (body: Registration) => Promise<void>;
  logout: () => Promise<void>;
  refreshToken: () => Promise<boolean>;
};
const auth = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
  timeout: 8000,
});
export const api = axios.create({
  baseURL: "/api/v1",
  withCredentials: true,
  timeout: 8000,
});
let pending: Promise<boolean> | undefined;
let epoch = 0;

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  accessToken: null,
  ready: false,
  login: async (body) => {
    const current = ++epoch;
    const { data } = await auth.post<Session>("/auth/login", body);
    if (current === epoch) set({ ...data, ready: true });
  },
  register: async (body) => {
    const current = ++epoch;
    const { data } = await auth.post<Session>("/auth/register", body);
    if (current === epoch) set({ ...data, ready: true });
  },
  logout: async () => {
    ++epoch;
    set({ user: null, accessToken: null, ready: true });
    await pending?.catch(() => false);
    await auth.post("/auth/logout");
  },
  refreshToken: () => {
    if (pending) return pending;
    const current = epoch;
    const rotate = async () => {
      if (current !== epoch) return false;
      try {
        const { data } = await auth.post<Session>("/auth/refresh");
        if (current !== epoch) return false;
        set({ ...data, ready: true });
        return true;
      } catch {
        if (current === epoch)
          set({ user: null, accessToken: null, ready: true });
        return false;
      }
    };
    const request = navigator.locks
      ? navigator.locks.request("aitutor-refresh", rotate)
      : rotate();
    pending = request.finally(() => {
      pending = undefined;
    });
    return pending;
  },
}));

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken;
  if (token) config.headers.set("Authorization", `Bearer ${token}`);
  return config;
});
api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!axios.isAxiosError(error)) throw error;
    const config:
      | (InternalAxiosRequestConfig & { retried?: boolean })
      | undefined = error.config;
    if (error.response?.status !== 401 || !config || config.retried)
      throw error;
    const state = useAuthStore.getState();
    config.retried = true;
    const previous = config.headers.get("Authorization");
    if (
      !(state.accessToken && previous !== `Bearer ${state.accessToken}`) &&
      !(await state.refreshToken())
    )
      throw error;
    return api(config);
  },
);
