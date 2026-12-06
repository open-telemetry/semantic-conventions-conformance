# CodeIgniter HTTP conformance scenarios

This server workload is measured with CodeIgniter auto-instrumentation. It
needs the `intl` extension in addition to the
[shared PHP prerequisites](../README.md).

CodeIgniter copies its pinned framework app skeleton into an ignored runtime
directory during Composer install, then overlays the committed routes and
controller. The fixture needs no external service. See the
[PHP run instructions](../README.md#running).
