import { z } from "zod";

export const signupSchema = z.object({
  name: z.string().trim().min(1, "Enter your name"),
  email: z.email("Enter an email address like name@example.com"),
});

export type Signup = z.infer<typeof signupSchema>;
