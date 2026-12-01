export default function StatusPill({ active }: { active: boolean }) {
  return (
    <span className={`status-pill${active ? " status-active" : ""}`}>
      {active ? "Active" : "Inactive"}
    </span>
  );
}
