import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";

import { type Signup, signupSchema } from "./schema";

const field = "block w-full rounded-md border border-input bg-background px-sm py-xs";

export function SignupForm({ onSubmit }: { onSubmit: (value: Signup) => void }) {
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Signup>({ resolver: zodResolver(signupSchema), defaultValues: { name: "", email: "" } });

  return (
    <form
      noValidate
      onSubmit={(event) => {
        void handleSubmit(onSubmit)(event);
      }}
      className="space-y-md"
    >
      <div className="space-y-xs">
        <label htmlFor="name">Name</label>
        <input
          id="name"
          autoComplete="name"
          className={field}
          aria-invalid={errors.name ? true : undefined}
          aria-describedby={errors.name ? "name-error" : undefined}
          {...register("name")}
        />
        {errors.name && (
          <p id="name-error" className="text-destructive">
            {errors.name.message}
          </p>
        )}
      </div>
      <div className="space-y-xs">
        <label htmlFor="email">Email</label>
        <input
          id="email"
          type="email"
          autoComplete="email"
          className={field}
          aria-invalid={errors.email ? true : undefined}
          aria-describedby={errors.email ? "email-error" : undefined}
          {...register("email")}
        />
        {errors.email && (
          <p id="email-error" className="text-destructive">
            {errors.email.message}
          </p>
        )}
      </div>
      <Button type="submit" disabled={isSubmitting}>
        Sign up
      </Button>
    </form>
  );
}
