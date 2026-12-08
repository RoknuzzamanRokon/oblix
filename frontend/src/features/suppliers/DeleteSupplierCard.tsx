"use client";

import { Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Card } from "@/components/Card";
import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, TextInput } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { apiFetch, errorMessage } from "@/lib/api";
import type { SupplierDetail } from "@/types/registry";

/** Super admins only (suppliers.delete). For a supplier entered by mistake: its slug and code
 * cannot be changed. OBLIX refuses it while the supplier has connections. */
export function DeleteSupplierCard({ supplier }: { supplier: SupplierDetail }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function close() {
    setOpen(false);
    setTyped("");
    setError(null);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (typed !== supplier.slug) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch<void>(`/api/v1/admin/suppliers/${supplier.id}`, { method: "DELETE" });
      router.push("/suppliers");
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <Card title="Delete supplier">
      <p className="text-[13px] text-ink-muted">
        For a supplier entered by mistake: its slug and code cannot be changed. Only a supplier without connections can be deleted;
        one that clients use can only be disabled.
      </p>
      <div className="mt-3">
        <Button variant="danger" icon={Trash2} onClick={() => setOpen(true)}>
          Delete supplier…
        </Button>
      </div>
      <Modal
        open={open}
        title={`Delete ${supplier.supplier_name}?`}
        description="The supplier, its capabilities and allowed hosts are deleted. Request logs keep its slug. This cannot be undone."
        onClose={close}
      >
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label={`Type the slug ${supplier.slug} to confirm`} htmlFor="delete_supplier_slug">
            <TextInput
              id="delete_supplier_slug"
              className="font-mono"
              autoComplete="off"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={supplier.slug}
            />
          </Field>
          <ErrorBanner message={error} />
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={close}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" icon={Trash2} disabled={busy || typed !== supplier.slug}>
              {busy ? "Deleting…" : "Delete supplier"}
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
