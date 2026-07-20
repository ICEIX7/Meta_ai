"use client";

import { FormEvent, useState } from "react";
import { Apple, Facebook, Loader2, Mail } from "lucide-react";
import { NivaLogo } from "@/components/brand/NivaLogo";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { signin, signup } from "@/lib/api";
import type { AuthUser } from "@/lib/types";

export function AuthModal({
  onClose,
  onOpenChange,
  onSuccess,
  open,
}: {
  onClose: () => void;
  onOpenChange: (open: boolean) => void;
  onSuccess: (token: string, user: AuthUser) => void;
  open: boolean;
}) {
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const response =
        mode === "signup"
          ? await signup(email, password, name || undefined)
          : await signin(email, password);
      onSuccess(response.token, response.user);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setSubmitting(false);
    }
  }

  function socialUnavailable(provider: string) {
    setError(`${provider} OAuth is not connected yet. Use email for the local SQLite account.`);
  }

  return (
    <Dialog onOpenChange={onOpenChange} open={open}>
      <DialogContent className="niva-modal border-primary/15 bg-white/95 p-6 shadow-2xl shadow-emerald-950/20 backdrop-blur sm:max-w-lg">
        <div className="mx-auto">
          <NivaLogo />
        </div>
        <DialogHeader className="text-center">
          <DialogTitle className="text-3xl font-black text-[#0b2f21]">
            {mode === "signup" ? "Create your NIVA account" : "Sign in to NIVA"}
          </DialogTitle>
          <DialogDescription>
            Command desktop apps, inspect web pages, run tools, and keep memory private on your machine.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-2">
          <Button variant="outline" onClick={() => socialUnavailable("Google")} type="button">
            <span className="font-black text-[#4285f4]">G</span>
            Continue with Google
          </Button>
          <Button variant="outline" onClick={() => socialUnavailable("Facebook")} type="button">
            <Facebook className="size-4 text-[#1877f2]" />
            Continue with Facebook
          </Button>
          <Button variant="outline" onClick={() => socialUnavailable("Apple")} type="button">
            <Apple className="size-4" />
            Continue with Apple
          </Button>
        </div>

        <Separator />

        <form className="grid gap-3" onSubmit={submit}>
          {mode === "signup" && (
            <Input
              autoComplete="name"
              onChange={(event) => setName(event.target.value)}
              placeholder="Name"
              value={name}
            />
          )}
          <Input
            autoComplete="email"
            onChange={(event) => setEmail(event.target.value)}
            placeholder="Email"
            type="email"
            value={email}
          />
          <Input
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Password"
            type="password"
            value={password}
          />
          {error && (
            <div className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </div>
          )}
          <Button disabled={submitting} type="submit">
            {submitting ? <Loader2 className="size-4 animate-spin" /> : <Mail className="size-4" />}
            {mode === "signup" ? "Create account" : "Continue with Email"}
          </Button>
        </form>

        <Button
          variant="ghost"
          onClick={() => {
            setError("");
            setMode(mode === "signup" ? "signin" : "signup");
          }}
          type="button"
        >
          {mode === "signup" ? "Already have an account? Sign in" : "New here? Create an account"}
        </Button>
      </DialogContent>
    </Dialog>
  );
}
