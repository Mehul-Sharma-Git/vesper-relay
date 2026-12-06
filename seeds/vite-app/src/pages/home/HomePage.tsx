import { Link } from "react-router";

import { Button } from "@/components/ui/button";

export function HomePage() {
  return (
    <section className="space-y-md">
      <h1 className="text-heading">Welcome</h1>
      <p className="text-muted-foreground">A Vite and React app, started from Vesper's vite-app seed.</p>
      <Button asChild>
        <Link to="/signup">Create an account</Link>
      </Button>
    </section>
  );
}
