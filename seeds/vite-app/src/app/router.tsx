import { createBrowserRouter, type RouteObject } from "react-router";

import { ErrorPage } from "@/pages/error/ErrorPage";
import { Layout } from "@/pages/Layout";

export const routes: RouteObject[] = [
  {
    path: "/",
    element: <Layout />,
    errorElement: <ErrorPage />,
    children: [
      { index: true, lazy: async () => ({ Component: (await import("@/pages/home/HomePage")).HomePage }) },
      {
        path: "signup",
        lazy: async () => ({ Component: (await import("@/pages/signup/SignupPage")).SignupPage }),
      },
      {
        path: "*",
        lazy: async () => ({ Component: (await import("@/pages/not-found/NotFoundPage")).NotFoundPage }),
      },
    ],
  },
];

export const router = createBrowserRouter(routes);
