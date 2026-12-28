import type { components } from "./schema";
export { portraitArt, artOrder } from "./portraits";
export type Models = components["schemas"];
export type Card = Models["Card"];
export type Profile = Models["Profile"];
export type Account = Models["Account"];
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}
const csrf = () =>
  document.cookie.match(/(?:^|; )(?:__Host-)?csrf=([^;]+)/)?.[1];
export async function api<T>(
  path: string,
  method = "GET",
  data?: unknown,
): Promise<T> {
  const write = method !== "GET";
  const binary = typeof Blob !== "undefined" && data instanceof Blob;
  if (write && !csrf()) await api("/auth/me");
  const r = await fetch(
    (typeof window === "undefined"
      ? process.env.API_INTERNAL || "http://localhost:8080"
      : "") +
      "/api/v1" +
      path,
    {
      method,
      cache: "no-store",
      headers: write
        ? {
            "Content-Type": binary
              ? "application/octet-stream"
              : "application/json",
            "X-CSRF-Token": csrf() || "",
          }
        : {},
      body: binary
        ? data
        : data === undefined
          ? undefined
          : JSON.stringify(data),
    },
  );
  if (!r.ok)
    throw new ApiError(
      (await r.json().catch(() => null))?.detail || "服务暂时不可用",
      r.status,
    );
  return r.json();
}
