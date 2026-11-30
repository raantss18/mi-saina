// URL du backend centralisées.
// Surcharge possible via .env.local :
//   NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
//   NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8000/chat/ws
const DEFAULT_API_URL = "http://127.0.0.1:8000";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL || DEFAULT_API_URL).replace(/\/+$/, "");

export const WS_URL =
  process.env.NEXT_PUBLIC_WS_URL || `${API_URL.replace(/^http/, "ws")}/chat/ws`;

export function apiUrl(path: string): string {
  return `${API_URL}${path.startsWith("/") ? path : `/${path}`}`;
}
