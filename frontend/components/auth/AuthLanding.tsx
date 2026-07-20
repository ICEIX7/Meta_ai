"use client";

import { useState } from "react";
import { ArrowRight, Bot, BrainCircuit, CheckCircle2, Download, Eye, MousePointerClick, Network } from "lucide-react";
import { AuthModal } from "@/components/auth/AuthModal";
import { NivaCommandScene } from "@/components/auth/NivaCommandScene";
import { NivaLogo } from "@/components/brand/NivaLogo";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useDashboardStore } from "@/lib/store";

const productHighlights = [
  {
    icon: Eye,
    title: "เข้าใจ context ที่กำลังใช้งาน",
    description: "อ่านหน้าเว็บ, active tab, desktop state, memory และ planner state เพื่อรู้ว่าคุณกำลังทำอะไรอยู่",
  },
  {
    icon: Network,
    title: "วางแผนเป็น task graph",
    description: "แยกคำสั่งใหญ่เป็นขั้นตอน เห็น dependency ก่อน execute จริง และตรวจว่า tool ไหนเหมาะกับงาน",
  },
  {
    icon: MousePointerClick,
    title: "สั่ง browser และ desktop ได้",
    description: "เปิดเว็บ คลิก พิมพ์ เปิด/ปิดโปรแกรม และต่อยอดสู่ automation ผ่าน checkpoint approval",
  },
  {
    icon: BrainCircuit,
    title: "จำ workflow แยกตาม account",
    description: "รองรับ memory ต่อผู้ใช้ เพื่อให้ NIVA เรียนรู้นิสัยการเปิดโปรแกรม งานประจำ และ preference ของแต่ละบัญชี",
  },
];

const productFlow = [
  "Observe current screen and active tools",
  "Plan the safest next action",
  "Ask approval for risky operations",
  "Execute through browser, desktop, or model tools",
  "Save useful memory per account",
];

export function AuthLanding() {
  const setSession = useDashboardStore((state) => state.setSession);
  const [modalOpen, setModalOpen] = useState(false);

  return (
    <main className="niva-landing relative min-h-dvh overflow-hidden bg-[radial-gradient(circle_at_80%_8%,rgba(34,197,94,0.18),transparent_30%),linear-gradient(135deg,#ffffff,#eefbf2_58%,#dff6e8)] text-foreground">
      <div className="relative z-10 mx-auto grid min-h-dvh w-full max-w-7xl grid-rows-[auto_1fr] px-5 md:px-8">
        <header className="niva-reveal flex min-h-20 items-center justify-between gap-4">
          <NivaLogo />
          <nav className="hidden items-center gap-2 text-sm text-muted-foreground lg:flex">
            {["Command", "Browser", "Desktop", "Memory", "Models"].map((item) => (
              <Button key={item} variant="ghost" size="sm" type="button">
                {item}
              </Button>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={() => setModalOpen(true)} type="button">
              Login
            </Button>
            <Button className="hidden md:inline-flex" variant="outline" type="button">
              Roadmap
            </Button>
            <Button onClick={() => setModalOpen(true)} type="button">
              Try NIVA
            </Button>
          </div>
        </header>

        <section className="grid items-center gap-10 py-10 lg:grid-cols-[minmax(0,0.88fr)_minmax(420px,1.12fr)] lg:py-16">
          <div className="max-w-2xl">
            <Badge variant="outline" className="niva-reveal niva-reveal-delay-1 mb-6 border-primary/30 bg-white/80 text-primary shadow-sm">
              Private command intelligence for your machine
            </Badge>
            <h1 className="niva-reveal niva-reveal-delay-2 max-w-[11ch] text-balance text-6xl font-black leading-[0.94] tracking-normal text-[#0b2f21] md:text-7xl lg:text-8xl">
              NIVA runs with you
            </h1>
            <p className="niva-reveal niva-reveal-delay-3 mt-6 max-w-xl text-lg leading-8 text-muted-foreground md:text-xl">
              One calm green workspace for voice, text, browser actions, desktop control, planner execution, memory, and multi-model AI.
            </p>
            <Card className="niva-depth-card niva-reveal niva-reveal-delay-4 mt-8 max-w-lg border-primary/15 bg-white/90 backdrop-blur">
              <CardContent className="grid gap-3 pt-0">
                <Button variant="outline" onClick={() => setModalOpen(true)} type="button">
                  <span className="font-black text-[#4285f4]">G</span>
                  Continue with Google
                </Button>
                <div className="text-center text-xs text-muted-foreground">OR</div>
                <Button onClick={() => setModalOpen(true)} type="button">
                  Continue with email
                  <ArrowRight className="size-4" />
                </Button>
                <p className="text-center text-xs leading-5 text-muted-foreground">
                  SQLite accounts now. OAuth buttons stay ready for provider integration.
                </p>
              </CardContent>
            </Card>
            <Button className="niva-reveal niva-reveal-delay-5 mt-5" variant="outline" type="button">
              <Download className="size-4" />
              Download desktop app
            </Button>
          </div>

          <Card className="niva-depth-card niva-preview-panel niva-reveal niva-reveal-delay-3 min-h-0 justify-center overflow-hidden border-primary/15 bg-white text-[#0b2f21] lg:min-h-[560px]">
            <CardContent className="mx-auto w-full max-w-2xl">
              <NivaCommandScene />
            </CardContent>
          </Card>
        </section>

        <section className="niva-reveal niva-reveal-delay-5 grid gap-6 pb-14">
          <div className="grid gap-3 md:grid-cols-[minmax(0,0.8fr)_minmax(320px,0.5fr)] md:items-end">
            <div>
              <Badge variant="outline" className="mb-3 border-primary/30 bg-white/80 text-primary">
                Product layer
              </Badge>
              <h2 className="max-w-3xl text-balance text-3xl font-black leading-tight text-[#0b2f21] md:text-4xl">
                NIVA is not just chat. It is a local operating layer for browser, desktop, tools, memory, and models.
              </h2>
            </div>
            <p className="text-base leading-7 text-muted-foreground">
              The product is built around visible control: NIVA can understand context, propose a plan, ask for checkpoint approval, execute actions, and remember what matters for each account.
            </p>
          </div>

          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {productHighlights.map(({ icon: Icon, title, description }) => (
              <Card className="border-primary/15 bg-white/88" key={title}>
                <CardContent className="grid gap-3 p-4">
                  <div className="grid size-10 place-items-center rounded-lg border border-primary/20 bg-primary/10 text-primary">
                    <Icon className="size-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-[#0b2f21]">{title}</h3>
                    <p className="mt-1 text-sm leading-6 text-muted-foreground">{description}</p>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>

          <Card className="border-primary/15 bg-white/90">
            <CardContent className="grid gap-4 p-4 md:grid-cols-[260px_minmax(0,1fr)] md:items-center">
              <div className="flex items-center gap-3">
                <div className="grid size-11 place-items-center rounded-xl bg-primary text-primary-foreground">
                  <Bot className="size-5" />
                </div>
                <div>
                  <h3 className="font-black text-[#0b2f21]">How NIVA works</h3>
                  <p className="text-sm text-muted-foreground">Observe → Plan → Approve → Act → Remember</p>
                </div>
              </div>
              <div className="grid gap-2 md:grid-cols-5">
                {productFlow.map((step) => (
                  <div className="rounded-lg border border-primary/15 bg-primary/5 p-3 text-sm font-semibold text-[#0b2f21]" key={step}>
                    <CheckCircle2 className="mb-2 size-4 text-primary" />
                    {step}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </section>
      </div>

      <AuthModal
        onClose={() => setModalOpen(false)}
        onOpenChange={setModalOpen}
        onSuccess={(token, user) => {
          localStorage.setItem("ai-os-token", token);
          setSession(token, user);
        }}
        open={modalOpen}
      />
    </main>
  );
}
