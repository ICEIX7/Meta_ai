import { selectRuntimeModel, selectRuntimeProfile } from "@/lib/api";
import type { RuntimeModelsResponse } from "@/lib/types";

export type RuntimeSelectionKind = "profile" | "provider";

type StoredRuntimeSelection = {
  kind: RuntimeSelectionKind;
  profile?: string;
  provider?: string;
  model?: string;
};

type RestoredRuntimeSelection = {
  kind: RuntimeSelectionKind;
  response: RuntimeModelsResponse;
};

const RUNTIME_SELECTION_KEY = "niva:runtime-selection";

export function readRuntimeSelection(): StoredRuntimeSelection {
  if (typeof window === "undefined") {
    return { kind: "profile" };
  }

  try {
    const raw = window.localStorage.getItem(RUNTIME_SELECTION_KEY);
    if (!raw) {
      return { kind: "profile" };
    }

    const parsed = JSON.parse(raw) as Partial<StoredRuntimeSelection>;
    return parsed.kind === "provider"
      ? {
          kind: "provider",
          provider: parsed.provider,
          model: parsed.model,
          profile: parsed.profile,
        }
      : {
          kind: "profile",
          profile: parsed.profile,
          provider: parsed.provider,
          model: parsed.model,
        };
  } catch {
    return { kind: "profile" };
  }
}

export function persistRuntimeProfileSelection(response: RuntimeModelsResponse) {
  writeRuntimeSelection({
    kind: "profile",
    profile: response.active_profile,
    provider: response.current,
    model: currentRuntimeModel(response),
  });
}

export function persistRuntimeProviderSelection(
  response: RuntimeModelsResponse,
  provider = response.current,
  model = currentRuntimeModel(response),
) {
  writeRuntimeSelection({
    kind: "provider",
    profile: response.active_profile,
    provider,
    model,
  });
}

export async function restoreRuntimeSelection(
  response: RuntimeModelsResponse,
): Promise<RestoredRuntimeSelection> {
  const stored = readRuntimeSelection();

  if (stored.kind === "provider" && stored.provider && isConfiguredProvider(response, stored.provider)) {
    const current = response.models.find((model) => model.provider === stored.provider);
    const shouldSelect = response.current !== stored.provider || (stored.model && current?.model !== stored.model);

    if (shouldSelect) {
      try {
        const selected = await selectRuntimeModel(stored.provider, stored.model);
        persistRuntimeProviderSelection(selected, stored.provider, stored.model || currentRuntimeModel(selected));
        return { kind: "provider", response: selected };
      } catch {
        return { kind: "provider", response };
      }
    }

    persistRuntimeProviderSelection(response, stored.provider, stored.model || currentRuntimeModel(response));
    return { kind: "provider", response };
  }

  if (stored.kind === "profile" && stored.profile && isConfiguredProfile(response, stored.profile)) {
    if (response.active_profile !== stored.profile) {
      try {
        const selected = await selectRuntimeProfile(stored.profile);
        persistRuntimeProfileSelection(selected);
        return { kind: "profile", response: selected };
      } catch {
        return { kind: "profile", response };
      }
    }

    persistRuntimeProfileSelection(response);
    return { kind: "profile", response };
  }

  persistRuntimeProfileSelection(response);
  return { kind: "profile", response };
}

function writeRuntimeSelection(selection: StoredRuntimeSelection) {
  if (typeof window === "undefined") {
    return;
  }

  window.localStorage.setItem(RUNTIME_SELECTION_KEY, JSON.stringify(selection));
}

function currentRuntimeModel(response: RuntimeModelsResponse) {
  return response.models.find((model) => model.current || model.provider === response.current)?.model || "";
}

function isConfiguredProvider(response: RuntimeModelsResponse, provider: string) {
  return response.models.some((model) => model.provider === provider && model.configured);
}

function isConfiguredProfile(response: RuntimeModelsResponse, profile: string) {
  return response.profiles.some((item) => item.id === profile && item.configured);
}
