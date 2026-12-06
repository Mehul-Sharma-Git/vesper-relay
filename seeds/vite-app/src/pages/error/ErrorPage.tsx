import { isRouteErrorResponse, useRouteError } from "react-router";

export function ErrorPage() {
  const error = useRouteError();
  const message = isRouteErrorResponse(error)
    ? `${String(error.status)} ${error.statusText}`
    : "Something went wrong.";
  return (
    <main className="mx-auto max-w-3xl space-y-md px-lg py-xl">
      <h1 className="text-heading">Sorry</h1>
      <p role="alert">{message}</p>
    </main>
  );
}
