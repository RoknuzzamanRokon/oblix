"use client";

import Link from "next/link";
import { useState } from "react";

import { Status } from "@/components/StatusPill";
import { Button } from "@/components/ui/Button";
import { EmptyState, ErrorBanner, Loading } from "@/components/ui/Feedback";
import { Select, TextInput } from "@/components/ui/Field";
import { Pagination } from "@/components/ui/Pagination";
import { Table, Td, Th } from "@/components/ui/Table";
import { useAuth } from "@/features/auth/AuthProvider";
import { CreateSupplierModal } from "@/features/suppliers/CreateSupplierModal";
import { formatDateTime } from "@/lib/format";
import { buildQuery, useApi, useDebounced } from "@/lib/hooks/useApi";
import type { Paginated } from "@/types/api";
import type { Supplier } from "@/types/registry";

const PAGE_SIZE = 25;

export function SupplierList() {
  const { can } = useAuth();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(false);
  const term = useDebounced(search);

  const { data, error, loading } = useApi<Paginated<Supplier>>(
    `/api/v1/admin/suppliers${buildQuery({ search: term, status, page, page_size: PAGE_SIZE })}`,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <TextInput
          aria-label="Search suppliers"
          placeholder="Search code, name or slug…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          className="max-w-xs"
        />
        <Select
          aria-label="Status filter"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="w-40"
        >
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="disabled">Disabled</option>
        </Select>
        <div className="flex-1" />
        {can("suppliers.write") ? <Button onClick={() => setCreating(true)}>New supplier</Button> : null}
      </div>

      <ErrorBanner message={error} />
      {loading && !data ? <Loading /> : null}
      {data && data.items.length === 0 ? (
        <EmptyState title="No suppliers found">
          {term || status ? "Try a different search or filter." : "Register the first supplier integration."}
        </EmptyState>
      ) : null}
      {data && data.items.length > 0 ? (
        <>
          <Table
            head={
              <tr>
                <Th>Code</Th>
                <Th>Name</Th>
                <Th>Slug</Th>
                <Th>Status</Th>
                <Th>Updated</Th>
              </tr>
            }
          >
            {data.items.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <Td>
                  <Link href={`/suppliers/${s.id}`} className="font-mono text-sm font-medium text-ink-900 hover:underline">
                    {s.supplier_code}
                  </Link>
                </Td>
                <Td>{s.supplier_name}</Td>
                <Td className="font-mono text-slate-500">{s.slug}</Td>
                <Td>
                  <Status value={s.status} />
                </Td>
                <Td className="text-slate-500">{formatDateTime(s.updated_at)}</Td>
              </tr>
            ))}
          </Table>
          <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPage={setPage} />
        </>
      ) : null}

      <CreateSupplierModal open={creating} onClose={() => setCreating(false)} />
    </div>
  );
}
