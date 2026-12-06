import { api } from "./base";

/** GET /healthz from the Go API seed's spec; replace with the generated endpoints. */
export type Status = { status: string; request_id: string };

export const healthApi = api.injectEndpoints({
  endpoints: (build) => ({
    getHealth: build.query<Status, undefined>({ query: () => "/healthz" }),
  }),
});

export const { useGetHealthQuery } = healthApi;
