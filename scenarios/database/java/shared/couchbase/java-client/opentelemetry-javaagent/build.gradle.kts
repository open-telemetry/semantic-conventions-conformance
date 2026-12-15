plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(project(":shared:couchbase:java-client:scenarios"))
    implementation(libs.couchbase)
    add("javaAgent", libs.opentelemetry.javaagent)
}
