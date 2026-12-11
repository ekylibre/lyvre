// Connexion (FM5) : POST /api/v1/session/login, puis instance ou page demandée (`next`) ; lien
// « Mot de passe oublié ? » vers la demande d'un lien de réinitialisation.
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { Alert, Anchor, Button, Code, PasswordInput, Stack, Text, TextInput } from "@mantine/core";
import { useForm } from "@mantine/form";
import { safeNext } from "../../api/client";
import { demoCredentials, helpUrl, isStagingPage, ssoLogin, useLogin, useSession, type Session } from "../../api/session";
import { AppLink, useGoTo } from "../../app/navigation";
import { AuthCard } from "./AuthCard";
import { DemoAltcha, type DemoAltchaHandle } from "./DemoAltcha";

/** Preuve ALTCHA absente ou refusée (démonstration). */
export const ALTCHA_REFUSED = "Vérification anti-robot échouée : réessayez.";

/** Après connexion : choisir son mot de passe s'il est à changer, puis l'instance s'il n'y en a
 * pas, sinon la page demandée. */
export function afterLogin(session: Session, next: string): string {
  if (session.user?.must_change_password) return `/password?next=${encodeURIComponent(next)}`;
  if (!session.instance) return `/select-instance?next=${encodeURIComponent(next)}`;
  return next;
}

export default function LoginPage() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const reset = params.get("reset") === "1";
  const goTo = useGoTo();
  const { data: session } = useSession();
  const login = useLogin();
  const demo = demoCredentials();
  const sso = ssoLogin();
  const ssoError = params.get("sso_error");
  const [showPassword, setShowPassword] = useState(!sso?.passwordAdminOnly);
  const altcha = useRef<DemoAltchaHandle>(null);
  const [altchaError, setAltchaError] = useState<string | null>(null);
  const [proving, setProving] = useState(false);
  const form = useForm({
    mode: "uncontrolled",
    initialValues: { email: "", password: "" },
    validate: {
      email: (v) => (v.trim() ? null : "Email obligatoire."),
      password: (v) => (v ? null : "Mot de passe obligatoire."),
    },
  });

  // Déjà connecté : la page de connexion ne sert à rien.
  useEffect(() => {
    if (session?.user && !login.isPending) goTo(afterLogin(session, next), { replace: true });
  }, [session, next, goTo, login.isPending]);

  return (
    <AuthCard title="Connexion">
      <form onSubmit={form.onSubmit(async (values) => {
        setAltchaError(null);
        let proof: string | undefined;
        if (demo?.altcha) {
          // Démonstration : la preuve est calculée dès l'ouverture de la page ; on attend la fin du calcul.
          setProving(true);
          proof = await altcha.current?.waitPayload().catch(() => undefined);
          setProving(false);
          if (!proof) {
            altcha.current?.reset();
            setAltchaError(ALTCHA_REFUSED);
            return;
          }
        }
        login.mutate({ ...values, altcha: proof }, {
          onSuccess: (s) => goTo(afterLogin(s, next), { replace: true }),
          onError: () => altcha.current?.reset(),   // une preuve ne sert qu'une fois
        });
      })}>
        <Stack>
          {reset && !login.error && <Alert color="lichen" role="status">Mot de passe modifié : connectez-vous avec le nouveau.</Alert>}
          {(altchaError || login.error) && <Alert color="red" role="alert">{altchaError ?? login.error?.message}</Alert>}
          {isStagingPage() && (
            <Alert color="brique" title="Recette" role="note">
              Environnement de test d'Ekylibre : vos données y restent séparées de la production.
              {helpUrl() && (
                <>
                  {" "}Une question ?{" "}
                  <Anchor href={helpUrl()} target="_blank" rel="noopener noreferrer" inherit>
                    Écrire au support de la recette
                  </Anchor>
                </>
              )}
            </Alert>
          )}
          {!isStagingPage() && helpUrl() && (
            <Text size="sm" c="dimmed" ta="center">
              Une question ?{" "}
              <Anchor href={helpUrl()} target="_blank" rel="noopener noreferrer" inherit>Écrire au support</Anchor>
            </Text>
          )}
          {ssoError && <Alert color="red" role="alert">{ssoError}</Alert>}
          {sso && (
            <Button component="a" href={`${sso.url}?next=${encodeURIComponent(next)}`} size="md">
              Se connecter avec mon compte Ekylibre
            </Button>
          )}
          {sso && !showPassword && (
            <Anchor component="button" type="button" size="sm" ta="center" onClick={() => setShowPassword(true)}>
              Administration de Lyvre : connexion par mot de passe
            </Anchor>
          )}
          {demo?.altcha && <DemoAltcha ref={altcha} />}
          {demo && (
            <Alert color="lichen" title="Démonstration">
              <Stack gap="xs">
                <Text size="sm">Données fictives partagées entre visiteurs, remises à zéro chaque nuit.
                  Email : <Code>{demo.email}</Code> · mot de passe : <Code>{demo.password}</Code></Text>
                <Button size="xs" variant="light" w="fit-content"
                  onClick={() => form.setValues({ email: demo.email, password: demo.password })}>
                  Remplir les identifiants
                </Button>
              </Stack>
            </Alert>
          )}
          {showPassword && <>
            <TextInput label="Email" type="email" autoComplete="username" autoFocus={!sso} required
              key={form.key("email")} {...form.getInputProps("email")} />
            <PasswordInput label="Mot de passe" autoComplete="current-password" required
              key={form.key("password")} {...form.getInputProps("password")} />
            <Button type="submit" variant={sso ? "light" : "filled"} loading={proving || login.isPending}>Se connecter</Button>
            {!demo && <Anchor component={AppLink} href="/password/forgot" size="sm" ta="center">Mot de passe oublié ?</Anchor>}
          </>}
          <Anchor href="/about" size="sm" ta="center">Découvrir Lyvre et ses fonctionnalités</Anchor>
        </Stack>
      </form>
    </AuthCard>
  );
}
