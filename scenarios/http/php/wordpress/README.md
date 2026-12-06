# WordPress HTTP conformance scenarios

This server workload is measured with WordPress auto-instrumentation. Its
self-contained fixture uses `pdo_sqlite` in addition to the
[shared PHP prerequisites](../README.md).

Composer installs WordPress and its SQLite drop-in. The fixture creates its
own database, so no external service is needed. See the
[PHP run instructions](../README.md#running).
