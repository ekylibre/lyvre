import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import type {} from "altcha/types/react";

/**
 * Preuve de travail ALTCHA de la page de connexion de la démo (demo.lyvre.org) : calculée
 * en arrière-plan dès l'ouverture de la page, invisible ; la charge utile part avec la
 * connexion (champ `altcha` de POST /api/v1/session/login), vérifiée par l'API avant le compte.
 * Le widget n'est chargé qu'en démonstration (import dynamique) ; composant repris de Fourmy.
 */
export type DemoAltchaHandle = {
  /** Charge utile du défi résolu ; attend la fin du calcul, 15 s au plus. */
  waitPayload: () => Promise<string>;
  /** Nouveau défi (après un refus de l'API). */
  reset: () => void;
};

type StateDetail = { state: string; payload?: string };
const TIMEOUT_MS = 15_000;

export const DemoAltcha = forwardRef<DemoAltchaHandle>(function DemoAltcha(_props, ref) {
  const widget = useRef<HTMLElement & { reset?: () => void; verify?: () => void }>(null);
  const payload = useRef<string | null>(null);
  const waiters = useRef<((p: string | null) => void)[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    let alive = true;
    void Promise.all([import("altcha"), import("altcha/i18n/fr-fr")]).then(() => alive && setLoaded(true));
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    const el = widget.current;
    if (!loaded || !el) return;
    const onState = (e: Event) => {
      const { state, payload: p } = (e as CustomEvent<StateDetail>).detail;
      if (state === "verified" && p) payload.current = p;
      else if (state !== "verifying") payload.current = null;
      if (state === "verified" || state === "error" || state === "expired") {
        for (const w of waiters.current.splice(0)) w(payload.current);
      }
    };
    el.addEventListener("statechange", onState);
    return () => el.removeEventListener("statechange", onState);
  }, [loaded]);

  useImperativeHandle(ref, () => ({
    waitPayload: () =>
      new Promise<string>((resolve, reject) => {
        if (payload.current) return resolve(payload.current);
        const timer = setTimeout(() => reject(new Error("timeout")), TIMEOUT_MS);
        waiters.current.push((p) => {
          clearTimeout(timer);
          if (p) resolve(p);
          else reject(new Error("altcha"));
        });
      }),
    reset: () => {
      payload.current = null;
      widget.current?.reset?.();
      widget.current?.verify?.();
    },
  }));

  if (!loaded) return null;
  return (
    <altcha-widget
      ref={widget}
      challenge="/api/v1/demo/altcha"
      auto="onload"
      display="invisible"
      language="fr-fr"
      name="altcha"
    />
  );
});
