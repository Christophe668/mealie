import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { computed, effectScope, nextTick, reactive, ref, toValue, watchEffect, type EffectScope } from "vue";

describe("useAppShellTitle", () => {
  let scope: EffectScope;
  const route = reactive({ path: "/" });

  beforeEach(() => {
    const titles = ref<Record<string, string>>({});
    vi.stubGlobal("computed", computed);
    vi.stubGlobal("toValue", toValue);
    vi.stubGlobal("watchEffect", watchEffect);
    vi.stubGlobal("useState", () => titles);
    vi.stubGlobal("useRoute", () => route);
    scope = effectScope();
  });

  afterEach(() => {
    scope.stop();
    vi.unstubAllGlobals();
  });

  test("keeps the title when a page opened with a trailing slash is linked to without one", async () => {
    const { useAppShellTitle } = await import("./use-app-shell-title");
    // the built app serves a reloaded page at "/household/bar/"; its tabs link to "/household/bar?tab=…"
    route.path = "/household/bar/";
    const shown = scope.run(() => useAppShellTitle(() => "Bar"))!;
    expect(shown.value).toBe("Bar");

    route.path = "/household/bar";
    await nextTick();
    expect(shown.value).toBe("Bar");

    route.path = "/household/pantry";
    expect(shown.value).toBe("");
  });
});
