/** The left panel shared by the account-recovery pages (matches the sign-in page). */
export function AuthAside({ label }: { label: string }) {
  return (
    <section className="lg-art login-aside" aria-label="ConferenceBookManager introduction">
      <p className="lbl">{label}</p>
      <div>
        <div className="lg-word">Conference<br />Book<br />Manager</div>
        <p className="lg-line">Turn conference submissions into a professionally typeset proceedings book.</p>
      </div>
      <div className="lg-foot login-aside-footer">
        <span>Account recovery</span>
        <span>Links expire after 30 minutes</span>
      </div>
    </section>
  );
}
