import { useState } from "react";

import type { Signup } from "@/features/signup/schema";
import { SignupForm } from "@/features/signup/SignupForm";

export function SignupPage() {
  const [done, setDone] = useState<Signup | null>(null);
  return (
    <section className="space-y-md">
      <h1 className="text-heading">Sign up</h1>
      {done ? <p role="status">Thanks, {done.name}.</p> : <SignupForm onSubmit={setDone} />}
    </section>
  );
}
