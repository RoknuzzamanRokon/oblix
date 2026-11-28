# Supplier adapters

One folder per supplier. The folder name is the supplier slug, and the slug in the
adapter's contract must match the slug of the supplier record in the dashboard.

```
suppliers/<slug>/
  adapter.py        adapter class: contract (auth, credentials, operations) and routing
  auth.py           request signing, when the supplier uses its own scheme
  request.py        the request helper every operation uses
  operations/       one module per OBLIX operation: SPEC (default endpoint) and run()
  docs/README.md    documentation links, base URLs, auth, operation mapping, quotas
```

`mock/` is the exception: a single file, loaded only outside production.

An adapter is loaded by the running app only when its module is listed in
`BUILTIN_MODULES` in `../registry.py`. List it there after it has been checked against
the supplier's sandbox.
