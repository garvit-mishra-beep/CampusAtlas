import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { SegmentedControl } from "@/components/ui/segmented-control";

const options = [
  { value: "answer", label: "Answer" },
  { value: "explain", label: "Explain" },
  { value: "simplify", label: "Simplify" },
] as const;

describe("SegmentedControl", () => {
  it("is a radiogroup that marks the selected option (not colour alone)", () => {
    render(
      <SegmentedControl ariaLabel="Response mode" options={[...options]} value="answer" onChange={() => {}} />,
    );
    expect(screen.getByRole("radiogroup", { name: "Response mode" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Answer" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByRole("radio", { name: "Explain" })).toHaveAttribute("aria-checked", "false");
  });

  it("selects on click", async () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl ariaLabel="Response mode" options={[...options]} value="answer" onChange={onChange} />,
    );
    await userEvent.click(screen.getByRole("radio", { name: "Explain" }));
    expect(onChange).toHaveBeenCalledWith("explain");
  });

  it("moves selection with arrow keys", async () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl ariaLabel="Response mode" options={[...options]} value="answer" onChange={onChange} />,
    );
    screen.getByRole("radio", { name: "Answer" }).focus();
    await userEvent.keyboard("{ArrowRight}");
    expect(onChange).toHaveBeenCalledWith("explain");
  });
});
