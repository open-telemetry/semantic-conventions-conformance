# WordPress HTTP conformance scenarios

This server workload is measured with WordPress auto-instrumentation. Its
self-contained fixture uses `pdo_sqlite` in addition to the
[shared PHP prerequisites](../README.md).

WordPress installs its pinned core and SQLite drop-in through Composer,
creates its local database once, and loads a must-use plugin that answers the
shared contract after `WP::main()` runs. The fixture needs no external service.
See the [PHP run instructions](../README.md#running).
