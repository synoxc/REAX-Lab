# Security

## Supported release

The current development release is 0.1.x. Run the server as an unprivileged user on Linux. Use only inputs covered by ownership, permission, and applicable license terms.

The worker processes at most 8 MiB per artifact. It reads through stdin and emits metadata on stdout. CPU, memory, wall-time and descriptor limits bound the worker. Before artifact parsing, Linux seccomp restricts filesystem opens, network access and process creation. The worker inherits standard streams and has a reduced environment. The dashboard limits concurrent static inspections to two workers and discards uploaded bytes after answering.

The HTTP service defaults to loopback and has no built-in authentication or multi-user authorization. If a hosted preview is needed, use an authenticated portal. Treat the dashboard and MCP output as workspace access. Local notes, submissions, labels and source snippets may be sensitive, so grant workspace access accordingly. The database is local storage and is unencrypted. This project does not provide a hardened multi-tenant artifact processing service.

Only the local operator can add an artifact with `authorize`. The MCP server accepts approved identifiers and exposes no arbitrary path reads or artifact registration. Approved inventories are persisted. The operator separately enables source sharing or compiled code recovery. Binary bytes are processed by the restricted worker and discarded. Any requested recovery results are stored as derived C with byte-range evidence. Revoke removes future lookup access. Review what the selected agent client sends to its model provider.

## Reporting vulnerabilities

Use the repository's private vulnerability reporting feature when available. For a private checkout before public release, contact the repository owner privately. Include the affected version, relevant component, impact and a minimal safe description. Keep credentials, private source, and real third-party artifacts out of reports.
