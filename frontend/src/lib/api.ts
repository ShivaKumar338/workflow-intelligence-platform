import axios from "axios";

const root =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export const api = axios.create({
  baseURL: `${root}/api/v1`,
});

api.interceptors.request.use((config) => {
  if (typeof window === "undefined") return config;
  const raw = localStorage.getItem("wi-auth");
  if (raw) {
    try {
      const parsed = JSON.parse(raw) as { state?: { token?: string } };
      const token = parsed.state?.token;
      if (token) {
        config.headers.Authorization = `Bearer ${token}`;
      }
    } catch {
      /* ignore */
    }
  }
  return config;
});

export function getWsUrl(projectId: string, token: string) {
  const u = new URL(root);
  const proto = u.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${u.host}/ws/projects/${projectId}?token=${encodeURIComponent(token)}`;
}
