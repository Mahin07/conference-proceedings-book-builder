"use client";

import { useEffect, useState } from "react";
import { apiRequest, Conference, errorMessage, UNIVERSITY_SESSION_KEY } from "./admin-api";

export function useUniversityConference(conferenceId: string) {
  const [conference, setConference] = useState<Conference | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setConference(null);
    setLoading(true);
    setError("");

    const token = window.sessionStorage.getItem(UNIVERSITY_SESSION_KEY);
    if (!token) {
      setError("Your university session is unavailable. Sign in again to continue.");
      setLoading(false);
      return () => {
        active = false;
      };
    }

    apiRequest<Conference>(`/conferences/${encodeURIComponent(conferenceId)}`, {}, token)
      .then((item) => {
        if (active) setConference(item);
      })
      .catch((requestError: unknown) => {
        if (active) setError(errorMessage(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [conferenceId]);

  return { conference, loading, error };
}
