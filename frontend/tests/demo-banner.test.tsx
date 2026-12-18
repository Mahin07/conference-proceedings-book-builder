// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DemoBanner } from "../components/demo-banner";

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

describe("DemoBanner", () => {
  it("is not shown on a normal deployment", () => {
    vi.stubEnv("NEXT_PUBLIC_DEMO_MODE", "");
    const { container } = render(<DemoBanner />);
    expect(container.innerHTML).toBe("");
  });

  it("tells demo visitors that files are temporary and the data is fictional", () => {
    vi.stubEnv("NEXT_PUBLIC_DEMO_MODE", "true");
    render(<DemoBanner />);
    const note = screen.getByRole("complementary", { name: "About this demo" });
    const text = note.textContent ?? "";
    expect(text).toContain("erased whenever the server sleeps or restarts");
    expect(text).toContain("fictional");
    expect(text).toContain("No real payments");
  });
});
