import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <section className="space-y-md">
      <h1 className="text-heading">Page not found</h1>
      <Link to="/">Go home</Link>
    </section>
  );
}
