"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { getPlans } from "../../lib/subscriptions-api";
import styles from "./site.module.css";

/** Contact options. The support address comes from the server (SUPPORT_EMAIL); nothing is invented. */
export function ContactLinks() {
  const [email, setEmail] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getPlans()
      .then((data) => active && setEmail(data.support_email))
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  return (
    <div>
      <p className={styles.intro} style={{ marginBottom: 22 }}>
        {email
          ? "Planning a large program, paying by invoice, or not sure which plan fits? Write to us and we will help you choose."
          : "Registering takes a few minutes, and your details are kept if you stop before paying. Already a customer? Sign in to your workspace."}
      </p>
      <div className={styles.contactLinks}>
        {email && (
          <a className={styles.button} href={`mailto:${email}`}>
            Email {email}
          </a>
        )}
        <Link className={email ? styles.buttonQuiet : styles.button} href="/university/register">
          Register your organization
        </Link>
        <Link className={styles.buttonQuiet} href="/university/login">
          Sign in
        </Link>
      </div>
    </div>
  );
}
