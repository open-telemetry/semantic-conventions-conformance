plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:couchbase:java-client:opentelemetry-javaagent"))
    implementation(project(":scenario-support"))
    implementation(project(":scenario-sdk"))
    implementation(libs.couchbase)
    implementation(libs.couchbase.tracing.opentelemetry)
}
