type Job = { status: string; design_created: boolean; design?: { id: string } | null };

function delay(signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(new DOMException("Aborted", "AbortError")); };
    const timer = setTimeout(() => { signal.removeEventListener("abort", abort); resolve(); }, 2000);
    signal.addEventListener("abort", abort, { once: true });
    if (signal.aborted) abort();
  });
}

export async function pollCanvaJob<T extends Job>(read: () => Promise<T>, signal: AbortSignal,
  pause: (signal: AbortSignal) => Promise<void> = delay): Promise<T | null> {
  for (let attempt = 0; attempt < 12; attempt++) {
    if (signal.aborted) return null;
    const job = await read();
    if (signal.aborted) return null;
    if (job.status === "failed") return job;
    if (job.status === "success") {
      if (!job.design_created || !job.design?.id) throw new Error("Canva returned no confirmed design");
      return job;
    }
    if (attempt < 11) await pause(signal);
  }
  return null;
}
