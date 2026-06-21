"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Bot, Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useAuthStore } from "@/store/auth-store";

const loginSchema = z.object({
  username_or_email: z.string().min(1, "Enter your username or email"),
  password: z.string().min(8, "Password must be at least 8 characters")
});

const registerSchema = z.object({
  username: z.string().min(3, "Username must be at least 3 characters"),
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Password must be at least 8 characters")
});

type LoginValues = z.infer<typeof loginSchema>;
type RegisterValues = z.infer<typeof registerSchema>;

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const login = useAuthStore((state) => state.login);
  const register = useAuthStore((state) => state.register);
  const status = useAuthStore((state) => state.status);
  const isRegister = mode === "register";

  const form = useForm<LoginValues | RegisterValues>({
    resolver: zodResolver(isRegister ? registerSchema : loginSchema),
    defaultValues: isRegister
      ? { username: "", email: "", password: "" }
      : { username_or_email: "", password: "" }
  });
  const formErrors = form.formState.errors as Partial<Record<"username" | "email" | "password" | "username_or_email", { message?: string }>>;

  async function onSubmit(values: LoginValues | RegisterValues) {
    try {
      if (isRegister) {
        const payload = values as RegisterValues;
        await register({ username: payload.username, email: payload.email, password: payload.password });
        toast.success("Account created");
      } else {
        await login(values as LoginValues);
        toast.success("Welcome back");
      }
      router.replace(searchParams.get("next") ?? "/chat");
    } catch (error) {
      toast.error((error as Error).message);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-md flex-col gap-6">
      <div className="flex flex-col items-center text-center">
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-md bg-primary text-primary-foreground">
          <Bot className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-semibold tracking-normal">{isRegister ? "Create your workspace" : "Sign in to RAG MIND"}</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {isRegister ? "Upload documents and ask grounded questions in seconds." : "Continue your document research sessions."}
        </p>
      </div>

      <form className="rounded-md border bg-card p-5 shadow-soft" onSubmit={form.handleSubmit(onSubmit)} noValidate>
        <div className="space-y-4">
          {isRegister ? (
            <>
              <FieldError id="username" label="Username" error={formErrors.username?.message}>
                <Input id="username" autoComplete="username" {...form.register("username" as const)} />
              </FieldError>
              <FieldError id="email" label="Email" error={formErrors.email?.message}>
                <Input id="email" type="email" autoComplete="email" {...form.register("email" as const)} />
              </FieldError>
            </>
          ) : null}

          {!isRegister ? (
            <FieldError id="username_or_email" label="Username or email" error={formErrors.username_or_email?.message}>
              <Input id="username_or_email" autoComplete="username" {...form.register("username_or_email" as const)} />
            </FieldError>
          ) : null}

          <FieldError id="password" label="Password" error={formErrors.password?.message}>
            <Input id="password" type="password" autoComplete={isRegister ? "new-password" : "current-password"} {...form.register("password" as const)} />
          </FieldError>

          <Button className="w-full" type="submit" disabled={status === "loading"}>
            {status === "loading" ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
            {isRegister ? "Create account" : "Sign in"}
          </Button>
        </div>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        {isRegister ? "Already have an account?" : "New here?"}{" "}
        <Link className="font-medium text-primary underline-offset-4 hover:underline" href={isRegister ? "/login" : "/register"}>
          {isRegister ? "Sign in" : "Create an account"}
        </Link>
      </p>
    </div>
  );
}

function FieldError({ id, label, error, children }: { id: string; label: string; error?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      {children}
      {error ? (
        <p className="text-sm text-destructive" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}
