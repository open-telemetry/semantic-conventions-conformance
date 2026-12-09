# Copyright The OpenTelemetry Authors
# SPDX-License-Identifier: Apache-2.0

create_namespace 'conformance' unless list_namespace.include?('conformance')
create 'conformance:items', 'data' unless exists 'conformance:items'
put 'conformance:items', 'seed', 'data:name', 'seed'
