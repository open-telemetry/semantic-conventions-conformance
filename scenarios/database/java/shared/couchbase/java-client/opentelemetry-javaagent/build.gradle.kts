plugins {
    id("otel-conformance.scenario-launcher")
}

dependencies {
    implementation(libs.couchbase)
    implementation(project(":scenario-support"))
    add("javaAgent", libs.opentelemetry.javaagent)
}
