"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, TextArea, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { apiFetch, errorMessage } from "@/lib/api";
import type { Client } from "@/types/registry";

export function CreateClientModal({
  open,
  onClose,
  onCreated,
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (client: Client) => void;
}) {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const client = await apiFetch<Client>("/api/v1/admin/clients", {
        json: { client_code: code, client_name: name, description: description || null },
      });
      setCode("");
      setName("");
      setDescription("");
      onCreated(client);
      router.push(`/clients/${client.id}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="New client" onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Field label="Client code" htmlFor="client_code" hint="Letters, digits, _ and -. Stored upper-case. Cannot be changed later.">
          <TextInput id="client_code" className="font-mono" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="XCLIENT" />
        </Field>
        <Field label="Client name" htmlFor="client_name">
          <TextInput id="client_name" required value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Description" htmlFor="client_description">
          <TextArea id="client_description" value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <ErrorBanner message={error} />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={busy || !code || !name}>
            {busy ? "Creating…" : "Create client"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
