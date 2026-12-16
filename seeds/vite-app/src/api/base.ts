import { createApi, fetchBaseQuery } from "@reduxjs/toolkit/query/react";

/**
 * The empty base API. Endpoints are generated from the API's OpenAPI spec with
 * @rtk-query/codegen-openapi and injected here (`api.injectEndpoints`), never written by hand
 * once the spec exists. VITE_API_URL is public (it ends up in the bundle); /api is proxied to
 * the Go server in development.
 */
export const api = createApi({
  reducerPath: "api",
  baseQuery: fetchBaseQuery({ baseUrl: import.meta.env.VITE_API_URL ?? "/api" }),
  endpoints: () => ({}),
});
