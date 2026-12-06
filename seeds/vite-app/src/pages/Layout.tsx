import { Link, Outlet } from "react-router";

export function Layout() {
  return (
    <div className="min-h-dvh">
      <header className="border-b px-lg py-md">
        <nav aria-label="Main" className="flex gap-md">
          <Link to="/" className="font-medium">
            Home
          </Link>
          <Link to="/signup">Sign up</Link>
        </nav>
      </header>
      <main className="mx-auto max-w-3xl px-lg py-xl">
        <Outlet />
      </main>
    </div>
  );
}
