// Aide (recette et production de la plateforme, partout où elle est configurée) : formulaire identifié qui crée
// un ticket Zammad par billing (POST /api/v1/support/tickets), ou, à défaut, le lien d'aide ZAMMAD_HELP_URL
// (mailto: ou formulaire web). En recette, dans le bandeau « Recette » (« Aide de la recette ») ; ailleurs, dans
// l'en-tête (« Aide »). Sans réglage (installation autonome), rien n'apparaît.
import { useState } from "react";
import { Alert, Anchor, Button, CopyButton, Group, Modal, Stack, Text, TextInput, Textarea } from "@mantine/core";
import { useMutation } from "@tanstack/react-query";
import { api, ApiError } from "../../api/client";

export const SUBJECT_MAX = 150;
export const MESSAGE_MAX = 5000;

/** Clé d'idempotence de la demande (UUID v4), tirée à l'ouverture du formulaire. */
function newRequestId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const hex = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/** Adresse e-mail d'un lien `mailto:`, ou null. */
export function mailtoAddress(url?: string): string | null {
  if (!url || !url.toLowerCase().startsWith("mailto:")) return null;
  return decodeURIComponent(url.slice("mailto:".length).split("?")[0]) || null;
}

/** Repli : l'adresse du support en clair (copiable), ou le lien du formulaire web. */
export function HelpAddress({ helpUrl }: { helpUrl: string }) {
  const address = mailtoAddress(helpUrl);
  if (!address) {
    return <Anchor href={helpUrl} inherit>{helpUrl}</Anchor>;
  }
  return (
    <Group gap={6} wrap="nowrap" component="span" display="inline-flex">
      <Text span inherit ff="monospace">{address}</Text>
      <CopyButton value={address}>
        {({ copied, copy }) => (
          <Button size="compact-xs" variant="subtle" onClick={copy}>{copied ? "Copiée" : "Copier"}</Button>
        )}
      </CopyButton>
    </Group>
  );
}

interface Ticket { ticket_number: string }

function SupportModal({ opened, onClose, helpUrl, title }: {
  opened: boolean; onClose: () => void; helpUrl?: string; title: string;
}) {
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [requestId, setRequestId] = useState(newRequestId);
  const send = useMutation<Ticket, ApiError>({
    mutationFn: () => api.post<Ticket>("/api/v1/support/tickets", {
      subject: subject.trim(), message: message.trim(), request_id: requestId, page_url: window.location.href,
    }),
  });

  const close = () => {
    if (send.isSuccess) {
      // Demande envoyée : la suivante repart d'un formulaire vide, avec une nouvelle clé.
      setSubject("");
      setMessage("");
      setRequestId(newRequestId());
      send.reset();
    }
    onClose();
  };

  const error = send.error;
  const fallback = error && (error.status === 503 || error.status === 0 || "help_url" in error.details) ? helpUrl : undefined;
  const ready = subject.trim().length > 0 && message.trim().length > 0;

  return (
    <Modal opened={opened} onClose={close} title={title} size="lg">
      {send.isSuccess ? (
        <Stack>
          <Alert color="green" role="status">
            Demande n° {send.data.ticket_number} envoyée, la réponse arrivera par e-mail.
          </Alert>
          <Group justify="flex-end"><Button onClick={close}>Fermer</Button></Group>
        </Stack>
      ) : (
        <form onSubmit={(event) => { event.preventDefault(); if (ready) send.mutate(); }}>
          <Stack>
            <Text size="sm" c="dimmed">
              Votre demande est transmise au support d'Ekylibre avec votre compte et l'instance en cours ; la réponse
              arrivera par e-mail.
            </Text>
            <TextInput label="Objet" required maxLength={SUBJECT_MAX} value={subject}
              onChange={(e) => setSubject(e.currentTarget.value)} error={error?.fields.subject} />
            <Textarea label="Message" required autosize minRows={5} maxRows={14} maxLength={MESSAGE_MAX} value={message}
              onChange={(e) => setMessage(e.currentTarget.value)} error={error?.fields.message} />
            {error && (
              <Alert color="red" role="alert">
                {error.message}
                {fallback && <> Écrivez-nous directement : <HelpAddress helpUrl={fallback} /></>}
              </Alert>
            )}
            <Group justify="flex-end">
              <Button variant="default" onClick={close}>Annuler</Button>
              <Button type="submit" loading={send.isPending} disabled={!ready || send.isPending}>Envoyer</Button>
            </Group>
          </Stack>
        </form>
      )}
    </Modal>
  );
}

/** Lien d'aide (`label`, « Aide » par défaut) : formulaire si `form`, sinon le lien d'aide (même onglet), suivi
 * de son adresse en clair si `showAddress` (bandeau ; pas dans l'en-tête, trop étroit). */
export function SupportHelp({ helpUrl, form, label = "Aide", showAddress = true }: {
  helpUrl?: string; form?: boolean; label?: string; showAddress?: boolean;
}) {
  const [opened, setOpened] = useState(false);
  if (form) {
    return (
      <>
        <Anchor component="button" type="button" inherit onClick={() => setOpened(true)}>{label}</Anchor>
        <SupportModal opened={opened} onClose={() => setOpened(false)} helpUrl={helpUrl} title={label} />
      </>
    );
  }
  if (!helpUrl) return null;
  return (
    <>
      <Anchor href={helpUrl} inherit>{label}</Anchor>
      {showAddress && mailtoAddress(helpUrl) && <> : <HelpAddress helpUrl={helpUrl} /></>}
    </>
  );
}
