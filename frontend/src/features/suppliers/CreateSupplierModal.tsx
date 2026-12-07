"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, TextArea, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { apiFetch, errorMessage } from "@/lib/api";
import type { SupplierDetail } from "@/types/registry";

export function CreateSupplierModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const router = useRouter();
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const supplier = await apiFetch<SupplierDetail>("/api/v1/admin/suppliers", {
        json: {
          supplier_code: code,
          supplier_name: name,
          slug: slug || null,
          description: description || null,
        },
      });
      router.push(`/suppliers/${supplier.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Modal open={open} title="New supplier" onClose={onClose}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <Field label="Supplier code" htmlFor="supplier_code" hint="Stored upper-case. Cannot be changed later.">
          <TextInput id="supplier_code" className="font-mono" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="TBO" />
        </Field>
        <Field label="Supplier name" htmlFor="supplier_name">
          <TextInput id="supplier_name" required value={name} onChange={(e) => setName(e.target.value)} placeholder="TBO Holidays" />
        </Field>
        <Field
          label="Slug"
          htmlFor="supplier_slug"
          hint="Used in client API URLs (/connections/{slug}/…) and to pick the adapter. The case is kept as written (eLonghotel) and matched ignoring case. Defaults to the code in lower-case."
        >
          <TextInput id="supplier_slug" className="font-mono" value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="tbo" />
        </Field>
        <Field label="Description" htmlFor="supplier_description">
          <TextArea id="supplier_description" value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
        <ErrorBanner message={error} />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" disabled={busy || !code || !name}>
            {busy ? "Creating…" : "Create supplier"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
