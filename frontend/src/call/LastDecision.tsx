import type { Decision } from "../decisions";

const WORDS: Record<Decision["decided"], string> = {
  allowed: "Code said yes.",
  refused: "Code said no.",
  "needs a person": "A person has to look.",
  stopped: "Code stopped him",
};

/** The newest thing our code decided, beside the call while it goes on. The whole list is at the foot of the page. */
export function LastDecision({ step, number }: { step: Decision | undefined; number: number }) {
  if (!step) {
    return (
      <p className="decided decided-none">
        <span>Our code decides, not the teller.</span> Each answer it gives him shows here.
      </p>
    );
  }
  return (
    <div className={`decided decided-${step.decided.replaceAll(" ", "-")}`} key={number}>
      <p>
        <strong>{WORDS[step.decided]}</strong>
        {step.decided === "stopped" ? " before you heard it." : ""} <span className="decided-why">{step.why || `${step.asked}.`}</span>
      </p>
    </div>
  );
}
