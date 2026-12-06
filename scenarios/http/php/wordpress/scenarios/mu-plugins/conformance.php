<?php

// Copyright The OpenTelemetry Authors
// SPDX-License-Identifier: Apache-2.0

declare(strict_types=1);

use OpenTelemetry\Conformance\Http\Contract;
use OpenTelemetry\Conformance\Http\ServerWorkload;

$conformanceRoutes = [
    '^health$' => 'index.php?conformance_route=health',
    '^users/([^/]+)$'
        => 'index.php?conformance_route=users&conformance_user_id=$matches[1]',
    '^items$' => 'index.php?conformance_route=items',
    '^status/([0-9]+)$'
        => 'index.php?conformance_route=status&conformance_status_code=$matches[1]',
];

// WordPress does not generate a rewrite table with plain permalinks.
$withRoutes = static fn (mixed $rules): array =>
    $conformanceRoutes + (is_array($rules) ? $rules : []);
add_filter('option_rewrite_rules', $withRoutes);
add_filter('default_option_rewrite_rules', $withRoutes);

add_action('template_redirect', static function () use ($conformanceRoutes): void {
    global $wp, $wp_query;
    if (!isset($conformanceRoutes[$wp->matched_rule ?? ''])) {
        return;
    }

    $requestBody = file_get_contents('php://input');
    $response = ServerWorkload::respond(
        $_SERVER['REQUEST_METHOD'],
        $_SERVER['REQUEST_URI'],
        $requestBody === false ? null : $requestBody,
    );

    $wp_query->is_404 = $response->statusCode === 404;
    status_header($response->statusCode);
    header('Content-Type: ' . Contract::CONTENT_TYPE);
    echo $response->body;
    exit;
}, PHP_INT_MIN);
