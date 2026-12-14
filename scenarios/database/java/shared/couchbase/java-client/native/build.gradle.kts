plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:couchbase:java-client:scenarios"))
    implementation(project(":scenario-sdk"))
    implementation(libs.couchbase)
    implementation(libs.couchbase.tracing.opentelemetry)
}
